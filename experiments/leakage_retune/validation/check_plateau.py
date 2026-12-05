#!/usr/bin/env python3
"""Bounded tests of the hold interpolation and its full-H split replay."""
import argparse
from copy import deepcopy
import json
import math
import os
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from runtime import memory_peaks, setup
limit = setup()

import numpy as np
from scipy.integrate import solve_ivp
from qldpc_study.bb8_cz_search import ShapedFlux
from qldpc_study.geometry_risk_physics import embedding, make_model
from qldpc_study.geometry_risk_pipeline import require, sha, signature
from qldpc_study.memory_dynamics import ContinuousPropagator
from qldpc_study.pulse_calibration import CalibrationContext, PlateauFlux

from spec import OUT_ROOT, archived_wave, check_wave, context, matrix


def check_shapes(w):
    # Use the second physical CZ: its clock does not begin at a whole ns.
    x = deepcopy(w)
    row = x['flux'][1]
    slot = 2*row['ramp_ns'] + row['hold_ns']
    row.update(hold_ns=16., ramp_ns=(slot-16.)/2)
    rows = []
    for shape in ('sin2', 'quintic'):
        row['shape'] = shape
        row.pop('plateau_correction_Phi0', None)
        _, edge = check_wave(x, w)
        fields = {k: row[k] for k in w['flux'][1]}
        expected = PlateauFlux(**fields) if shape == 'sin2' else ShapedFlux(**fields, shape=shape)
        require(type(edge) is type(expected) and edge == expected and edge.knots() == expected.knots(),
                'Legacy pulse changed')
        start, lo, hi, end = expected.knots()
        for name, c in [('symmetric', [0., .015, -.013, .015, 0.]),
                        ('asymmetric', [0., -.011, .007, .003, 0.])]:
            row['plateau_correction_Phi0'] = c
            _, pulse = check_wave(x, w)
            knots = [lo+4*j for j in range(5)]
            require(pulse.knots() == [start, *knots, end] and pulse.node == 2 and pulse.amplitude == row['amplitude'],
                    'Changed slot or incorrect placement of anchors')
            for t in (start-1, start, start+1, (start+lo)/2, lo-1, hi+1, (hi+end)/2, end-1, end, end+1):
                require(pulse.value(t) == expected.value(t), 'Altered CZ edge')
            np.testing.assert_array_equal([pulse.value(k) for k in knots], np.array(c)+row['amplitude'])
            mids = [(k+l)/2 for k,l in zip(knots, knots[1:])]
            np.testing.assert_allclose([pulse.value(t) for t in mids], row['amplitude']+(np.array(c[:-1])+c[1:])/2,
                                       rtol=0, atol=1e-16)
            # On either side of each knot the departure must be O(h²);
            # this also exercises the joins to the rising/falling ramps.
            h = 1e-4
            secant = max(abs(pulse.value(k+side*h)-pulse.value(k))/h for k in knots for side in (-1, 1))
            require(secant < 5e-7, 'Discontinuous value or nonzero limiting anchor slope')
            reflection = abs(pulse.value(lo+1)-pulse.value(hi-1))
            require((reflection < 1e-15) == (name == 'symmetric'), 'Profile spuriously symmetrized')
            rows.append(dict(edge=shape, profile=name, max_abs_one_sided_secant_Phi0_per_ns=secant))
    # Length limits inclusive; enforce bounds on the offsets AND total flux.
    for count in (3, 97):
        row['plateau_correction_Phi0'] = [0.]*count
        require(len(check_wave(x, w)[1].knots()) == count+2, 'Omitted equal-valued anchors')
    key = 'plateau_correction_Phi0'
    cases = dict(too_short={key:[0,0]}, too_long={key:[0]*98}, null={key:None}, boolean={key:[0,True,0]},
                 nonfinite={key:[0,float('nan'),0]}, nonzero_first={key:[1e-14,0,0]},
                 nonzero_last={key:[0,0,-1e-14]}, offset_bound={key:[0,-.01500001,0]},
                 upper_flux={key:[0,.002,0], 'amplitude':.299}, lower_flux={key:[0,-.002,0], 'amplitude':.001},
                 zero_hold={'hold_ns':0., 'ramp_ns':slot/2}, changed_slot={'hold_ns':17.})
    for label, edits in cases.items():
        bad = deepcopy(x)
        bad['flux'][1].update(edits)
        try:
            check_wave(bad, w)
        except ValueError:
            continue
        raise AssertionError('Accepted ' + label)
    return dict(profiles=rows, rejected=list(cases), anchor_count_extremes=[3,97])


def check_physics(w):
    # Keep the physical slot end. Only integrate a 0.5 ns window spanning
    # every anchor, starting from all 16 full idle dressed columns.
    x = deepcopy(w)
    p = x['flux'][1]
    hold = .5
    c = [0., .014, -.011, .004, 0.]
    p.update(ramp_ns=(2*p['ramp_ns']+p['hold_ns']-hold)/2, hold_ns=hold, plateau_correction_Phi0=c)
    full, nominal = (make_model(matrix(g)[0], 5) for g in (160, 100))
    V, _ = embedding(full, nominal)
    controls = context(x, check_wave(x, w), full, nominal)
    lo = p['start_ns']+p['ramp_ns']
    hi = lo+hold
    knots = [t for t in controls.boundaries() if lo <= t <= hi]
    require(knots == [lo+j*hold/4 for j in range(5)], 'Full replay context missed hold anchor')

    class Window(CalibrationContext):
        def boundaries(self):
            return knots

    window = Window(lo, hi, controls.flux, controls.microwave, [])
    # Independent scalar time law: relative ns, sin² blending, no calls to
    # CorrectedFlux, Q2 split factors, or reported-map demodulation. The flux
    # term in H/h is linear in (1-cos(pi*Phi)) for this symmetric SQUID.
    H0 = full.sparse_hamiltonian()
    flux = np.zeros(4)
    flux[p['node']] = .25
    Hphi = (full.sparse_hamiltonian(flux)-H0)/(1-math.cos(math.pi*.25))

    def reference(offsets):
        def rhs(t, state):
            u = t*4/hold
            j = min(3, int(u))
            blend = math.sin(.5*math.pi*(u-j))**2
            phi = p['amplitude'] + (1-blend)*offsets[j] + blend*offsets[j+1]
            W = state.reshape(V.shape)
            return (-2j*math.pi*((H0@W)+(1-math.cos(math.pi*phi))*(Hphi@W))).ravel()
        ode = solve_ivp(rhs, (0, hold), V.ravel(), method='DOP853', rtol=1e-11, atol=1e-13, t_eval=[hold])
        require(ode.success, ode.message)
        return ode.y[:, -1].reshape(V.shape)

    truth = reference(c)
    flat_difference = float(np.linalg.norm(reference([0.]*5)-truth, 2))
    require(flat_difference > 1e-4, 'Window is insensitive to the correction')
    records = []
    for dt in (.0125, .00625):
        solver = ContinuousPropagator(full, {'eigenvector_prefixes': []})
        result = solver.cycle(window, V, V, dt, np.zeros(4), w['start_ns'])
        err = float(np.linalg.norm(result['states']-truth, 2))
        require(result['steps'] == round(hold/dt) and not result['stationary_segments'], 'Unexpected stationary path')
        records.append(dict(dt_ns=dt, split_steps=result['steps'], full_columns_operator_error=err,
                            isometry_defect=result['isometry_defect']))
    require(records[-1]['full_columns_operator_error'] < 3e-7 and
            records[-1]['full_columns_operator_error'] < .15*records[0]['full_columns_operator_error'],
            'Unexpected discrepancy or missing time-step refinement')
    return dict(gap_um=160, levels=5, charge_cutoff=22, absolute_window_ns=[lo,hi], offsets_Phi0=c,
                waveform_sha256=signature(x), scalar_reference='full-H DOP853, sin² scalar blend',
                flat_vs_modulated_operator_difference=flat_difference, refinements=records)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, help='new receipt under results/leakage_retune/validation')
    args = parser.parse_args()
    if args.out:
        require(OUT_ROOT.resolve() in args.out.resolve().parents and not args.out.exists(), 'Expected new receipt')
    started = time.monotonic()
    w = archived_wave()
    result = dict(contract=check_shapes(w), short_replay=check_physics(w), affinity=sorted(os.sched_getaffinity(0)),
                  address_space_limit_bytes=limit, wall_seconds=time.monotonic()-started, **memory_peaks(),
                  source_sha256={p:sha(HERE/p) for p in ('plateau.py','spec.py','replay.py','check_plateau.py')})
    text = json.dumps(result, indent=2, allow_nan=False)
    print(text)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open('x') as f:
            f.write(text+'\n')
