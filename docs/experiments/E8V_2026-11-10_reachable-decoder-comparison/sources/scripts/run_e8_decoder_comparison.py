"""Registered frozen-decoder paired-record and exact-grid comparison."""

import argparse
from datetime import datetime,timezone
from pathlib import Path
import subprocess
import sys
import time
from pulse_calibration_worker import ROOT,load,save,sha,canonical
sys.path.insert(0,str(ROOT/'src'))
CONFIG=ROOT/'configs/e8_decoder_comparison.json'


def register(config,run):
    assert subprocess.check_output(['git','branch','--show-current'],cwd=ROOT,text=True).strip()=='research/part-8-decoder-comparison'
    commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    assert commit=='a546bc721ddb1532d4a3f0d8b77f499c13f21450'
    grid=ROOT/'results/e8'/config['source_e8']; grid_review=load(grid/'review.json'); grid_registration=load(grid/'registration.json')
    assert grid_review['status']=='PASS_DECLARED_FIXED_CONTROL_COUPLING_GRID'
    parent=ROOT/'results/e7'/config['source_e7']; previous=load(parent/'registration.json')
    assert load(parent/'review.json')['status']=='PASS_SCOPED_E7_INTEGRATION_AND_FIXED_SAMPLING'
    names=['configs/e8_decoder_comparison.json','docs/PART_8_DECODER_COMPARISON.md','src/qldpc_study/decoder_comparison.py',
        'src/qldpc_study/e7_sampler.py','src/qldpc_study/e7_support.py','src/qldpc_study/window_interface.py',
        'src/qldpc_study/window_context.py','src/qldpc_study/clifford_context.py','src/qldpc_study/channel_screen.py',
        'src/qldpc_study/dynamics.py','src/qldpc_study/hamiltonian.py','scripts/e8_decoder_worker.py',
        'scripts/run_e8_decoder_comparison.py','scripts/export_e8_decoder_comparison.py','scripts/verify_e8_decoder_comparison.py',
        'scripts/pulse_calibration_worker.py','scripts/pulse_calibration_pool.py','scripts/pulse_pool_optimized.py','tests/test_decoder_comparison.py']
    sources={name:sha(ROOT/name) for name in names}; inputs={}; contexts=[]; views=[]; decoders=[]
    for path in (grid/'registration.json',grid/'review.json',parent/'registration.json',parent/'review.json',ROOT/config['decoder_contract']):
        inputs[str(path.relative_to(ROOT))]=sha(path)
    for name in ('primary_circuit.stim','z_basis_circuit.stim'):
        path=ROOT/'reference/bb8-baseline/qualification'/name; inputs[str(path.relative_to(ROOT))]=sha(path)
    for process in grid_review['processes']: inputs[process['archive']]=process['sha256']
    for job in previous['decoder_jobs']:
        path=parent/'jobs'/canonical(dict(job=job,source=previous['source_signature']))/'result.json'; row=load(path)
        assert sha(path)==load(path.parent/'result_digest.json')['sha256']
        archive=path.parent/row['best']['archive']; assert sha(archive)==row['best']['sha256']
        for p in (path,archive): inputs[str(p.relative_to(ROOT))]=sha(p)
        decoders.append(dict(basis=job['basis'],archive=str(archive.relative_to(ROOT))))
    for job in previous['integration_jobs']:
        path=parent/'jobs'/canonical(dict(job=job,source=previous['source_signature']))/'result.json'; row=load(path)
        archive=path.parent/row['best']['archive']; joint=path.parent/row['best']['exact_joint_file']
        assert sha(archive)==row['best']['sha256'] and sha(joint)==row['best']['exact_joint_sha256']
        for p in (path,archive,joint): inputs[str(p.relative_to(ROOT))]=sha(p)
        contexts.append(dict(basis=job['basis'],bridge=job['bridge'],leaked_one=job['leaked_one'],archive=str(archive.relative_to(ROOT)),joint_archive=str(joint.relative_to(ROOT))))
    for stage in previous['sampling_stages']:
        for job in stage['jobs']:
            path=parent/'jobs'/canonical(dict(job=job,source=previous['source_signature']))/'result.json'; row=load(path)
            assert sha(path)==load(path.parent/'result_digest.json')['sha256']
            archive=path.parent/row['best']['archive']; assert sha(archive)==row['best']['sha256']
            for p in (path,archive): inputs[str(p.relative_to(ROOT))]=sha(p)
            views.append(dict(result=str(path.relative_to(ROOT)),basis=job['basis'],bridge=job['bridge'],leaked_one=job['leaked_one'],baseline=job.get('baseline',False)))
    plan=dict(config=config,limits=config['limits'],parallel=config['parallel'],sources=sources,inputs=inputs,
        contexts=contexts,decoder_sources=decoders,sampling_views=views,processes=grid_review['processes'],
        primary_rates=grid_review['rates'],scales=grid_registration['plan']['config']['scales'],source_primary_review=str((parent/'review.json').relative_to(ROOT)))
    signature=canonical(plan)
    decoder_jobs=[dict(kind='decoder',basis=b) for b in ('x','z')]
    paths={j['basis']:str((run/'jobs'/canonical(dict(job=j,source=signature))/'result.json').relative_to(ROOT)) for j in decoder_jobs}
    jobs=[dict(kind='context',context_index=i,basis=c['basis'],bridge=c['bridge'],leaked_one=c['leaked_one'],decoder_result=paths[c['basis']]) for i,c in enumerate(contexts)]
    registration=dict(at=datetime.now(timezone.utc).isoformat(),source_commit=commit,plan=plan,source_signature=signature,
        decoder_jobs=decoder_jobs,context_jobs=jobs,scope=config['scope'],registered_before_secondary_outcomes=True)
    run.mkdir(parents=True,exist_ok=False); save(run/'registration.json',registration)
    for name in [*sources,*inputs]:
        if Path(name).suffix=='.npz': continue
        target=run/'sources'/name; target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes((ROOT/name).read_bytes())
    return registration


def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('action',choices=['register','run']); args=parser.parse_args()
    config=load(CONFIG); run=ROOT/'results/e8'/config['run_id']
    registration=load(run/'registration.json') if (run/'registration.json').exists() else register(config,run)
    if args.action=='register': print(dict(run=str(run),jobs=14,paired_main_records=2600000,new_shots=0)); return
    if not (run/'review.json').exists():
        import pulse_pool_optimized
        from e8_decoder_worker import run_job
        pulse_pool_optimized.dispatch=run_job
        for name,digest in {**registration['plan']['sources'],**registration['plan']['inputs']}.items(): assert sha(ROOT/name)==digest,name
        sessions=run/'sessions'; sessions.mkdir(exist_ok=True); prior=sum(load(p)['wall_seconds'] for p in sessions.glob('*/completed.json'))
        session=sessions/f'{len(list(sessions.iterdir()))+1:04d}'; session.mkdir(); started=time.monotonic()
        save(session/'started.json',dict(at=datetime.now(timezone.utc).isoformat())); pool=None; status='PASS'; error=None
        try:
            pool=pulse_pool_optimized.IncrementalPool(run,registration['plan'],registration['source_signature'],workers=2,threads=1,expected_job_GiB=1.5,
                deadline=started+3600-prior-90)
            decoders,performance=pool.batch(registration['decoder_jobs'],'frozen_secondary_tables_and_paired_baselines'); save(run/'decoder_performance.json',performance)
            print('FROZEN DECODER TABLES PASS: comparing identical records and all coefficient points',flush=True)
            rows,performance=pool.batch(registration['context_jobs'],'paired_context_and_exact_grid_comparison'); save(run/'context_performance.json',performance)
            from export_e8_decoder_comparison import analyze
            save(run/'review.json',analyze(run,registration,decoders,rows))
        except Exception as exc:
            import traceback
            status='FAIL'; error=f'{type(exc).__name__}: {exc}'; (session/'traceback.txt').write_text(traceback.format_exc())
            save(run/'review.json',dict(status='DECODER_OR_RESOURCE_LIMITATION',error=error,scope=config['scope']))
        finally:
            if pool is not None: pool.close()
            save(session/'completed.json',dict(status=status,error=error,wall_seconds=time.monotonic()-started))
    print(load(run/'review.json')['status'],flush=True)
    from export_e8_decoder_comparison import export
    from verify_e8_decoder_comparison import verify
    export(run); verify(ROOT/'docs/experiments'/run.name)


if __name__=='__main__': main()
