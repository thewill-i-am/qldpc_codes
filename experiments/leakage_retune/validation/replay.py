#!/usr/bin/env python3
"""Replay one frozen per-gap candidate through the Q2 full Hamiltonian."""
import argparse
from dataclasses import asdict
import json
import math
import os
from pathlib import Path
import sys
import time

# Set limits before loading BLAS or any physics modules. Worktree sources win
# even when the interpreter has another checkout installed in editable mode.
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from runtime import memory_peaks, setup
limit = setup()

import numpy as np
import scipy
from qldpc_study.fused_charge_propagation import FusedChargeSplit
from qldpc_study.geometry_risk_physics import TARGET, embedding, endpoint_map, frame_from_waveform, make_model
from qldpc_study.geometry_risk_pipeline import ROLES, load, require, sha, signature
from qldpc_study.memory_dynamics import ContinuousPropagator

from endpoint import audit
from spec import OUT_ROOT, ROOT, archived_wave, check_wave, context, matrix


def write(path, data):
    with path.open('x') as f:
        json.dump(data, f, indent=2, allow_nan=False)
        f.write('\n')


def replay(candidate, levels, dt, directory, source, *, check_only=False):
    start = time.monotonic()
    require(isinstance(candidate, dict) and 'gap_um' in candidate and 'waveform' in candidate,
            'Candidate must contain gap_um and waveform')
    gap, w = candidate['gap_um'], candidate['waveform']
    ref = archived_wave()
    flux = check_wave(w, ref)
    C, primary = matrix(gap)
    C0, anchor = matrix(100)
    role = next((r for r, grid in ROLES.items() if grid == (levels, dt)), 'smoke')
    require(role != 'smoke' or (levels in (5, 7) and .00625 <= dt <= .1), 'Use a Q2 role or a bounded L5/L7 smoke')
    if check_only:
        return dict(status='INPUT_CHECK_ONLY', gap_um=gap, role=role, levels=levels, dt_ns=dt,
                    matrix=primary, nominal=anchor, waveform_sha256=signature(w))
    directory = directory.resolve()
    require(OUT_ROOT.resolve() in directory.parents, f'Use a new output directory below {OUT_ROOT}')
    directory.mkdir(exist_ok=False, parents=True)
    write(directory / 'candidate.json', candidate)
    files = {Path(m.__file__).resolve() for name, m in sys.modules.copy().items()
             if name.split('.')[0] == 'qldpc_study' and getattr(m, '__file__', None)}
    require(all(p.is_relative_to(ROOT/'src') for p in files), 'Foreign physics module in interpreter')
    files |= {HERE / n for n in ('spec.py', 'plateau.py', 'endpoint.py', 'replay.py', 'runtime.py')}
    write(directory / 'plan.json', dict(role=role, levels=levels, dt_ns=dt, charge_cutoff=22,
          arm='full', solver='ContinuousPropagator/FusedChargeSplit', eigenvector_prefixes=[],
          gap_um=gap, matrix=primary, nominal=anchor, candidate_source=source,
          candidate_sha256=signature(candidate), waveform_sha256=signature(w),
          software={str(p.relative_to(ROOT)): sha(p) for p in sorted(files)},
          python=sys.version, numpy=np.__version__, scipy=scipy.__version__, affinity=sorted(os.sched_getaffinity(0)),
          address_space_limit_bytes=limit))
    full = make_model(C, levels)
    nominal = full if gap == 100 else make_model(C0, levels)
    V, tracking = embedding(full, nominal)
    ctx = context(w, flux, full, nominal)
    frame = frame_from_waveform(w, nominal)
    bounds = ctx.boundaries()
    expected_steps = sum(math.ceil((b-a)/dt) for a,b in zip(bounds, bounds[1:]))
    write(directory / 'controls.json', dict(frame=asdict(frame), pulse_boundaries_ns=bounds, expected_steps=expected_steps,
          compiled_iq=[asdict(p) for p in ctx.microwave], nominal_n01=[m.charge[0,1] for m in nominal.modes],
          gap_n01=[m.charge[0,1] for m in full.modes], tracking=tracking))
    engine = ContinuousPropagator(full, {'eigenvector_prefixes': []})
    require(type(engine.split) is FusedChargeSplit, 'Unexpected propagation kernel')
    def observe(_states, t, kind):
        require(kind == 'driven_or_ramp', 'Non-split propagation interval')
        print(f't={t:.6f} ns, wall={time.monotonic()-start:.1f} s', flush=True)
    out = engine.cycle(ctx, V, V, dt, np.zeros(4), ctx.start_ns, observer=observe)
    require(out['steps'] == expected_steps and np.array_equal(out['offsets'], frame.offsets_rad),
            'Propagator step coverage or frame accumulation mismatch')
    M = endpoint_map(out['raw_map'], out['offsets'], frame.duration_ns, nominal)
    summary, witness = audit(V, out['states'], out['raw_map'], M, frame.nominal_f01_GHz,
                             frame.duration_ns, out['offsets'], levels)
    path = directory / 'endpoint.npz'
    np.savez_compressed(path, states=out['states'], embedding=V, raw_map=out['raw_map'], computational_map=M,
                        target=TARGET, frame_offsets_rad=out['offsets'], nominal_f01_GHz=frame.nominal_f01_GHz,
                        frame_duration_ns=frame.duration_ns, waveform_sha256=frame.waveform_sha256, **witness)
    result = dict(status='COMPLETE_SINGLE_ROLE_GATE_REPLAY', role=role, gap_um=gap, levels=levels, dt_ns=dt,
                  steps=out['steps'], **summary, files={n: sha(directory/n) for n in
                  ('plan.json', 'candidate.json', 'controls.json', 'endpoint.npz')},
                  wall_seconds=time.monotonic()-start, **memory_peaks())
    write(directory / 'result.json', result)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument('--candidate', type=Path)
    src.add_argument('--baseline-gap', type=int, choices=(80, 100, 120, 160))
    p.add_argument('--levels', type=int, default=9)
    p.add_argument('--dt', type=float, default=.00625, help='maximum split step (ns)')
    action = p.add_mutually_exclusive_group(required=True)
    action.add_argument('--out', type=Path, help='new run directory under results/leakage_retune/validation')
    action.add_argument('--check-only', action='store_true', help='check waveform, matrices and grid without propagation or output files')
    args = p.parse_args()
    if args.candidate:
        path = args.candidate.resolve()
        require(path.is_relative_to(ROOT), 'Expected worktree-local candidate')
        source = dict(path=str(path.relative_to(ROOT)), sha256=sha(path))
        candidate = load(path)
        require(sha(path) == source['sha256'], 'Candidate changed while loading')
    else:
        candidate = dict(gap_um=args.baseline_gap, waveform=archived_wave())
        source = 'ML selected_reference.json -> finest_results.full -> best'
    result = replay(candidate, args.levels, args.dt, args.out, source, check_only=args.check_only)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
