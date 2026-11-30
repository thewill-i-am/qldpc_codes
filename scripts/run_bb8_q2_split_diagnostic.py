#!/usr/bin/env python3
"""Run a bounded one-cycle Q2 gate screen with the frozen pulses and split fallback."""

import argparse
import json
import math
from pathlib import Path
import resource
import signal
import socket
import sys
import time
from types import SimpleNamespace

from run_bb8_geometry_risk import ROOT, case_definition, prepare
import numpy as np
from qldpc_study.dynamics import map_metrics
from qldpc_study.geometry_risk_physics import (TARGET, embedding, endpoint_map, frame_from_waveform,
                                               make_model, model_analytical, process, wave_context)
from qldpc_study.geometry_risk_pipeline import (GUARD, ROLES, checkpoint, checked, exclusive,
                                                gate_screen, immutable_json, load, read_checkpoint,
                                                require, sha, signature)
from qldpc_study.memory_dynamics import ContinuousPropagator, shifted_cycle


OUT = ROOT / 'results/bb8_q2_fixed_395d887'
GIB = 1024**3


def observe_job(data, history, frozen, plan, attempt, started):
    levels, dt = ROLES[plan['role']]
    nominal = make_model(history.C, levels)
    full = make_model(data['C'], levels)
    masked = make_model(data['C'], levels, 'no_parasitic')
    V, track = embedding(full, nominal)
    analytical = model_analytical(data['C'], full, masked)
    system = full if plan['arm'] == 'full' else masked
    base = wave_context(frozen, system, nominal)
    context = shifted_cycle(base, 0, frozen['output_calibration_angles_rad'])
    frame = frame_from_waveform(frozen, nominal)
    settings = dict(history.settings, eigenvector_prefixes=[])

    with (attempt / 'progress.jsonl').open('x', buffering=1, encoding='utf-8') as stream:
        def record(mark, t):
            stamp = dict(mark=mark, physical_ns=t-context.start_ns, wall_seconds=time.monotonic()-started)
            stream.write(json.dumps(stamp)+'\n')
            print(json.dumps(stamp), flush=True)

        record('start', context.start_ns)
        out = ContinuousPropagator(system, settings).cycle(context, V, V, dt, np.zeros(4), base.start_ns,
                observer=lambda _states, t, kind: record(kind, t))
    require(np.array_equal(out['offsets'], frame.offsets_rad) and out['isometry_defect'] < GUARD,
            'Frozen frame or propagated-isometry check failed')
    M = endpoint_map(out['raw_map'], out['offsets'], frozen['physical_duration_ns'], nominal)
    require(np.isfinite(M).all(), 'Nonfinite fixed-frame map')
    gate = gate_screen(map_metrics(M, TARGET))
    arrays = dict(states=out['states'], embedding=V, computational_map=M, raw_map=out['raw_map'], target=TARGET,
                  frame_duration_ns=np.array(frame.duration_ns), frame_offsets_rad=out['offsets'],
                  nominal_f01_GHz=np.asarray(frame.nominal_f01_GHz), waveform_sha256=np.array(frame.waveform_sha256))
    path = attempt / 'endpoint.npz'
    with path.open('xb') as stream:
        np.savez_compressed(stream, **arrays)
    with np.load(path, allow_pickle=False) as verified:
        require(all(np.array_equal(v, verified[k]) for k, v in arrays.items()), 'Endpoint changed on load')
        try:
            _, _, reduction, _ = process(verified, levels, frame, require_worker_metadata=True)
            interface = dict(status='LOCAL_CODEC_CHECKS_PASS_ONLY', result=reduction)
        except (ValueError, ArithmeticError, np.linalg.LinAlgError) as exc:
            interface = dict(status='LOCAL_CODEC_WITHHELD', reason=f'{type(exc).__name__}: {exc}')
    return dict(status='COMPLETE_ONE_ROLE_GATE_DIAGNOSTIC', gate=gate, interface=interface,
                steps=out['steps'], isometry_defect=out['isometry_defect'],
                endpoint=str(path.relative_to(attempt.parent)), resources=dict(
                    wall_seconds=time.monotonic()-started, peak_rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
                embedding=track, analytical=analytical, waveform_sha256=frame.waveform_sha256,
                admitted_tested_point=False, logical_risk=None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--forecast', type=Path, required=True)
    parser.add_argument('--forecast-sha256', required=True)
    args = parser.parse_args()
    forecast_path = (ROOT / args.forecast).resolve()
    require(forecast_path.is_relative_to(OUT), 'Expected a Q2 timing receipt')
    f = load(checked(forecast_path, args.forecast_sha256))
    require(f['status'] == 'MEASURED_SPLIT_ONLY_DIAGNOSTIC_FORECAST' and f['threads'] == 1
            and f['hostname'] == socket.gethostname() and f['python_sha256'] == sha(sys.executable)
            and f['probe_script_sha256'] == sha(ROOT / 'scripts/benchmark_bb8_q2_fixed_controls.py'),
            'Stale or nonmatching timing receipt')
    require((f['matrix']['spacing_um'], f['arm'], f['role']) in
            {(d, a, 'time') for d in (80,120) for a in ('full','no_parasitic')}, 'Outside this bounded screening allocation')
    matrix = Path(f['matrix']['path'])
    checked(matrix, f['matrix']['sha256'])
    data, meta, history, frozen, *_ = prepare(SimpleNamespace(matrix=matrix, nominal_replay=False, em_variant='primary'))
    case = case_definition(meta, history)
    require(signature(case) == f['case_id'], 'Readiness or case bytes changed since measurement')
    timing = f['forecasts'][f"{f['arm']}/{f['role']}"]
    limits = dict(wall_seconds=math.ceil(1.25*timing['forecast_wall_seconds']), memory_bytes=4*GIB, disk_bytes=64*1024**2)
    require(limits['wall_seconds'] <= 3600 and limits['memory_bytes'] >= 1.25*timing['forecast_memory_bytes']
            and limits['disk_bytes'] >= 1.25*timing['forecast_disk_bytes'], 'Does not fit the registered local allocation')
    plan = dict(kind='q2-local-fixed-control-split-only-diagnostic-v1', role=f['role'], arm=f['arm'], case=case,
                timing_receipt=dict(path=str(forecast_path.relative_to(ROOT)), sha256=args.forecast_sha256),
                host=socket.gethostname(), threads=1, implementation_sha256=sha(__file__), limits=limits,
                method='UNCHANGED_FOURTH_ORDER_SPLIT_KERNEL_NO_STATIONARY_ACCELERATION')
    run = OUT / f"d{meta['spacing_um']}-{f['arm']}-{f['role']}-split-screen"
    with exclusive(run):
        old = read_checkpoint(run, plan)
        if old is not None:
            print(json.dumps(old, indent=2))
            return 0
        attempt = run / 'attempt-01'
        attempt.mkdir(exist_ok=False)
        immutable_json(attempt / 'plan.json', plan)
        started = time.monotonic()
        resource.setrlimit(resource.RLIMIT_AS, (limits['memory_bytes'],)*2)
        resource.setrlimit(resource.RLIMIT_FSIZE, (limits['disk_bytes'],)*2)

        def stop(_signum, _frame):
            raise TimeoutError('Local diagnostic reached its wall cap')

        signal.signal(signal.SIGALRM, stop)
        signal.alarm(limits['wall_seconds'])
        try:
            result = observe_job(data, history, frozen, plan, attempt, started)
            immutable_json(attempt / 'diagnostic.json', result)
            checkpoint(run, plan, result, [attempt / name for name in ('plan.json', 'progress.jsonl', 'endpoint.npz', 'diagnostic.json')])
            print(json.dumps(result, indent=2))
        except (OSError, ValueError, ArithmeticError, MemoryError) as exc:
            immutable_json(attempt / 'stop.json', dict(status='STOPPED', reason=f'{type(exc).__name__}: {exc}',
                                                        wall_seconds=time.monotonic()-started))
            raise
        finally:
            signal.alarm(0)
    return 0


if __name__ == '__main__':
    sys.exit(main())
