"""Reference-derived quantum data instruments and controlled output truncation."""

import os
from pathlib import Path
import resource
import sys
import time
import numpy as np
from pulse_calibration_worker import ROOT,load,save,sha
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.reset_instruments import data_kraus,record_weights,compressed_instrument,quantum_records,retained_indices
from qldpc_study.boundary_channels import trace_distances,lift_data_density,reset_closure
from qldpc_study.reduction_diagnostics import input_ensemble
from qldpc_study.channel_screen import product


def run_instrument(payload):
    started=time.monotonic()
    job=payload['job']
    plan=payload['plan']
    for name,digest in plan['sources'].items():
        assert sha(ROOT/name)==digest,name
    directory=Path(payload['directory'])
    attempts=directory/'attempts'
    attempts.mkdir(exist_ok=True)
    attempt=attempts/f'{len(list(attempts.iterdir()))+1:04d}'
    attempt.mkdir()
    save(attempt/'started.json',dict(job=job,pid=os.getpid()))
    try:
        references={}
        for name in ('reference','time','basis'):
            path=ROOT/job[name+'_result']
            assert sha(path)==job[name+'_sha256']
            row=load(path)
            item=row['best']['archives'][job['folds']-1]
            assert sha(path.parent/item['file'])==item['sha256']
            with np.load(path.parent/item['file']) as data:
                references[name]=dict(W=data['states'],V=data['embedding'],levels=row['job']['numerics']['levels'])
        W=references['reference']['W']
        V=references['reference']['V']
        _,input_domain=reset_closure(W,V,9,'all_levels_to_ground')
        data_inputs,data_labels=input_ensemble(2)
        plus=np.array([1,1])/np.sqrt(2)
        preparation=np.column_stack([product([plus[:,None],np.eye(2)[:,a:a+1],plus[:,None],np.eye(2)[:,b:b+1]])[:,0] for a,b in ((0,0),(0,1),(1,0),(1,1))])
        probes=np.column_stack([np.eye(16),preparation@data_inputs])
        artifacts={}
        trials=[]
        for basis in ('Z','X'):
            K={name:data_kraus(data['W'],data['levels'],basis) for name,data in references.items()}
            for assignment,p in plan['config']['leaked_bit_assignments'].items():
                weights={name:record_weights(data['levels'],p) for name,data in references.items()}
                for cutoff in plan['config']['data_levels']:
                    small,lost,checks=compressed_instrument(K['reference'],weights['reference'],9,cutoff)
                    assert checks['trace_preservation_defect']<=1e-9 and checks['minimum_loss_effect_eigenvalue']>=-1e-9
                    witness=np.array(checks['witness_real'])+1j*np.array(checks['witness_imag'])
                    inputs=np.column_stack([probes,witness])
                    exact=quantum_records(K['reference'],weights['reference'],inputs)
                    coarse=quantum_records(K['time'],weights['time'],inputs)
                    higher=quantum_records(K['basis'],weights['basis'],inputs)
                    numerical_time=np.sum(trace_distances(exact,coarse),axis=0)
                    numerical_basis=np.sum(trace_distances(lift_data_density(coarse.reshape(-1,81,81),9,11).reshape(4,len(inputs.T),121,121),higher),axis=0)
                    mask=np.zeros(81)
                    mask[retained_indices(9,cutoff)]=1
                    projected=exact*mask[None,None,:,None]*mask[None,None,None,:]
                    loss=np.trace(exact-projected,axis1=-2,axis2=-1).real
                    distance=np.sum(trace_distances(exact,projected)+.5*abs(loss),axis=0)
                    model_pass=checks['uniform_trace_distance_bound']<=.0008 and distance.max()<=.0008
                    numeric_pass=max(numerical_time.max(),numerical_basis.max())<=.0002
                    trial=dict(basis=basis,assignment=assignment,**checks,
                        maximum_probe_trace_distance=float(distance.max()),reference_time_distance=float(numerical_time.max()),reference_basis_distance=float(numerical_basis.max()),
                        model_status='PASS' if model_pass else 'FAIL',reference_status='PASS' if numeric_pass else 'FAIL',
                        status='PASS' if model_pass and numeric_pass else 'FAIL',
                        qualification='Uniform truncation bound is relative to the finite reference; numerical reference comparisons are declared probes, not certified hardware error bars')
                    trials.append(trial)
                    key=f'{basis}_{assignment}_L{cutoff}'
                    artifacts[key+'_kraus']=small
                    artifacts[key+'_lost']=lost
                    artifacts[key+'_weights']=weights['reference']
                    save(attempt/f'trial_{len(trials):02d}.json',trial)
        file=attempt/'instruments.npz'
        np.savez_compressed(file,**artifacts)
        result=dict(status='PASS',job=job,source_signature=payload['source_signature'],history=[],cache_hits=0,pid=os.getpid(),
            best=dict(trials=trials,input_domain_reset_escape=input_domain,instrument_file=str(file.relative_to(directory)),instrument_sha256=sha(file),
                metrics=dict(maximum_uniform_bound=max(t['uniform_trace_distance_bound'] for t in trials)),isometry_defect=float(np.linalg.norm(W.conj().T@W-np.eye(16),2))),
            worker_wall_seconds=time.monotonic()-started,worker_peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    except Exception as exc:
        import traceback
        (attempt/'traceback.txt').write_text(traceback.format_exc())
        result=dict(status='FAIL',job=job,source_signature=payload['source_signature'],history=[],pid=os.getpid(),error=f'{type(exc).__name__}: {exc}',worker_wall_seconds=time.monotonic()-started)
    save(attempt/'result.json',result)
    if result['status']=='PASS':
        save(directory/'result.json',result)
        save(directory/'result_digest.json',dict(sha256=sha(directory/'result.json')))
    return result
