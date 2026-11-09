"""Control timing and selection guards for the new full-sequence loop."""

from dataclasses import asdict
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))

from cz_local_loop_worker import make_local_context
from run_cz_local_loop import acceptable, attains, neighbors, objective


def plan():
    singles = {}
    for node in (1, 3):
        for gate in ('x_pi', 'y_half_pi'):
            singles[f'{node}:{gate}'] = dict(parameters=dict(duration_ns=80,
                scale=1., envelope='sin2', drag_ns=1.5, detuning_MHz=.2))
    czs = {pair: dict(parameters=dict(shape='plateau', amplitude=.2, ramp_ns=20., hold_ns=100.),
        phase_corrections_rad=[.1, -.1], post_CNOT_phase_corrections_rad=[.02, .03])
        for pair in ('0-1', '2-3')}
    return dict(local_controls=dict(singles=singles, czs=czs),
        physical_plan=dict(intended_pairs=[[0, 1], [2, 3]], schedule=dict(
            local_start_ns=540., settling_idle_ns=10., external_slot_idle_ns=150.)),
        frozen_carriers_GHz=[0., 5., 0., 5.2])


def test_ramp_keeps_duration_and_hold_shift_recompiles_all_later_events():
    p = plan()
    base, base_events = make_local_context(None, p, {})
    ramp, _ = make_local_context(None, p, dict(ramp_delta_ns=4))
    assert ramp.flux[0].ramp_ns == 24
    assert ramp.flux[0].hold_ns == 92
    assert ramp.end_ns == base.end_ns
    assert ramp.microwave == base.microwave
    assert ramp.frames == base.frames
    shifted, events = make_local_context(None, p, dict(hold_delta_ns=2, amplitude_delta=.0005))
    assert shifted.end_ns == base.end_ns+2
    assert shifted.flux[0].amplitude == pytest.approx(.2005)
    assert shifted.flux[1].start_ns == base.flux[1].start_ns+2
    assert shifted.flux[1].amplitude == base.flux[1].amplitude
    for original, new in zip(base.microwave[2:], shifted.microwave[2:]):
        assert new.start_ns == original.start_ns+2
        assert new.carrier_GHz == original.carrier_GHz
        assert new.origin_ns == original.origin_ns
    for (t, angles), (u, changed) in zip(base.frames, shifted.frames):
        assert u == t+2
        assert changed == angles
    assert events[0]['cz_end_ns'] == base_events[0]['cz_end_ns']+2
    assert p['local_controls']['czs']['0-1']['parameters']['hold_ns'] == 100


def test_microwave_adjustments_affect_only_D4_and_keep_timing_and_carriers():
    p = plan()
    base, _ = make_local_context(None, p, {})
    new, _ = make_local_context(None, p, dict(D4_detuning_delta_MHz=.05, D4_drag_delta_ns=-.1))
    assert new.end_ns == base.end_ns
    for a, b in zip(base.microwave, new.microwave):
        expected = asdict(a)
        if a.node == 1:
            expected.update(detuning_MHz=.25, drag_ns=1.4)
        assert asdict(b) == expected
    with pytest.raises(ValueError):
        make_local_context(None, p, dict(ramp_delta_ns=100))
    with pytest.raises(ValueError):
        make_local_context(None, p, dict(unregistered=1))


def test_selection_rejects_leakage_improvement_that_hides_overlap_regression():
    base = dict(average_target_overlap=.98984, average_final_leakage=.00293, worst_final_leakage=.0148)
    settings = dict(minimum_objective_improvement=1e-5, maximum_overlap_regression=.0002,
        maximum_worst_leakage_regression=.0002)
    bad = dict(average_target_overlap=.98, average_final_leakage=.0001, worst_final_leakage=.0001)
    assert objective(bad) < objective(base) + .01
    assert not acceptable(bad, base, base, settings)
    good = dict(average_target_overlap=.9902, average_final_leakage=.0025, worst_final_leakage=.009)
    assert acceptable(good, base, base, settings)
    assert attains(good, dict(average_overlap_min=.99, average_leakage_max=.005, worst_leakage_max=.01))
    coordinate = dict(name='ramp_delta_ns', step=4, bounds=[-8, 8])
    assert neighbors({'ramp_delta_ns': 8}, coordinate) == [{'ramp_delta_ns': 4}]
    assert neighbors({}, coordinate, .5) == [{'ramp_delta_ns': -2}, {'ramp_delta_ns': 2}]


def test_output_frame_correction_keeps_physical_leakage():
    from qldpc_study.composition_analysis import apply_common_frame
    from qldpc_study.dynamics import logical_cnot, map_metrics
    U = logical_cnot(4, 2, 3)@logical_cnot(4, 0, 1)
    M = np.sqrt(.997)*U
    corrected = apply_common_frame(M, [.1, -.2, .3, -.4])
    before, after = map_metrics(M, U), map_metrics(corrected, U)
    assert after['average_final_leakage'] == pytest.approx(before['average_final_leakage'], abs=1e-14)
    assert after['worst_final_leakage'] == pytest.approx(before['worst_final_leakage'], abs=1e-14)
