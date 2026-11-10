"""Prospective semantic-record recovery within the original E7 envelope."""

import argparse
import copy
from datetime import datetime,timezone
from pathlib import Path
import sys
import time
from pulse_calibration_worker import ROOT,load,save,sha,canonical
sys.path.insert(0,str(ROOT/'src'))
CONFIG=ROOT/'configs/e7_record_recovery.json'


def register(extra,run):
    previous_run=ROOT/'results/e7'/extra['predecessor']; old=load(previous_run/'registration.json')
    assert load(previous_run/'review.json')['status']=='INTEGRATION_OR_RESOURCE_LIMITATION'
    previous=sum(load(p)['wall_seconds'] for p in (previous_run/'sessions').glob('*/completed.json'))
    count=load(previous_run/'closure.json')['defined_jobs']
    plan=copy.deepcopy(old['plan'])
    for name,digest in {**plan['sources'],**plan['inputs']}.items(): assert sha(ROOT/name)==digest,name
    plan['config']['run_id']=extra['run_id']
    plan['limits']=dict(plan['limits'],campaign_wall_seconds=extra['total_active_seconds']-previous,
        maximum_jobs=extra['total_definitions']-count+2)
    plan['config']['limits']=plan['limits']
    plan['original_window_review']=plan['window_review']
    plan['window_review']=str((run/'corrected_window_review.json').relative_to(ROOT))
    for name in ('configs/e7_record_recovery.json','docs/E7_RECORD_ALIGNMENT_RECOVERY.md',
        'src/qldpc_study/window_record_alignment.py','tests/test_window_record_alignment.py',
        'scripts/run_e7_record_recovery.py','scripts/e7_record_recovery_worker.py','scripts/finish_e7_record_recovery.py',
        'scripts/e6_window_worker.py','scripts/validate_memory_contexts.py'):
        plan['sources'][name]=sha(ROOT/name)
    window_run=ROOT/'results/e6/E6W2_2026-11-10_stable-window'
    plan['inputs'][str((window_run/'registration.json').relative_to(ROOT))]=sha(window_run/'registration.json')
    for case in load(ROOT/plan['original_window_review'])['processes']:
        path=window_run/case['result_path']; row=load(path); archive=path.parent/row['best']['archive']
        assert sha(archive)==row['best']['sha256']
        plan['inputs'][str(archive.relative_to(ROOT))]=sha(archive)
    for name in ('registration.json','review.json','closure.json'):
        p=previous_run/name; plan['inputs'][str(p.relative_to(ROOT))]=sha(p)
    decoders=old['decoder_jobs']; imported=[]
    for job in decoders:
        path=previous_run/'jobs'/canonical(dict(job=job,source=old['source_signature']))/'result.json'; row=load(path)
        assert sha(path)==load(path.parent/'result_digest.json')['sha256']
        archive=path.parent/row['best']['archive']; assert sha(archive)==row['best']['sha256']
        for p in (path,archive): plan['inputs'][str(p.relative_to(ROOT))]=sha(p)
        imported.append((job,path,archive))
    signature=canonical(plan)
    def path_for(job): return str((run/'jobs'/canonical(dict(job=job,source=signature))/'result.json').relative_to(ROOT))
    dec_paths={j['basis']:path_for(j) for j in decoders}
    pilots=[dict(j,decoder_result=dec_paths[j['basis']]) for j in old['integration_jobs']]
    stages=[]
    for stage in old['sampling_stages']:
        jobs=[]
        for j in stage['jobs']:
            pilot=next(p for p in pilots if all(p[k]==j[k] for k in ('basis','bridge','leaked_one')))
            jobs.append(dict(j,decoder_result=dec_paths[j['basis']],compiled_result=path_for(pilot)))
        stages.append(dict(target=stage['target'],jobs=jobs))
    combined=[]
    for first,second in zip(stages[0]['jobs'],stages[1]['jobs']):
        combined.append(dict(kind='combined',basis=first['basis'],bridge=first['bridge'],leaked_one=first['leaked_one'],
            baseline=first.get('baseline',False),sub_jobs=[first,second]))
    registration=dict(at=datetime.now(timezone.utc).isoformat(),plan=plan,source_signature=signature,decoder_jobs=decoders,
        correction_job=dict(kind='reference_correction'),integration_jobs=pilots,sampling_stages=stages,combined_jobs=combined,
        source_commit=old['source_commit'],branch=old['branch'],scope=old['scope'],prior_active_seconds=previous,
        prior_definitions=count,reused_decoder_definitions=2,recovery_policy=extra['policy'])
    run.mkdir(parents=True,exist_ok=False); save(run/'registration.json',registration)
    for name in [*plan['sources'],*plan['inputs']]:
        if Path(name).suffix=='.npz': continue
        target=run/'sources'/name; target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes((ROOT/name).read_bytes())
    for job,path,archive in imported:
        identity=canonical(dict(job=job,source=signature)); directory=run/'jobs'/identity; directory.mkdir(parents=True)
        save(directory/'definition.json',dict(job=job,source_signature=signature,job_id=identity,reused_from=str(path.relative_to(ROOT))))
        target=directory/'imported_decoder.npz'; target.write_bytes(archive.read_bytes()); row=copy.deepcopy(load(path))
        row.update(source_signature=signature,worker_wall_seconds=0.,reused_from=str(path.relative_to(ROOT)))
        row['best'].update(archive=target.name,sha256=sha(target))
        save(directory/'result.json',row); save(directory/'result_digest.json',dict(sha256=sha(directory/'result.json')))
    return registration


def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('action',choices=['register','run']); args=parser.parse_args()
    extra=load(CONFIG); run=ROOT/'results/e7'/extra['run_id']
    registration=load(run/'registration.json') if (run/'registration.json').exists() else register(extra,run)
    if args.action=='register': print(dict(run=str(run),recovery_definitions=29,cumulative_definitions=41)); return
    plan=registration['plan']; config=plan['config']
    if not (run/'review.json').exists():
        for name,digest in {**plan['sources'],**plan['inputs']}.items(): assert sha(ROOT/name)==digest,name
        import pulse_pool_optimized
        from e7_record_recovery_worker import run_job
        pulse_pool_optimized.dispatch=run_job
        sessions=run/'sessions'; sessions.mkdir(exist_ok=True)
        previous=sum(load(p)['wall_seconds'] for p in sessions.glob('*/completed.json'))
        session=sessions/f'{len(list(sessions.iterdir()))+1:04d}'; session.mkdir(); started=time.monotonic()
        save(session/'started.json',dict(at=datetime.now(timezone.utc).isoformat())); pool=None; status='PASS'; error=None
        try:
            pool=pulse_pool_optimized.IncrementalPool(run,plan,registration['source_signature'],workers=2,threads=1,expected_job_GiB=1.5,
                deadline=started+plan['limits']['campaign_wall_seconds']-previous-config['admission']['analysis_reserve_seconds'])
            correction,performance=pool.batch([registration['correction_job']],'independent_semantic_record_reference_correction')
            save(run/'correction_performance.json',performance)
            print('REFERENCE RECORD IDENTITIES CORRECTED: independent Heisenberg audits complete',flush=True)
            decoders,performance=pool.batch(registration['decoder_jobs'],'verified_decoder_tables_reused')
            save(run/'decoder_performance.json',performance)
            pilots,performance=pool.batch(registration['integration_jobs'],'all_twelve_corrected_pilots')
            save(run/'pilot_performance.json',performance)
            assert all(p['best']['integration_status']=='PASS' for p in pilots)
            forecast=2*sum(p['best']['sampling_seconds'] for p in pilots)*(50000/1024)/2+120
            remaining=plan['limits']['campaign_wall_seconds']-previous-(time.monotonic()-started)
            admitted=forecast+180<remaining
            save(run/'sampling_admission.json',dict(status='ADMIT' if admitted else 'COST_LIMITATION',all_integration_gates_pass=True,
                forecast_main_seconds=forecast,remaining_seconds=remaining,policy='Same fixed scientific stages/seeds packaged by context; no effect-based admission.'))
            if admitted:
                print('ALL PILOTS PASS: executing fixed 5000 then 50000-shot stages in each context',flush=True)
                samples,performance=pool.batch(registration['combined_jobs'],'fixed_cohorts_combined_workers')
                save(run/'combined_sampling_performance.json',performance)
                from export_e7_pilot import analyze
                result=analyze(run,registration)
                result['reference_correction']='Semantic measurement-index remapping supersedes E6W2 cross-sector event/CQ predictions; original source and first E7 failure preserved.'
            else: result=dict(status='PILOT_PASS_SAMPLING_COST_LIMITATION',scope=config['scope'])
            save(run/'review.json',result)
        except Exception as exc:
            import traceback
            status='FAIL'; error=f'{type(exc).__name__}: {exc}'; (session/'traceback.txt').write_text(traceback.format_exc())
            save(run/'review.json',dict(status='INTEGRATION_OR_RESOURCE_LIMITATION',error=error,scope=config['scope']))
        finally:
            if pool is not None: pool.close()
            save(session/'completed.json',dict(status=status,error=error,wall_seconds=time.monotonic()-started))
    print(load(run/'review.json')['status'],flush=True)
    from finish_e7_record_recovery import finish
    finish(run)


if __name__=='__main__': main()
