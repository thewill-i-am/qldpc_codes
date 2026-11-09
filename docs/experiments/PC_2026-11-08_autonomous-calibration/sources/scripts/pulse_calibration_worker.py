"""Lazy-import numerical worker for bounded process-pool pulse experiments."""

import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
_MODELS={}
_PROPS={}


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path,data):
    with path.open('x') as stream:
        json.dump(data,stream,indent=2,allow_nan=False)
        stream.write('\n')


def canonical(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def initialize(threads=1):
    for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
        os.environ[key]=str(threads)
    resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,8*1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE,(500*1024**2,500*1024**2))
    if os.getpid()!=os.getpgrp():
        os.setsid()
    sys.path.insert(0,str(ROOT/'src'))


def model(plan,levels,cutoff,nodes=None,arm='full'):
    from qldpc_study.hamiltonian import TransmonSystem
    from qldpc_study.controls import restrict_coefficients
    artifact=load(ROOT/plan['em_artifact'])
    key=(canonical(artifact['C_F']),tuple(plan['EJ_GHz']),levels,cutoff,tuple(nodes) if nodes is not None else None,arm)
    if key not in _MODELS:
        if nodes is not None:
            full=model(plan,levels,cutoff)
            _MODELS[key]=restrict_coefficients(full,nodes,levels)
        else:
            _MODELS[key]=TransmonSystem(artifact['C_F'],plan['EJ_GHz'],levels,cutoff,
                plan['intended_pairs'] if arm=='no_parasitic' else None)
    return _MODELS[key]


def propagator(system):
    from qldpc_study.pulse_calibration import CachedPropagator
    key=id(system)
    if key not in _PROPS:
        _PROPS[key]=CachedPropagator(system)
    # Time-step phases are numerical-configuration-specific; bound reuse storage.
    if len(_PROPS[key].phase_cache)>32:
        _PROPS[key].phase_cache.clear()
    return _PROPS[key]


def map_json(M):
    return dict(real=M.real.tolist(),imag=M.imag.tolist())


def pulse_from_parameters(system,parameters,node=0,start=0,origin=0):
    import numpy as np
    from qldpc_study.pulse_calibration import IQPulse
    gate=parameters['gate']
    return IQPulse(node,start,parameters['duration_ns'],np.pi if gate=='x_pi' else np.pi/2,
        0 if gate=='x_pi' else -np.pi/2,system.modes[node].energies[1],parameters.get('scale',1),
        parameters.get('envelope','sin2'),parameters.get('drag_ns',0),parameters.get('detuning_MHz',0),
        parameters.get('phase_offset',0),origin)


def score(metrics):
    return 1-metrics['average_target_overlap']+.25*max(0,metrics['worst_final_leakage']-.001)


def simulate_single(plan,parameters,numerics):
    import numpy as np
    from qldpc_study.dynamics import logical_rotation
    from qldpc_study.pulse_calibration import CalibrationContext,coherent_qubit_diagnostics
    system=model(plan,numerics['levels'],numerics['cutoff'],[parameters['node']])
    pulse=pulse_from_parameters(system,parameters)
    target=logical_rotation(1,0,pulse.angle,'x' if parameters['gate']=='x_pi' else 'y')
    result=propagator(system).evolve(CalibrationContext(0,pulse.duration_ns,microwave=[pulse]),
        numerics['dt'],target=target,sample_interval_ns=1e9)
    return dict(parameters=parameters,metrics=result['metrics'],
        coherent=coherent_qubit_diagnostics(result['map'],target),map=map_json(result['map']),
        isometry_defect=result['propagated_isometry_defect'],score=score(result['metrics']))


def flux_pulse(parameters,node=0,start=0):
    from qldpc_study.dynamics import FluxPulse
    from qldpc_study.pulse_calibration import PlateauFlux
    if parameters.get('shape','sin2')=='sin2':
        return FluxPulse(node,start,parameters['duration_ns'],parameters['amplitude'])
    return PlateauFlux(node,start,parameters['amplitude'],parameters['ramp_ns'],parameters['hold_ns'])


def simulate_pair(plan,parameters,numerics):
    import numpy as np
    from qldpc_study.controls import phase_corrections,corrected_pair_map
    from qldpc_study.dynamics import logical_cz,map_metrics,phase_diagnostics
    from qldpc_study.pulse_calibration import CalibrationContext
    system=model(plan,numerics['levels'],numerics['cutoff'],parameters['pair'])
    pulse=flux_pulse(parameters)
    target=logical_cz(2,[0,1])
    result=propagator(system).evolve(CalibrationContext(0,pulse.duration_ns,flux=[pulse]),
        numerics['dt'],target=target,sample_interval_ns=1e9)
    angles=phase_corrections(result['map'])
    corrected=corrected_pair_map(result['map'],angles)
    metrics=map_metrics(corrected,target)
    phase=phase_diagnostics(result['map'],2)['0-1']
    return dict(parameters=parameters,duration_ns=pulse.duration_ns,metrics=metrics,
        phase_corrections_rad=angles.tolist(),conditional_phase_rad=phase['ground_spectator_diagonal_phase_rad'],
        conditional_phase_error_rad=float(np.angle(np.exp(1j*(phase['ground_spectator_diagonal_phase_rad']-np.pi)))),
        minimum_relevant_diagonal_magnitude=phase['minimum_relevant_diagonal_magnitude'],
        map=map_json(corrected),uncorrected_map=map_json(result['map']),
        isometry_defect=result['propagated_isometry_defect'],score=score(metrics))


def compile_context(plan,singles,czs,frequencies,nodes=4,pair_index=None):
    import numpy as np
    from qldpc_study.dynamics import logical_cnot
    from qldpc_study.pulse_calibration import CalibrationContext
    pairs=plan['intended_pairs'] if nodes==4 else [plan['intended_pairs'][pair_index]]
    origin=plan['schedule']['local_start_ns'] if nodes==4 else 0
    now=origin
    microwave=[]
    flux=[]
    frames=[]
    events=[]
    target=np.eye(2**nodes,dtype=complex)
    for local_index,physical_pair in enumerate(pairs):
        pair=physical_pair if nodes==4 else [0,1]
        data=physical_pair[1]
        selected=czs['-'.join(map(str,physical_pair))]
        start=now
        for gate in ('y_half_pi','x_pi'):
            parameters=singles[f'{data}:{gate}']['parameters']
            from qldpc_study.pulse_calibration import IQPulse
            angle=np.pi if gate=='x_pi' else np.pi/2
            microwave.append(IQPulse(pair[1],now,parameters['duration_ns'],angle,0 if gate=='x_pi' else -np.pi/2,
                frequencies[pair[1]],parameters['scale'],parameters['envelope'],parameters.get('drag_ns',0),
                parameters.get('detuning_MHz',0),parameters.get('phase_offset',0),origin))
            now+=parameters['duration_ns']
        cz_start=now
        pulse=flux_pulse(selected['parameters'],pair[0],now)
        flux.append(pulse)
        now+=pulse.duration_ns
        angles=np.zeros(nodes)
        angles[pair]=selected['phase_corrections_rad']
        frames.append((now,angles.tolist()))
        for gate in ('y_half_pi','x_pi'):
            parameters=singles[f'{data}:{gate}']['parameters']
            microwave.append(IQPulse(pair[1],now,parameters['duration_ns'],np.pi if gate=='x_pi' else np.pi/2,
                0 if gate=='x_pi' else -np.pi/2,frequencies[pair[1]],parameters['scale'],parameters['envelope'],
                parameters.get('drag_ns',0),parameters.get('detuning_MHz',0),parameters.get('phase_offset',0),origin))
            now+=parameters['duration_ns']
        now+=plan['schedule']['settling_idle_ns']
        events.append(dict(physical_pair=physical_pair,local_pair=pair,start_ns=start,cz_start_ns=cz_start,
            cz_end_ns=cz_start+pulse.duration_ns,end_ns=now))
        if 'post_CNOT_phase_corrections_rad' in selected:
            post=np.zeros(nodes)
            post[pair]=selected['post_CNOT_phase_corrections_rad']
            frames.append((now,post.tolist()))
        target=logical_cnot(nodes,*pair)@target
        if nodes==4 and local_index==0:
            events.append(dict(external_slot_local_idle_start_ns=now,
                external_slot_local_idle_end_ns=now+plan['schedule']['external_slot_idle_ns']))
            now+=plan['schedule']['external_slot_idle_ns']
    return CalibrationContext(origin,now,flux,microwave,frames,'calibrated_sequence'),target,events


def simulate_composition(plan,parameters,numerics):
    from dataclasses import asdict
    from qldpc_study.pulse_calibration import spectator_diagnostics
    if parameters['kind']=='pair_CNOT':
        physical_pair=parameters['pair']
        index=plan['intended_pairs'].index(physical_pair)
        system=model(plan,numerics['levels'],numerics['cutoff'],physical_pair)
        embedding=system.computational_embedding()['embedding']
        context,target,events=compile_context(plan,parameters['singles'],parameters['czs'],
            [mode.energies[1] for mode in system.modes],2,index)
    else:
        full=model(plan,numerics['levels'],numerics['cutoff'])
        system=model(plan,numerics['levels'],numerics['cutoff'],arm=parameters.get('arm','full'))
        embedding=full.computational_embedding()['embedding']
        context,target,events=compile_context(plan,parameters['singles'],parameters['czs'],
            [mode.energies[1] for mode in full.modes])
    result=propagator(system).evolve(context,numerics['dt'],embedding=embedding,target=target,sample_interval_ns=10)
    report=dict(parameters=parameters,metrics=result['metrics'],map=map_json(result['map']),
        isometry_defect=result['propagated_isometry_defect'],score=score(result['metrics']),
        phases=result['phases'],ideal_relative_phases=result['ideal_relative_phases'],trace=result['trace'],
        physical_duration_ns=context.end_ns-context.start_ns,absolute_end_ns=context.end_ns,
        events=events,microwave=[asdict(p) for p in context.microwave],flux=[asdict(p) for p in context.flux],
        frames=[dict(time_ns=t,angles_rad=a) for t,a in context.frames],
        frame_policy=result['frame_policy'],frame_offsets_rad=result['frame_offsets_rad'])
    if system.nodes==4:
        report['spectators']=spectator_diagnostics(result['map'],target,plan['intended_pairs'])
    return report,result


def run_job(payload):
    """Each worker writes one unique attempt; exact per-evaluation caches survive resume."""
    started=time.monotonic()
    run=Path(payload['run'])
    plan=payload['plan']
    job=payload['job']
    directory=Path(payload['directory'])
    directory.mkdir(parents=True,exist_ok=True)
    attempts=directory/'attempts'
    attempts.mkdir(exist_ok=True)
    attempt=attempts/f'{len(list(attempts.iterdir()))+1:04d}'
    attempt.mkdir(exist_ok=False)
    save(attempt/'started.json',dict(pid=os.getpid(),job=job,source_signature=payload['source_signature']))
    history=[]
    cache_hits=0
    def evaluate(parameters):
        nonlocal cache_hits
        key=canonical(dict(parameters=parameters,numerics=job['numerics'],source=payload['source_signature']))
        cache=directory/'evaluations'/f'{key}.json'
        if cache.exists():
            row=load(cache)
            cache_hits+=1
        else:
            if len(history)>=plan['limits']['maximum_scalar_evaluations_per_job']:
                raise RuntimeError('Registered scalar-evaluation ceiling reached')
            t=time.monotonic()
            row=simulate_single(plan,parameters,job['numerics']) if job['kind'].startswith('single') else simulate_pair(plan,parameters,job['numerics'])
            row['evaluation_seconds']=time.monotonic()-t
            cache.parent.mkdir(exist_ok=True)
            save(cache,row)
        history.append(dict(parameters=row['parameters'],metrics=row['metrics'],score=row['score'],cache_hits_so_far=cache_hits,
            coherent=row.get('coherent'),conditional_phase_error_rad=row.get('conditional_phase_error_rad')))
        return row
    try:
        if job['kind'] in ('single_evaluate','CZ_evaluate'):
            best=evaluate(job['parameters'])
        elif job['kind'] in ('single_calibrate','CZ_calibrate'):
            from scipy.optimize import minimize_scalar,minimize
            parameters=dict(job['parameters'])
            family=job.get('family','amplitude')
            bounds=job['bounds']
            variables=job.get('variables',['scale'])
            if len(variables)==1:
                def objective(value):
                    return evaluate({**parameters,variables[0]:float(value)})['score']
                optimize=minimize_scalar(objective,bounds=bounds[0],method='bounded',
                    options=dict(maxiter=job.get('max_evaluations',18),xatol=1e-5))
            else:
                def objective(values):
                    return evaluate({**parameters,**{name:float(value) for name,value in zip(variables,values)}})['score']
                optimize=minimize(objective,[parameters.get(name,0) for name in variables],method='Powell',bounds=bounds,
                    options=dict(maxfev=job.get('max_evaluations',80),xtol=1e-4,ftol=1e-9))
            selected=min(history,key=lambda row:row['score'])['parameters']
            best=evaluate(selected)
            best={**best, 'optimizer_success':bool(optimize.success),'optimizer_message':str(optimize.message),
                'optimization_family':family}
        elif job['kind'] in ('pair_CNOT','four_sequence'):
            import numpy as np
            best,evolution=simulate_composition(plan,job['parameters'],job['numerics'])
            np.savez_compressed(attempt/'evolution.npz',computational_map=evolution['map'],raw_map=evolution['raw_map'],
                final_isometry=evolution['final_states'],target=evolution['target'],
                ideal_relative_map=evolution['target'].conj().T@evolution['map'])
            best['evolution_file']=str((attempt/'evolution.npz').relative_to(directory))
            best['evolution_sha256']=sha(attempt/'evolution.npz')
        elif job['kind']=='full_profile':
            from qldpc_study.pulse_calibration import CalibrationContext
            full=model(plan,9,22)
            actual=model(plan,9,22,arm=job['parameters'].get('arm','full'))
            result=propagator(actual).evolve(CalibrationContext(0,40),.05,
                embedding=full.computational_embedding()['embedding'],sample_interval_ns=1e9)
            best=dict(metrics=result['metrics'],map=map_json(result['map']),isometry_defect=result['propagated_isometry_defect'],
                scope='40 ns idle workload profile only; not a gate-calibration result')
        else:
            raise ValueError('Unknown job kind')
        result=dict(status='PASS',job=job,best=best,history=history,cache_hits=cache_hits,
            pid=os.getpid(),worker_wall_seconds=time.monotonic()-started,
            worker_peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            source_signature=payload['source_signature'],physical_interpretation='Numerical candidate evaluation; PASS is execution, not gate or hardware validation')
    except Exception as error:
        result=dict(status='FAIL',job=job,error=f'{type(error).__name__}: {error}',history=history,pid=os.getpid(),
            worker_wall_seconds=time.monotonic()-started,source_signature=payload['source_signature'],
            worker_peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save(attempt/'result.json',result)
    if result['status']=='PASS':
        save(directory/'result.json',result)
        save(directory/'result_digest.json',dict(sha256=sha(directory/'result.json')))
    return result
