#!/usr/bin/env python3
"""Rerun a Q2 split-only endpoint at L9 and half the time step."""

import argparse
import json
import math
from pathlib import Path
import resource
import shutil
import signal
import socket
import sys
import time
from types import SimpleNamespace

from run_bb8_q2_split_diagnostic import GIB, OUT, ROOT, observe_job
from run_bb8_geometry_risk import case_definition, prepare
from qldpc_study.geometry_risk_pipeline import (checkpoint, checked, exclusive, immutable_json, load,
                                                read_checkpoint, require, sha, signature)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--forecast', required=True, type=Path)
    parser.add_argument('--forecast-sha256', required=True)
    args = parser.parse_args()
    path = (ROOT / args.forecast).resolve()
    require(path.is_relative_to(OUT), 'Expected a Q2 timing receipt')
    f = load(checked(path, args.forecast_sha256))
    d, arm, role = f['matrix']['spacing_um'], f['arm'], f['role']
    require(d in (80, 120) and arm in ('full', 'no_parasitic') and role == 'reference', 'Unknown refinement job')
    require(f['status'] == 'MEASURED_SPLIT_ONLY_DIAGNOSTIC_FORECAST' and f['threads'] == 1 and
            f['hostname'] == socket.gethostname() and f['python_sha256'] == sha(sys.executable) and
            f['probe_script_sha256'] == sha(ROOT / 'scripts/benchmark_bb8_q2_fixed_controls.py'), 'Stale timing receipt')
    matrix = checked(Path(f['matrix']['path']), f['matrix']['sha256'])
    data, meta, history, frozen, *_ = prepare(SimpleNamespace(matrix=matrix, nominal_replay=False, em_variant='primary'))
    case = case_definition(meta, history)
    require(signature(case) == f['case_id'], 'Prepared case changed after profiling')
    initial = OUT / f'd{d}-{arm}-time-split-screen'
    parent = read_checkpoint(initial, load(initial / 'attempt-01/plan.json'))
    require(parent['status'] == 'COMPLETE_ONE_ROLE_GATE_DIAGNOSTIC', 'Missing coarse endpoint')
    m = f['forecasts'][f'{arm}/{role}']
    cap = dict(wall_seconds=math.ceil(1.25*m['forecast_wall_seconds']), memory_bytes=4*GIB, disk_bytes=64*1024**2)
    require(cap['wall_seconds'] <= 7500 and cap['memory_bytes'] >= 1.25*m['forecast_memory_bytes'] and
            cap['disk_bytes'] >= 1.25*m['forecast_disk_bytes'] and shutil.disk_usage(OUT).free >= cap['disk_bytes'],
            'Reference role exceeds the local resource allocation')
    plan = dict(kind='q2-local-fixed-control-split-only-time-refinement-v1', role=role, arm=arm, case=case,
                timing_receipt=dict(path=str(path.relative_to(ROOT)), sha256=args.forecast_sha256),
                coarse_checkpoint_sha256=sha(initial / 'checkpoint.json'), host=f['hostname'], threads=1,
                implementation_sha256=sha(__file__), propagation_wrapper_sha256=sha(Path(__file__).with_name('run_bb8_q2_split_diagnostic.py')),
                limits=cap, method='UNCHANGED_FOURTH_ORDER_SPLIT_KERNEL_NO_STATIONARY_ACCELERATION')
    run = OUT / f'd{d}-{arm}-{role}-split-screen'
    with exclusive(run):
        old = read_checkpoint(run, plan)
        if old is not None:
            print(json.dumps(old, indent=2))
            return
        attempt = run / 'attempt-01'
        attempt.mkdir(exist_ok=False)
        immutable_json(attempt / 'plan.json', plan)
        resource.setrlimit(resource.RLIMIT_AS, (cap['memory_bytes'],)*2)
        resource.setrlimit(resource.RLIMIT_FSIZE, (cap['disk_bytes'],)*2)

        def deadline(*_):
            raise TimeoutError('Reference diagnostic reached its wall cap')

        signal.signal(signal.SIGALRM, deadline)
        signal.alarm(cap['wall_seconds'])
        started = time.monotonic()
        try:
            result = observe_job(data, history, frozen, plan, attempt, started)
            require(result['waveform_sha256'] == parent['waveform_sha256'], 'Fixed waveform changed')
            immutable_json(attempt / 'diagnostic.json', result)
            checkpoint(run, plan, result, [attempt / name for name in ('plan.json', 'progress.jsonl', 'endpoint.npz', 'diagnostic.json')])
            print(json.dumps(result, indent=2))
        except (OSError, ValueError, ArithmeticError, MemoryError) as exc:
            immutable_json(attempt / 'stop.json', dict(status='STOPPED', reason=f'{type(exc).__name__}: {exc}',
                                                        wall_seconds=time.monotonic()-started))
            raise
        finally:
            signal.alarm(0)


if __name__ == '__main__':
    main()
