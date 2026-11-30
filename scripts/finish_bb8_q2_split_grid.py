#!/usr/bin/env python3
"""Execute the bounded L11 split grid after the L9 queues, then compare exact rates."""

import argparse
import json
import math
from pathlib import Path
import resource
import shutil
import signal
import socket
import subprocess
import sys
import time
from types import SimpleNamespace

from run_bb8_q2_split_diagnostic import GIB, OUT, ROOT, observe_job
from run_bb8_geometry_risk import case_definition, prepare
import numpy as np
from qldpc_study.geometry_risk_archive import evaluate, restore_endpoints
from qldpc_study.geometry_risk_pipeline import (ARMS, ROLES, checkpoint, checked, exclusive,
                                                immutable_json, load, read_checkpoint, require, sha, signature)


FORECAST = {
    (80, 'full'): 'eb142002a39dccf81a9cda548b9dfecc69b5f32cd73d6f556e25c1774952c8ed',
    (80, 'no_parasitic'): 'f5d22b9f0ad2e0464e3ee301db5a07e710d74f691e690c5e5bba0d074894362c',
    (120, 'full'): '7cb63546d8feaedd4cee7a26eda16ff27eb12b4177462467f69144e4c852c576',
    (120, 'no_parasitic'): '731e79826a7f7aca9b72e92968e7082e6ed104854f4e85a80716c63b71132ea9',
}
MATRIX = {
    80: '8c7cdc59066bb0074a5563faea9d9c0932d7b06882c59bf9e811fd2a44f49a40',
    120: '7998e241dc32446345df6516b4d4707222665f55cf515c8e25bd76acbd5e2a5b',
}
CAP_SECONDS = 10800
REFERENCE_QUEUES = {80: 202131, 120: 202132}


def job_path(d, arm, role):
    return OUT / f'd{d}-{arm}-{role}-split-screen'


def job_readback(d, arm, role):
    run = job_path(d, arm, role)
    return read_checkpoint(run, load(run / 'attempt-01/plan.json'))


def matrix_case(d):
    path = checked(ROOT / f'docs/experiments/E9S_2026-11-27_spacing-em/d{d}/dan_{d}.json', MATRIX[d])
    return prepare(SimpleNamespace(matrix=path, nominal_replay=False, em_variant='primary'))


def basis(d, arm):
    role = 'basis'
    path = OUT / f'd{d}-{arm}-basis-split-forecast.json'
    pin = FORECAST[d, arm]
    f = load(checked(path, pin))
    require((f['matrix']['spacing_um'], f['matrix']['sha256'], f['arm'], f['role']) == (d, MATRIX[d], arm, role),
            'Timing receipt does not bind this basis job')
    require(f['status'] == 'MEASURED_SPLIT_ONLY_DIAGNOSTIC_FORECAST' and f['hostname'] == socket.gethostname()
            and f['threads'] == 1 and f['python_sha256'] == sha(sys.executable)
            and f['probe_script_sha256'] == sha(ROOT / 'scripts/benchmark_bb8_q2_fixed_controls.py'), 'Stale basis forecast')
    data, meta, history, frozen, *_ = matrix_case(d)
    case = case_definition(meta, history)
    require(signature(case) == f['case_id'], 'Prepared case changed after profiling')
    parent = job_readback(d, arm, 'time')
    finer = job_readback(d, arm, 'reference')
    require(all(r['status'] == 'COMPLETE_ONE_ROLE_GATE_DIAGNOSTIC' for r in (parent, finer)), 'Missing earlier jobs')
    m = f['forecasts'][f'{arm}/{role}']
    cap = dict(wall_seconds=math.ceil(1.25*m['forecast_wall_seconds']), memory_bytes=8*GIB, disk_bytes=64*1024**2)
    require(cap['wall_seconds'] <= CAP_SECONDS and cap['memory_bytes'] >= 1.25*m['forecast_memory_bytes']
            and cap['disk_bytes'] >= 1.25*m['forecast_disk_bytes'] and shutil.disk_usage(OUT).free >= cap['disk_bytes'],
            'Basis job exceeds its finite allocation')
    available = next(int(line.split()[1])*1024 for line in Path('/proc/meminfo').read_text().splitlines()
                     if line.startswith('MemAvailable:'))
    require(available >= cap['memory_bytes'], 'Insufficient memory for serial basis role')
    plan = dict(kind='q2-local-fixed-control-split-only-basis-refinement-v1', role=role, arm=arm, case=case,
                timing_receipt=dict(path=path.relative_to(ROOT).as_posix(), sha256=pin), host=f['hostname'],
                time_checkpoint_sha256=sha(job_path(d, arm, 'time')/'checkpoint.json'),
                reference_checkpoint_sha256=sha(job_path(d, arm, 'reference')/'checkpoint.json'),
                implementation_sha256=sha(__file__),
                propagation_wrapper_sha256=sha(Path(__file__).with_name('run_bb8_q2_split_diagnostic.py')),
                threads=1, limits=cap, method='UNCHANGED_FOURTH_ORDER_SPLIT_KERNEL_NO_STATIONARY_ACCELERATION')
    run = job_path(d, arm, role)
    with exclusive(run):
        old = read_checkpoint(run, plan)
        if old is not None:
            return
        attempt = run / 'attempt-01'
        attempt.mkdir(exist_ok=False)
        immutable_json(attempt / 'plan.json', plan)
        resource.setrlimit(resource.RLIMIT_AS, (cap['memory_bytes'],)*2)
        resource.setrlimit(resource.RLIMIT_FSIZE, (cap['disk_bytes'],)*2)

        def deadline(*_):
            raise TimeoutError('Basis diagnostic reached its wall cap')

        signal.signal(signal.SIGALRM, deadline)
        signal.alarm(cap['wall_seconds'])
        started = time.monotonic()
        try:
            result = observe_job(data, history, frozen, plan, attempt, started)
            require(result['waveform_sha256'] == parent['waveform_sha256'] == finer['waveform_sha256'], 'Changed waveform')
            immutable_json(attempt / 'diagnostic.json', result)
            checkpoint(run, plan, result, [attempt / n for n in ('plan.json', 'progress.jsonl', 'endpoint.npz', 'diagnostic.json')])
        except (OSError, ValueError, ArithmeticError, MemoryError) as exc:
            immutable_json(attempt / 'stop.json', dict(status='STOPPED', reason=str(exc), wall_seconds=time.monotonic()-started))
            raise
        finally:
            signal.alarm(0)


def verify_grid(d):
    _, _, h, waveform, _, dec, contexts, _ = matrix_case(d)
    paths, refs = {}, {}
    for role in ROLES:
        embeds = []
        for arm in ARMS:
            root = job_path(d, arm, role)
            case = job_readback(d, arm, role)
            require(case['interface']['status'] == 'LOCAL_CODEC_CHECKS_PASS_ONLY', 'Incomplete local codec')
            paths[arm, role] = root / case['endpoint']
            refs[f'{arm}/{role}'] = sha(root / 'checkpoint.json')
            with np.load(paths[arm, role], allow_pickle=False) as arr:
                embeds.append(arr['embedding'])
        require(np.array_equal(*embeds), 'Physical arms do not share preparation')
    ep = restore_endpoints(paths, waveform, h.C)
    outcome = evaluate(h, ep, dec, contexts)
    require(not outcome['decision']['admitted'], 'Local split-only grid cannot authorize admission')
    immutable_json(OUT/f'd{d}-three-role-exact-diagnostic.json', dict(kind='q2-local-fixed-control-split-only-grid-v1',
                    evidence='DIAGNOSTIC_ONLY', scope='No independently admitted EM margin or off-anchor flag transport.',
                    spacing_um=d, endpoint_checkpoints=refs, implementation_sha256=sha(__file__), **outcome))


def wait_for_reference():
    deadline = time.monotonic() + 15100
    while True:
        active = []
        for gap,pid in REFERENCE_QUEUES.items():
            try:
                cmd = Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0')
                if any(n.endswith(b'/dispatch_reference.sh') for n in cmd) and str(gap).encode() in cmd:
                    active.append(gap)
            except (FileNotFoundError, ProcessLookupError):
                pass
        if not active:
            return
        require(time.monotonic() < deadline, 'Reference queues exceeded their registered horizon')
        time.sleep(30)


def queue():
    # Keep the published 8 GiB aggregate dynamics allocation: do not overlap
    # an 8 GiB basis worker with any other long propagation.
    wait_for_reference()
    for d in (120, 80):
        try:
            for arm in ARMS:
                require(job_readback(d, arm, 'reference') is not None, 'Reference role did not complete')
            for arm in ARMS:
                print(f'Started d={d}, {arm}, basis refinement', flush=True)
                subprocess.run([sys.executable, '-B', __file__, '--basis', str(d), arm], cwd=ROOT,
                               timeout=CAP_SECONDS+120, check=True)
            subprocess.run([sys.executable, '-B', __file__, '--score', str(d)], cwd=ROOT, timeout=240, check=True)
            print(f'Finished three-role diagnostic d={d}', flush=True)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            print(f'Diagnostic withheld at d={d}: {exc}', flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    modes = p.add_mutually_exclusive_group(required=True)
    modes.add_argument('--basis', nargs=2, metavar=('GAP', 'ARM'))
    modes.add_argument('--score', type=int, choices=(80,120))
    modes.add_argument('--queue', action='store_true')
    args = p.parse_args()
    if args.basis:
        basis(int(args.basis[0]), args.basis[1])
    elif args.score:
        verify_grid(args.score)
    else:
        queue()
