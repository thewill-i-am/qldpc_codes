"""Audited postprocessing-only recovery; all physical state arrays stay sealed."""

import argparse
from datetime import datetime,timezone
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import traceback
from pulse_calibration_worker import ROOT,load,save,sha
sys.path.insert(0,str(ROOT/'src'))


def interrupt(run,pid):
    # Only a known analysis parent with all seven durable results may be stopped.
    command=Path(f'/proc/{pid}/cmdline').read_bytes().replace(b'\0',b' ')
    assert b'scripts/run_e6_reset_transfer_recovery.py run' in command
    results=list((run/'jobs').glob('*/result.json'))
    assert len(results)==7 and not (run/'review.json').exists()
    sessions=list((run/'sessions').glob('*/started.json'))
    unclosed=[p.parent for p in sessions if not (p.parent/'completed.json').exists()]
    assert len(unclosed)==1
    session=unclosed[0]
    started=datetime.fromisoformat(load(session/'started.json')['at'])
    save(run/'analysis_interruption_registration.json',dict(at=datetime.now(timezone.utc).isoformat(),
        controller_pid=pid,completed_results=[str(p.relative_to(run)) for p in results],
        reason='All propagation is complete. Default einsum path forbids useful intermediates and selects a 70.86-billion-flop scalar contraction per L11 probe. Resume the identical equations with an explicit bounded intermediate allowance.',
        adapter_sha256=sha(Path(__file__)),fast_source_sha256=sha(ROOT/'src/qldpc_study/transfer_analysis_contractions.py'),
        test_sha256=sha(ROOT/'tests/test_transfer_analysis_contractions.py'),
        policy='No physics, state, observable, cutoff, tolerance or outcome selection changes. Preserve incomplete analysis and charge its execution.'))
    pairs=[tuple(map(int,line.split())) for line in subprocess.check_output(['ps','-eo','pid=,ppid='],text=True).splitlines()]
    children=[p for p,parent in pairs if parent==pid]
    os.kill(pid,signal.SIGTERM)
    for child in children:
        try:
            if os.getpgid(child)==child:
                os.killpg(child,signal.SIGTERM)
            else:
                os.kill(child,signal.SIGTERM)
        except ProcessLookupError:
            pass
    elapsed=math.ceil((datetime.now(timezone.utc)-started).total_seconds())+2
    save(session/'administrative_interruption.json',dict(at=datetime.now(timezone.utc).isoformat(),
        reason='Postprocessing contraction optimization only; all propagation results complete. Parent and idle pool processes stopped.',
        accounting='Conservative UTC elapsed from recorded session start, rounded upward plus two seconds; original parent terminated before it could write its finally block.'))
    save(session/'completed.json',dict(status='ANALYSIS_INTERRUPTED_FOR_EQUIVALENT_CONTRACTION',error=None,wall_seconds=elapsed))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--interrupt-pid',type=int)
    args=parser.parse_args()
    extra=load(ROOT/'configs/e6_reset_transfer_recovery.json')
    run=ROOT/'results/e6'/extra['run_id']
    if args.interrupt_pid:
        interrupt(run,args.interrupt_pid)
    registration=load(run/'registration.json')
    if not (run/'review.json').exists():
        from qldpc_study.transfer_analysis_contractions import quantum_output
        import analyze_e6_reset_transfer as analysis
        for name,digest in {**registration['plan']['sources'],**registration['plan']['inputs']}.items():
            assert sha(ROOT/name)==digest,name
        rows=[]
        for path in (run/'jobs').glob('*/result.json'):
            row=load(path)
            assert sha(path)==load(path.parent/'result_digest.json')['sha256']
            assert sha(path.parent/row['best']['archive'])==row['best']['sha256']
            if row['job']['role']!='validation':
                rows.append(row)
        assert len(rows)==6
        previous=sum(load(p)['wall_seconds'] for p in (run/'sessions').glob('*/completed.json'))
        remaining=registration['owner_total_active_seconds']-registration['prior_active_seconds']-previous
        assert remaining>60
        session=run/'sessions'/f'{len(list((run/"sessions").iterdir()))+1:04d}'
        session.mkdir()
        save(session/'started.json',dict(at=datetime.now(timezone.utc).isoformat()))
        started=time.monotonic()
        save(run/'analysis_contraction_registration.json',dict(adapter_sha256=sha(Path(__file__)),
            fast_source_sha256=sha(ROOT/'src/qldpc_study/transfer_analysis_contractions.py'),
            remaining_owner_seconds=remaining,equations='Identical to reset_transfer.quantum_output; only contraction order/intermediate allowance changes',
            allocation='10 million complex elements maximum allowed per einsum intermediate (160 MiB); no amplitude or branch truncation'))
        snapshots=run/'analysis_optimization_sources'
        for name in ('scripts/resume_e6_transfer_analysis.py','src/qldpc_study/transfer_analysis_contractions.py','tests/test_transfer_analysis_contractions.py'):
            target=snapshots/name
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes((ROOT/name).read_bytes())
        analysis.quantum_output=quantum_output
        def deadline(signum,frame):
            raise TimeoutError('Cumulative owner eight-hour allowance reached during postprocessing')
        signal.signal(signal.SIGALRM,deadline)
        signal.setitimer(signal.ITIMER_REAL,remaining-60)
        status='PASS'
        error=None
        try:
            print('RESUMED ANALYSIS: identical equations, bounded BLAS contraction path, no new propagation',flush=True)
            result=analysis.analyze(run,registration,rows,'optimized')
            result['refinement_admission']='Conservative cumulative definition ceiling retained; no new propagation admitted.'
            save(run/'review.json',result)
        except Exception as exc:
            status='FAIL'
            error=f'{type(exc).__name__}: {exc}'
            (session/'traceback.txt').write_text(traceback.format_exc())
            save(run/'review.json',dict(status='POSTPROCESSING_LIMITATION',error=error,scope=registration['scope']))
        finally:
            signal.setitimer(signal.ITIMER_REAL,0)
            save(session/'completed.json',dict(status=status,error=error,wall_seconds=time.monotonic()-started))
        print(load(run/'review.json')['status'],flush=True)
    from finish_e6_reset_transfer_recovery import finish
    finish(run)


if __name__=='__main__':
    main()
