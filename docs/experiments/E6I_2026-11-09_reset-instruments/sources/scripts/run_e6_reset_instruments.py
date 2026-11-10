"""Fixed data-output cutoff family; no reuse of the failed post-reset surrogate."""

import argparse
from datetime import datetime,timezone
from pathlib import Path
import sys
import time
from pulse_calibration_worker import ROOT,canonical,load,save,sha

CONFIG=ROOT/'configs/e6_reset_instruments.json'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['register','run'])
    args=parser.parse_args()
    config=load(CONFIG)
    run=ROOT/'results/e6'/config['run_id']
    parent=ROOT/'results/e6'/config['parent']
    if not (run/'registration.json').exists():
        original=load(parent/'registration.json')
        assert load(parent/'review.json')['status']=='FIXED_BOUNDARY_FAMILY_COMPLETED'
        names=['src/qldpc_study/reset_instruments.py','scripts/e6_instrument_worker.py','tests/test_reset_instruments.py',
            'src/qldpc_study/boundary_channels.py','src/qldpc_study/reduction_diagnostics.py',str(CONFIG.relative_to(ROOT))]
        sources={name:sha(ROOT/name) for name in names}
        inputs={str((parent/name).relative_to(ROOT)):sha(parent/name) for name in ('registration.json','review.json')}
        jobs=[]
        for source in original['jobs']:
            job={key:value for key,value in source.items() if not key.startswith('candidate')}
            job['kind']='reset_instrument'
            jobs.append(job)
            for name in ('reference','time','basis'):
                inputs[job[name+'_result']]=job[name+'_sha256']
        plan=dict(config=config,limits=config['limits'],parallel=config['parallel'],sources=sources)
        registration=dict(at=datetime.now(timezone.utc).isoformat(),plan=plan,input_hashes=inputs,jobs=jobs,source_signature=canonical(plan),
            scope='A distinct reference-derived representation experiment. E6B surrogate failures are preserved, no physical reset/readout hypothesis is selected as hardware truth.')
        run.mkdir(parents=True)
        save(run/'registration.json',registration)
        for name in [*sources,*inputs,'scripts/run_e6_reset_instruments.py']:
            target=run/'sources'/name
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes((ROOT/name).read_bytes())
    else:
        registration=load(run/'registration.json')
    if args.action=='register':
        print(str(run))
        return
    if (run/'review.json').exists():
        print('Completed fixed instrument family reused')
        return
    for name,digest in {**registration['input_hashes'],**registration['plan']['sources']}.items():
        assert sha(ROOT/name)==digest,name
    import pulse_pool_optimized
    from e6_instrument_worker import run_instrument
    pulse_pool_optimized.dispatch=run_instrument
    sessions=run/'sessions'
    sessions.mkdir(exist_ok=True)
    previous=sum(load(p)['wall_seconds'] for p in sessions.glob('*/completed.json'))
    session=sessions/f'{len(list(sessions.iterdir()))+1:04d}'
    session.mkdir()
    started=time.monotonic()
    save(session/'started.json',dict(at=datetime.now(timezone.utc).isoformat()))
    (session/'controller.py').write_bytes(Path(__file__).read_bytes())
    pool=pulse_pool_optimized.IncrementalPool(run,registration['plan'],registration['source_signature'],workers=2,threads=1,expected_job_GiB=1.2,
        deadline=started+config['limits']['campaign_wall_seconds']-previous)
    status='PASS'
    error=None
    try:
        rows,performance=pool.batch(registration['jobs'],'reference_reset_instruments')
        passing=[]
        for cutoff in config['data_levels']:
            if all(t['status']=='PASS' for row in rows for t in row['best']['trials'] if t['cutoff']==cutoff):
                passing.append(cutoff)
        selected=min(passing) if passing else None
        entries=[]
        for row in rows:
            identity=canonical(dict(job=row['job'],source=registration['source_signature']))
            entries.append(dict(job=row['job'],result_path=f'jobs/{identity}/result.json',trials=row['best']['trials'],input_domain_reset_escape=row['best']['input_domain_reset_escape']))
        save(run/'review.json',dict(status='PASS_DECLARED_TERMINAL_INSTRUMENT' if selected is not None else 'NO_CUTOFF_ADMITTED',selected_common_data_levels=selected,
            cases=entries,performance=performance,
            scope='One-use, reference-derived terminal ideal-reset/readout instruments on the initial dressed computational domain. Higher-level input and actual BB8 scheduled-round reuse are not inferred. Hardware boundary truth and full G6 remain open.'))
        print(selected)
    except Exception as exc:
        import traceback
        status='FAIL'
        error=f'{type(exc).__name__}: {exc}'
        (session/'traceback.txt').write_text(traceback.format_exc())
        raise
    finally:
        pool.close()
        save(session/'completed.json',dict(status=status,error=error,wall_seconds=time.monotonic()-started))


if __name__=='__main__':
    main()
