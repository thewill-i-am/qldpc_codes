"""Numerically stable E6W retry inside the original cumulative hour/job envelope."""

import copy
from datetime import datetime,timezone
from pathlib import Path
import sys
from pulse_calibration_worker import ROOT,load,save,sha,canonical
sys.path.insert(0,str(ROOT/'src'))
import run_e6_window_validation as engine
import e6_window_worker
from e6_window_retry_worker import run_window

CONFIG=ROOT/'configs/e6_window_retry.json'


def effective_load(path):
    raw=load(path)
    if Path(path)!=CONFIG: return raw
    base=load(ROOT/'configs/e6_window_validation.json')
    base.update(raw)
    old_run=ROOT/'results/e6'/raw['predecessor']
    previous=sum(load(p)['wall_seconds'] for p in (old_run/'sessions').glob('*/completed.json'))
    count=load(old_run/'closure.json')['defined_jobs']
    base['limits']=dict(base['limits'],maximum_jobs=raw['total_definition_ceiling']-count,
        campaign_wall_seconds=raw['total_active_seconds']-previous)
    return base


def register(config,run):
    old_run=ROOT/'results/e6'/config['predecessor']; old=load(old_run/'registration.json')
    assert load(old_run/'review.json')['status']=='RESOURCE_OR_INTERFACE_LIMITATION'
    previous=sum(load(p)['wall_seconds'] for p in (old_run/'sessions').glob('*/completed.json'))
    old_count=load(old_run/'closure.json')['defined_jobs']
    plan=copy.deepcopy(old['plan'])
    for name,digest in {**plan['sources'],**plan['inputs']}.items(): assert sha(ROOT/name)==digest,name
    plan['config']['run_id']=config['run_id']
    plan['limits']=dict(plan['limits'],maximum_jobs=config['total_definition_ceiling']-old_count,campaign_wall_seconds=config['total_active_seconds']-previous)
    plan['config']['limits']=plan['limits']
    for name in ('scripts/run_e6_window_retry.py','scripts/e6_window_retry_worker.py','src/qldpc_study/window_codec_stable.py',
        'configs/e6_window_retry.json','tests/test_window_recovery.py'):
        plan['sources'][name]=sha(ROOT/name)
    for name in ('registration.json','review.json','closure.json'):
        path=old_run/name; plan['inputs'][str(path.relative_to(ROOT))]=sha(path)
    signature=canonical(plan)
    paths=[str((run/'jobs'/canonical(dict(job=j,source=signature))/'result.json').relative_to(ROOT)) for j in old['process_jobs']]
    windows=[dict(j,process_results=paths) for j in old['window_jobs']]
    registration=dict(at=datetime.now(timezone.utc).isoformat(),plan=plan,source_signature=signature,
        process_jobs=old['process_jobs'],window_jobs=windows,source_commit=old['source_commit'],scope=old['scope'],
        prior_active_seconds=previous,prior_definitions=old_count,total_active_ceiling=3600,stable_codec_policy=config['policy'])
    run.mkdir(parents=True,exist_ok=False); save(run/'registration.json',registration)
    for name in [*plan['sources'],*plan['inputs']]:
        if Path(name).suffix=='.npz': continue
        target=run/'sources'/name; target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes((ROOT/name).read_bytes())
    return registration


if __name__=='__main__':
    engine.CONFIG=CONFIG
    engine.register=register
    engine.load=effective_load
    e6_window_worker.run_window=run_window
    engine.main()
