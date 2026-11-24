"""Frozen secondary decoder lookup, paired records and coherent risk operators."""

import os
from pathlib import Path
import resource
import sys
import time
import numpy as np
import stim
from pulse_calibration_worker import ROOT,load,save,sha
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.e7_sampler import load_kernels,failure_effect
from qldpc_study.e7_support import seed_for
from qldpc_study.window_interface import FLAGS,apply_channels,pair_channels,split_density


def circuit(basis):
    name='primary_circuit.stim' if basis=='x' else 'z_basis_circuit.stim'
    return stim.Circuit.from_file(str(ROOT/'reference/bb8-baseline/qualification'/name))


def paired_record_counts(basis,views,osd,lsd):
    c=circuit(basis); totals={}; raw_count=0
    for view in views:
        path=ROOT/view['result']; row=load(path)
        assert sha(path)==load(path.parent/'result_digest.json')['sha256']
        archive=path.parent/row['best']['archive']; assert sha(archive)==row['best']['sha256']
        with np.load(archive) as data:
            for repeat in row['best']['rows']:
                arm=repeat['arm']; records=data[f"{arm}_r{repeat['repeat']}_records"]
                flags=data[f"{arm}_r{repeat['repeat']}_flags"]
                bits=np.unpackbits(records.astype('<u4').view(np.uint8).reshape(-1,4),axis=1,bitorder='little').astype(bool)
                converted=c.compile_m2d_converter().convert(measurements=bits,append_observables=True)
                syndrome=np.sum(converted[:,:16].astype(np.uint32)*(np.uint32(1)<<np.arange(16,dtype=np.uint32)),axis=1)
                logical=converted[:,16].astype(np.uint8)+2*converted[:,17].astype(np.uint8)
                a=osd[syndrome]!=logical; b=lsd[syndrome]!=logical
                assert int(a.sum())==repeat['failures'] and len(records)==repeat['shots']
                counts=np.bincount(2*a.astype(np.uint8)+b.astype(np.uint8),minlength=4)
                summary=totals.setdefault(arm,dict(counts=np.zeros(4,dtype=np.int64),prediction_disagreements=0,leaked_shots=0,
                    lsd_failures_with_leakage=0,osd_failures_with_leakage=0,seeds=[]))
                summary['counts']+=counts
                summary['prediction_disagreements']+=int(np.count_nonzero(osd[syndrome]!=lsd[syndrome]))
                summary['leaked_shots']+=int((flags!=0).sum())
                summary['lsd_failures_with_leakage']+=int((b&(flags!=0)).sum())
                summary['osd_failures_with_leakage']+=int((a&(flags!=0)).sum())
                summary['seeds'].append(repeat['seed']); raw_count+=len(records)
    rows=[dict(arm=arm,**{k:v.tolist() if isinstance(v,np.ndarray) else v for k,v in values.items()}) for arm,values in totals.items()]
    return rows,raw_count


def build_decoder(job,plan,attempt):
    from qldpc.decoders import SinterDecoder
    config=load(ROOT/plan['config']['decoder_contract']); c=circuit(job['basis']); dem=c.detector_error_model(decompose_errors=False)
    decoder=SinterDecoder(**config['sinter_settings'],**config['secondary']['constructor_kwargs']).compile_decoder_for_dem(dem)
    assert decoder.num_detectors==16
    settings={}
    for key,expected in config['secondary']['effective_settings'].items():
        value=getattr(decoder.decoder,key); value=value.tolist() if isinstance(value,np.ndarray) else value
        assert value==expected,(key,value,expected); settings[key]=value
    indices=np.arange(65536,dtype=np.uint32); packed=np.column_stack([indices&255,indices>>8]).astype(np.uint8)
    lsd=decoder.decode_shots_bit_packed(packed)[:,0]; assert lsd.max()<4 and lsd[0]==0
    source=next(d for d in plan['decoder_sources'] if d['basis']==job['basis'])
    with np.load(ROOT/source['archive']) as data: osd=data['table']
    probes=np.random.default_rng(seed_for(plan['config']['master_seed'],job['basis'])).choice(65536,512,replace=False)
    fresh=SinterDecoder(**config['sinter_settings'],**config['secondary']['constructor_kwargs']).compile_decoder_for_dem(dem)
    assert np.array_equal(fresh.decode_shots_bit_packed(packed[probes[::-1]])[:,0],lsd[probes[::-1]])
    primary=SinterDecoder(**config['sinter_settings'],**config['primary']['constructor_kwargs']).compile_decoder_for_dem(dem)
    assert np.array_equal(primary.decode_shots_bit_packed(packed[probes])[:,0],osd[probes])
    views=[v for v in plan['sampling_views'] if v['basis']==job['basis'] and v['baseline']]
    rows,count=paired_record_counts(job['basis'],views,osd,lsd)
    file=attempt/'decoder_tables.npz'; np.savez_compressed(file,osd=osd,lsd=lsd,different_syndromes=np.flatnonzero(osd!=lsd).astype(np.uint16))
    return dict(archive=file.name,sha256=sha(file),rows=rows,paired_raw_records=count,settings=settings,
        decoder_type=type(decoder.decoder).__module__+'.'+type(decoder.decoder).__qualname__,
        table_disagreements=int(np.count_nonzero(osd!=lsd)),structurally_identical=bool(np.array_equal(osd,lsd)),fresh_probes=512)


def compare_context(job,plan,attempt):
    source=plan['contexts'][job['context_index']]
    path=ROOT/job['decoder_result']; decoder=load(path)
    assert sha(path)==load(path.parent/'result_digest.json')['sha256']
    with np.load(path.parent/decoder['best']['archive']) as data: osd=data['osd']; lsd=data['lsd']
    with np.load(ROOT/source['archive']) as data:
        kernels=load_kernels(data); effects_osd=[data[f'effect_s{i}'] for i in range(16)]
        ideal=[data[f'rho_ideal_window_s{i}'] for i in range(16)]
    effects_lsd=effects_osd if np.array_equal(osd,lsd) else [failure_effect(k,lsd)[0] for k in kernels]
    effects={'BP_OSD':effects_osd,'BP_LSD':effects_lsd}
    def rate(blocks,effect):
        mass=sum(np.trace(rho).real for rho in blocks); assert abs(mass-1)<1e-9
        return float(sum(np.trace(rho@F).real for rho,F in zip(blocks,effect))/mass)
    baseline={label:rate(ideal,F) for label,F in effects.items()}; rates=[]
    for process in plan['processes']:
        with np.load(ROOT/process['archive']) as data:
            J=[data['J_'+''.join(map(str,f))] for f in FLAGS]; rho=data[job['basis']+'_rho']
        physical=apply_channels(J,rho); shaped=rho.reshape(4,4,4,4)
        sigma=[np.trace(shaped,axis1=1,axis2=3),np.trace(shaped,axis1=0,axis2=2)]
        pair,_=pair_channels(J,*sigma)
        independent=split_density(np.kron(*[np.einsum('oipj,ij->op',p,s,optimize=True) for p,s in zip(pair,sigma)]))
        for arm,blocks in (('correlated',physical),('matched_independent',independent)):
            values={label:rate(blocks,F) for label,F in effects.items()}
            expected=next(r[arm] for r in plan['primary_rates'] if r['scale']==process['scale'] and r['role']==process['role'] and all(r[k]==job[k] for k in ('basis','bridge','leaked_one')))
            assert abs(values['BP_OSD']-expected)<=plan['config']['guards']['exact_rate']
            rates.append(dict(scale=process['scale'],role=process['role'],arm=arm,**values,lsd_minus_osd=values['BP_LSD']-values['BP_OSD']))
    numerical=[]
    for scale in plan['scales']:
        for arm in ('correlated','matched_independent'):
            values=[r for r in rates if r['scale']==scale and r['arm']==arm]
            role='finer' if any(r['role']=='finer' for r in values) else 'reference'
            reference=next(r for r in values if r['role']==role)
            time=next(r for r in values if r['role']==('reference' if role=='finer' else 'time'))
            higher=next(r for r in values if r['role']=='basis'); coarse=next(r for r in values if r['role']=='time')
            for method in effects:
                a=abs(reference[method]-time[method]); b=abs(higher[method]-coarse[method])
                numerical.append(dict(scale=scale,arm=arm,decoder=method,time_variation=a,basis_variation=b,
                    status='PASS' if max(a,b)<=plan['config']['guards']['reference_variation'] else 'FAIL'))
    joint_file=ROOT/source['joint_archive']; ids=np.arange(1<<18,dtype=np.uint64)
    actual=ids>>16; syndrome=(ids&65535).astype(int); endpoint_error=0.
    mapping={'full':(1.,'correlated'),'independent_full':(1.,'matched_independent'),
        'no_parasitic':(0.,'correlated'),'independent_no_parasitic':(0.,'matched_independent')}
    with np.load(joint_file) as data:
        for arm,(scale,process_arm) in mapping.items():
            target=next(r for r in rates if r['scale']==scale and r['role']=='reference' and r['arm']==process_arm)
            for label,table in (('BP_OSD',osd),('BP_LSD',lsd)):
                value=float(data['joint_'+arm][actual!=table[syndrome]].sum())
                endpoint_error=max(endpoint_error,abs(value-target[label]))
    assert endpoint_error<=plan['config']['guards']['exact_rate']
    views=[v for v in plan['sampling_views'] if not v['baseline'] and all(v[k]==job[k] for k in ('basis','bridge','leaked_one'))]
    rows,count=paired_record_counts(job['basis'],views,osd,lsd)
    arrays={f'{method}_s{i}':F for method,items in effects.items() for i,F in enumerate(items)}
    file=attempt/'decoder_effects.npz'; np.savez_compressed(file,**arrays)
    save(attempt/'comparison_review.json',dict(job=job,paired_rows=rows,grid_rates=rates,numerical_checks=numerical,
        exact_baselines=baseline,maximum_endpoint_joint_error=endpoint_error,paired_raw_records=count,
        status='PASS' if all(r['status']=='PASS' for r in numerical) else 'SECONDARY_REFERENCE_LIMITATION'))
    return dict(archive=file.name,sha256=sha(file),review='comparison_review.json',review_sha256=sha(attempt/'comparison_review.json'),
        paired_rows=rows,paired_raw_records=count,numerical_failures=sum(n['status']=='FAIL' for n in numerical))


def run_job(payload):
    started=time.monotonic(); plan=payload['plan']; job=payload['job']; directory=Path(payload['directory'])
    attempts=directory/'attempts'; attempts.mkdir(exist_ok=True); attempt=attempts/f'{len(list(attempts.iterdir()))+1:04d}'; attempt.mkdir()
    save(attempt/'started.json',dict(job=job,pid=os.getpid()))
    try:
        for name,digest in {**plan['sources'],**plan['inputs']}.items(): assert sha(ROOT/name)==digest,name
        best=build_decoder(job,plan,attempt) if job['kind']=='decoder' else compare_context(job,plan,attempt)
        for key in ('archive','review'):
            if key in best: best[key]=str((attempt/best[key]).relative_to(directory))
        result=dict(status='PASS',job=job,best=best,source_signature=payload['source_signature'],pid=os.getpid(),history=[],cache_hits=0,
            worker_wall_seconds=time.monotonic()-started,worker_peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    except Exception as exc:
        import traceback
        (attempt/'traceback.txt').write_text(traceback.format_exc())
        result=dict(status='FAIL',job=job,source_signature=payload['source_signature'],pid=os.getpid(),history=[],
            error=f'{type(exc).__name__}: {exc}',worker_wall_seconds=time.monotonic()-started)
    save(attempt/'result.json',result)
    if result['status']=='PASS': save(directory/'result.json',result); save(directory/'result_digest.json',dict(sha256=sha(directory/'result.json')))
    return result
