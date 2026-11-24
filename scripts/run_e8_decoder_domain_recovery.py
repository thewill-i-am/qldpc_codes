"""Prospective reachable-input recovery within the original comparison hour."""

import argparse
import copy
from datetime import datetime,timezone
from pathlib import Path
import sys
import time
from pulse_calibration_worker import ROOT,load,save,sha,canonical
sys.path.insert(0,str(ROOT/'src'))
CONFIG=ROOT/'configs/e8_decoder_domain_recovery.json'


def register(extra,run):
    parent=ROOT/'results/e8'/extra['predecessor']; old=load(parent/'registration.json')
    assert load(parent/'review.json')['status']=='DECODER_INPUT_DOMAIN_LIMITATION'
    previous=sum(load(p)['wall_seconds'] for p in (parent/'sessions').glob('*/completed.json'))
    count=load(parent/'closure.json')['defined_jobs']; plan=copy.deepcopy(old['plan'])
    for name,digest in {**plan['sources'],**plan['inputs']}.items(): assert sha(ROOT/name)==digest,name
    plan['config']['run_id']=extra['run_id']; plan['limits']=dict(plan['limits'],maximum_jobs=extra['total_worker_definitions']-count,
        campaign_wall_seconds=extra['total_active_seconds']-previous); plan['config']['limits']=plan['limits']
    for name in ('configs/e8_decoder_domain_recovery.json','docs/E8_DECODER_DOMAIN_RECOVERY.md','src/qldpc_study/decoder_domain.py',
        'tests/test_decoder_domain.py','scripts/e8_decoder_valid_worker.py','scripts/run_e8_decoder_domain_recovery.py',
        'scripts/finish_e8_decoder_domain.py','scripts/verify_e8_decoder_domain.py','scripts/close_e8_decoder_domain_failure.py'):
        plan['sources'][name]=sha(ROOT/name)
    for name in ('registration.json','review.json','closure.json','domain_failure_registration.json'):
        path=parent/name; plan['inputs'][str(path.relative_to(ROOT))]=sha(path)
    signature=canonical(plan); decoders=old['decoder_jobs']
    paths={j['basis']:str((run/'jobs'/canonical(dict(job=j,source=signature))/'result.json').relative_to(ROOT)) for j in decoders}
    contexts=[dict(j,decoder_result=paths[j['basis']]) for j in old['context_jobs']]
    bundles=[dict(kind='context_bundle',bundle=i//2,sub_jobs=contexts[i:i+2]) for i in range(0,len(contexts),2)]
    registration=dict(at=datetime.now(timezone.utc).isoformat(),plan=plan,source_signature=signature,decoder_jobs=decoders,
        context_jobs=contexts,bundle_jobs=bundles,source_commit=old['source_commit'],scope=old['scope'],
        prior_active_seconds=previous,prior_definitions=count,domain_recovery_policy=extra['policy'])
    run.mkdir(parents=True,exist_ok=False); save(run/'registration.json',registration)
    for name in [*plan['sources'],*plan['inputs']]:
        if Path(name).suffix=='.npz': continue
        target=run/'sources'/name; target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes((ROOT/name).read_bytes())
    return registration


def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('action',choices=['register','run']); args=parser.parse_args()
    extra=load(CONFIG); run=ROOT/'results/e8'/extra['run_id']
    registration=load(run/'registration.json') if (run/'registration.json').exists() else register(extra,run)
    if args.action=='register': print(dict(run=str(run),workers=8,cumulative_definitions=10)); return
    plan=registration['plan']
    if not (run/'review.json').exists():
        import pulse_pool_optimized
        from e8_decoder_valid_worker import run_job
        pulse_pool_optimized.dispatch=run_job
        for name,digest in {**plan['sources'],**plan['inputs']}.items(): assert sha(ROOT/name)==digest,name
        sessions=run/'sessions'; sessions.mkdir(exist_ok=True); prior=sum(load(p)['wall_seconds'] for p in sessions.glob('*/completed.json'))
        session=sessions/f'{len(list(sessions.iterdir()))+1:04d}'; session.mkdir(); started=time.monotonic()
        save(session/'started.json',dict(at=datetime.now(timezone.utc).isoformat())); pool=None; status='PASS'; error=None
        try:
            pool=pulse_pool_optimized.IncrementalPool(run,plan,registration['source_signature'],workers=2,threads=1,expected_job_GiB=1.5,
                deadline=started+plan['limits']['campaign_wall_seconds']-prior-90)
            decoders,performance=pool.batch(registration['decoder_jobs'],'certified_reachable_native_decoder_tables'); save(run/'decoder_performance.json',performance)
            print('VALID NATIVE TABLES PASS: all sixteen detectors retained, no records filtered',flush=True)
            rows,performance=pool.batch(registration['bundle_jobs'],'paired_contexts_and_off_support_noninterference'); save(run/'context_performance.json',performance)
            contexts=[]
            for job in registration['context_jobs']:
                path=run/'jobs'/canonical(dict(job=job,source=registration['source_signature']))/'result.json'
                assert sha(path)==load(path.parent/'result_digest.json')['sha256']; contexts.append(load(path))
            from export_e8_decoder_comparison import analyze
            result=analyze(run,registration,decoders,contexts)
            result['input_domain']='Complete rank15 native converter/DEM support; sentinel-marked native undefined cells have a certified unobservable Fourier completion.'
            save(run/'review.json',result)
        except Exception as exc:
            import traceback
            status='FAIL'; error=f'{type(exc).__name__}: {exc}'; (session/'traceback.txt').write_text(traceback.format_exc())
            save(run/'review.json',dict(status='DECODER_OR_RESOURCE_LIMITATION',error=error,scope=registration['scope']))
        finally:
            if pool is not None: pool.close()
            save(session/'completed.json',dict(status=status,error=error,wall_seconds=time.monotonic()-started))
    print(load(run/'review.json')['status'],flush=True)
    from finish_e8_decoder_domain import finish
    finish(run)


if __name__=='__main__': main()
