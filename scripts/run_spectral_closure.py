"""A separate successor family inside the unused ORIGINAL ML resource envelope."""

import copy
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import subprocess
import sys
import time

from pulse_calibration_worker import ROOT,canonical,load,save,sha
from pulse_pool_optimized import inventory

CONFIG=ROOT/'configs/e6_spectral_closure.json'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--register-only',action='store_true')
    args=parser.parse_args()
    config=load(CONFIG)
    parent=ROOT/'results/pulse_calibration'/config['parent']
    run=ROOT/'results/pulse_calibration'/config['run_id']
    if (run/'review.json').exists():
        print('Completed successor exists')
        return
    closed=load(parent/'closure.json')
    assert closed['memory_model']=='REDUCTION_UNCONFIRMED_OR_FAILED'
    old=load(parent/'registration.json')
    if not (run/'registration.json').exists():
        size,jobs=inventory(parent)
        remaining=config['shared_series_limits']['active_seconds']-closed['active_seconds']
        remaining_disk=config['shared_series_limits']['disk_MiB']-size/1024**2
        assert jobs+2<=config['shared_series_limits']['maximum_jobs'] and remaining>600 and remaining_disk>100
        plan=copy.deepcopy(old['plan'])
        plan['spectral_study']=config
        plan['limits']=dict(maximum_jobs=2,seconds_per_job=int(remaining)-300,campaign_wall_seconds=int(remaining),disk_MiB=int(remaining_disk))
        names=['scripts/spectral_closure_worker.py','src/qldpc_study/spectral_closure.py','tests/test_spectral_closure.py',
            'src/qldpc_study/coherent_memory_model.py','scripts/memory_model_worker.py','scripts/second_cz_worker.py',str(CONFIG.relative_to(ROOT))]
        hashes={name:sha(ROOT/name) for name in names}
        inputs={str((parent/name).relative_to(ROOT)):sha(parent/name) for name in ('registration.json','closure.json','selected_reference.json','memory_model_review.json','bb8_context_review.json')}
        registration=dict(at=datetime.now(timezone.utc).isoformat(),plan=plan,source_signature=canonical(dict(plan=plan,sources=hashes)),
            source_hashes=hashes,input_hashes=inputs,parent_active_seconds=closed['active_seconds'],parent_jobs=jobs,parent_bytes=size,
            original_series_limits=config['shared_series_limits'],qualification='ML three-rank family is closed and remains failed. This distinct spectral/operator-closure hypothesis receives only unused original series resources; no extension or changed acceptance threshold.')
        run.mkdir(parents=True)
        save(run/'registration.json',registration)
        for name in set(hashes)|set(inputs)|{'scripts/run_spectral_closure.py','scripts/spectral_contexts.py'}:
            target=run/'sources'/name
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes((ROOT/name).read_bytes())
    else:
        registration=load(run/'registration.json')
    for name,digest in {**registration['source_hashes'],**registration['input_hashes']}.items():
        assert sha(ROOT/name)==digest,name
    if args.register_only:
        print(str(run))
        return
    plan=registration['plan']
    previous=sum(load(p)['wall_seconds'] for p in (run/'sessions').glob('*/completed.json'))
    started=time.monotonic()
    sessions=run/'sessions'
    sessions.mkdir(exist_ok=True)
    session=sessions/f'{len(list(sessions.iterdir()))+1:04d}'
    session.mkdir()
    (session/'controller.py').write_bytes(Path(__file__).read_bytes())
    save(session/'started.json',dict(at=datetime.now(timezone.utc).isoformat()))
    selected=load(parent/'selected_reference.json')
    jobs=[]
    for arm,relative in selected['reference_results'].items():
        path=parent/relative
        jobs.append(dict(kind='projected_memory',arm=arm,rank=config['maximum_basis_dimension'],rtol=1e-10,
            reference_result='../'+parent.name+'/'+relative,reference_sha256=sha(path),model_source_hashes=registration['source_hashes']))
    import pulse_pool_optimized
    fix=run/'implementation_fix_registration.json'
    if not fix.exists():
        name='scripts/spectral_closure_metadata_fix.py'
        save(fix,dict(at=datetime.now(timezone.utc).isoformat(),corrected_dispatch_sha256=sha(ROOT/name),
            issue='Duplicate source_snapshots metadata keyword before ODE evolution',
            correction='Serialization-only adapter strips the duplicate key before the legacy runner appends the same snapshot manifest. Basis, Hamiltonian, integration and acceptance unchanged.',
            preserved_failure_session='sessions/0001',budget='First failed session remains charged; same two unsealed model definitions resume with new attempts, no new resource allowance'))
        target=run/'implementation_fix_sources'/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes())
    from spectral_closure_metadata_fix import run_fixed
    pulse_pool_optimized.dispatch=run_fixed
    pool=pulse_pool_optimized.IncrementalPool(run,plan,registration['source_signature'],workers=2,threads=1,expected_job_GiB=1.5,
        deadline=started+plan['limits']['campaign_wall_seconds']-previous-300)
    status='PASS'
    error=None
    try:
        rows,performance=pool.batch(jobs,'spectral_closure')
        chosen={}
        trials=[]
        for row in rows:
            identity=canonical(dict(job=row['job'],source=registration['source_signature']))
            relative=f'jobs/{identity}/result.json'
            trials.append(dict(arm=row['job']['arm'],rank=row['best']['training']['rank'],validation=row['best']['validation'],
                comparisons=row['best']['comparisons'],result_path=relative))
            if row['best']['validation']=='PASS':
                chosen[row['job']['arm']]=relative
        review=dict(status='PASS_SCOPED_SPECTRAL_MEMORY' if len(chosen)==2 else 'SPECTRAL_REDUCTION_NOT_VALIDATED',trials=trials,selected=chosen,performance=performance)
        save(run/'memory_model_review.json',review)
        save(run/'review.json',review)
        routed=copy.deepcopy(selected)
        for key in ('reference_results','finest_results'):
            routed[key]={arm:'../'+parent.name+'/'+relative for arm,relative in routed[key].items()}
        save(run/'selected_reference.json',routed)
    except Exception as exc:
        import traceback
        status='FAIL'
        error=f'{type(exc).__name__}: {exc}'
        (session/'traceback.txt').write_text(traceback.format_exc())
        raise
    finally:
        pool.close()
        save(session/'completed.json',dict(status=status,error=error,wall_seconds=time.monotonic()-started))
    subprocess.run([sys.executable,str(ROOT/'scripts/spectral_contexts.py'),'contexts'],check=True,timeout=240)
    subprocess.run([sys.executable,str(ROOT/'scripts/spectral_contexts.py'),'temporal'],check=True,timeout=60)
    print(json.dumps({key:value for key,value in review.items() if key!='performance'},indent=2),flush=True)


if __name__=='__main__':
    main()
