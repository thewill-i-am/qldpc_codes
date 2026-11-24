"""Audited interruption of native LSD calls on impossible detector inputs."""

from datetime import datetime,timezone
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
from pulse_calibration_worker import ROOT,load,save,sha
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.decoder_domain import reachable_syndromes
import stim


def main():
    run=ROOT/'results/e8'/load(ROOT/'configs/e8_decoder_comparison.json')['run_id']
    assert not (run/'review.json').exists()
    reports={}
    for basis,name in (('x','primary_circuit.stim'),('z','z_basis_circuit.stim')):
        mask,report=reachable_syndromes(stim.Circuit.from_file(str(ROOT/'reference/bb8-baseline/qualification'/name)))
        assert report['rank']==15 and not mask[1]; reports[basis]=report
    lines=subprocess.check_output(['ps','-eo','pid=,ppid=,args='],text=True).splitlines()
    parsed=[line.strip().split(None,2) for line in lines]
    candidates=[int(p) for p,parent,args in parsed if args.endswith('scripts/run_e8_decoder_comparison.py run')]
    assert len(candidates)==1,candidates
    pid=candidates[0]; children=[int(p) for p,parent,args in parsed if int(parent)==pid]
    sessions=[p.parent for p in (run/'sessions').glob('*/started.json') if not (p.parent/'completed.json').exists()]
    assert len(sessions)==1
    session=sessions[0]; start=datetime.fromisoformat(load(session/'started.json')['at'])
    save(run/'domain_failure_registration.json',dict(at=datetime.now(timezone.utc).isoformat(),source_sha256=sha(Path(__file__)),
        support_source_sha256=sha(ROOT/'src/qldpc_study/decoder_domain.py'),support=reports,
        isolated_diagnostic='Native frozen LSD zero syndrome returned [[0]]; isolated [1,0] bit-packed syndrome did not return before an 8-second subprocess timeout. No scientific record has this syndrome.',
        action='Stop only the known comparison parent and its children, retaining original code/config/attempts and charging elapsed execution. No decoder/physics change.'))
    os.kill(pid,signal.SIGTERM)
    for child in children:
        try:
            if os.getpgid(child)==child: os.killpg(child,signal.SIGTERM)
            else: os.kill(child,signal.SIGTERM)
        except ProcessLookupError: pass
    elapsed=math.ceil((datetime.now(timezone.utc)-start).total_seconds())+2
    save(session/'completed.json',dict(status='DECODER_INPUT_DOMAIN_LIMITATION',error='Native LSD called outside the converter/DEM support',wall_seconds=elapsed,
        accounting='Conservative UTC elapsed rounded upward plus two seconds; administrative stop before native nontermination can exhaust the per-job cap.'))
    config=load(ROOT/'configs/e8_decoder_comparison.json')
    save(run/'review.json',dict(status='DECODER_INPUT_DOMAIN_LIMITATION',error='Exhaustive 16-bit enumeration includes 32768 impossible syndromes; native LSD does not return on the isolated invalid input. Reachable converter/DEM support must be certified before lookup.',
        scope=config['scope'],support=reports,primary_cohort_unchanged=True,new_shots=0))
    from export_e8_decoder_comparison import export
    export(run)
    from verify_e8_decoder_comparison import verify
    verify(ROOT/'docs/experiments'/run.name)


if __name__=='__main__': main()
