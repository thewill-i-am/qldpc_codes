"""Complete-state repetition, leakage checkpoints and directed control jobs."""

from dataclasses import asdict
import copy
import os
from pathlib import Path
import resource
import sys
import time

from pulse_calibration_worker import ROOT,model,load,save,sha,map_json

_PROP={}


def run_memory(payload):
    sys.path.insert(0,str(ROOT/'src'))
    import numpy as np
    from cz_local_loop_worker import make_local_context
    from qldpc_study.memory_dynamics import ContinuousPropagator,shifted_cycle,leakage_diagnosis
    from qldpc_study.dynamics import logical_cnot,map_metrics,map_difference
    job=payload['job']
    plan=payload['plan']
    for name,digest in plan['kernel_hashes'].items():
        if sha(ROOT/name)!=digest:
            raise ValueError('Frozen source changed: '+name)
    directory=Path(payload['directory'])
    attempts=directory/'attempts'
    attempts.mkdir(exist_ok=True)
    attempt=attempts/f'{len(list(attempts.iterdir()))+1:04d}'
    attempt.mkdir()
    started=time.monotonic()
    save(attempt/'started.json',dict(job=job,pid=os.getpid(),source_signature=payload['source_signature']))
    try:
        n=job['numerics']
        full=model(plan['physical_plan'],n['levels'],22)
        system=model(plan['physical_plan'],n['levels'],22,arm=job['arm'])
        V=full.computational_embedding()['embedding']
        key=id(system)
        if key not in _PROP:
            _PROP[key]=ContinuousPropagator(system,load(ROOT/'configs/e5_stationary_acceleration.json'))
        propagator=_PROP[key]
        variant=copy.deepcopy(plan['base_variant'])
        for name,value in job.get('variant',{}).items():
            variant[name]=variant.get(name,0)+value
        base,events=make_local_context(None,plan,variant)
        output_angles=np.array(plan['common_output_angles_rad'])+np.array(job.get('extra_output_angles',plan['base_extra_angles']))
        U=logical_cnot(4,2,3)@logical_cnot(4,0,1)
        W=V.copy()
        offsets=np.zeros(4)
        cycles=[]
        diagnostics=[]
        archives=[]
        for index in range(job.get('cycles',1)):
            context=shifted_cycle(base,index,output_angles)
            def observe(states,t,kind):
                if index==0:
                    diagnosis=leakage_diagnosis(states,V,n['levels'])
                    diagnosis.update(time_ns=t,kind=kind)
                    diagnostics.append(diagnosis)
                    if job.get('save_snapshots'):
                        file=attempt/f'checkpoint_{len(diagnostics):03d}.npz'
                        np.savez_compressed(file,states=states)
                    save(attempt/f'progress_{len(diagnostics):03d}.json',dict(time_ns=t,average_leakage=diagnosis['average_leakage'],worst_leakage=diagnosis['worst_leakage']))
            result=propagator.cycle(context,W,V,n['dt'],offsets,base.start_ns,observe)
            W=result['states']
            offsets=result['offsets']
            target=np.linalg.matrix_power(U,index+1)
            metrics=map_metrics(result['map'],target)
            anchor_key=f"{job['arm']}:{n['levels']}:{n['dt']}"
            anchor=job.get('anchor_map')
            if anchor is None and not job.get('variant') and 'extra_output_angles' not in job:
                anchor=plan.get('anchor_maps',{}).get(anchor_key)
            if index==0 and anchor is not None:
                expected=np.array(anchor['real'])+1j*np.array(anchor['imag'])
                difference=map_difference(expected,result['map'])
                save(attempt/'first_cycle_anchor.json',difference)
                if difference['global_phase_aligned_operator_norm']>1e-8:
                    raise ValueError('First cycle does not reproduce the frozen one-pass physical/frame reference')
            file=attempt/f'cycle_{index+1}.npz'
            np.savez_compressed(file,states=W,embedding=V,computational_map=result['map'],raw_map=result['raw_map'],target=target)
            archives.append(dict(file=str(file.relative_to(directory)),sha256=sha(file)))
            cycles.append(dict(cycle=index+1,map=map_json(result['map']),metrics=metrics,isometry_defect=result['isometry_defect'],
                frame_offsets_rad=offsets.tolist(),stationary_segments=result['stationary_segments']))
            save(attempt/f'cycle_{index+1}.json',cycles[-1])
        output=dict(status='PASS',job=job,source_signature=payload['source_signature'],pid=os.getpid(),history=[],cache_hits=0,
            best=dict(cycles=cycles,metrics=cycles[-1]['metrics'],map=cycles[-1]['map'],isometry_defect=max(row['isometry_defect'] for row in cycles),
                diagnostics=diagnostics,archives=archives,physical_duration_ns=base.end_ns-base.start_ns,
                microwave=[asdict(p) for p in base.microwave],flux=[asdict(p) for p in base.flux],frames=base.frames,events=events,
                output_calibration_angles_rad=output_angles.tolist(),checkpoint_directory=str(attempt.relative_to(directory))),
            worker_wall_seconds=time.monotonic()-started,worker_peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    except Exception as error:
        import traceback
        (attempt/'traceback.txt').write_text(traceback.format_exc())
        output=dict(status='FAIL',job=job,source_signature=payload['source_signature'],error=f'{type(error).__name__}: {error}',history=[],pid=os.getpid(),worker_wall_seconds=time.monotonic()-started)
    save(attempt/'result.json',output)
    if output['status']=='PASS':
        save(directory/'result.json',output)
        save(directory/'result_digest.json',dict(sha256=sha(directory/'result.json')))
    return output
