"""Exact coherent/flag integration gates and registered fixed-cohort sampling."""

from pathlib import Path
import os
import resource
import sys
import time
import numpy as np
import stim
from pulse_calibration_worker import ROOT,load,save,sha
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.e7_sampler import (compile_sector,characteristics,convert_masks,failure_effect,exact_distribution,
    sample_mixture,save_kernels,load_kernels,probabilities)
from qldpc_study.e7_support import state_bundle,seed_for,event_description,exact_events,empirical_events,normalized_weights
from qldpc_study.window_context import SectorContext,preparation,SUPPORT
from qldpc_study.window_interface import FLAGS,PAULIS,tensor
from qldpc_study.clifford_context import CliffordContext,pullback
from qldpc_study.dynamics import logical_cnot


def circuit(basis):
    return stim.Circuit.from_file(str(ROOT/'reference/bb8-baseline/qualification'/('primary_circuit.stim' if basis=='x' else 'z_basis_circuit.stim')))


def sealed(path):
    path=ROOT/path; row=load(path)
    assert sha(path)==load(path.parent/'result_digest.json')['sha256']
    archive=path.parent/row['best']['archive']
    assert sha(archive)==row['best']['sha256']
    return row,archive


def original_character(c,query):
    P=stim.PauliString(c.next_wire)
    for i,q in enumerate(c.records):
        if int(query)>>i&1: P[q]=3
    P,weight=pullback(P,c.operations)
    return 0. if any(a in (1,2) for a in P) else float(weight*P.sign.real)


def baseline_state(context):
    local,_=preparation(context); U=logical_cnot(4,2,3)@logical_cnot(4,0,1)
    return U@tensor(local)@U.conj().T


def audit_baseline(c,basis,config,kernel,rho):
    rng=np.random.default_rng(seed_for(config['master_seed'],basis,'record_audit'))
    queries=np.r_[np.array([1<<i for i in range(32)],dtype=np.uint64),rng.integers(0,1<<32,128,dtype=np.uint64)]
    maximum=0.
    for letter,q in (('I',None),('X',5),('Z',4)):
        P=np.eye(16) if q is None else tensor([PAULIS['IXYZ'.index(letter)] if target==q else PAULIS[0] for target in SUPPORT])
        actual=characteristics(kernel,P@rho@P.conj().T,queries)
        changed=stim.Circuit(); inserted=False
        for instruction in c.flattened():
            changed.append(instruction)
            if not inserted and instruction.name=='CX':
                if q is not None: changed.append(letter+'_ERROR',[q],1)
                inserted=True
        full=CliffordContext(changed)
        expected=np.array([original_character(full,v) for v in queries])
        maximum=max(maximum,float(abs(actual-expected).max()))
    assert maximum<=config['admission']['baseline_record_guard']
    records=rng.integers(0,1<<32,256,dtype=np.uint64)
    check_converter(c,kernel,records)
    return dict(maximum_full_record_parity_error=maximum,parity_queries_per_signature=len(queries),signatures=3,
        arbitrary_record_conversions=256,status='PASS')


def check_converter(c,kernel,records):
    bits=((records[:,None]>>np.arange(32,dtype=np.uint64))&1).astype(bool)
    expected=c.compile_m2d_converter().convert(measurements=bits,append_observables=True)
    converted=convert_masks(records,kernel['converter_masks'])
    actual=((converted[:,None]>>np.arange(18,dtype=np.uint64))&1).astype(bool)
    assert np.array_equal(actual,expected),'Measurement order or converter offset changed'
    return converted


def decoder_job(job,plan,attempt):
    from qldpc.decoders import SinterDecoder
    c=circuit(job['basis']); cfg=load(ROOT/'reference/bb8-baseline/qualification/decoders.json')
    dem=c.detector_error_model(decompose_errors=False)
    decoder=SinterDecoder(**cfg['sinter_settings'],**cfg['primary']['constructor_kwargs']).compile_decoder_for_dem(dem)
    effective={}
    for key,value in cfg['primary']['effective_settings'].items():
        actual=getattr(decoder.decoder,key)
        actual=actual.tolist() if isinstance(actual,np.ndarray) else actual
        assert actual==value,(key,actual,value)
        effective[key]=actual
    patterns=np.arange(65536,dtype=np.uint32)
    packed=np.column_stack([patterns&255,patterns>>8]).astype(np.uint8)
    started=time.monotonic(); table=decoder.decode_shots_bit_packed(packed)[:,0]
    assert table.shape==(65536,) and table.max()<4 and table[0]==0
    fresh=SinterDecoder(**cfg['sinter_settings'],**cfg['primary']['constructor_kwargs']).compile_decoder_for_dem(dem)
    rng=np.random.default_rng(seed_for(plan['config']['master_seed'],job['basis'],'decoder_audit'))
    probes=rng.choice(65536,512,replace=False)
    assert np.array_equal(fresh.decode_shots_bit_packed(packed[probes[::-1]])[:,0],table[probes[::-1]])
    context=SectorContext(c,(0,0,0,0)); kernel=compile_sector(context); rho=baseline_state(context)
    audit=audit_baseline(c,job['basis'],plan['config'],kernel,rho)
    effect,chi=failure_effect(kernel,table)
    distribution=exact_distribution(kernel,rho,chi)
    indices=np.arange(1<<18,dtype=np.uint64)
    bad=(indices>>16)!=table[(indices&65535).astype(int)]
    rate=float(np.trace(rho@effect).real)
    assert abs(rate-float(distribution[bad].sum()))<1e-10
    file=attempt/'decoder.npz'
    np.savez_compressed(file,table=table,baseline_rho=rho,baseline_failure_effect=effect,baseline_joint=distribution)
    return dict(archive=file.name,sha256=sha(file),effective_settings=effective,lookup_entries=65536,
        direct_reordered_checks=512,decoder_and_audit_seconds=time.monotonic()-started,
        exact_baseline_rate=rate,record_audit=audit)


def load_states(plan,basis):
    result={role:{} for role in ('reference','time','basis')}
    for item in plan['physical_sources']:
        with np.load(ROOT/item['archive']) as data:
            result[item['role']].update(state_bundle(data,basis,item['arm']))
    return result


def rate(kernels,blocks,effects):
    weights,correction=normalized_weights(blocks)
    value=0.
    for weight,rho,effect,kernel in zip(weights,blocks,effects,kernels):
        if weight:
            p,fix=probabilities(kernel,rho/np.trace(rho).real)
            correction+=weight*fix
            value+=weight*float(np.trace((rho/np.trace(rho).real)@effect).real)
    assert correction<1e-9
    return value,correction


def validation_job(job,plan,attempt):
    config=plan['config']; c=circuit(job['basis'])
    decoder,archive=sealed(job['decoder_result'])
    with np.load(archive) as data: table=data['table']
    contexts=[SectorContext(c,flags,job['bridge'],job['leaked_one']) for flags in FLAGS]
    kernels=[compile_sector(context) for context in contexts]
    assert len(contexts[0].records)==32
    effects=[]; noise=[]
    for k in kernels:
        effect,chi=failure_effect(k,table); effects.append(effect); noise.append(chi)
    states=load_states(plan,job['basis']); description=event_description(contexts[0])
    source=load(ROOT/plan['window_review'])
    window=next(w for w in source['windows'] if all(w['job'][key]==job[key] for key in ('basis','bridge','leaked_one')))
    rates={}; event_errors=[]; extra={}; exact_reference={}; correction=0.
    for role,arms in states.items():
        rates[role]={}
        for arm,blocks in arms.items():
            rates[role][arm],fix=rate(kernels,blocks,effects); correction=max(correction,fix)
            rows,fix=exact_events(kernels,blocks,description); correction=max(correction,fix)
            physical=arm.removeprefix('independent_'); label='independent' if arm.startswith('independent_') else 'reference'
            expected=next(case for case in window['cases'] if case['arm']==physical and case['role']==role)['events'][label]
            error=max(abs(a['probability']-b['probability']) for a,b in zip(rows,expected))
            assert error<=config['admission']['physical_event_guard'],(arm,role,error)
            event_errors.append(dict(role=role,arm=arm,maximum_error=error))
            if role=='reference': exact_reference[arm]=rows
    variations=[]
    for arm in config['physical_arms']:
        time_error=abs(rates['reference'][arm]-rates['time'][arm]); basis_error=abs(rates['basis'][arm]-rates['time'][arm])
        assert max(time_error,basis_error)<=config['admission']['decoded_reference_variation']
        variations.append(dict(arm=arm,time=time_error,basis=basis_error))
    indices=np.arange(1<<18,dtype=np.uint64); bad=(indices>>16)!=table[(indices&65535).astype(int)]
    distributions={}
    for arm,blocks in states['reference'].items():
        weights,_=normalized_weights(blocks); distribution=np.zeros(1<<18)
        for weight,kernel,rho,chi in zip(weights,kernels,blocks,noise):
            if weight: distribution+=weight*exact_distribution(kernel,rho/np.trace(rho).real,chi)
        assert abs(float(distribution[bad].sum())-rates['reference'][arm])<1e-10
        distributions['joint_'+arm]=distribution
        for i,rho in enumerate(blocks): extra[f'rho_{arm}_s{i}']=rho
    ideal=[np.zeros((2**(4-sum(f)),)*2,complex) for f in FLAGS]; ideal[0]=baseline_state(contexts[0])
    ideal_rate,_=rate(kernels,ideal,effects)
    assert abs(ideal_rate-decoder['best']['exact_baseline_rate'])<1e-10
    for i,rho in enumerate(ideal): extra[f'rho_ideal_window_s{i}']=rho
    for i,effect in enumerate(effects): extra[f'effect_s{i}']=effect
    pilot=[]; sampling_started=time.monotonic()
    comparisons=12*4*143
    bound=float(np.sqrt(np.log(2*comparisons/config['admission']['pilot_family_false_alarm'])/(2*config['pilot_shots_per_arm'])))
    for arm,blocks in states['reference'].items():
        seed=seed_for(config['master_seed'],'pilot',job['basis'],job['bridge'],job['leaked_one'],arm)
        records,flags,fix=sample_mixture(kernels,blocks,config['pilot_shots_per_arm'],seed)
        correction=max(correction,fix); converted=check_converter(c,kernels[0],records)
        actual=empirical_events(converted,records); error=max(abs(actual[e['event']]-e['probability']) for e in exact_reference[arm])
        failures=int(np.count_nonzero((converted>>16)!=table[(converted&65535).astype(int)]))
        rate_error=abs(failures/len(records)-rates['reference'][arm])
        assert max(error,rate_error)<=bound
        pilot.append(dict(arm=arm,seed=seed,shots=len(records),failures=failures,event_maximum_sampling_difference=error,
            failure_rate_sampling_difference=rate_error,Hoeffding_bound=bound))
        extra[f'pilot_{arm}_records']=records.astype(np.uint32); extra[f'pilot_{arm}_flags']=flags
    sampling_seconds=time.monotonic()-sampling_started
    file=attempt/'compiled_model.npz'; save_kernels(file,kernels,extra)
    np.savez_compressed(attempt/'exact_joint.npz',**distributions)
    save(attempt/'integration_review.json',dict(status='PASS',job=job,event_errors=event_errors,exact_rates=rates,
        decoded_numerical_variations=variations,pilot=pilot,maximum_probability_roundoff_correction=correction,
        exact_baseline_rate=ideal_rate,scope=plan['config']['scope']))
    return dict(archive=file.name,sha256=sha(file),review='integration_review.json',review_sha256=sha(attempt/'integration_review.json'),
        exact_joint_file='exact_joint.npz',exact_joint_sha256=sha(attempt/'exact_joint.npz'),sampling_seconds=sampling_seconds,
        integration_status='PASS',exact_rates=rates['reference'],maximum_event_error=max(v['maximum_error'] for v in event_errors))


def sampling_job(job,plan,attempt):
    config=plan['config']; c=circuit(job['basis']); compiled,archive=sealed(job['compiled_result']); decoder,decoder_path=sealed(job['decoder_result'])
    with np.load(decoder_path) as data: table=data['table']
    arrays={}; rows=[]; started=time.monotonic()
    with np.load(archive) as data:
        kernels=load_kernels(data)
        for arm in job['arms']:
            if arm!='native_stim': blocks=[data[f'rho_{arm}_s{i}'] for i in range(16)]
            exact=decoder['best']['exact_baseline_rate'] if arm in ('ideal_window','native_stim') else compiled['best']['exact_rates'][arm]
            for repeat in range(config['independent_repeats']):
                shots=(job['target']-job['previous_target'])//config['independent_repeats']
                seed=seed_for(config['master_seed'],'main',job['basis'],job.get('bridge','baseline'),job.get('leaked_one','baseline'),arm,job['target'],repeat)
                if arm=='native_stim':
                    bits=c.compile_sampler(seed=seed).sample(shots)
                    records=np.sum(bits.astype(np.uint64)*(np.uint64(1)<<np.arange(32,dtype=np.uint64)),axis=1)
                    flags=np.zeros(shots,dtype=np.uint8); correction=0.
                else:
                    records,flags,correction=sample_mixture(kernels,blocks,shots,seed)
                converted=check_converter(c,kernels[0],records)
                prediction=table[(converted&65535).astype(int)]; actual=(converted>>16).astype(np.uint8)
                failed=actual!=prediction; leaked=flags!=0
                prefix=f'{arm}_r{repeat}'
                arrays[prefix+'_records']=records.astype(np.uint32); arrays[prefix+'_flags']=flags
                rows.append(dict(arm=arm,repeat=repeat,seed=seed,shots=shots,failures=int(failed.sum()),
                    logical0_failures=int(((actual^prediction)&1).astype(bool).sum()),logical1_failures=int(((actual^prediction)&2).astype(bool).sum()),
                    leaked_shots=int(leaked.sum()),failures_with_leakage=int((failed&leaked).sum()),
                    failures_without_leakage=int((failed&~leaked).sum()),exact_finite_model_rate=exact,
                    probability_roundoff_correction=correction,discarded_shots=0))
    file=attempt/'samples.npz'; np.savez_compressed(file,**arrays)
    save(attempt/'sampling_review.json',dict(status='PASS',job=job,rows=rows,seconds=time.monotonic()-started,
        scope='All leakage sectors included; frozen flag-unaware baseline BP+OSD lookup; no physical hypothesis pooling.'))
    return dict(archive=file.name,sha256=sha(file),review='sampling_review.json',review_sha256=sha(attempt/'sampling_review.json'),rows=rows,
        sampling_seconds=time.monotonic()-started)


def run_job(payload):
    started=time.monotonic(); job=payload['job']; plan=payload['plan']; directory=Path(payload['directory'])
    attempts=directory/'attempts'; attempts.mkdir(exist_ok=True)
    attempt=attempts/f'{len(list(attempts.iterdir()))+1:04d}'; attempt.mkdir()
    save(attempt/'started.json',dict(job=job,pid=os.getpid()))
    try:
        for name,digest in {**plan['sources'],**plan['inputs']}.items(): assert sha(ROOT/name)==digest,name
        best=decoder_job(job,plan,attempt) if job['kind']=='decoder' else validation_job(job,plan,attempt) if job['kind']=='integration' else sampling_job(job,plan,attempt)
        for key in ('archive','review','exact_joint_file'):
            if key in best: best[key]=str((attempt/best[key]).relative_to(directory))
        result=dict(status='PASS',job=job,best=best,source_signature=payload['source_signature'],pid=os.getpid(),history=[],cache_hits=0,
            worker_wall_seconds=time.monotonic()-started,worker_peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    except Exception as exc:
        import traceback
        (attempt/'traceback.txt').write_text(traceback.format_exc())
        result=dict(status='FAIL',job=job,source_signature=payload['source_signature'],pid=os.getpid(),history=[],
            error=f'{type(exc).__name__}: {exc}',worker_wall_seconds=time.monotonic()-started)
    save(attempt/'result.json',result)
    if result['status']=='PASS':
        save(directory/'result.json',result); save(directory/'result_digest.json',dict(sha256=sha(directory/'result.json')))
    return result
