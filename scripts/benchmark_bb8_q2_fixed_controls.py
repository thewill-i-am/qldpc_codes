#!/usr/bin/env python3
"""Measure a matrix-bound, single-thread Family A endpoint cost without evolving the motif."""

import argparse
from dataclasses import replace
import json
import math
from pathlib import Path
import resource
import signal
import socket
import sys
import time
from types import SimpleNamespace

# The production entry point sets the numeric thread limits before importing NumPy.
from run_bb8_geometry_risk import ROOT, case_definition, prepare
import numpy as np
from qldpc_study.geometry_risk_physics import embedding, make_model, model_analytical, wave_context
from qldpc_study.geometry_risk_pipeline import ARMS, ROLES, checked, immutable_json, require, sha, signature
from qldpc_study.memory_dynamics import ContinuousPropagator, shifted_cycle
from qldpc_study.stationary_propagation import SegmentContext


OUT = ROOT / 'results/bb8_q2_fixed_395d887'
GIB = 1024**3


def measure(data, history, frozen, arm, role, split_only=False):
    start = time.monotonic()
    levels, dt = ROLES[role]
    nominal = make_model(history.C, levels)
    full = make_model(data['C'], levels)
    masked = make_model(data['C'], levels, 'no_parasitic')
    V, track = embedding(full, nominal)
    model_analytical(data['C'], full, masked)
    system = full if arm == 'full' else masked
    context = shifted_cycle(wave_context(frozen, system, nominal), 0, frozen['output_calibration_angles_rad'])
    runner = ContinuousPropagator(system, history.settings)
    setup = time.monotonic() - start
    offsets = np.zeros(system.nodes)
    frames = {}
    for t, angles in context.frames:
        frames.setdefault(t, []).append(np.asarray(angles))
    samples, fluxes = [], set()
    for low, high in zip(context.boundaries(), context.boundaries()[1:]):
        for angles in frames.get(low, []):
            offsets += angles
        flux = runner.stationary.constant_flux(context, low, high)
        if flux is not None:
            fluxes.add(tuple(map(float, flux)))
        count = max(1, int(np.ceil((high-low)/dt)))
        step = (high-low)/count
        n = min(24, count)
        center = low+(high-low)/2
        sample = SegmentContext(center-n*step/2, center+n*step/2, flux=context.flux,
                                microwave=[replace(p, phase_offset=p.phase_offset-offsets[p.node])
                                           for p in context.microwave], frames=[])
        started = time.monotonic()
        out = runner.split.evolve(sample, step, embedding=V)
        elapsed = time.monotonic()-started
        require(out['propagated_isometry_defect'] < 1e-9, 'Kernel probe failed isometry guard')
        samples.append(dict(start_ns=low, end_ns=high, constant=flux is not None, full_split_steps=count,
                            sampled_steps=out['steps'], seconds=elapsed))
    spectra = []
    for flux in [] if split_only else sorted(fluxes):
        for prefix in history.settings['eigenvector_prefixes']:
            _, _, residual, orth, cost = runner.stationary.eigensystem(flux, prefix)
            spectra.append(dict(flux_Phi0=flux, prefix=prefix, seconds=cost,
                                residual_GHz=residual, orthogonality=orth))
    # Use every interval's split cost even when the constant-segment certificate might
    # succeed. Count all cold cached eigensolver prefixes once per flux signature.
    projected_split = math.fsum(s['seconds'] * s['full_split_steps'] / s['sampled_steps'] for s in samples)
    projected_spectrum = math.fsum(s['seconds'] for s in spectra)
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    forecast = dict(forecast_wall_seconds=math.ceil(1.35*(setup+projected_split+projected_spectrum)+60),
                    forecast_memory_bytes=max(2*GIB, math.ceil(1.35*rss)), forecast_disk_bytes=32*1024**2)
    return dict(forecast=forecast, setup_seconds=setup, worst_split_projection_seconds=projected_split,
                cold_spectrum_seconds=projected_spectrum, peak_RSS_bytes=rss, samples=samples, spectra=spectra,
                minimum_nominal_dressed_weight=track['minimum_nominal_dressed_weight'],
                timing_wall_seconds=time.monotonic()-start)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--matrix', type=Path, required=True)
    parser.add_argument('--matrix-sha256', required=True)
    parser.add_argument('--arm', choices=ARMS, required=True)
    parser.add_argument('--role', choices=ROLES, default='time')
    parser.add_argument('--split-only', action='store_true', help='Time a separate fully split diagnostic with no stationary acceleration')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.matrix = (ROOT / args.matrix).resolve()
    path = (ROOT / args.output).resolve()
    require(args.matrix.is_relative_to(ROOT) and path.is_relative_to(OUT) and path.suffix == '.json',
            'Use a repository matrix and a JSON destination under the Q2 results directory')
    checked(args.matrix, args.matrix_sha256)

    def deadline(_sig, _frame):
        raise TimeoutError('Fixed-control timing probe exceeded its 240 s wall cap')

    _, hard = resource.getrlimit(resource.RLIMIT_AS)
    cap = min(4*GIB, hard) if hard >= 0 else 4*GIB
    resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(240)
    data, meta, history, frozen, *_ = prepare(SimpleNamespace(matrix=args.matrix, nominal_replay=False, em_variant='primary'))
    require(meta['sha256'] == args.matrix_sha256 and meta['em_status'] == 'EXTRACTED',
            'Expected a pinned nonnominal primary extraction')
    case = case_definition(meta, history)
    observation = measure(data, history, frozen, args.arm, args.role, args.split_only)
    result = dict(status=('MEASURED_SPLIT_ONLY_DIAGNOSTIC_FORECAST' if args.split_only else
                          'MEASURED_FIXED_CONTROL_ROLE_FORECAST_ONLY'), hostname=socket.gethostname(),
                  python_sha256=sha(sys.executable), threads=1, memory_cap_bytes=cap,
                  matrix=meta, case_id=signature(case), arm=args.arm, role=args.role,
                  probe_script_sha256=sha(__file__), duration_ns=frozen['physical_duration_ns'],
                  forecasts={f'{args.arm}/{args.role}': observation['forecast']}, observation=observation,
                  method=('Sample all actual intervals and charge full split for each one. ' if args.split_only else
                          'Sample all actual intervals; charge full split fallback for each interval and all cold spectra. ')
                         + 'Apply 1.35 multiplier and 60 s reserve; operational estimate, not a guaranteed bound.',
                  new_full_motif_jobs=0)
    path.parent.mkdir(parents=True, exist_ok=True)
    immutable_json(path, result)
    print(json.dumps({k: result[k] for k in ('status', 'case_id', 'arm', 'role', 'forecasts')}, indent=2))
    print(path.relative_to(ROOT), sha(path))


if __name__ == '__main__':
    main()
