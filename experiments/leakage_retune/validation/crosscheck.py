#!/usr/bin/env python3
"""Check the frozen input contract, Q2 L5 physical replay, or published d160 L9 columns."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from runtime import memory_peaks, setup
setup()

import numpy as np
from qldpc_study.geometry_risk_physics import (TARGET, embedding, endpoint_map, frame_from_waveform,
                                               make_model, wave_context)
from qldpc_study.geometry_risk_pipeline import EXACT, checked, load, require, sha
from qldpc_study.memory_dynamics import ContinuousPropagator, shifted_cycle
from qldpc_study.pulse_calibration import CalibrationContext, PlateauFlux

from endpoint import audit
from spec import OUT_ROOT, ROOT, archived_wave, check_wave, matrix


def check_contract():
    w = archived_wave()
    matrices = {g: matrix(g) for g in (80, 100, 120, 160)}
    require(len({c.tobytes() for c, _ in matrices.values()}) == 4, 'Repeated primary matrix')
    # Both shapes at identical knots, nontrivial amplitude and non-midpoint
    # edge value; reject slot creep even when still inside the outer timeline.
    for shape in ('sin2', 'quintic'):
        x = deepcopy(w)
        del x['events']
        p = x['flux'][1]
        p.update(shape=shape, amplitude=.21, ramp_ns=p['ramp_ns']+4, hold_ns=p['hold_ns']-8)
        a, b = check_wave(x, w)
        require(type(a) is PlateauFlux and (type(b) is PlateauFlux) == (shape == 'sin2'), 'Wrong edge family')
        value = .21*(np.sin(np.pi/8)**2 if shape == 'sin2' else .25**3*(10-15*.25+6*.25**2))
        np.testing.assert_allclose(b.value(b.start_ns + b.ramp_ns/4), value, rtol=0, atol=1e-15)
    invalid = {
        'unknown shape': lambda x: x['flux'][0].update(shape='linear'),
        'shifted CZ end': lambda x: x['flux'][0].update(hold_ns=123),
        'flux bound': lambda x: x['flux'][0].update(amplitude=.300001),
        'zero ramp': lambda x: x['flux'][1].update(ramp_ns=0),
        'IQ origin': lambda x: x['microwave'][6].update(origin_ns=x['microwave'][6]['start_ns']),
        'lost IQ pulse': lambda x: x['microwave'].pop(),
        'wrong physical axis': lambda x: x['microwave'][7].update(angle=.1),
        'outer timeline': lambda x: x.update(end_ns=x['end_ns']+1),
        'missing frame': lambda x: x['frames'].pop(),
        'nonfinite frame': lambda x: x['output_calibration_angles_rad'].__setitem__(1, float('nan')),
    }
    for label, edit in invalid.items():
        x = deepcopy(w)
        edit(x)
        try:
            check_wave(x, w)
        except ValueError:
            continue
        raise AssertionError('Accepted ' + label)
    return dict(matrices={g: m for g, (_, m) in matrices.items()}, valid_edges=['implicit sin2', 'sin2', 'quintic'],
                rejected_inputs=list(invalid))


def check_published(directory):
    # Only these two digest-checked raw files need be available outside the
    # worktree. Do not add the archive directory to sys.path or write into it.
    gridpath = ROOT/'docs/experiments/E9S_2026-11-30_d160/d160-three-role-exact-diagnostic.json'
    grid = load(checked(gridpath, '055c21c41018761ed1c770843d6942ced9d751bee242df162ff5863b7eb8792b'))
    cp = load(checked(directory/'checkpoint.json', grid['endpoint_checkpoints']['full/reference']))
    key = 'attempt-01/endpoint.npz'
    path = checked(directory/key, cp['artifacts'][key])
    nominal = make_model(matrix(100)[0], 9)
    frame = frame_from_waveform(archived_wave(), nominal)
    with np.load(path, allow_pickle=False) as ep:
        for k, v in dict(target=TARGET, nominal_f01_GHz=frame.nominal_f01_GHz, frame_duration_ns=frame.duration_ns,
                         frame_offsets_rad=frame.offsets_rad, waveform_sha256=frame.waveform_sha256).items():
            require(np.array_equal(ep[k], v), f'Published {k} mismatch')
        report, _ = audit(ep['embedding'], ep['states'], ep['raw_map'], ep['computational_map'],
                          frame.nominal_f01_GHz, frame.duration_ns, frame.offsets_rad, 9)
    m = grid['gates']['full/reference']['metrics']
    error = {k: abs(m[k]-report['gate']['metrics'][k]) for k in
             ('average_target_overlap', 'average_final_leakage', 'worst_final_leakage')}
    require(max(error.values()) < EXACT, 'Published gate metrics disagree')
    return dict(kind='READBACK_OF_EXISTING_Q2_L9_ENDPOINT', path=str(path), sha256=sha(path),
                metric_absolute_differences=error, **report)


def check_replay(directory):
    # Independently re-run with the historical Q2 compiler and cycle shifter,
    # rather than using validation/spec.py's parser or scaled pulse objects.
    r = load(directory/'result.json')
    for k in ('plan.json', 'controls.json', 'candidate.json', 'endpoint.npz'):
        checked(directory/k, r['files'][k])
    w = archived_wave()
    require(load(directory/'candidate.json') == dict(gap_um=160, waveform=w) and
            (r['levels'], r['dt_ns']) == (5, .025), 'Expected the bounded d160 L5 baseline')
    full, nominal = (make_model(matrix(g)[0], 5) for g in (160, 100))
    V, _ = embedding(full, nominal)
    base = wave_context(w, full, nominal)
    ctx = shifted_cycle(base, 0, w['output_calibration_angles_rad'])
    solver = ContinuousPropagator(full, {'eigenvector_prefixes': []})
    out = solver.cycle(ctx, V, V, .025, np.zeros(4), base.start_ns)
    M = endpoint_map(out['raw_map'], out['offsets'], w['physical_duration_ns'], nominal)
    require(out['steps'] == r['steps'], 'Q2 split step count mismatch')
    with np.load(directory/'endpoint.npz', allow_pickle=False) as ep:
        error = {k: float(np.linalg.norm(ep[k]-v, 2)) for k, v in dict(states=out['states'], embedding=V,
                 raw_map=out['raw_map'], computational_map=M, frame_offsets_rad=out['offsets']).items()}
    require(max(error.values()) < EXACT, 'Q2 same-grid replay mismatch')
    return dict(kind='NEW_SAME_GRID_Q2_PHYSICAL_REPLAY', gap_um=160, levels=5, dt_ns=.025, steps=out['steps'],
                endpoint_sha256=r['files']['endpoint.npz'], absolute_errors_without_phase_alignment=error)


def probe_basis(levels, dts):
    """Exercise real full/nominal embeddings under the memory cap at production L.

    One short idle interval: the labeled eigenenergies give a separately known
    propagation of *all* input columns. This is not a complete gate replay.
    """
    full, nominal = (make_model(matrix(g)[0], levels) for g in (160, 100))
    V, track = embedding(full, nominal)
    solver = ContinuousPropagator(full, {'eigenvector_prefixes': []})
    energies = full.computational_embedding()['energies_GHz']
    rows = []
    # Binary-exact endpoints to avoid ceil() adding a tiny extra step.
    ctx = CalibrationContext(1500., 1500.03125)
    exact = V * np.exp(-2j*np.pi*energies*(ctx.end_ns-ctx.start_ns))
    for dt in dts:
        ans = solver.cycle(ctx, V, V, dt, np.zeros(4), 540.)
        err = float(np.linalg.norm(ans['states']-exact, 2))
        require(err < 1e-7, 'Short-time split inconsistent with idle dressed energies')
        rows.append(dict(levels=levels, dt_ns=dt, steps=ans['steps'], absolute_states_error=err,
                         isometry_defect=ans['isometry_defect'], embedding_residual_GHz=track['eigensolver_residual_GHz']))
    return rows


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--published-d160-run', type=Path)
    p.add_argument('--smoke-run', type=Path)
    p.add_argument('--probe-grids', action='store_true', help='short d160 idle check at all three production resolutions')
    p.add_argument('--out', type=Path, help='optional new receipt JSON under results/leakage_retune/validation')
    args = p.parse_args()
    if args.out:
        require(OUT_ROOT.resolve() in args.out.resolve().parents and not args.out.exists(), 'Expected new validation receipt')
    start = time.monotonic()
    result = dict(contract=check_contract())
    if args.published_d160_run:
        result['published'] = check_published(args.published_d160_run)
    if args.smoke_run:
        result['same_grid'] = check_replay(args.smoke_run)
    if args.probe_grids:
        result['short_idle_tests'] = probe_basis(9, [.00625, .0125]) + probe_basis(11, [.0125])
    result.update(wall_seconds=time.monotonic()-start, **memory_peaks())
    text = json.dumps(result, indent=2, allow_nan=False)
    print(text)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open('x') as f:
            f.write(text+'\n')
