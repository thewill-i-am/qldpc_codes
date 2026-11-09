"""First-cycle-only memory-basis training and later-cycle prediction."""

import os
from pathlib import Path
import resource
import sys
import time

from pulse_calibration_worker import ROOT,load,save,sha,map_json,model


def run_projected(payload):
    sys.path.insert(0,str(ROOT/'src'))
    import numpy as np
    from second_cz_worker import make_second_context as make_local_context
    from qldpc_study.coherent_memory_model import training_basis,CoherentMemoryModel
    from qldpc_study.dynamics import logical_cnot,map_metrics,map_difference
    for name,digest in {**payload['plan']['kernel_hashes'],**payload['job']['model_source_hashes']}.items():
        assert sha(ROOT/name)==digest,name
    job=payload['job']
    plan=payload['plan']
    directory=Path(payload['directory'])
    attempts=directory/'attempts'
    attempts.mkdir(exist_ok=True)
    attempt=attempts/f'{len(list(attempts.iterdir()))+1:04d}'
    attempt.mkdir(exist_ok=False)
    started=time.monotonic()
    save(attempt/'started.json',dict(job=job,pid=os.getpid()))
    try:
        reference_path=Path(payload['run'])/job['reference_result']
        assert sha(reference_path)==job['reference_sha256']
        reference=load(reference_path)
        base_directory=reference_path.parent
        first=reference['best']['archives'][0]
        assert sha(base_directory/first['file'])==first['sha256']
        with np.load(base_directory/first['file']) as data:
            V=data['embedding']
        checkpoint=base_directory/reference['best']['checkpoint_directory']
        files=sorted(checkpoint.glob('checkpoint_*.npz'))
        if not files:
            raise ValueError('No first-cycle snapshots for this arm')
        snapshots=[]
        for path in files:
            with np.load(path) as data:
                snapshots.append(data['states'])
        basis,training=training_basis(V,snapshots,job['rank'])
        save(attempt/'training.json',dict(**training,source_snapshots={str(p.relative_to(base_directory)):sha(p) for p in files}))
        if training['training_final_state_lower_bound']>.0002:
            # No state in this subspace can approximate the first-cycle physical
            # endpoint within the predeclared state budget. Avoid an ODE run
            # that cannot pass the registered validation, without repairing W.
            best=dict(metrics=dict(training_lower_bound=training['training_final_state_lower_bound']),isometry_defect=None,
                validation='FAIL',training=training,cycles=[],comparisons=[dict(cycle=1,status='FAIL',
                    minimum_state_error=training['training_final_state_lower_bound'],reason='Geometric subspace lower bound exceeds the unchanged 2e-4 state budget')])
            result=dict(status='PASS',job=job,source_signature=payload['source_signature'],best=best,history=[],cache_hits=0,pid=os.getpid(),
                worker_wall_seconds=time.monotonic()-started,worker_peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            save(attempt/'result.json',result)
            save(directory/'result.json',result)
            save(directory/'result_digest.json',dict(sha256=sha(directory/'result.json')))
            return result
        arm=reference['job']['arm']
        system=model(plan['physical_plan'],9,22,arm=arm)
        numerical=CoherentMemoryModel(system,basis,rtol=job.get('rtol',1e-10),atol=1e-12)
        variant=dict(plan['base_variant'])
        for name,value in reference['job']['variant'].items():
            variant[name]=variant.get(name,0)+value
        base,_=make_local_context(None,plan,variant)
        progress=[]
        def observe(cycle,t,nfev):
            progress.append(dict(cycle=cycle,time_ns=t,rhs_evaluations=nfev,elapsed_seconds=time.monotonic()-started))
            save(attempt/f'progress_{len(progress):03d}.json',progress[-1])
        rows,performance=numerical.evolve(base,V,3,reference['best']['output_calibration_angles_rad'],observe)
        integration_attempts=[dict(rtol=numerical.rtol,atol=numerical.atol,
            maximum_isometry_defect=max(row['isometry_defect'] for row in rows),rhs_evaluations=performance['rhs_evaluations'])]
        if integration_attempts[-1]['maximum_isometry_defect']>1e-9:
            save(attempt/'initial_integration_guard_failure.json',integration_attempts[-1])
            numerical.rtol*=.1
            numerical.atol*=.1
            rows,performance=numerical.evolve(base,V,3,reference['best']['output_calibration_angles_rad'],observe)
            integration_attempts.append(dict(rtol=numerical.rtol,atol=numerical.atol,
                maximum_isometry_defect=max(row['isometry_defect'] for row in rows),rhs_evaluations=performance['rhs_evaluations']))
        performance['integration_attempts']=integration_attempts
        U=logical_cnot(4,2,3)@logical_cnot(4,0,1)
        comparisons=[]
        outputs=[]
        for result,archived in zip(rows,reference['best']['archives']):
            archive=base_directory/archived['file']
            assert sha(archive)==archived['sha256']
            with np.load(archive) as data:
                exact=data['states']
                target=data['target']
                actual=data['computational_map']
            overlap=np.trace(exact.conj().T@result['states'])
            phase=np.exp(-1j*np.angle(overlap)) if abs(overlap)>0 else 1
            state_error=float(np.linalg.norm(exact-result['states']*phase,2))
            difference=map_difference(actual,result['map'])
            metrics=map_metrics(result['map'],target)
            reference_metrics=map_metrics(actual,target)
            difference.update(cycle=result['cycle'],state_operator_error=state_error,isometry_defect=result['isometry_defect'],
                average_leakage_difference=abs(metrics['average_final_leakage']-reference_metrics['average_final_leakage']),
                worst_leakage_difference=abs(metrics['worst_final_leakage']-reference_metrics['worst_final_leakage']))
            passed=(state_error<=.0002 and difference['global_phase_aligned_operator_norm']<=.0002 and
                max(difference['average_leakage_difference'],difference['worst_leakage_difference'])<=.0002 and result['isometry_defect']<=1e-9)
            difference['status']='PASS' if passed else 'FAIL'
            comparisons.append(difference)
            outputs.append(dict(cycle=result['cycle'],map=map_json(result['map']),metrics=metrics,isometry_defect=result['isometry_defect']))
        validation='PASS' if all(row['status']=='PASS' for row in comparisons) else 'FAIL'
        model_file=attempt/'memory_model.npz'
        np.savez_compressed(model_file,basis=numerical.basis,idle_energies=numerical.energies,
            cosine_operators=np.array(numerical.cosines),charge_operators=np.array(numerical.charges),
            EJ_GHz=numerical.EJ,n01=numerical.n01,f01_GHz=numerical.f01,input_coefficients=numerical.basis.conj().T@V,
            input_embedding=V,cycle_coefficients=np.array([numerical.basis.conj().T@row['states'] for row in rows]),
            cycle_maps=np.array([row['map'] for row in rows]),frame_offsets=np.array([row['offsets'] for row in rows]))
        best=dict(cycles=outputs,metrics=outputs[-1]['metrics'],isometry_defect=max(row['isometry_defect'] for row in outputs),
            comparisons=comparisons,validation=validation,training=training,performance=performance,
            model_file=str(model_file.relative_to(directory)),model_sha256=sha(model_file),
            qualification='Only first cycle trains the basis; later cycles validate temporal reuse. Physical reference is never projected or normalized.')
        result=dict(status='PASS',job=job,source_signature=payload['source_signature'],best=best,history=[],cache_hits=0,pid=os.getpid(),
            worker_wall_seconds=time.monotonic()-started,worker_peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    except Exception as exc:
        import traceback
        (attempt/'traceback.txt').write_text(traceback.format_exc())
        result=dict(status='FAIL',job=job,source_signature=payload['source_signature'],error=f'{type(exc).__name__}: {exc}',history=[],pid=os.getpid(),worker_wall_seconds=time.monotonic()-started)
    save(attempt/'result.json',result)
    if result['status']=='PASS':
        save(directory/'result.json',result)
        save(directory/'result_digest.json',dict(sha256=sha(directory/'result.json')))
    return result
