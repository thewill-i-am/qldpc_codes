"""Prospective exact-control recovery, charged to the same eight-hour total."""

import argparse
import copy
from datetime import datetime,timezone
from pathlib import Path
import sys
import time
import traceback
from pulse_calibration_worker import ROOT,load,save,sha,canonical
sys.path.insert(0,str(ROOT/'src'))
CONFIG=ROOT/'configs/e6_reset_transfer_recovery.json'


def register(extra,run):
    predecessor=ROOT/'results/e6'/extra['predecessor']
    old=load(predecessor/'registration.json')
    assert load(predecessor/'review.json')['status']=='RESOURCE_OR_EXECUTION_LIMITATION'
    sessions=list((predecessor/'sessions').glob('*/completed.json'))
    assert len(sessions)==len(list((predecessor/'sessions').glob('*/started.json')))
    charged=sum(load(p)['wall_seconds'] for p in sessions)
    plan=copy.deepcopy(old['plan'])
    for name,digest in {**plan['sources'],**plan['inputs']}.items():
        assert sha(ROOT/name)==digest,name
    remaining=extra['owner_total_active_seconds']-charged
    assert remaining>extra['seconds_per_job']+extra['analysis_reserve_seconds']
    plan['limits']=dict(plan['limits'],campaign_wall_seconds=remaining,seconds_per_job=extra['seconds_per_job'],maximum_jobs=extra['maximum_definitions'])
    plan['config'].update(run_id=extra['run_id'],parent=extra['predecessor'],limits=plan['limits'])
    plan['config']['loop']=extra['policy']
    names=['configs/e6_reset_transfer_recovery.json','scripts/run_e6_reset_transfer_recovery.py','scripts/e6_factorized_worker.py',
        'src/qldpc_study/factorized_control.py','tests/test_factorized_control.py','docs/PART_6_RESET_TRANSFER_RECOVERY.md',
        'scripts/finish_e6_reset_transfer_recovery.py','scripts/verify_e6_reset_transfer_recovery.py']
    plan['sources'].update({name:sha(ROOT/name) for name in names})
    for name in ('registration.json','review.json','closure.json'):
        p=predecessor/name
        plan['inputs'][str(p.relative_to(ROOT))]=sha(p)
    completed=[]
    for path in (predecessor/'jobs').glob('*/result.json'):
        row=load(path)
        assert row['job']['arm']=='full' and row['job']['levels']==9
        assert sha(path)==load(path.parent/'result_digest.json')['sha256']
        archive=path.parent/row['best']['archive']
        assert sha(archive)==row['best']['sha256']
        completed.append(dict(result=str(path.relative_to(ROOT)),archive=str(archive.relative_to(ROOT))))
        for p in (path,archive):
            plan['inputs'][str(p.relative_to(ROOT))]=sha(p)
    assert len(completed)==2
    run.mkdir(parents=True,exist_ok=False)
    for name in ('reachable_data_basis.npz','input_domain_review.json'):
        (run/name).write_bytes((predecessor/name).read_bytes())
    plan['basis_file']=str((run/'reachable_data_basis.npz').relative_to(ROOT))
    plan['basis_sha256']=sha(run/'reachable_data_basis.npz')
    registration=dict(at=datetime.now(timezone.utc).isoformat(),plan=plan,jobs=old['jobs'],source_signature=canonical(plan),
        reused_results=completed,reused_pilot_seconds=old['reused_pilot_seconds'],
        prior_active_seconds=charged,owner_total_active_seconds=extra['owner_total_active_seconds'],
        scope=plan['config']['scope'],authorization='Recovery remains inside the existing owner-authorized eight-active-hour total; no extra aggregate time requested or inferred.')
    save(run/'registration.json',registration)
    for name in [*plan['sources'],*plan['inputs']]:
        target=run/'sources'/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes())
    for item in completed:
        row=copy.deepcopy(load(ROOT/item['result']))
        identity=canonical(dict(job=row['job'],source=registration['source_signature']))
        directory=run/'jobs'/identity
        directory.mkdir(parents=True)
        save(directory/'definition.json',dict(job=row['job'],source_signature=registration['source_signature'],job_id=identity,reused_from=item['result']))
        file=directory/'imported_transition.npz'
        file.write_bytes((ROOT/item['archive']).read_bytes())
        row.update(source_signature=registration['source_signature'],original_worker_wall_seconds=row['worker_wall_seconds'],worker_wall_seconds=0.,
            reused_from=item['result'],reused_source_sha256=sha(ROOT/item['result']))
        row['best'].update(archive=file.name,sha256=sha(file))
        save(directory/'result.json',row)
        save(directory/'result_digest.json',dict(sha256=sha(directory/'result.json')))
    return registration


def execute(extra,run,registration):
    if (run/'review.json').exists():
        return
    plan=registration['plan']
    for name,digest in {**plan['sources'],**plan['inputs']}.items():
        assert sha(ROOT/name)==digest,name
    import pulse_pool_optimized
    from e6_factorized_worker import run_factorized
    from analyze_e6_reset_transfer_8h import analyze_successor
    pulse_pool_optimized.dispatch=run_factorized
    sessions=run/'sessions'
    sessions.mkdir(exist_ok=True)
    completed=list(sessions.glob('*/completed.json'))
    assert len(completed)==len(list(sessions.glob('*/started.json')))
    previous=sum(load(p)['wall_seconds'] for p in completed)
    session=sessions/f'{len(list(sessions.iterdir()))+1:04d}'
    session.mkdir()
    started=time.monotonic()
    save(session/'started.json',dict(at=datetime.now(timezone.utc).isoformat()))
    pool=None
    error=None
    status='PASS'
    try:
        remaining=plan['limits']['campaign_wall_seconds']-previous
        pool=pulse_pool_optimized.IncrementalPool(run,plan,registration['source_signature'],workers=2,threads=1,expected_job_GiB=1.2,
            deadline=started+remaining-extra['analysis_reserve_seconds'])
        validation=dict(next(j for j in registration['jobs'] if j['arm']=='no_parasitic' and j['role']=='time'))
        validation.update(kind='factorized_validation',role='validation',dt=extra['validation']['dt'])
        checks,performance=pool.batch([validation],'full_size_factorization_validation')
        check=checks[0]
        assert check['best']['validation']['status']=='PASS'
        # Remaining actual work: a full-arm retry plus small exact pair unitaries.
        # The per-job retry ceiling is used directly as its conservative forecast.
        control_estimate=2*check['best']['factorized_seconds']*16*(2+4+2*(11/9)**6)+180
        forecast=extra['seconds_per_job']+control_estimate
        admitted=forecast+extra['analysis_reserve_seconds']<remaining-(time.monotonic()-started)
        if not (run/'pilot_admission.json').exists():
            save(run/'pilot_admission.json',dict(status='ADMIT' if admitted else 'COST_LIMITATION',corrected_forecast_seconds=forecast,
                analysis_reserve_seconds=extra['analysis_reserve_seconds'],remaining_seconds=remaining,
                factorized_control_forecast_seconds=control_estimate,full_arm_retry_ceiling_seconds=extra['seconds_per_job'],
                validation=check['best']['validation'],performance=performance))
        if admitted:
            print('FACTORIZATION VERIFIED: admitted full-arm retry and exact controls within remaining owner allowance',flush=True)
            rows,performance=pool.batch(registration['jobs'],'recovered_reference_family')
            save(run/'baseline_performance.json',performance)
            print('RECOVERY PROPAGATION COMPLETE: analyzing all registered two-record outputs',flush=True)
            save(run/'recovery_analysis_registration.json',dict(effective_configuration_sha256=sha(CONFIG),registration_sha256=sha(run/'registration.json'),
                policy='Unchanged scientific analyzer; reference method changes only for the exactly disconnected control. No post-data scientific tolerance change.'))
            result=analyze_successor(run,registration,rows,'baseline')
            result['refinement_admission']='No further two-arm pair within the conservative cumulative twelve-definition ceiling; baseline failures retained.'
        else:
            result=dict(status='RECOVERY_COST_LIMITATION',scope=plan['config']['scope'])
        save(run/'review.json',result)
    except Exception as exc:
        status='FAIL'
        error=f'{type(exc).__name__}: {exc}'
        (session/'traceback.txt').write_text(traceback.format_exc())
        if not (run/'review.json').exists():
            save(run/'review.json',dict(status='RESOURCE_OR_EXECUTION_LIMITATION',error=error,scope=plan['config']['scope']))
    finally:
        if pool is not None:
            pool.close()
        save(session/'completed.json',dict(status=status,error=error,wall_seconds=time.monotonic()-started))
    print(load(run/'review.json')['status'],flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['register','run'])
    args=parser.parse_args()
    extra=load(CONFIG)
    run=ROOT/'results/e6'/extra['run_id']
    registration=load(run/'registration.json') if (run/'registration.json').exists() else register(extra,run)
    if args.action=='register':
        print(dict(run=str(run),remaining_active_seconds=registration['plan']['limits']['campaign_wall_seconds']))
        return
    execute(extra,run,registration)
    from finish_e6_reset_transfer_recovery import finish
    finish(run)


if __name__=='__main__':
    main()
