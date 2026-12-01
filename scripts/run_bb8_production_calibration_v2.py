#!/usr/bin/env python3
"""Campaign V full-only training and independently granted frozen replay."""

import argparse
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.dont_write_bytecode = True
for _key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'BLIS_NUM_THREADS',
             'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS'):
    os.environ[_key] = '1'
CAP = 4 * 1024**3


def worker(path, sha, started):
    resource.setrlimit(resource.RLIMIT_AS, (CAP, CAP))
    from qldpc_study.bb8_production_calibration_replay import read_grant, work
    from qldpc_study.geometry_risk_pipeline import load, require, signature

    g, a, d, p, h = read_grant(ROOT, dict(path=path, sha256=sha))
    launch = load(d / 'launch.json')
    require(launch['grant'] == a and launch['plan_sha256'] == signature(launch['plan']) == signature(p)
            and launch['supervisor_pid'] == os.getppid() and launch['started_monotonic'] == float(started),
            'Missing matching supervised launch')
    work(ROOT, g, a, d, p, h, float(started))


def dispatch(pin):
    from qldpc_study.bb8_production_calibration_replay import (BASE, COMPLETION, TRAIN, authorize, inventory, read_grant, ref,
                                                             snapshot_sources)
    from qldpc_study.geometry_risk_pipeline import atomic_new, exclusive, immutable_json, load, require, signature

    g, a, d, plan, _ = read_grant(ROOT, pin)
    case = plan['cases'][0]
    role = g['role']
    source = None if role == TRAIN else authorize(ROOT, g['parent_completion'], g['freeze_authority'], role, case)
    registry = ROOT / BASE
    with exclusive(registry):
        require(not d.exists(), 'Attempt name already used')
        identity = dict(role=role, matrix_payload_sha256=case['matrix_payload_sha256'], numerics=plan['numerics'],
                        waveform_sha256=source['selection']['waveform_sha256'] if source else None,
                        benchmark_only=g['benchmark_only'])
        # The lock identity deliberately excludes path, authority ID, and source
        # hashes: repackaging the same role cannot redispatch physical work.
        atomic_new(registry / f'v2-{signature(identity)}.claim.json', json.dumps(dict(identity, grant=a), sort_keys=True).encode()+b'\n')
        d.mkdir()
        snapshot_sources(ROOT, d, plan['producer_sources'])
        started = time.monotonic()
        immutable_json(d / 'launch.json', dict(grant=a, plan_sha256=signature(plan), plan=plan, supervisor_pid=os.getpid(),
                                                started_monotonic=started))
        try:
            child = subprocess.run([sys.executable, '-B', __file__, '_worker', a['path'], a['sha256'], str(started)], cwd=ROOT,
                                   timeout=max(.01, g['active_seconds']-(time.monotonic()-started)), capture_output=True, check=False)
            code = child.returncode
            status = 'WORKER_COMPLETED' if code == 0 else 'STOPPED_WORKER_FAILURE'
            stderr = child.stderr.decode(errors='replace')[-6000:]
        except subprocess.TimeoutExpired:
            status, code, stderr = 'STOPPED_HARD_WALL', None, ''
        elapsed = time.monotonic()-started
        prefix = case['matrix_payload_sha256']
        outcome = d / prefix / 'outcome.json'
        results = {prefix: load(outcome)['status']} if outcome.is_file() else {}
        c = dict(kind=COMPLETION, status=status, grant=a, returncode=code, stderr=stderr,
                 active_wall_seconds=elapsed, ceiling_active_seconds=g['active_seconds'], outcomes=results, files=inventory(d))
        immutable_json(d / 'completion.json', c)
    return dict(status=status, completion=ref(ROOT, d / 'completion.json'), outcomes=results, active_wall_seconds=elapsed)


def main():
    if sys.argv[1:2] == ['_worker'] and len(sys.argv) == 5:
        worker(*sys.argv[2:])
        return 0
    from qldpc_study.bb8_production_calibration import make_plan
    from qldpc_study.bb8_production_calibration_grid import grid_contract, workload
    from qldpc_study.bb8_production_calibration_replay import STAGES, TRAIN, export, normalize_local, plan
    from qldpc_study.geometry_risk_pipeline import signature

    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    pp = commands.add_parser('plan', aliases=['dry-run'], help='Prepare a finite plan; no writes or propagation')
    pp.add_argument('--matrix', required=True)
    pp.add_argument('--matrix-sha256', required=True)
    pp.add_argument('--role', choices=STAGES, default=TRAIN)
    pp.add_argument('--prepare-benchmark', action='store_true', help='Plan only a separately granted target-host timing probe')
    for k in ('parent-completion', 'freeze-authority', 'host-benchmark'):
        pp.add_argument(f'--{k}')
        pp.add_argument(f'--{k}-sha256')
    gp = commands.add_parser('grid', help='Print the exact grid and optional archive training work counts, without a grant')
    gp.add_argument('--archive', choices=('h2_p3','h12_p3'))
    rp = commands.add_parser('run', help='Dispatch a host- and plan-bound grant once')
    rp.add_argument('--grant', required=True)
    rp.add_argument('--grant-sha256', required=True)
    xp = commands.add_parser('export', aliases=['resume'], help='Verify raw bytes and emit typed evidence or a typed stop')
    xp.add_argument('--completion', required=True)
    xp.add_argument('--completion-sha256', required=True)
    lp = commands.add_parser('local-export', help='Write an Agent 8 ABI adapter from passing original at-slot jobs')
    for name in ('completion', 'completion-sha256', 'registration', 'registration-sha256', 'output-label'):
        lp.add_argument(f'--{name}', required=True)
    args = parser.parse_args()
    if args.action in ('plan', 'dry-run'):
        def optional(path, pin):
            if bool(path) != bool(pin):
                parser.error('Artifact paths require their independently supplied SHA-256 pins')
            return dict(path=path, sha256=pin) if path else None

        parent = optional(args.parent_completion, args.parent_completion_sha256)
        authority = optional(args.freeze_authority, args.freeze_authority_sha256)
        bench = optional(args.host_benchmark, args.host_benchmark_sha256)
        p, _ = plan(ROOT, [dict(matrix=args.matrix, matrix_sha256=args.matrix_sha256)], args.role, parent, authority,
                    benchmark_only=args.prepare_benchmark, host_benchmark=bench)
        result = dict(status='PLAN_ONLY_NO_PROPAGATION', plan=p, plan_sha256=signature(p))
    elif args.action == 'grid':
        result = dict(status='GRID_ONLY_NO_PROPAGATION', contract=grid_contract(), grantable=False)
        if args.archive:
            metadata, handoffs = make_plan(ROOT, [{'archive':args.archive}], 'archive-demo')
            result.update(archive=metadata['cases'][0], training_work_units=workload(handoffs[0], TRAIN),
                          forecast_active_seconds=None, forecast_status='ARCHIVE_METADATA_ONLY_NO_CANDIDATE_RUN')
    elif args.action == 'run':
        result = dispatch(dict(path=args.grant, sha256=args.grant_sha256))
    elif args.action == 'local-export':
        result = normalize_local(ROOT, dict(path=args.completion, sha256=args.completion_sha256),
                                 dict(path=args.registration, sha256=args.registration_sha256), args.output_label)
    else:
        result = export(ROOT, dict(path=args.completion, sha256=args.completion_sha256))
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return int(result['status'].startswith('STOPPED_'))


if __name__ == '__main__':
    from jsonschema.exceptions import ValidationError

    try:
        sys.exit(main())
    except (ValueError, KeyError, OSError, RuntimeError, ValidationError) as exc:
        sys.exit(f'BB8 frozen replay refused: {type(exc).__name__}: {exc}')
