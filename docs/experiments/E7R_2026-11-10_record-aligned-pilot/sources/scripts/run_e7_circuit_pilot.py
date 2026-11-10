"""Registered integration/pilot/fixed-cohort loop on the Part 7 branch."""

import argparse
from datetime import datetime,timezone
import importlib.metadata
from pathlib import Path
import subprocess
import sys
import time
from pulse_calibration_worker import ROOT,load,save,sha,canonical
sys.path.insert(0,str(ROOT/'src'))
CONFIG=ROOT/'configs/e7_circuit_pilot.json'


def register(config,run):
    assert subprocess.check_output(['git','branch','--show-current'],cwd=ROOT,text=True).strip()=='research/part-7-circuit-fault-integration'
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()==config['part6_commit']
    source_run=ROOT/'results/e6'/config['source_run']; record=ROOT/'docs/experiments'/config['source_run']
    review=load(record/'review.json'); library=load(record/'window_process_library.json')
    assert review['status']=='PASS_DECLARED_WINDOW_ALGEBRA_HYPOTHESIS_SENSITIVE'
    assert review['local_flag_failures']==review['numerical_failures']==review['local_flag_relative_contrast_failures']==0
    names=['configs/e7_circuit_pilot.json','docs/PART_7_COHERENT_FLAG_PILOT.md','scripts/run_e7_circuit_pilot.py',
        'scripts/e7_pilot_worker.py','scripts/export_e7_pilot.py','scripts/verify_e7_pilot.py',
        'src/qldpc_study/e7_sampler.py','src/qldpc_study/e7_support.py','src/qldpc_study/window_context.py',
        'src/qldpc_study/window_interface.py','src/qldpc_study/clifford_context.py','src/qldpc_study/dynamics.py',
        'src/qldpc_study/channel_screen.py','src/qldpc_study/hamiltonian.py',
        'scripts/pulse_calibration_worker.py','scripts/pulse_calibration_pool.py','scripts/pulse_pool_optimized.py',
        'tests/test_e7_sampler.py','tests/test_e7_records.py']
    sources={name:sha(ROOT/name) for name in names}; inputs={}; physical=[]
    for name in ('review.json','window_followup_review.json','window_process_library.json','EXPORT_MANIFEST.json'):
        inputs[str((record/name).relative_to(ROOT))]=sha(record/name)
    for name in ('primary_circuit.stim','z_basis_circuit.stim','decoders.json','schedule.json'):
        path=ROOT/'reference/bb8-baseline/qualification'/name; inputs[str(path.relative_to(ROOT))]=sha(path)
    for case in review['processes']:
        result_path=source_run/case['result_path']; result=load(result_path)
        assert sha(result_path)==load(result_path.parent/'result_digest.json')['sha256']
        archive=result_path.parent/result['best']['archive']; assert sha(archive)==result['best']['sha256']
        inputs[str(result_path.relative_to(ROOT))]=sha(result_path)
        if case['job']['role']=='reference':
            archive=record/library[case['job']['arm']]['file']
            assert sha(archive)==library[case['job']['arm']]['sha256']
        inputs[str(archive.relative_to(ROOT))]=sha(archive)
        physical.append(dict(arm=case['job']['arm'],role=case['job']['role'],archive=str(archive.relative_to(ROOT))))
    plan=dict(config=config,limits=config['limits'],parallel=config['parallel'],sources=sources,inputs=inputs,
        window_review=str((record/'review.json').relative_to(ROOT)),physical_sources=physical)
    signature=canonical(plan)
    def result_path(job): return str((run/'jobs'/canonical(dict(job=job,source=signature))/'result.json').relative_to(ROOT))
    decoders=[dict(kind='decoder',basis=b) for b in config['memory_bases']]
    dec_paths={j['basis']:result_path(j) for j in decoders}
    pilots=[dict(kind='integration',basis=b,bridge=bridge,leaked_one=p,decoder_result=dec_paths[b])
        for b in config['memory_bases'] for bridge in config['bridges'] for p in config['leaked_one_probabilities']]
    stages=[]; previous=0
    for target in config['main_stages']:
        jobs=[dict(kind='sample',basis=j['basis'],bridge=j['bridge'],leaked_one=j['leaked_one'],decoder_result=j['decoder_result'],
            compiled_result=result_path(j),target=target,previous_target=previous,arms=config['physical_arms']) for j in pilots]
        for basis in config['memory_bases']:
            j=next(j for j in pilots if j['basis']==basis and j['bridge']=='dark' and j['leaked_one']==.5)
            jobs.append(dict(kind='sample',basis=basis,bridge='dark',leaked_one=.5,decoder_result=j['decoder_result'],compiled_result=result_path(j),
                target=target,previous_target=previous,arms=config['baseline_arms'],baseline=True))
        stages.append(dict(target=target,jobs=jobs)); previous=target
    registration=dict(at=datetime.now(timezone.utc).isoformat(),source_commit=config['part6_commit'],branch='research/part-7-circuit-fault-integration',
        plan=plan,source_signature=signature,decoder_jobs=decoders,integration_jobs=pilots,sampling_stages=stages,
        scope=config['scope'],registered_before_decoded_risk_and_sampling=True)
    run.mkdir(parents=True,exist_ok=False); save(run/'registration.json',registration)
    save(run/'environment.json',dict(python=sys.version,executable=sys.executable,
        versions={name:importlib.metadata.version(name) for name in ('numpy','scipy','stim','ldpc','qldpc','sinter')}))
    for name in [*sources,*inputs]:
        if Path(name).suffix=='.npz': continue
        target=run/'sources'/name; target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes((ROOT/name).read_bytes())
    return registration


def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('action',choices=['register','run']); args=parser.parse_args()
    config=load(CONFIG); run=ROOT/'results/e7'/config['run_id']
    registration=load(run/'registration.json') if (run/'registration.json').exists() else register(config,run)
    if args.action=='register': print(dict(run=str(run),jobs=42,final_arms=52,shots_per_arm=50000)); return
    if not (run/'review.json').exists():
        import pulse_pool_optimized
        from e7_pilot_worker import run_job
        pulse_pool_optimized.dispatch=run_job
        for name,digest in {**registration['plan']['sources'],**registration['plan']['inputs']}.items(): assert sha(ROOT/name)==digest,name
        sessions=run/'sessions'; sessions.mkdir(exist_ok=True)
        previous=sum(load(p)['wall_seconds'] for p in sessions.glob('*/completed.json'))
        session=sessions/f'{len(list(sessions.iterdir()))+1:04d}'; session.mkdir()
        started=time.monotonic(); save(session/'started.json',dict(at=datetime.now(timezone.utc).isoformat()))
        pool=None; status='PASS'; error=None
        try:
            pool=pulse_pool_optimized.IncrementalPool(run,registration['plan'],registration['source_signature'],workers=2,threads=1,expected_job_GiB=1.5,
                deadline=started+config['limits']['campaign_wall_seconds']-previous-config['admission']['analysis_reserve_seconds'])
            decoders,perf=pool.batch(registration['decoder_jobs'],'frozen_decoder_and_baseline_record_audit')
            save(run/'decoder_performance.json',perf)
            print('DECODERS AND BASELINE RECORDS PASS: compiling all twelve coherent/flag pilots',flush=True)
            pilots,perf=pool.batch(registration['integration_jobs'],'exact_integration_and_1024_shot_pilots')
            save(run/'pilot_performance.json',perf)
            assert all(r['best']['integration_status']=='PASS' for r in pilots)
            forecast=2*sum(r['best']['sampling_seconds'] for r in pilots)*(config['main_stages'][-1]/config['pilot_shots_per_arm'])/2+120
            remaining=config['limits']['campaign_wall_seconds']-previous-(time.monotonic()-started)
            admitted=forecast+config['admission']['analysis_reserve_seconds']<remaining
            save(run/'sampling_admission.json',dict(status='ADMIT' if admitted else 'COST_LIMITATION',all_integration_gates_pass=True,
                forecast_main_seconds=forecast,remaining_seconds=remaining,policy='Runtime admission only; no selection on observed effect sizes.'))
            if admitted:
                for stage in registration['sampling_stages']:
                    print(f"SAMPLING ADMITTED: fixed cumulative {stage['target']} shots per arm",flush=True)
                    rows,perf=pool.batch(stage['jobs'],f"fixed_{stage['target']}_shot_stage")
                    save(run/f"stage_{stage['target']}_performance.json",perf)
                from export_e7_pilot import analyze
                result=analyze(run,registration)
            else:
                result=dict(status='PILOT_PASS_SAMPLING_COST_LIMITATION',scope=config['scope'])
            save(run/'review.json',result)
        except Exception as exc:
            import traceback
            status='FAIL'; error=f'{type(exc).__name__}: {exc}'; (session/'traceback.txt').write_text(traceback.format_exc())
            save(run/'review.json',dict(status='INTEGRATION_OR_RESOURCE_LIMITATION',error=error,scope=config['scope']))
        finally:
            if pool is not None: pool.close()
            save(session/'completed.json',dict(status=status,error=error,wall_seconds=time.monotonic()-started))
    print(load(run/'review.json')['status'],flush=True)
    from export_e7_pilot import export
    from verify_e7_pilot import verify
    export(run); verify(ROOT/'docs/experiments'/run.name)


if __name__=='__main__': main()
