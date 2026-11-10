"""Registered finite E6W candidate/hypothesis loop with durable stage closure."""

import argparse
from datetime import datetime,timezone
from pathlib import Path
import sys
import time
from pulse_calibration_worker import ROOT,load,save,sha,canonical
sys.path.insert(0,str(ROOT/'src'))
CONFIG=ROOT/'configs/e6_window_validation.json'


def register(config,run):
    parent=ROOT/'results/e6'/config['source_campaign']
    old=load(parent/'registration.json')
    names=['src/qldpc_study/window_interface.py','src/qldpc_study/window_context.py',
        'src/qldpc_study/clifford_context.py','src/qldpc_study/hamiltonian.py','src/qldpc_study/dynamics.py',
        'src/qldpc_study/channel_screen.py','scripts/e6_window_worker.py','scripts/run_e6_window_validation.py',
        'scripts/export_e6_window.py','scripts/verify_e6_window.py','scripts/validate_memory_contexts.py',
        'scripts/pulse_calibration_worker.py','scripts/pulse_calibration_pool.py','scripts/pulse_pool_optimized.py',
        'tests/test_window_interface.py','tests/test_window_context.py','configs/e6_window_validation.json','docs/PART_6_SCHEDULED_WINDOW.md']
    sources={name:sha(ROOT/name) for name in names}
    inputs={str((parent/'registration.json').relative_to(ROOT)):sha(parent/'registration.json')}
    for name in ('reference/bb8-baseline/qualification/primary_circuit.stim','reference/bb8-baseline/qualification/z_basis_circuit.stim',
        'reference/bb8-baseline/qualification/schedule.json','docs/HARDWARE_CONTRACT.md','data/em/bb8_glass_h2_p3_final.json'):
        inputs[name]=sha(ROOT/name)
    process=[]
    for job in old['jobs']:
        source=job['first_result']; result=load(ROOT/source)
        assert sha(ROOT/source)==old['plan']['inputs'][source]
        archive=(ROOT/source).parent/result['best']['archives'][0]['file']
        assert sha(archive)==result['best']['archives'][0]['sha256']
        inputs[source]=sha(ROOT/source); inputs[str(archive.relative_to(ROOT))]=sha(archive)
        process.append(dict(kind='process',arm=job['arm'],role=job['role'],levels=job['levels'],source_result=source))
    plan=dict(config=config,limits=config['limits'],parallel=config['parallel'],sources=sources,inputs=inputs)
    signature=canonical(plan)
    paths=[str((run/'jobs'/canonical(dict(job=j,source=signature))/'result.json').relative_to(ROOT)) for j in process]
    contexts=[dict(kind='window',basis=basis,bridge=bridge,leaked_one=p,process_results=paths)
        for basis in config['memory_bases'] for bridge in config['bridges'] for p in config['leaked_one_probabilities']]
    registration=dict(at=datetime.now(timezone.utc).isoformat(),plan=plan,source_signature=signature,process_jobs=process,window_jobs=contexts,
        source_commit='b34ac4ab6dd3a5a211dceaefe51f99d958ee290a',scope=config['scope'])
    run.mkdir(parents=True,exist_ok=False)
    save(run/'registration.json',registration)
    for name in [*sources,*inputs]:
        if Path(name).suffix=='.npz': continue
        target=run/'sources'/name; target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes((ROOT/name).read_bytes())
    return registration


def review_family(run,registration,process_rows,window_rows):
    import numpy as np
    windows=[]
    for row in window_rows:
        identity=canonical(dict(job=row['job'],source=registration['source_signature']))
        path=run/'jobs'/identity/row['best']['review']
        assert sha(path)==row['best']['review_sha256']
        windows.append(dict(result_path=f'jobs/{identity}/result.json',review_path=str(path.relative_to(run)),**load(path)))
    failures=sum(c['local_flags_status']=='FAIL' for w in windows for c in w['cases'])
    numerical=sum(n['status']=='FAIL' for w in windows for n in w['numerics'])
    contrast=sum(c['relative_failures'] for w in windows for c in w['contrasts'] if c['model']=='local_flags')
    sensitivity=[]
    for basis in ('x','z'):
        for arm in ('full','no_parasitic'):
            cases=[next(c for c in w['cases'] if c['arm']==arm and c['role']=='reference') for w in windows if w['job']['basis']==basis]
            values=np.array([[e['probability'] for e in c['events']['reference']] for c in cases])
            spread=values.max(axis=0)-values.min(axis=0)
            i=int(np.argmax(spread))
            sensitivity.append(dict(basis=basis,arm=arm,maximum_event_spread=float(spread[i]),event=cases[0]['events']['reference'][i]['event'],
                status='HYPOTHESIS_SENSITIVE' if spread[i]>.001 else 'WITHIN_DECLARED_ABSOLUTE_BUDGET'))
    sensitive=any(s['status']=='HYPOTHESIS_SENSITIVE' for s in sensitivity)
    status='PASS_DECLARED_WINDOW_ALGEBRA'+('_HYPOTHESIS_SENSITIVE' if sensitive else '') if not(failures or numerical or contrast) else 'WINDOW_OR_REFERENCE_LIMITATION'
    processes=[]
    for row in process_rows:
        identity=canonical(dict(job=row['job'],source=registration['source_signature']))
        processes.append(dict(result_path=f'jobs/{identity}/result.json',job=row['job'],checks=row['best']))
    return dict(status=status,processes=processes,windows=windows,local_flag_failures=failures,numerical_failures=numerical,
        local_flag_relative_contrast_failures=contrast,population_failures=sum(c['population_status']=='FAIL' for w in windows for c in w['cases']),
        full_state_lower_bound_failures=sum(c['full_state_claim']=='FAIL' for p in process_rows for c in p['best']['contexts']),
        sensitivity=sensitivity,scope=registration['scope'],
        G6='OPEN: declared coordinate codec and external leakage hypotheses only; not calibrated hardware, general state closure or decoded QEC',
        stopping_reason='Finite candidate/hypothesis family completed; retain population/full-state failures and extension sensitivity. No data-driven hardware-hypothesis selection.')


def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('action',choices=['register','run']); args=parser.parse_args()
    config=load(CONFIG); run=ROOT/'results/e6'/config['run_id']
    registration=load(run/'registration.json') if (run/'registration.json').exists() else register(config,run)
    if args.action=='register':
        print(dict(run=str(run),processes=6,contexts=12)); return
    if not (run/'review.json').exists():
        import pulse_pool_optimized
        from e6_window_worker import run_window
        pulse_pool_optimized.dispatch=run_window
        for name,digest in {**registration['plan']['sources'],**registration['plan']['inputs']}.items(): assert sha(ROOT/name)==digest,name
        sessions=run/'sessions'; sessions.mkdir(exist_ok=True)
        prior=sum(load(p)['wall_seconds'] for p in sessions.glob('*/completed.json'))
        session=sessions/f'{len(list(sessions.iterdir()))+1:04d}'; session.mkdir()
        started=time.monotonic(); save(session/'started.json',dict(at=datetime.now(timezone.utc).isoformat()))
        pool=None; status='PASS'; error=None
        try:
            pool=pulse_pool_optimized.IncrementalPool(run,registration['plan'],registration['source_signature'],workers=2,threads=1,expected_job_GiB=1.,
                deadline=started+config['limits']['campaign_wall_seconds']-prior-60)
            rows,performance=pool.batch(registration['process_jobs'],'saved_physical_processes')
            save(run/'process_performance.json',performance) if not (run/'process_performance.json').exists() else None
            print('SIX PROCESSES COMPLETE: evaluating twelve scheduled-window hypotheses',flush=True)
            windows,performance=pool.batch(registration['window_jobs'],'scheduled_window_loop')
            save(run/'window_performance.json',performance)
            result=review_family(run,registration,rows,windows); save(run/'review.json',result)
        except Exception as exc:
            import traceback
            status='FAIL'; error=f'{type(exc).__name__}: {exc}'; (session/'traceback.txt').write_text(traceback.format_exc())
            save(run/'review.json',dict(status='RESOURCE_OR_INTERFACE_LIMITATION',error=error,scope=config['scope']))
        finally:
            if pool is not None: pool.close()
            save(session/'completed.json',dict(status=status,error=error,wall_seconds=time.monotonic()-started))
    print(load(run/'review.json')['status'],flush=True)
    from export_e6_window import export
    from verify_e6_window import verify
    export(run); verify(ROOT/'docs/experiments'/run.name)


if __name__=='__main__': main()
