"""Selected full-system confirmation worker with explicit stationary-kernel provenance."""

from dataclasses import asdict
import os
from pathlib import Path
import resource
import time

from pulse_calibration_worker import ROOT,model,compile_context,map_json,score,load,save,sha

_PROPAGATORS={}


def run_full(payload):
    import sys
    sys.path.insert(0,str(ROOT/'src'))
    import numpy as np
    from qldpc_study.stationary_propagation import StationaryPropagator
    from qldpc_study.pulse_calibration import CalibrationContext,spectator_diagnostics
    started=time.monotonic()
    job=payload['job']
    plan=payload['plan']
    numerics=job['numerics']
    for name,digest in job['stationary_kernel_hashes'].items():
        if sha(ROOT/name)!=digest:
            raise ValueError('Stationary acceleration source changed')
    settings=load(ROOT/'configs/e5_stationary_acceleration.json')
    directory=Path(payload['directory'])
    directory.mkdir(parents=True,exist_ok=True)
    attempts=directory/'attempts'
    attempts.mkdir(exist_ok=True)
    attempt=attempts/f'{len(list(attempts.iterdir()))+1:04d}'
    attempt.mkdir(exist_ok=False)
    save(attempt/'started.json',dict(pid=os.getpid(),job=job,source_signature=payload['source_signature']))
    try:
        full=model(plan,numerics['levels'],numerics['cutoff'])
        system=model(plan,numerics['levels'],numerics['cutoff'],arm=job['parameters']['arm'])
        embedding=full.computational_embedding()['embedding']
        if id(system) not in _PROPAGATORS:
            _PROPAGATORS[id(system)]=StationaryPropagator(system,settings)
        propagator=_PROPAGATORS[id(system)]
        profile=None
        if not getattr(propagator,'warmup_checked',False):
            import numpy as np
            warm_start=time.monotonic()
            oracle=system.computational_embedding()
            warm=propagator.evolve(CalibrationContext(0,40),.025,
                embedding=oracle['embedding'],target=np.eye(16),sample_interval_ns=1e9)
            exact=oracle['embedding']*np.exp(-2j*np.pi*oracle['energies_GHz']*40)
            error=float(np.linalg.norm(warm['final_states']-exact,2))
            if error>1e-7:
                raise ValueError('Actual full-system stationary warmup disagrees with its independent idle-eigenstate oracle')
            profile=dict(scope='40 ns constant-H numerical warmup, not a calibrated gate or the scientific comparison embedding',
                wall_seconds=time.monotonic()-warm_start,state_error_vs_idle_eigenstate_oracle=error,
                worker_peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                stationary_segments=warm['stationary_segments'])
            save(attempt/'stationary_warmup.json',profile)
            propagator.warmup_checked=True
        if job['kind']=='stationary_profile':
            context=CalibrationContext(0,40)
            target=np.eye(16)
            events=[]
        else:
            context,target,events=compile_context(plan,job['parameters']['singles'],job['parameters']['czs'],
                [mode.energies[1] for mode in full.modes])
        result=propagator.evolve(context,numerics['dt'],embedding,target,10)
        np.savez_compressed(attempt/'evolution.npz',computational_map=result['map'],raw_map=result['raw_map'],
            final_isometry=result['final_states'],target=target,idle_embedding=embedding,
            ideal_relative_map=target.conj().T@result['map'])
        best=dict(parameters=job['parameters'],metrics=result['metrics'],map=map_json(result['map']),
            score=score(result['metrics']),isometry_defect=result['propagated_isometry_defect'],
            phases=result['phases'],ideal_relative_phases=result['ideal_relative_phases'],trace=result['trace'],
            physical_duration_ns=context.end_ns-context.start_ns,absolute_end_ns=context.end_ns,
            events=events,microwave=[asdict(p) for p in context.microwave],flux=[asdict(p) for p in context.flux],
            frames=[dict(time_ns=t,angles_rad=angles) for t,angles in context.frames],
            frame_offsets_rad=result['frame_offsets_rad'],frame_policy=result['frame_policy'],
            stationary_segments=result['stationary_segments'],sum_computed_stationary_error_estimates=result['sum_computed_stationary_error_estimates'],
            acceleration_scope=result['acceleration_scope'],split_steps=result['split_steps'],
            spectators=spectator_diagnostics(result['map'],target,plan['intended_pairs']),
            evolution_file=str((attempt/'evolution.npz').relative_to(directory)),evolution_sha256=sha(attempt/'evolution.npz'))
        best['numerical_warmup']=profile
        output=dict(status='PASS',job=job,best=best,history=[],cache_hits=0,pid=os.getpid(),
            worker_wall_seconds=time.monotonic()-started,worker_peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            source_signature=payload['source_signature'],scope='Execution PASS only; evaluate numerical/gate criteria separately')
    except Exception as error:
        import traceback
        (attempt/'traceback.txt').write_text(traceback.format_exc())
        output=dict(status='FAIL',job=job,error=f'{type(error).__name__}: {error}',history=[],pid=os.getpid(),
            worker_wall_seconds=time.monotonic()-started,worker_peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            source_signature=payload['source_signature'])
    save(attempt/'result.json',output)
    if output['status']=='PASS':
        save(directory/'result.json',output)
        save(directory/'result_digest.json',dict(sha256=sha(directory/'result.json')))
    return output
