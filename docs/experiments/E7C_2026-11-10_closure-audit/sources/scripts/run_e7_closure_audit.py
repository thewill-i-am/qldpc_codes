"""Prospectively registered finite all-sector and channel-mixture E7 closure."""

import argparse
from datetime import datetime,timezone
from pathlib import Path
import sys
import time
from pulse_calibration_worker import ROOT,load,save,sha,canonical
sys.path.insert(0,str(ROOT/'src'))
CONFIG=ROOT/'configs/e7_closure_audit.json'


def register(config,run):
    parent=ROOT/'results/e7'/config['source_run']; old=load(parent/'registration.json')
    assert load(parent/'review.json')['status']=='PASS_SCOPED_E7_INTEGRATION_AND_FIXED_SAMPLING'
    names=['configs/e7_closure_audit.json','docs/E7_CLOSURE_AUDIT.md','src/qldpc_study/e7_closure_checks.py',
        'src/qldpc_study/e7_sampler.py','src/qldpc_study/e7_support.py','src/qldpc_study/window_context.py',
        'src/qldpc_study/window_record_alignment.py','src/qldpc_study/window_interface.py','src/qldpc_study/clifford_context.py',
        'src/qldpc_study/channel_screen.py','src/qldpc_study/dynamics.py','src/qldpc_study/hamiltonian.py',
        'scripts/run_e7_closure_audit.py','scripts/e7_closure_worker.py','scripts/export_e7_closure.py','scripts/verify_e7_closure.py',
        'scripts/pulse_calibration_worker.py','scripts/pulse_calibration_pool.py','scripts/pulse_pool_optimized.py',
        'tests/test_e7_closure_checks.py','tests/test_e7_records.py','tests/test_window_record_alignment.py']
    sources={name:sha(ROOT/name) for name in names}; inputs={}; contexts=[]
    for name in ('registration.json','review.json','closure.json'):
        p=parent/name; inputs[str(p.relative_to(ROOT))]=sha(p)
    record=ROOT/'docs/experiments'/config['source_run']
    for name in ('EXPORT_MANIFEST.json','RECOVERY_MANIFEST.json','RECOVERY_CLOSURE.json'):
        p=record/name; inputs[str(p.relative_to(ROOT))]=sha(p)
    for name in ('primary_circuit.stim','z_basis_circuit.stim','decoders.json'):
        p=ROOT/'reference/bb8-baseline/qualification'/name; inputs[str(p.relative_to(ROOT))]=sha(p)
    for job in old['integration_jobs']:
        p=parent/'jobs'/canonical(dict(job=job,source=old['source_signature']))/'result.json'; row=load(p)
        assert sha(p)==load(p.parent/'result_digest.json')['sha256']
        decoder_path=ROOT/job['decoder_result']; decoder=load(decoder_path)
        assert sha(decoder_path)==load(decoder_path.parent/'result_digest.json')['sha256']
        compiled=p.parent/row['best']['archive']; joint=p.parent/row['best']['exact_joint_file']; table=decoder_path.parent/decoder['best']['archive']
        assert sha(compiled)==row['best']['sha256'] and sha(joint)==row['best']['exact_joint_sha256'] and sha(table)==decoder['best']['sha256']
        for file in (p,decoder_path,compiled,joint,table): inputs[str(file.relative_to(ROOT))]=sha(file)
        contexts.append(dict(basis=job['basis'],bridge=job['bridge'],leaked_one=job['leaked_one'],
            compiled_archive=str(compiled.relative_to(ROOT)),joint_archive=str(joint.relative_to(ROOT)),decoder_archive=str(table.relative_to(ROOT))))
    plan=dict(config=config,limits=config['limits'],parallel=config['parallel'],sources=sources,inputs=inputs,
        contexts=contexts,physical_arms=old['plan']['config']['physical_arms'])
    jobs=[dict(context_index=i,basis=c['basis'],bridge=c['bridge'],leaked_one=c['leaked_one']) for i,c in enumerate(contexts)]
    registration=dict(at=datetime.now(timezone.utc).isoformat(),plan=plan,source_signature=canonical(plan),jobs=jobs,
        source_commit=old['source_commit'],scope=config['scope'],registered_before_audit=True)
    run.mkdir(parents=True,exist_ok=False); save(run/'registration.json',registration)
    for name in [*sources,*inputs]:
        if Path(name).suffix=='.npz': continue
        target=run/'sources'/name; target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes((ROOT/name).read_bytes())
    return registration


def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('action',choices=['register','run']); args=parser.parse_args()
    config=load(CONFIG); run=ROOT/'results/e7'/config['run_id']
    registration=load(run/'registration.json') if (run/'registration.json').exists() else register(config,run)
    if args.action=='register': print(dict(run=str(run),contexts=12,sector_state_cases=384,mixture_cases=336)); return
    if not (run/'review.json').exists():
        import pulse_pool_optimized
        from e7_closure_worker import run_job
        pulse_pool_optimized.dispatch=run_job
        for name,digest in {**registration['plan']['sources'],**registration['plan']['inputs']}.items(): assert sha(ROOT/name)==digest,name
        sessions=run/'sessions'; sessions.mkdir(exist_ok=True)
        previous=sum(load(p)['wall_seconds'] for p in sessions.glob('*/completed.json'))
        session=sessions/f'{len(list(sessions.iterdir()))+1:04d}'; session.mkdir(); started=time.monotonic()
        save(session/'started.json',dict(at=datetime.now(timezone.utc).isoformat())); pool=None; status='PASS'; error=None
        try:
            pool=pulse_pool_optimized.IncrementalPool(run,registration['plan'],registration['source_signature'],workers=2,threads=1,expected_job_GiB=1.,
                deadline=started+config['limits']['campaign_wall_seconds']-previous-60)
            rows,performance=pool.batch(registration['jobs'],'all_sector_semantic_and_convex_channel_closure')
            save(run/'performance.json',performance)
            from export_e7_closure import analyze
            save(run/'review.json',analyze(run,registration,rows))
        except Exception as exc:
            import traceback
            status='FAIL'; error=f'{type(exc).__name__}: {exc}'; (session/'traceback.txt').write_text(traceback.format_exc())
            save(run/'review.json',dict(status='AUDIT_OR_RESOURCE_LIMITATION',error=error,scope=config['scope']))
        finally:
            if pool is not None: pool.close()
            save(session/'completed.json',dict(status=status,error=error,wall_seconds=time.monotonic()-started))
    print(load(run/'review.json')['status'],flush=True)
    from export_e7_closure import export
    from verify_e7_closure import verify
    export(run); verify(ROOT/'docs/experiments'/run.name)


if __name__=='__main__': main()
