"""Corrected eight-active-hour E6R successor, with durable stages and closure."""

import argparse
import copy
from datetime import datetime,timezone
from pathlib import Path
import sys
import time
import traceback
from pulse_calibration_worker import ROOT,load,save,sha,canonical

sys.path.insert(0,str(ROOT/'src'))
CONFIG=ROOT/'configs/e6_reset_transfer_8h.json'


def register(extra,run):
    old_run=ROOT/'results/e6'/extra['parent']
    old=load(old_run/'registration.json')
    assert load(old_run/'review.json')['status']=='PILOT_COST_LIMITATION'
    for name,digest in {**old['plan']['sources'],**old['plan']['inputs']}.items():
        assert sha(ROOT/name)==digest,name
    config=copy.deepcopy(old['plan']['config'])
    config.update(run_id=extra['run_id'],parent=extra['parent'],limits=extra['limits'])
    config['loop']=extra['policy']
    plan=copy.deepcopy(old['plan'])
    plan.update(config=config,limits=config['limits'],parallel=config['parallel'])
    names=['configs/e6_reset_transfer_8h.json','scripts/run_e6_reset_transfer_8h.py',
        'scripts/analyze_e6_reset_transfer.py','scripts/analyze_e6_reset_transfer_8h.py',
        'scripts/export_e6_reset_transfer_8h.py','scripts/verify_e6_reset_transfer_8h.py',
        'tests/test_reset_transfer_records.py','docs/PART_6_RESET_TRANSFER_8H.md']
    plan['sources'].update({name:sha(ROOT/name) for name in names})
    for name in ('registration.json','review.json','pilot_cost_audit_registration.json','input_domain_review.json','reachable_data_basis.npz'):
        path=old_run/name
        plan['inputs'][str(path.relative_to(ROOT))]=sha(path)
    pilot_path=old_run/load(old_run/'review.json')['pilot_result_path']
    pilot=load(pilot_path)
    assert sha(pilot_path)==load(pilot_path.parent/'result_digest.json')['sha256']
    archive=pilot_path.parent/pilot['best']['archive']
    assert sha(archive)==pilot['best']['sha256']
    for path in (pilot_path,archive):
        plan['inputs'][str(path.relative_to(ROOT))]=sha(path)
    run.mkdir(parents=True,exist_ok=False)
    (run/'reachable_data_basis.npz').write_bytes((old_run/'reachable_data_basis.npz').read_bytes())
    (run/'input_domain_review.json').write_bytes((old_run/'input_domain_review.json').read_bytes())
    plan['basis_file']=str((run/'reachable_data_basis.npz').relative_to(ROOT))
    plan['basis_sha256']=sha(run/'reachable_data_basis.npz')
    registration=dict(at=datetime.now(timezone.utc).isoformat(),authorization=extra['authorization'],
        plan=plan,jobs=old['jobs'],source_signature=canonical(plan),pilot_result=str(pilot_path.relative_to(ROOT)),
        reused_pilot_seconds=pilot['worker_wall_seconds'],parent_closed_record=extra['parent'],
        base_commit=old['base_commit'],scope=config['scope'])
    save(run/'registration.json',registration)
    for name in [*plan['sources'],*plan['inputs']]:
        target=run/'sources'/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes())
    return registration


def execute(extra,run,registration):
    if (run/'review.json').exists():
        return load(run/'review.json')
    plan=registration['plan']
    config=plan['config']
    for name,digest in {**plan['sources'],**plan['inputs']}.items():
        assert sha(ROOT/name)==digest,name
    import pulse_pool_optimized
    from e6_transfer_worker import run_transfer
    from cz_local_loop_worker import make_local_context
    from analyze_e6_reset_transfer_8h import analyze_successor
    pulse_pool_optimized.dispatch=run_transfer
    sessions=run/'sessions'
    sessions.mkdir(exist_ok=True)
    completed=list(sessions.glob('*/completed.json'))
    assert len(completed)==len(list(sessions.glob('*/started.json'))),'Unclosed session must be audited before resuming'
    previous=sum(load(p)['wall_seconds'] for p in completed)
    session=sessions/f'{len(list(sessions.iterdir()))+1:04d}'
    session.mkdir()
    started=time.monotonic()
    save(session/'started.json',dict(at=datetime.now(timezone.utc).isoformat()))
    pool=None
    error=None
    status='PASS'
    result=None
    try:
        context,_=make_local_context(None,plan['inherited'],plan['inherited']['base_variant'])
        driven=sum(high-low for low,high in zip(context.boundaries(),context.boundaries()[1:]) if any(low<p.start_ns+p.duration_ns-1e-9 and high>p.start_ns+1e-9 for p in context.microwave))
        pilot=load(ROOT/registration['pilot_result'])
        estimate=sum(pilot['worker_wall_seconds']*driven/config['pilot']['duration_ns']*(n/config['pilot']['levels'])**4*config['pilot']['dt']/dt
            for n,dt in config['numerics']['configurations'])
        estimate=estimate*config['pilot']['forecast_safety_factor']+len(config['numerics']['configurations'])*config['pilot']['eigensystem_reserve_seconds_per_job']
        remaining=config['limits']['campaign_wall_seconds']-previous
        admitted=estimate+extra['analysis_reserve_seconds']<remaining
        if not (run/'pilot_admission.json').exists():
            save(run/'pilot_admission.json',dict(status='ADMIT' if admitted else 'COST_LIMITATION',reused_pilot=True,
                corrected_forecast_seconds=estimate,driven_duration_ns=driven,remaining_seconds=remaining,
                analysis_reserve_seconds=extra['analysis_reserve_seconds']))
        if not admitted:
            result=dict(status='PILOT_COST_LIMITATION',scope=config['scope'])
        else:
            pool=pulse_pool_optimized.IncrementalPool(run,plan,registration['source_signature'],workers=2,threads=1,expected_job_GiB=1.2,
                deadline=started+remaining-extra['analysis_reserve_seconds'])
            print('ADMITTED: six baseline propagation jobs',flush=True)
            rows,performance=pool.batch(registration['jobs'],'two_block_reference_family')
            if not (run/'baseline_performance.json').exists():
                save(run/'baseline_performance.json',performance)
            print('BASELINE PROPAGATION COMPLETE: analyzing records and quantum data',flush=True)
            result=analyze_successor(run,registration,rows,'baseline')
            additions=[]
            if result['time_status']=='FAIL':
                n,dt=config['numerics']['conditional_time']
                additions.extend(dict(j,role='finer_time',levels=n,dt=dt) for j in registration['jobs'] if j['role']=='reference')
            if result['basis_status']=='FAIL':
                n,dt=config['numerics']['conditional_basis_time']
                additions.extend(dict(j,role='finer_basis',levels=n,dt=dt) for j in registration['jobs'] if j['role']=='basis')
            if additions:
                print(f'REFINEMENT: {len(additions)} predeclared numerical jobs',flush=True)
                more,performance=pool.batch(additions,'conditional_numerical_refinement')
                if not (run/'refinement_performance.json').exists():
                    save(run/'refinement_performance.json',performance)
                result=analyze_successor(run,registration,rows+more,'refined')
        save(run/'review.json',result)
    except Exception as exc:
        status='FAIL'
        error=f'{type(exc).__name__}: {exc}'
        (session/'traceback.txt').write_text(traceback.format_exc())
        result=dict(status='RESOURCE_OR_EXECUTION_LIMITATION',error=error,
            scope=config['scope'],qualification='Partial successful jobs and every attempted job are retained. No automatic admission of an unconfirmed model.')
        if not (run/'review.json').exists():
            save(run/'review.json',result)
    finally:
        if pool is not None:
            pool.close()
        save(session/'completed.json',dict(status=status,error=error,wall_seconds=time.monotonic()-started))
    print(result['status'],flush=True)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['register','run'])
    args=parser.parse_args()
    extra=load(CONFIG)
    run=ROOT/'results/e6'/extra['run_id']
    registration=load(run/'registration.json') if (run/'registration.json').exists() else register(extra,run)
    if args.action=='register':
        print(dict(run=str(run),reference_rank=registration['plan']['reference_rank'],seconds=extra['limits']['campaign_wall_seconds']))
        return
    execute(extra,run,registration)
    from export_e6_reset_transfer_8h import export
    from verify_e6_reset_transfer_8h import verify
    export(run)
    verify(ROOT/'docs/experiments'/extra['run_id'])


if __name__=='__main__':
    main()
