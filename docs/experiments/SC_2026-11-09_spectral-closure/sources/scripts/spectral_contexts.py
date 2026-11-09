"""Reuse sealed ML analysis engines with successor-only input/output routing."""

import argparse
from pathlib import Path
import sys
from pulse_calibration_worker import ROOT,load,save,sha


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('task',choices=['contexts','temporal'])
    args=parser.parse_args()
    config=load(ROOT/'configs/e6_spectral_closure.json')
    run=ROOT/'results/pulse_calibration'/config['run_id']
    if args.task=='contexts':
        import validate_memory_contexts as engine
    else:
        import analyze_memory_loop as engine
    original=engine.load
    def routed(path):
        if Path(path)==ROOT/'configs/e6_memory_loop.json':
            return config
        return original(path)
    save(run/(args.task+'_routing_registration.json'),dict(wrapper_sha256=sha(Path(__file__)),
        engine_sha256=sha(Path(engine.__file__)),policy='Only the configuration/run-id routing changes; thresholds, observables and mathematical engines are unchanged'))
    engine.load=routed
    sys.argv=[str(engine.__file__)]
    engine.main()


if __name__=='__main__':
    main()
