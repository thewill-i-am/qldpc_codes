"""Check the tail handoff and frame without running any physical dynamics."""

from dataclasses import replace
from itertools import product
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bb8_h12_tail as tail
from qldpc_study.pulse_calibration import CalibrationContext, IQPulse, PlateauFlux


def test_frozen_tail_schedule_and_iq_drive_crosses_prefix_without_reset():
    old = tail.load(tail.legacy.REG)
    c = old["controls"]
    frames = [(t, np.asarray(a)) for t, a in c["frames"]] + [
        (c["end_ns"], np.asarray(c["output_calibration_angles_rad"]))]
    pulses = [IQPulse(**p) for p in c["microwave"]]
    ctx = CalibrationContext(c["start_ns"], c["end_ns"], [PlateauFlux(**p) for p in c["flux"]], pulses, frames)
    intervals = tail.tail_segments({"start_boundary": 7}, ctx)
    assert [i for i, _, _ in intervals] == list(range(8, 18))
    assert intervals[0][1] == tail.legacy.FIRST_CNOT_END
    assert intervals[-1][2] == 2571.735662024877
    np.testing.assert_allclose(tail.frame_at(frames, intervals[0][1]), [2.1093204674817683, .3311386424510109, 0, 0])
    np.testing.assert_allclose(tail.frame_at(frames, intervals[1][1]),
                               [2.0457815010726677, .3210305355582839, 0, 0])

    nominal = pulses[-1]
    physical = tail.load(tail.OLD_REVIEW)["physical_input"]
    n2, n12 = (physical[k][nominal.node] for k in ("h2_n01", "h12_n01"))
    frame = tail.frame_at(frames, nominal.start_ns)[nominal.node]
    actual = replace(nominal, scale=nominal.scale*n12/n2, phase_offset=nominal.phase_offset-frame)
    t = actual.start_ns + 33.0
    expected = nominal.value(t, frame)/n2
    assert abs(expected) > 1e-4
    assert actual.value(t)/n12 == pytest.approx(expected, abs=1e-14)
    assert abs(replace(actual, origin_ns=intervals[0][1]).value(t)/n12-expected) > 1e-4


def test_frame_changes_readout_only_without_renormalizing_leakage():
    bits = np.array(list(product(range(2), repeat=4)))
    V = np.eye(32, 16, dtype=complex)
    W = .8*V + .6*np.roll(V, 16, axis=0)
    f = np.array([2.48, 2.12, 2.57, 2.21])
    frames = [(540., np.zeros(4)), (1483., np.array([.3, 0, 0, 0])), (1483., np.array([0, 0, 0, -.4]))]
    M, raw = tail.maps(W, V, bits, f, 1483., 540., tail.frame_at(frames, 1483.))
    np.testing.assert_allclose(raw, .8*np.eye(16))
    np.testing.assert_allclose(M.conj().T@M, .64*np.eye(16), atol=1e-15)
    assert M[1, 1] == pytest.approx(.8*np.exp(2j*np.pi*f[-1]*943+.4j), abs=1e-12)
    assert M[0, 0] == .8
    assert tail.guard(W, 1e-9)[1]
    assert not tail.guard(.99*W, 1e-9)[1]
    W[0, 0] = np.nan
    assert tail.guard(W, 1e-9) == (None, False)


def test_one_gate_failure_stops_refinement_even_with_good_mean_overlap():
    limits = tail.load(tail.legacy.REG)["gates"]["nominal_h2_original_gate_aspirations"]
    checks = tail.gate_check(dict(average_target_overlap=.995, average_final_leakage=.0004,
                                  worst_final_leakage=.002), limits)
    assert checks == dict(average_overlap=True, average_leakage=True, worst_leakage=False)
