"""Bounded full-H follow-up worker; historical kernels and outputs stay intact."""

from dataclasses import asdict,replace
import copy
import os
from pathlib import Path
import resource
import sys
import time

from pulse_calibration_worker import ROOT,model,compile_context,map_json,score,load,save,sha

_PROPS={}


def make_context(parent,plan,variant):
    from qldpc_study.pulse_calibration import CalibrationContext,IQPulse,PlateauFlux
    if not variant:
        row=parent['final']['full']
        start=min(p['start_ns'] for p in row['microwave'])
        return CalibrationContext(start,row['absolute_end_ns'],
            flux=[PlateauFlux(**p) for p in row['flux']],microwave=[IQPulse(**p) for p in row['microwave']],
            frames=[(p['time_ns'],p['angles_rad']) for p in row['frames']]),row['events']
    inputs=copy.deepcopy(parent['final']['full']['parameters'])
    if 'hold_shift' in variant:
        pair,shift=variant['hold_shift']
        inputs['czs'][pair]['parameters']['hold_ns']+=shift
    if 'ramp' in variant:
        pair,ramp=variant['ramp']
        p=inputs['czs'][pair]['parameters']
        p['hold_ns']-=2*(ramp-p['ramp_ns'])
        p['ramp_ns']=ramp
    if variant.get('smooth_D4'):
        refined=load(ROOT/'docs/experiments'/plan['parent']/'single_selection_refined.json')['selected']
        for key in ('1:x_pi','1:y_half_pi'):
            inputs['singles'][key]=refined[key]
    frequencies=[0.0]*4
    # Physical carrier frequencies are frozen independently of retained levels.
    for p in parent['final']['full']['microwave']:
        frequencies[p['node']]=p['carrier_GHz']
    context,_,events=compile_context(plan['physical_plan'],inputs['singles'],inputs['czs'],frequencies)
    return context,events


def run_followup(payload):
    sys.path.insert(0,str(ROOT/'src'))
    import numpy as np
    from qldpc_study.dynamics import logical_cnot,map_metrics
    from qldpc_study.stationary_propagation import StationaryPropagator
    from qldpc_study.validated_propagation import StableSplit
    from qldpc_study.pulse_calibration import CalibrationContext,spectator_diagnostics
    job=payload['job']
    plan=payload['plan']
    for name,digest in plan['kernel_hashes'].items():
        if sha(ROOT/name)!=digest:
            raise ValueError('Frozen follow-up kernel changed: '+name)
    directory=Path(payload['directory'])
    attempts=directory/'attempts'
    attempts.mkdir(exist_ok=True)
    attempt=attempts/f'{len(list(attempts.iterdir()))+1:04d}'
    attempt.mkdir()
    save(attempt/'started.json',dict(pid=os.getpid(),job=job,source_signature=payload['source_signature']))
    started=time.monotonic()
    try:
        p=plan['physical_plan']
        n=job['numerics']
        full=model(p,n['levels'],n['cutoff'])
        system=model(p,n['levels'],n['cutoff'],arm=job['arm'])
        V=full.computational_embedding()['embedding']
        key=(id(system),job.get('kernel','stable'))
        if key not in _PROPS:
            prop=StationaryPropagator(system,load(ROOT/'configs/e5_stationary_acceleration.json'))
            if key[1]=='stable':
                prop.split=StableSplit(system)
            _PROPS[key]=prop
        prop=_PROPS[key]
        parent=load(ROOT/'docs/experiments'/plan['parent']/'full_review.json')
        context,events=make_context(parent,plan,job.get('variant',{}))
        if job.get('profile_ns'):
            end=context.start_ns+job['profile_ns']
            context=CalibrationContext(context.start_ns,end,microwave=[replace(p,duration_ns=min(p.duration_ns,end-p.start_ns)) for p in context.microwave if p.start_ns<end],flux=[],frames=[])
        target=logical_cnot(4,2,3)@logical_cnot(4,0,1)
        prefix=[]
        # Observe physical endpoints only; never repair, project or renormalize W.
        split_evolve=prop.split.evolve
        constant_step=prop.constant_step
        def observe(W,t,kind):
            raw=V.conj().T@W
            metrics=map_metrics(raw,np.eye(16))
            prefix.append(dict(time_ns=t,kind=kind,average_final_leakage=metrics['average_final_leakage'],
                worst_final_leakage=metrics['worst_final_leakage'],isometry_defect=float(np.linalg.norm(W.conj().T@W-np.eye(16),2))))
        def split_wrapper(c,*args,**kwargs):
            result=split_evolve(c,*args,**kwargs)
            observe(result['final_states'],c.end_ns,'split_endpoint')
            save(attempt/f'progress_{len(prefix):03d}.json',prefix[-1])
            return result
        def constant_wrapper(states,flux,duration,embedding,samples):
            result=constant_step(states,flux,duration,embedding,samples)
            if result[0] is not None:
                observe(result[0],None,'constant_endpoint')
            return result
        prop.split.evolve=split_wrapper
        prop.constant_step=constant_wrapper
        try:
            result=prop.evolve(context,n['dt'],V,target,1e9)
        finally:
            prop.split.evolve=split_evolve
            prop.constant_step=constant_step
        bits=np.array(list(__import__('itertools').product(range(2),repeat=4)))
        angles=np.array(plan['common_output_angles_rad'])
        corrected=np.exp(-1j*(bits@angles))[:,None]*result['map']
        np.savez_compressed(attempt/'evolution.npz',computational_map=result['map'],corrected_map=corrected,
            raw_map=result['raw_map'],final_isometry=result['final_states'],idle_embedding=V,target=target)
        best=dict(map=map_json(result['map']),corrected_map=map_json(corrected),metrics=map_metrics(corrected,target),
            uncorrected_metrics=result['metrics'],score=score(map_metrics(corrected,target)),
            isometry_defect=result['propagated_isometry_defect'],prefix=prefix,stationary_segments=result['stationary_segments'],
            duration_ns=context.end_ns-context.start_ns,microwave=[asdict(p) for p in context.microwave],
            flux=[asdict(p) for p in context.flux],frames=[dict(time_ns=t,angles_rad=a) for t,a in context.frames],events=events,
            spectators=spectator_diagnostics(corrected,target,p['intended_pairs']),
            evolution_file=str((attempt/'evolution.npz').relative_to(directory)),evolution_sha256=sha(attempt/'evolution.npz'))
        output=dict(status='PASS',job=job,best=best,history=[],cache_hits=0,pid=os.getpid(),
            worker_wall_seconds=time.monotonic()-started,worker_peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            source_signature=payload['source_signature'],scope='Execution PASS only')
    except Exception as error:
        import traceback
        (attempt/'traceback.txt').write_text(traceback.format_exc())
        output=dict(status='FAIL',job=job,error=f'{type(error).__name__}: {error}',history=[],pid=os.getpid(),
            worker_wall_seconds=time.monotonic()-started,source_signature=payload['source_signature'])
    save(attempt/'result.json',output)
    if output['status']=='PASS':
        save(directory/'result.json',output)
        save(directory/'result_digest.json',dict(sha256=sha(directory/'result.json')))
    return output
