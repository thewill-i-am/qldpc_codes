"""Register and execute the bounded reset/preparation transfer loop."""

import argparse
from datetime import datetime,timezone
from pathlib import Path
import sys
import time
from pulse_calibration_worker import ROOT,load,save,sha,canonical

CONFIG=ROOT/'configs/e6_reset_transfer.json'


def first_states(job):
    import numpy as np
    path=ROOT/job['first_result']
    result=load(path)
    item=result['best']['archives'][0]
    archive=path.parent/item['file']
    assert sha(archive)==item['sha256']
    with np.load(archive) as data:
        return data['states']


def register(config,run):
    import numpy as np
    sys.path.insert(0,str(ROOT/'src'))
    from qldpc_study.reset_instruments import data_kraus
    from qldpc_study.reset_transfer import compression_effect,lift_data_columns
    parent=ROOT/'results/e6'/config['parent']
    original=load(parent/'registration.json')
    inherited_path=ROOT/'results/pulse_calibration/ML_2026-11-09_coherent-memory-loop/registration.json'
    inherited=load(inherited_path)['plan']
    jobs=[]
    first=[]
    inputs={str(inherited_path.relative_to(ROOT)):sha(inherited_path)}
    for name in ('registration.json','review.json','contrast_precision_review.json'):
        inputs[str((parent/name).relative_to(ROOT))]=sha(parent/name)
    for case in original['jobs']:
        if case['folds']!=1:
            continue
        for role in ('reference','time','basis'):
            path=case[role+'_result']
            inputs[path]=case[role+'_sha256']
            row=load(ROOT/path)
            n=row['job']['numerics']
            job=dict(kind='reset_transfer',arm=case['arm'],role=role,levels=n['levels'],dt=n['dt'],first_result=path)
            jobs.append(job)
            first.append(dict(job=job,K=data_kraus(first_states(job),n['levels'],'X')))
    covariance=np.zeros((81,81),complex)
    for case in first:
        n=case['job']['levels']
        K=case['K'].reshape(n*n,n,n,16)[:,:9,:9,:].reshape(n*n,81,16)
        F=K.transpose(1,0,2).reshape(81,-1)
        covariance+=F@F.conj().T
    values,Q=np.linalg.eigh(covariance)
    Q=Q[:,::-1]
    checks=[]
    for rank in config['reference_input_ranks']:
        for case in first:
            n=case['job']['levels']
            basis=Q[:,:rank] if n==9 else lift_data_columns(Q[:,:rank],9,n)
            _,_,check=compression_effect(case['K'],basis)
            checks.append(dict(arm=case['job']['arm'],role=case['job']['role'],rank=rank,**check))
    def select(threshold):
        admitted=[r for r in config['reference_input_ranks'] if all(c['bound']<=threshold for c in checks if c['rank']==r)]
        return min(admitted) if admitted else None
    reference_rank=select(config['reference_input_bound'])
    model_rank=select(config['model_input_bound'])
    run.mkdir(parents=True,exist_ok=False)
    basis_file=run/'reachable_data_basis.npz'
    np.savez_compressed(basis_file,basis=Q,eigenvalues=values[::-1])
    save(run/'input_domain_review.json',dict(reference_rank=reference_rank,initial_model_rank=model_rank,checks=checks,
        policy='One common basis from both arms and saved first-boundary numerical configurations only. No second-block training; no initial computational re-embedding.'))
    names=[str(p.relative_to(ROOT)) for p in (ROOT/'src/qldpc_study').glob('*.py')]
    names+=['scripts/e6_transfer_worker.py','scripts/run_e6_reset_transfer.py','scripts/pulse_calibration_worker.py','scripts/pulse_calibration_pool.py',
        'scripts/pulse_pool_optimized.py','scripts/cz_local_loop_worker.py','configs/e5_stationary_acceleration.json',
        'configs/e6_reset_transfer.json','tests/test_reset_transfer.py','docs/PART_6_RESET_TRANSFER.md']
    sources={name:sha(ROOT/name) for name in names}
    physical=inherited['physical_plan']['em_artifact']
    inputs[physical]=sha(ROOT/physical)
    plan=dict(config=config,limits=config['limits'],parallel=config['parallel'],inherited={k:inherited[k] for k in
        ('physical_plan','local_controls','frozen_carriers_GHz','base_variant','common_output_angles_rad','base_extra_angles')},
        sources=sources,inputs=inputs,basis_file=str(basis_file.relative_to(ROOT)),basis_sha256=sha(basis_file),reference_rank=reference_rank,model_rank=model_rank)
    registration=dict(at=datetime.now(timezone.utc).isoformat(),plan=plan,jobs=jobs,source_signature=canonical(plan),
        base_commit='b34ac4ab6dd3a5a211dceaefe51f99d958ee290a',scope=config['scope'])
    save(run/'registration.json',registration)
    for name in [*sources,*inputs]:
        target=run/'sources'/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes())
    return registration


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['register','run'])
    args=parser.parse_args()
    config=load(CONFIG)
    run=ROOT/'results/e6'/config['run_id']
    registration=load(run/'registration.json') if (run/'registration.json').exists() else register(config,run)
    if args.action=='register':
        print(dict(run=str(run),reference_rank=registration['plan']['reference_rank'],model_rank=registration['plan']['model_rank']))
        return
    if (run/'review.json').exists():
        print(load(run/'review.json')['status'])
        return
    plan=registration['plan']
    for name,digest in {**plan['sources'],**plan['inputs']}.items():
        assert sha(ROOT/name)==digest,name
    if plan['reference_rank'] is None or plan['model_rank'] is None:
        save(run/'review.json',dict(status='INPUT_DOMAIN_LIMITATION',scope=config['scope']))
        return
    import pulse_pool_optimized
    from e6_transfer_worker import run_transfer
    pulse_pool_optimized.dispatch=run_transfer
    sessions=run/'sessions'
    sessions.mkdir(exist_ok=True)
    previous=sum(load(p)['wall_seconds'] for p in sessions.glob('*/completed.json'))
    session=sessions/f'{len(list(sessions.iterdir()))+1:04d}'
    session.mkdir()
    started=time.monotonic()
    save(session/'started.json',dict(at=datetime.now(timezone.utc).isoformat()))
    pool=pulse_pool_optimized.IncrementalPool(run,plan,registration['source_signature'],workers=2,threads=1,expected_job_GiB=1.2,
        deadline=started+config['limits']['campaign_wall_seconds']-previous)
    status='PASS'
    error=None
    try:
        pilot=dict(next(j for j in registration['jobs'] if j['arm']=='full' and j['role']=='time'))
        pilot.update(kind='transfer_pilot',role='pilot',dt=config['pilot']['dt'],duration_ns=config['pilot']['duration_ns'])
        rows,performance=pool.batch([pilot],'driven_pilot')
        p=rows[0]
        base=next(j for j in registration['jobs'] if j['role']=='time')
        from cz_local_loop_worker import make_local_context
        context,_=make_local_context(None,plan['inherited'],plan['inherited']['base_variant'])
        driven=sum(high-low for low,high in zip(context.boundaries(),context.boundaries()[1:]) if any(low<q.start_ns+q.duration_ns-1e-9 and high>q.start_ns+1e-9 for q in context.microwave))
        factor=config['pilot']['forecast_safety_factor']
        one=p['worker_wall_seconds']*driven/config['pilot']['duration_ns']
        forecast=factor*one*(1+2+(11/9)**4)+3*config['pilot']['eigensystem_reserve_seconds_per_job']
        admitted=forecast<config['limits']['campaign_wall_seconds']-previous-(time.monotonic()-started)
        if not (run/'pilot_review.json').exists():
            save(run/'pilot_review.json',dict(status='ADMIT' if admitted else 'COST_LIMITATION',performance=performance,
                driven_duration_ns=driven,forecast_two_worker_baseline_seconds=forecast,pilot_worker_seconds=p['worker_wall_seconds'],
                qualification='Pilot split cost scaled by driven duration, dt and Hilbert dimension plus explicit eigensystem reserves. Forecast only; measured caps remain enforced.'))
        if not admitted:
            save(run/'review.json',dict(status='PILOT_COST_LIMITATION',scope=config['scope']))
            return
        rows,performance=pool.batch(registration['jobs'],'two_block_reference_family')
        save(run/'baseline_performance.json',performance) if not (run/'baseline_performance.json').exists() else None
        from analyze_e6_reset_transfer import analyze
        review=analyze(run,registration,rows,'baseline')
        additions=[]
        if review['time_status']=='FAIL':
            n,dt=config['numerics']['conditional_time']
            additions.extend(dict(j,role='finer_time',levels=n,dt=dt) for j in registration['jobs'] if j['role']=='reference')
        if review['basis_status']=='FAIL':
            n,dt=config['numerics']['conditional_basis_time']
            additions.extend(dict(j,role='finer_basis',levels=n,dt=dt) for j in registration['jobs'] if j['role']=='basis')
        if additions:
            more,performance=pool.batch(additions,'conditional_numerical_refinement')
            save(run/'refinement_performance.json',performance)
            rows+=more
            review=analyze(run,registration,rows,'refined')
        save(run/'review.json',review)
        print(review['status'])
    except Exception as exc:
        import traceback
        status='FAIL'
        error=f'{type(exc).__name__}: {exc}'
        (session/'traceback.txt').write_text(traceback.format_exc())
        raise
    finally:
        pool.close()
        save(session/'completed.json',dict(status=status,error=error,wall_seconds=time.monotonic()-started))


if __name__=='__main__':
    main()
