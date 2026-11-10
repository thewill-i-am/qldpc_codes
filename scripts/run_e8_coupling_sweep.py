"""Bounded full-H coupling-coefficient family with reused validated endpoints."""

import argparse
import copy
from datetime import datetime,timezone
from pathlib import Path
import subprocess
import sys
import time
import numpy as np
from pulse_calibration_worker import ROOT,load,save,sha,canonical,model
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.coupling_sweep import scaled_system,coefficient_report
CONFIG=ROOT/'configs/e8_coupling_sweep.json'


def register(config,run):
    assert subprocess.check_output(['git','branch','--show-current'],cwd=ROOT,text=True).strip()=='research/part-8-coupling-risk'
    commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    assert commit=='db32b197c47ad54ee6054b7aad87507dbaa1fd05'
    parent=ROOT/'results/e7'/config['source_e7']; previous=load(parent/'registration.json'); evidence=load(parent/'review.json')
    assert evidence['status']=='PASS_SCOPED_E7_INTEGRATION_AND_FIXED_SAMPLING'
    physical_path=ROOT/config['source_physical_registration']; inherited=load(physical_path)['plan']['inherited']
    names=[str(p.relative_to(ROOT)) for p in (ROOT/'src/qldpc_study').glob('*.py')]
    names+=['configs/e8_coupling_sweep.json','docs/PART_8_FIXED_CONTROL_COUPLING.md','scripts/run_e8_coupling_sweep.py',
        'scripts/e8_coupling_worker.py','scripts/export_e8_coupling.py','scripts/verify_e8_coupling.py',
        'scripts/memory_loop_worker.py','scripts/cz_local_loop_worker.py','scripts/pulse_calibration_worker.py',
        'scripts/pulse_calibration_pool.py','scripts/pulse_pool_optimized.py','configs/e5_stationary_acceleration.json','tests/test_coupling_sweep.py']
    sources={name:sha(ROOT/name) for name in names}; inputs={}; endpoints=[]; risk_contexts=[]
    for path in (physical_path,parent/'registration.json',parent/'review.json',parent/'RECOVERY_CLOSURE.json' if (parent/'RECOVERY_CLOSURE.json').exists() else ROOT/'docs/experiments'/config['source_e7']/'RECOVERY_CLOSURE.json'):
        inputs[str(path.relative_to(ROOT))]=sha(path)
    em=ROOT/inherited['physical_plan']['em_artifact']; inputs[str(em.relative_to(ROOT))]=sha(em)
    for item in previous['plan']['physical_sources']:
        inputs[item['archive']]=sha(ROOT/item['archive'])
        endpoints.append(dict(scale=1. if item['arm']=='full' else 0.,role=item['role'],archive=item['archive']))
    embedding={}
    window=load(parent/'corrected_window_review.json')
    for role,n in (('reference',9),('basis',11)):
        case=next(p for p in window['processes'] if p['job']['arm']=='full' and p['job']['role']==role)
        source=ROOT/case['job']['source_result']; row=load(source); item=row['best']['archives'][0]; file=source.parent/item['file']
        assert sha(file)==item['sha256']
        inputs[str(source.relative_to(ROOT))]=sha(source); inputs[str(file.relative_to(ROOT))]=sha(file)
        embedding[str(n)]=str(file.relative_to(ROOT))
    for job in previous['integration_jobs']:
        path=parent/'jobs'/canonical(dict(job=job,source=previous['source_signature']))/'result.json'; row=load(path)
        assert sha(path)==load(path.parent/'result_digest.json')['sha256']
        archive=path.parent/row['best']['archive']; assert sha(archive)==row['best']['sha256']
        inputs[str(path.relative_to(ROOT))]=sha(path); inputs[str(archive.relative_to(ROOT))]=sha(archive)
        decoder_path=ROOT/job['decoder_result']; decoder=load(decoder_path)
        inputs[str(decoder_path.relative_to(ROOT))]=sha(decoder_path)
        risk_contexts.append(dict(basis=job['basis'],bridge=job['bridge'],leaked_one=job['leaked_one'],
            archive=str(archive.relative_to(ROOT)),ideal_baseline_rate=decoder['best']['exact_baseline_rate']))
    nominal=model(inherited['physical_plan'],3,22)
    reports=[coefficient_report(scaled_system(nominal,s),s) for s in config['scales']]
    control=model(inherited['physical_plan'],3,22,arm='no_parasitic')
    anchor=max(float(np.linalg.norm(scaled_system(nominal,s).sparse_hamiltonian().toarray()-expected.sparse_hamiltonian().toarray(),2)) for s,expected in ((0.,control),(1.,nominal)))
    assert anchor<1e-12
    plan=dict(copy.deepcopy(inherited),config=config,limits=config['limits'],parallel=config['parallel'],sources=sources,
        inputs=inputs,kernel_hashes=sources,source_embeddings=embedding,endpoints=endpoints,risk_contexts=risk_contexts,
        source_e7_review=str((parent/'review.json').relative_to(ROOT)))
    jobs=[dict(kind='coupling',arm='scaled',scale=s,role=n['role'],cycles=1,numerics=dict(levels=n['levels'],dt=n['dt']))
        for s in config['new_scales'] for n in config['configurations']]
    registration=dict(at=datetime.now(timezone.utc).isoformat(),source_commit=commit,plan=plan,jobs=jobs,
        source_signature=canonical(plan),coefficient_reports=reports,static_endpoint_Hamiltonian_error=anchor,
        scope=config['scope'],registered_before_new_propagation=True)
    run.mkdir(parents=True,exist_ok=False); save(run/'registration.json',registration)
    for name in [*sources,*inputs]:
        if Path(name).suffix=='.npz': continue
        target=run/'sources'/name; target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes((ROOT/name).read_bytes())
    return registration


def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('action',choices=['register','run']); args=parser.parse_args()
    config=load(CONFIG); run=ROOT/'results/e8'/config['run_id']
    registration=load(run/'registration.json') if (run/'registration.json').exists() else register(config,run)
    if args.action=='register': print(dict(run=str(run),new_jobs=9,reused_endpoint_configurations=6)); return
    if not (run/'review.json').exists():
        import pulse_pool_optimized
        from e8_coupling_worker import run_job
        from export_e8_coupling import analyze
        pulse_pool_optimized.dispatch=run_job
        for name,digest in {**registration['plan']['sources'],**registration['plan']['inputs']}.items(): assert sha(ROOT/name)==digest,name
        sessions=run/'sessions'; sessions.mkdir(exist_ok=True); prior=sum(load(p)['wall_seconds'] for p in sessions.glob('*/completed.json'))
        session=sessions/f'{len(list(sessions.iterdir()))+1:04d}'; session.mkdir(); started=time.monotonic()
        save(session/'started.json',dict(at=datetime.now(timezone.utc).isoformat())); pool=None; status='PASS'; error=None
        try:
            pool=pulse_pool_optimized.IncrementalPool(run,registration['plan'],registration['source_signature'],workers=2,threads=1,expected_job_GiB=1.5,
                deadline=started+config['limits']['campaign_wall_seconds']-prior-180)
            print('PROPAGATING: nine full-H fixed-control interior-grid references',flush=True)
            rows,performance=pool.batch(registration['jobs'],'new_coupling_references'); save(run/'baseline_performance.json',performance)
            result=analyze(run,registration,rows,'baseline')
            additions=[]
            for scale in config['new_scales']:
                if any(c['time_status']=='FAIL' for c in result['numerical_checks'] if c['scale']==scale):
                    job=next(j for j in registration['jobs'] if j['scale']==scale and j['role']=='reference')
                    additions.append(dict(job,role='finer',numerics=dict(levels=9,dt=config['conditional_finer_dt'])))
            if additions:
                more,performance=pool.batch(additions,'conditional_finer_time_checks'); save(run/'refinement_performance.json',performance)
                result=analyze(run,registration,rows+more,'refined')
            save(run/'review.json',result)
        except Exception as exc:
            import traceback
            status='FAIL'; error=f'{type(exc).__name__}: {exc}'; (session/'traceback.txt').write_text(traceback.format_exc())
            save(run/'review.json',dict(status='COUPLING_EXECUTION_OR_INTERFACE_LIMITATION',error=error,scope=config['scope']))
        finally:
            if pool is not None: pool.close()
            save(session/'completed.json',dict(status=status,error=error,wall_seconds=time.monotonic()-started))
    print(load(run/'review.json')['status'],flush=True)
    from export_e8_coupling import export
    from verify_e8_coupling import verify
    export(run); verify(ROOT/'docs/experiments'/run.name)


if __name__=='__main__': main()
