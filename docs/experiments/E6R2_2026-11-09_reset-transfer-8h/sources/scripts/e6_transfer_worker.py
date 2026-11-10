"""New full-H propagation from the registered reset/preparation data domain."""

from pathlib import Path
import os
import resource
import sys
import time
from pulse_calibration_worker import ROOT,load,save,sha,model


def run_transfer(payload):
    import numpy as np
    sys.path.insert(0,str(ROOT/'src'))
    from cz_local_loop_worker import make_local_context
    from qldpc_study.memory_dynamics import ContinuousPropagator,shifted_cycle
    from qldpc_study.stationary_propagation import SegmentContext
    from qldpc_study.reset_transfer import lift_data_columns,prepare_reset_data
    started=time.monotonic()
    job=payload['job']
    plan=payload['plan']
    directory=Path(payload['directory'])
    attempts=directory/'attempts'
    attempts.mkdir(exist_ok=True)
    attempt=attempts/f'{len(list(attempts.iterdir()))+1:04d}'
    attempt.mkdir()
    save(attempt/'started.json',dict(job=job,pid=os.getpid()))
    try:
        for name,digest in {**plan['sources'],**plan['inputs']}.items():
            assert sha(ROOT/name)==digest,name
        basis=ROOT/plan['basis_file']
        assert sha(basis)==plan['basis_sha256']
        with np.load(basis) as data:
            Q=data['basis'][:,:plan['reference_rank']]
        n=job['levels']
        if n!=9:
            Q=lift_data_columns(Q,9,n)
        W=prepare_reset_data(Q,n)
        source=load(ROOT/job['first_result'])
        archived=source['best']['archives'][0]
        archive=(ROOT/job['first_result']).parent/archived['file']
        assert sha(archive)==archived['sha256']
        with np.load(archive) as data:
            V=data['embedding']
        base,_=make_local_context(None,plan['inherited'],plan['inherited']['base_variant'])
        angles=np.array(plan['inherited']['common_output_angles_rad'])+plan['inherited']['base_extra_angles']
        context=shifted_cycle(base,1,angles)
        offsets=np.array(source['best']['cycles'][0]['frame_offsets_rad'])
        if job['kind']=='transfer_pilot':
            context=SegmentContext(context.start_ns,context.start_ns+job['duration_ns'],flux=context.flux,microwave=context.microwave,
                frames=[(t,a) for t,a in context.frames if t==context.start_ns])
        propagator=ContinuousPropagator(model(plan['inherited']['physical_plan'],n,22,arm=job['arm']),load(ROOT/'configs/e5_stationary_acceleration.json'))
        def observe(states,t,kind):
            save(attempt/f'progress_{t:.9f}.json',dict(time_ns=t,kind=kind,elapsed_seconds=time.monotonic()-started))
        result=propagator.cycle(context,W,V,job['dt'],offsets,base.start_ns,observe)
        file=attempt/'transition.npz'
        np.savez_compressed(file,states=result['states'],input_basis=Q,prepared_states=W)
        output=dict(status='PASS',job=job,source_signature=payload['source_signature'],pid=os.getpid(),history=[],cache_hits=0,
            best=dict(archive=str(file.relative_to(directory)),sha256=sha(file),isometry_defect=result['isometry_defect'],
                steps=result['steps'],stationary_segments=result['stationary_segments'],start_ns=context.start_ns,end_ns=context.end_ns,
                initial_offsets_rad=offsets.tolist(),final_offsets_rad=result['offsets'].tolist(),
                metrics=dict(duration_ns=context.end_ns-context.start_ns)),
            worker_wall_seconds=time.monotonic()-started,worker_peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    except Exception as exc:
        import traceback
        (attempt/'traceback.txt').write_text(traceback.format_exc())
        output=dict(status='FAIL',job=job,source_signature=payload['source_signature'],pid=os.getpid(),history=[],
            error=f'{type(exc).__name__}: {exc}',worker_wall_seconds=time.monotonic()-started)
    save(attempt/'result.json',output)
    if output['status']=='PASS':
        save(directory/'result.json',output)
        save(directory/'result_digest.json',dict(sha256=sha(directory/'result.json')))
    return output
