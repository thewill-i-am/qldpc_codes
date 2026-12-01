#!/usr/bin/env python3
"""Plan or run a granted Campaign V BB8 matrix-to-chronology calculation."""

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
_CAP = 4 * 1024**3


def worker(path, pin, started):
    resource.setrlimit(resource.RLIMIT_AS, (_CAP, _CAP))
    from qldpc_study.bb8_production_calibration import read_grant, work
    from qldpc_study.geometry_risk_pipeline import load, require, signature

    g, a, d, plan, h = read_grant(ROOT, path, pin)
    require(load(d / 'launch.json') == dict(grant=a, plan_sha256=signature(plan), plan=json.loads(json.dumps(plan)),
                                            supervisor_pid=os.getppid(), started_monotonic=float(started)),
            'Worker needs a matching supervised launch')
    work(ROOT, g, a, d, h, float(started))


def execute(path, pin):
    from qldpc_study.bb8_production_calibration import BASE, KINDS, inventory, parent_input, read_grant, ref
    from qldpc_study.geometry_risk_pipeline import atomic_new, exclusive, immutable_json, load, signature

    g, a, d, plan, h = read_grant(ROOT, path, pin)
    parent = parent_input(ROOT, g, h)
    registry = ROOT / BASE
    with exclusive(registry):
        identity = dict(profile=g['profile'], role=g['role'], matrices=[c['matrix_payload_sha256'] for c in plan['cases']],
                        frozen_waveform_sha256=parent['frozen']['waveform_sha256'] if parent and 'frozen' in parent else None)
        if parent and 'reuse' in parent:
            identity['initial_completion_sha256'] = g['parent_completion']['sha256']
        claim = registry / f'{signature(identity)}.claim.json'
        # Atomic-new (never idempotent) consumes the registered physical batch once,
        # even if someone presents a new grant path or attempt name for the same role.
        atomic_new(claim, json.dumps(dict(**identity, grant=a), sort_keys=True).encode()+b'\n')
        d.mkdir(exist_ok=False)
        started = time.monotonic()
        immutable_json(d / 'launch.json', dict(grant=a, plan_sha256=signature(plan), plan=plan,
                                               supervisor_pid=os.getpid(), started_monotonic=started))
        try:
            p = subprocess.run([sys.executable, '-B', __file__, '_worker', a['path'], pin, str(started)], cwd=ROOT,
                               timeout=max(.01, g['active_seconds']-(time.monotonic()-started)),
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
            status, code = ('WORKER_COMPLETED' if p.returncode == 0 else 'STOPPED_WORKER_FAILURE'), p.returncode
            stderr = p.stderr.decode(errors='replace')[-6000:]
        except subprocess.TimeoutExpired:
            status, code, stderr = 'STOPPED_HARD_WALL', None, ''
        elapsed = time.monotonic()-started
        results = {c['matrix_payload_sha256']: load(d / c['matrix_payload_sha256'] / 'outcome.json')['status']
                   for c in plan['cases'] if (d / c['matrix_payload_sha256'] / 'outcome.json').exists()}
        completion = dict(kind=KINDS['completion'], status=status, grant=a, returncode=code, stderr=stderr,
                          active_wall_seconds=elapsed, ceiling_active_seconds=g['active_seconds'],
                          outcomes=results, files=inventory(d))
        immutable_json(d / 'completion.json', completion)
    return {k: v for k, v in completion.items() if k != 'files'} | {'completion': ref(ROOT, d / 'completion.json')}


def main():
    if sys.argv[1:2] == ['_worker'] and len(sys.argv) == 5:
        worker(*sys.argv[2:])
        return 0
    from qldpc_study.bb8_production_calibration import INITIAL_ARCHIVE, make_plan, parent_input, read_completion
    from qldpc_study.bb8_production_calibration_engine import PROFILES, ROLES
    from qldpc_study.geometry_risk_pipeline import signature

    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    pp = commands.add_parser('plan', aliases=['dry-run'], help='Verify EM input and print the finite plan; no propagation or writes')
    source = pp.add_mutually_exclusive_group(required=True)
    source.add_argument('--archives', action='store_true', help='Register the finite h2+h12 archival batch')
    source.add_argument('--matrix', help='Existing signed Maxwell E9S EM-only handoff')
    pp.add_argument('--matrix-sha256')
    pp.add_argument('--profile', choices=PROFILES)
    pp.add_argument('--role', choices=ROLES, default='primary')
    pp.add_argument('--continue-archive', action='store_true', help='Plan the registered no-repeat archive continuation')
    pp.add_argument('--parent-completion', help='Pinned primary completion used by an independent refinement')
    pp.add_argument('--parent-completion-sha256')
    ap = commands.add_parser('run', help='Consume a byte-pinned, host-bound grant once')
    ap.add_argument('--grant', required=True)
    ap.add_argument('--grant-sha256', required=True)
    rp = commands.add_parser('resume', aliases=['validate'], help='Verify a pinned completion and every raw byte; never propagate')
    rp.add_argument('--completion', required=True)
    rp.add_argument('--completion-sha256', required=True)
    args = parser.parse_args()
    if args.action in ('plan', 'dry-run'):
        profile = 'archive-demo' if args.archives else 'bounded'
        if (args.profile not in (None, profile) or (args.archives and (args.matrix_sha256 or args.role != 'primary'))
                or (args.continue_archive and not args.archives)
                or (bool(args.parent_completion) != (args.role != 'primary'))
                or (bool(args.parent_completion) != bool(args.parent_completion_sha256))):
            parser.error('Input profile/role mismatch')
        rows = [{'archive': a} for a in ('h2_p3', 'h12_p3')] if args.archives else [
            dict(matrix=args.matrix, matrix_sha256=args.matrix_sha256)]
        parent = (dict(path=args.parent_completion, sha256=args.parent_completion_sha256) if args.parent_completion else
                  INITIAL_ARCHIVE if args.continue_archive else None)
        plan, handoffs = make_plan(ROOT, rows, profile, args.role, parent=parent)
        if args.role != 'primary':
            parent_input(ROOT, dict(profile=profile, parent_completion=parent), handoffs)
        out = dict(status='PLAN_ONLY_NO_PROPAGATION', plan_sha256=signature(plan), plan=plan)
    elif args.action == 'run':
        out = execute(args.grant, args.grant_sha256)
    else:
        c, cases, plan = read_completion(ROOT, dict(path=args.completion, sha256=args.completion_sha256))
        out = dict(status='VERIFIED_IMMUTABLE_READBACK', worker_status=c['status'],
                   plan_sha256=signature(plan), outcomes=cases, active_wall_seconds=c['active_wall_seconds'])
    print(json.dumps(out, indent=2, allow_nan=False))
    return int(out['status'].startswith('STOPPED_'))


if __name__ == '__main__':
    from jsonschema.exceptions import ValidationError

    try:
        sys.exit(main())
    except (ValueError, KeyError, OSError, RuntimeError, ValidationError) as exc:
        sys.exit(f'BB8 production calibration refused: {type(exc).__name__}: {exc}')
