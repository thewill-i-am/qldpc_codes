"""One coordinator-scoped full-H job per invocation; no automatic submission."""

import ctypes
import multiprocessing as mp
import os
from pathlib import Path
import re
import resource
import signal
import shutil
import socket
import sys
import time

import numpy as np

from qldpc_study.geometry_risk_physics import embedding, frame_from_waveform, make_model, model_analytical, process, propagate
from qldpc_study.geometry_risk_pipeline import (ARMS, ROLES, checkpoint, exclusive, immutable_json,
                                               load, read_checkpoint, require, sha, signature)

MIB = 1024**2


def positive_int(x):
    return type(x) is int and x > 0


def validate_grant(root, path, job_id, arm, role):
    path = path.resolve()
    data = load(path)
    keys = {'schema_version', 'status', 'campaign_id', 'hostname', 'python_sha256', 'threads', 'max_attempts',
            'cumulative_wall_seconds', 'cumulative_disk_bytes', 'jobs', 'benchmark'}
    require(set(data) == keys and data['schema_version'] == 1 and data['status'] == 'COORDINATOR_REGISTERED', 'Malformed compute grant')
    require(isinstance(data['campaign_id'], str) and re.fullmatch('[a-zA-Z0-9_-]{1,64}', data['campaign_id']), 'Invalid campaign ID')
    require(data['hostname'] == socket.gethostname() and data['python_sha256'] == sha(sys.executable)
            and type(data['threads']) is int and data['threads'] == 1, 'Compute grant is for a different host/interpreter/thread count')
    require(all(positive_int(data[k]) for k in ('max_attempts', 'cumulative_wall_seconds', 'cumulative_disk_bytes'))
            and data['max_attempts'] <= 118, 'Missing cumulative caps or attempts exceed registration')
    bench = data['benchmark']
    require(set(bench) == {'path', 'sha256', 'hostname'} and bench['hostname'] == data['hostname'], 'Missing target-host benchmark')
    bp = (root / bench['path']).resolve()
    require(bp.is_relative_to(root.resolve()) and sha(bp) == bench['sha256'], 'Benchmark provenance mismatch')
    profile = load(bp)
    require(profile['hostname'] == data['hostname'] and profile['python_sha256'] == data['python_sha256']
            and profile['threads'] == 1 and isinstance(profile['forecasts'], dict), 'Benchmark is not applicable to this host/interpreter')
    jobs = data['jobs']
    require(isinstance(jobs, list) and 0 < len(jobs) <= data['max_attempts'], 'Grant has no finite job allowlist')
    seen = set()
    for job in jobs:
        require(set(job) == {'case_id', 'arm', 'role', 'wall_seconds', 'address_space_bytes', 'disk_bytes',
                             'forecast_wall_seconds', 'forecast_memory_bytes', 'forecast_disk_bytes'}, 'Invalid granted job keys')
        identity = job['case_id'], job['arm'], job['role']
        require(isinstance(job['case_id'], str) and re.fullmatch('[0-9a-f]{64}', job['case_id'])
                and job['arm'] in ARMS and job['role'] in ROLES and identity not in seen, 'Illegal or duplicate job in allowlist')
        seen.add(identity)
        for limit, forecast in [('wall_seconds', 'forecast_wall_seconds'), ('address_space_bytes', 'forecast_memory_bytes'), ('disk_bytes', 'forecast_disk_bytes')]:
            require(positive_int(job[limit]) and positive_int(job[forecast]) and job[limit] >= 1.25 * job[forecast],
                    f'Missing forecast/headroom for {limit}')
            measured = profile['forecasts'][job['arm'] + '/' + job['role']][forecast]
            require(positive_int(measured) and job[forecast] >= measured, 'Grant understates the target-host benchmark forecast')
        require(job['disk_bytes'] >= 16*MIB and job['wall_seconds'] <= data['cumulative_wall_seconds']
                and job['disk_bytes'] <= data['cumulative_disk_bytes'], 'Per-job budget cannot fit the campaign cap or endpoint')
    match = next((j for j in jobs if (j['case_id'], j['arm'], j['role']) == (job_id, arm, role)), None)
    require(match is not None, 'No grant for this exact prepared case, arm and numeric role')
    return data, match


def physical_attempt(parent_pid, attempt, case, nominal, frozen, arm, role, settings, job):
    # Linux parent death must not leave long orphan propagation running.
    if ctypes.CDLL(None, use_errno=True).prctl(1, signal.SIGKILL, 0, 0, 0) != 0 or os.getppid() != parent_pid:
        raise RuntimeError('Cannot establish the worker parent-death guard')
    resource.setrlimit(resource.RLIMIT_AS, (job['address_space_bytes'],)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (job['disk_bytes']-MIB,)*2)
    resource.setrlimit(resource.RLIMIT_CPU, (job['wall_seconds'],)*2)
    started = time.monotonic()
    matrix = case['C']; levels = ROLES[role][0]
    full = make_model(matrix, levels); control = make_model(matrix, levels, 'no_parasitic')
    anchor = full if np.array_equal(matrix, nominal) else make_model(nominal, levels)
    V, track = embedding(full, anchor)
    analytical = model_analytical(matrix, full, control)
    arrays, result = propagate(full if arm == 'full' else control, V, anchor, frozen, role, settings)
    _, _, reduction, _ = process(arrays, levels, frame_from_waveform(frozen, anchor), require_worker_metadata=True)
    endpoint = attempt / 'endpoint.npz'
    # Only the parent publishes an authoritative immutable checkpoint after
    # successful exit. An interrupted attempt never becomes a reusable input.
    with endpoint.open('xb') as stream:
        np.savez_compressed(stream, **arrays)
    immutable_json(attempt / 'result.json', dict(embedding=track, analytical=analytical, reduction=reduction,
                   propagation=dict(steps=result['steps'], stationary_segments=result['stationary_segments']),
                   wall_seconds=time.monotonic()-started, peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))


def launch(root, ledger, job_dir, definition, case, history, frozen, arm, role, grant_path, retry):
    grant, job = validate_grant(root, grant_path, signature(definition), arm, role)
    item = dict(case=definition, arm=arm, role=role)
    with exclusive(ledger), exclusive(job_dir):
        immutable_json(ledger / 'grant.json', grant)
        existing = read_checkpoint(job_dir, item)
        if existing is not None:
            return existing
        ledger_attempts = ledger / 'attempts'
        ledger_attempts.mkdir(exist_ok=True)
        previous = [load(p) for p in sorted(ledger_attempts.glob('*.json'))]
        require(retry or not any(r['job'] == job for r in previous), 'Prior unfinished/failed attempt; explicitly pass --retry to spend another reservation')
        require(len(previous) < grant['max_attempts']
                and sum(r['job']['wall_seconds'] for r in previous) + job['wall_seconds'] <= grant['cumulative_wall_seconds']
                and sum(r['job']['disk_bytes'] for r in previous) + job['disk_bytes'] <= grant['cumulative_disk_bytes'],
                'Cumulative forecast caps exhausted (including all previous reservations)')
        require(shutil.disk_usage(job_dir).free >= job['disk_bytes'], 'Insufficient current disk space')
        available = next((int(line.split()[1])*1024 for line in Path('/proc/meminfo').read_text().splitlines()
                          if line.startswith('MemAvailable:')), 0)
        require(available >= job['address_space_bytes'], 'Insufficient current available host memory')
        count = len(previous) + 1
        attempt = job_dir / 'attempts' / f'{count:04d}'
        immutable_json(ledger_attempts / f'{count:04d}.json', dict(job=job, attempt=str(attempt)))
        attempt.mkdir(parents=True, exist_ok=False)
        worker = mp.get_context('fork').Process(target=physical_attempt,
            args=(os.getpid(), attempt, case, history.C, frozen, arm, role, history.settings, job))
        try:
            worker.start()
            worker.join(job['wall_seconds'])
        finally:
            if worker.pid and worker.is_alive():
                worker.kill()
                worker.join()
        immutable_json(attempt / 'exit.json', dict(exit_code=worker.exitcode))
        require(worker.exitcode == 0, f'Attempt stopped without a valid checkpoint (exit {worker.exitcode}): {attempt}')
        ep, result = (attempt / 'endpoint.npz', attempt / 'result.json')
        result_data = dict(**load(result), endpoint=ep.relative_to(job_dir).as_posix(), status='PASS_PHYSICAL_EXECUTION_ONLY')
        checkpoint(job_dir, item, result_data, [ep, result])
        return result_data
