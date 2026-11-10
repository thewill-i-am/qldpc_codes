"""Registered all-sector and convex-channel audits; no parent-artifact edits."""

import itertools
import os
from pathlib import Path
import resource
import sys
import time
import numpy as np
import stim
from pulse_calibration_worker import ROOT,load,save,sha
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.window_context import SectorContext,evaluate as legacy_evaluate
from qldpc_study.window_record_alignment import evaluate
from qldpc_study.window_interface import FLAGS,PAULIS,tensor,moments
from qldpc_study.e7_closure_checks import rename_internal_wires,complete_trace_normalize,mix_blocks,characteristic_operators
from qldpc_study.e7_sampler import (compile_sector,characteristics,convert_masks,load_kernels,noise_characteristic,
    probabilities,fwht,parity,sample_mixture)
from qldpc_study.e7_support import seed_for,event_description,exact_events,normalized_weights,intervals


def core_operator(context,query,window=False,data=()):
    records=tuple(q for i,q in enumerate(context.records) if int(query)>>i&1)
    label,weight=context.response(records,tuple(data),window)
    digits=[(label//4**i)%4 for i in reversed(range(len(context.live)))]
    return weight*tensor([PAULIS[a] for a in digits])


def direct_cq(contexts,blocks):
    output=np.zeros((4,9,9),complex)
    for flags,context,rho in zip(FLAGS,contexts,blocks):
        live=[j for j,i in enumerate((1,3)) if not flags[i]]
        idx=[]
        for bits in itertools.product((0,1),repeat=len(live)):
            iterator=iter(bits)
            idx.append(np.ravel_multi_index(tuple(2 if flags[i] else next(iterator) for i in (1,3)),(3,3)))
        for label in itertools.product(range(4),repeat=len(live)):
            data=tuple(((4,5)[j],a) for j,a in zip(live,label) if a)
            values=[np.trace(rho@core_operator(context,a+2*b,True,data)).real for a,b in itertools.product((0,1),repeat=2)]
            matrix=tensor([PAULIS[a] for a in label])
            for c,(u,v) in enumerate(itertools.product((0,1),repeat=2)):
                coefficient=sum((-1)**(a*u+b*v)*x for (a,b),x in zip(itertools.product((0,1),repeat=2),values))/(4*2**len(live))
                output[c][np.ix_(idx,idx)]+=coefficient*matrix
    return output


def sector_audit(job,config,circuit,arrays):
    contexts=[SectorContext(circuit,f,job['bridge'],job['leaked_one']) for f in FLAGS]
    rng=np.random.default_rng(seed_for(config['master_seed'],'sector',job['basis'],job['bridge'],job['leaked_one']))
    description=event_description(contexts[0])
    queries=np.array(sorted({0,*[1<<i for i in range(32)],*[q for name,qs,cs in description for q in qs],
        *map(int,rng.integers(0,1<<32,config['random_record_parities'],dtype=np.uint64))}),dtype=np.uint64)
    arrays['queries']=queries
    renamed=[]; kernels=[]; states={family:[] for family in config['state_families']}; checks=[]
    converted_bits=((queries[:,None]>>np.arange(32,dtype=np.uint64))&1).astype(bool)
    expected_conversion=circuit.compile_m2d_converter().convert(measurements=converted_bits,append_observables=True)
    for i,(flags,context) in enumerate(zip(FLAGS,contexts)):
        permutation=np.arange(context.next_wire); permutation[16:]=rng.permutation(permutation[16:])
        other=rename_internal_wires(context,permutation); renamed.append(other)
        a=compile_sector(context); b=compile_sector(other); kernels.append(a)
        arrays[f'permutation_s{i}']=permutation
        arrays[f'converter_s{i}']=a['converter_masks']
        for kernel in (a,b):
            value=convert_masks(queries,kernel['converter_masks'])
            assert np.array_equal(expected_conversion,((value[:,None]>>np.arange(18,dtype=np.uint64))&1).astype(bool))
        operator_a=characteristic_operators(a,queries); operator_b=characteristic_operators(b,queries)
        heisenberg=np.array([core_operator(context,q) for q in queries])
        other_heisenberg=np.array([core_operator(other,q) for q in queries])
        matrix_error=max(float(abs(np.linalg.eigvalsh(x-y)).max()) for x,y in
            ((operator_a,operator_b),(operator_a,heisenberg),(heisenberg,other_heisenberg)))
        assert matrix_error<=config['guards']['exact']
        per_state=[]; d=2**len(context.live)
        for family in config['state_families']:
            A=rng.normal(size=(d,1 if family=='pure' else d))+1j*rng.normal(size=(d,1 if family=='pure' else d))
            rho=A@A.conj().T/np.linalg.norm(A)**2
            states[family].append(rho/16)
            values=np.array([characteristics(a,rho,queries),characteristics(b,rho,queries),
                np.einsum('ij,qji->q',rho,heisenberg).real,np.einsum('ij,qji->q',rho,other_heisenberg).real])
            error=float(np.max(abs(values-values[0])))
            assert error<=config['guards']['exact']
            arrays[f'{family}_rho_s{i}']=rho; arrays[f'{family}_characters_s{i}']=values
            per_state.append(dict(family=family,maximum_character_error=error))
        measurements=[r for r in context.boundary_log if r['operation'] in ('M','MX')]
        for local,qubit,record in ((0,8,0),(2,9,1)):
            first=next(r for r in measurements if r['record_index']==record)
            later=next(r for r in measurements if r['record_index']==record+8)
            reset=next(r for r in context.boundary_log if r['operation']=='R' and r['qubit']==qubit and r['records_before']==8)
            assert first['was_leaked']==bool(flags[local]) and not later['was_leaked']
            assert first['instruction']<reset['instruction']<later['instruction']
        for local,record in ((1,28),(3,29)):
            assert next(r for r in measurements if r['record_index']==record)['was_leaked']==bool(flags[local])
        checks.append(dict(sector=i,flags=list(flags),record_queries=len(queries),maximum_operator_error=matrix_error,
            state_checks=per_state,readout_reset_order='PASS',record_conversion='PASS'))
    mixtures=[]
    for family,blocks in states.items():
        values,cq=evaluate(contexts,moments(blocks)); renamed_values,renamed_cq=evaluate(renamed,moments(blocks))
        independent,_=exact_events(kernels,blocks,description); direct=direct_cq(contexts,blocks)
        assert np.linalg.eigvalsh(cq).min()>=-1e-9 and abs(np.trace(cq,axis1=-2,axis2=-1).sum()-1)<1e-9
        error=max(max(abs(x['probability']-y['probability']) for x,y in zip(values,renamed_values)),
            max(abs(x['probability']-y['probability']) for x,y in zip(values,independent)))
        cq_error=max(float(abs(cq-renamed_cq).max()),float(abs(cq-direct).max()))
        assert max(error,cq_error)<=config['guards']['exact']
        legacy_error=None; legacy_status='EVALUATED'
        try:
            old,old_cq=legacy_evaluate(contexts,moments(blocks))
            legacy_error=max(max(abs(x['probability']-y['probability']) for x,y in zip(old,independent)),float(abs(old_cq-direct).max()))
        except AssertionError:
            legacy_status='ASSERTION_REJECTED'
        arrays[family+'_cq']=cq; arrays[family+'_cq_renamed']=renamed_cq; arrays[family+'_cq_direct']=direct
        mixtures.append(dict(family=family,maximum_event_error=error,maximum_cq_error=cq_error,
            legacy_status=legacy_status,legacy_maximum_error=legacy_error))
    return dict(status='PASS',sectors=checks,equal_weight_mixtures=mixtures)


def mixture_characters(kernels,blocks,queries):
    result=np.zeros(len(queries))
    for kernel,rho in zip(kernels,blocks):
        mass=float(np.trace(rho).real)
        if mass>0: result+=mass*characteristics(kernel,rho/mass,queries)
    return result


def sparse_quantum(kernel,rho,size):
    mass=float(np.trace(rho).real); result=np.zeros(size)
    if mass<=0: return result
    p,_=probabilities(kernel,rho/mass)
    for mask,value in zip(convert_masks(kernel['quantum_masks'],kernel['converter_masks']),p): result[int(mask)]+=mass*value
    return result


def branch_sample(kernels,ideal,physical,s,shots,seed):
    rng=np.random.default_rng(seed); branch=rng.random(shots)<s
    records=np.zeros(shots,dtype=np.uint64); flags=np.zeros(shots,dtype=np.uint8)
    for selected,blocks in ((False,ideal),(True,physical)):
        idx=np.flatnonzero(branch==selected)
        values,labels,_=sample_mixture(kernels,blocks,len(idx),int(rng.integers(0,1<<63)))
        records[idx]=values; flags[idx]=labels
    return records,flags,branch.astype(np.uint8)


def mixture_audit(job,plan,arrays):
    config=plan['config']; source=plan['contexts'][job['context_index']]
    with np.load(ROOT/source['compiled_archive']) as data:
        kernels=load_kernels(data)
        effects=[data[f'effect_s{i}'] for i in range(16)]
        ideal,roundoff=complete_trace_normalize([data[f'rho_ideal_window_s{i}'] for i in range(16)])
        physical={arm:complete_trace_normalize([data[f'rho_{arm}_s{i}'] for i in range(16)]) for arm in plan['physical_arms']}
    with np.load(ROOT/source['decoder_archive']) as data:
        table=data['table']; endpoint0=data['baseline_joint']
    with np.load(ROOT/source['joint_archive']) as data: endpoint1={arm:data['joint_'+arm] for arm in plan['physical_arms']}
    size=1<<18; indices=np.arange(size,dtype=np.uint64); failed=(indices>>16)!=table[(indices&65535).astype(int)]
    noise=[noise_characteristic(k,k['converter_masks']) for k in kernels]
    def risk(blocks): return float(sum(np.trace(rho@F).real for rho,F in zip(blocks,effects)))
    p0=risk(ideal)
    assert abs(p0-float(endpoint0[failed].sum()))<config['guards']['exact']
    queries=arrays['queries']; chi0=mixture_characters(kernels,ideal,queries)
    checks=[]; samples=[]
    do_sample=job['bridge']==config['sampling_context']['bridge'] and job['leaked_one']==config['sampling_context']['leaked_one']
    family_size=48*(len(queries)+2)
    bound=float(np.sqrt(np.log(2*family_size/config['diagnostic_family_false_alarm'])/(2*config['shots_per_diagnostic_method'])))
    for arm,(blocks,fix) in physical.items():
        roundoff=max(roundoff,fix); p1=risk(blocks); chi1=mixture_characters(kernels,blocks,queries)
        leak_characteristic=np.zeros(size)
        for i in range(1,16):
            if np.trace(blocks[i]).real>0:
                leak_characteristic+=noise[i]*fwht(sparse_quantum(kernels[i],blocks[i],size))
        flag1=float(sum(np.trace(rho).real for rho in blocks[1:]))
        for s in config['mixture_weights']:
            mixed=mix_blocks(ideal,blocks,s)
            distribution=fwht(noise[0]*fwht(sparse_quantum(kernels[0],mixed[0],size))+s*leak_characteristic)/size
            expected_distribution=(1-s)*endpoint0+s*endpoint1[arm]
            exact=risk(mixed); affine=(1-s)*p0+s*p1
            distribution_error=float(abs(distribution-expected_distribution).max())
            rate_error=max(abs(exact-affine),abs(exact-float(distribution[failed].sum())))
            record_error=float(abs(mixture_characters(kernels,mixed,queries)-((1-s)*chi0+s*chi1)).max())
            flag_error=abs(sum(np.trace(rho).real for rho in mixed[1:])-s*flag1)
            assert max(distribution_error,rate_error,record_error,flag_error)<=config['guards']['exact']
            assert distribution.min()>-1e-10 and abs(distribution.sum()-1)<1e-9
            checks.append(dict(arm=arm,s=s,decoded_rate=exact,affine_endpoint_rate=affine,rate_error=rate_error,
                full_distribution_maximum_error=distribution_error,record_characteristic_error=record_error,
                flagged_probability_error=float(flag_error),status='PASS'))
            if do_sample and s==.5: arrays['midpoint_joint_'+arm]=distribution
            if do_sample and s in config['sampling_weights']:
                expected_chi=(1-s)*chi0+s*chi1
                for method in ('density','branch'):
                    seed=seed_for(config['master_seed'],'mixture',job['basis'],arm,s,method)
                    n=config['shots_per_diagnostic_method']
                    if method=='density': records,flags,_=sample_mixture(kernels,mixed,n,seed); branch=None
                    else: records,flags,branch=branch_sample(kernels,ideal,blocks,s,n,seed)
                    converted=convert_masks(records,kernels[0]['converter_masks'])
                    failures=int(np.count_nonzero((converted>>16)!=table[(converted&65535).astype(int)]))
                    means=parity(records[:,None]&queries[None,:]).mean(axis=0)
                    error=max(float(abs(means-(1-expected_chi)/2).max()),abs(failures/n-exact),abs(float((flags!=0).mean())-s*flag1))
                    assert error<=bound
                    prefix=f'sample_{arm}_{s}_{method}'
                    arrays[prefix+'_records']=records.astype(np.uint32); arrays[prefix+'_flags']=flags
                    if branch is not None: arrays[prefix+'_branch']=branch
                    samples.append(dict(arm=arm,s=s,method=method,seed=seed,shots=n,failures=failures,
                        Wilson95=intervals(failures,n)['wilson'],maximum_sampling_error=error,Hoeffding_bound=bound,
                        expected_rate=exact,leaked_shots=int((flags!=0).sum()),status='PASS',discarded_shots=0))
    return dict(status='PASS',cases=checks,sampling=samples,complete_trace_roundoff=roundoff,
        physical_coupling_interpretation=False)


def run_job(payload):
    started=time.monotonic(); job=payload['job']; plan=payload['plan']; directory=Path(payload['directory'])
    attempts=directory/'attempts'; attempts.mkdir(exist_ok=True); attempt=attempts/f'{len(list(attempts.iterdir()))+1:04d}'; attempt.mkdir()
    save(attempt/'started.json',dict(job=job,pid=os.getpid()))
    try:
        for name,digest in {**plan['sources'],**plan['inputs']}.items(): assert sha(ROOT/name)==digest,name
        file='primary_circuit.stim' if job['basis']=='x' else 'z_basis_circuit.stim'
        circuit=stim.Circuit.from_file(str(ROOT/'reference/bb8-baseline/qualification'/file))
        arrays={}; sector=sector_audit(job,plan['config'],circuit,arrays); mixture=mixture_audit(job,plan,arrays)
        archive=attempt/'audit_arrays.npz'; np.savez_compressed(archive,**arrays)
        save(attempt/'audit_review.json',dict(status='PASS',job=job,sector=sector,mixture=mixture))
        result=dict(status='PASS',job=job,source_signature=payload['source_signature'],pid=os.getpid(),history=[],cache_hits=0,
            best=dict(archive=str(archive.relative_to(directory)),sha256=sha(archive),review=str((attempt/'audit_review.json').relative_to(directory)),
                review_sha256=sha(attempt/'audit_review.json'),status='PASS'),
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
