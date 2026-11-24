import json
from pathlib import Path

import numpy as np
import pytest

from qldpc_study.bb8_recalibration import (
    ArchiveCalibration, BITS, MWChoice, PLAN, choose_mw, control_spec, cz_indicators,
    cz_phase_angles, diagnostics, framed_map, motif_controls, phase_observables,
    physical_mw, quality, waveform,
)
from qldpc_study.dynamics import logical_cz, logical_rotation
from qldpc_study.pulse_calibration import IQPulse


ROOT = Path(__file__).resolve().parents[1]
PRE = ROOT / "docs/experiments/BB8_2026-11-24_pre-em-campaign/em_sensitivity"


def test_staged_search_honors_one_factor_incumbent_and_leakage_guard():
    base = IQPulse(1,540,80,np.pi/2,-np.pi/2,2.15)
    seen = []

    def evaluate(stage, point):
        seen.append((stage, point))
        score = .999 - .002*(point.carrier_shift_MHz+11)**2 - (point.scale_factor-1.03)**2
        # This sibling scores better on raw overlap but is ineligible.
        if point.drag_delta_ns == -.75:
            score = 1.
        return dict(average_target_overlap=score, average_final_leakage=0.,
                    worst_final_leakage=.003 if point.drag_delta_ns == -.75 else 0.)

    chosen = choose_mw(base, 2.14, evaluate)
    assert (chosen.carrier_shift_MHz, chosen.scale_factor, chosen.drag_delta_ns) == pytest.approx((-11.,1.03,0))
    assert len(seen) == 7
    assert len({p for _,p in seen}) == 7
    assert all(p.scale_factor == 1. and p.drag_delta_ns == 0. for _,p in seen[:3])
    assert all(p.carrier_shift_MHz == chosen.carrier_shift_MHz for _,p in seen[3:])
    assert all(p.scale_factor == chosen.scale_factor for _,p in seen[5:])
    assert all(PLAN["carrier_shift_bounds_MHz"][0] <= p.carrier_shift_MHz <=
               PLAN["carrier_shift_bounds_MHz"][1] for _,p in seen)


def test_absolute_frame_rotates_both_input_and_output_and_never_fits_spectator():
    start, duration = 319.,80.
    native = np.array([2.5,2.14,2.60,2.20])
    common = native + [.016,.014,.017,.015]
    r = logical_rotation(4,1,np.pi/2,"y")
    error = np.exp(1j*(.2*BITS[:,0]+.07*BITS[:,0]*BITS[:,3]))
    amp = np.where(BITS[:,3] == 0,1.,.95)
    freqs = BITS@native
    R = r@np.diag(error*amp)
    lab = np.exp(-2j*np.pi*freqs*(start+duration))[:,None]*R*np.exp(2j*np.pi*freqs*start)[None,:]
    M = framed_map(lab,native,duration,start_since_origin_ns=start)
    np.testing.assert_allclose(M,R,atol=2e-12)
    d = diagnostics(lab,r,duration,native,common,[1],start_since_origin_ns=start)
    assert d["native"]["worst_final_leakage"] == pytest.approx(1-.95**2)
    assert d["common"]["worst_final_leakage"] == pytest.approx(1-.95**2)
    assert d["native_phases"]["spectator_max_absolute_flip_phase_rad"] == pytest.approx(.27)
    assert d["native_phases"]["spectator_conditional_spread_rad"] == pytest.approx(.07)
    assert d["same_solution_reference_difference"]["global_phase_aligned_operator_norm"] > 1.
    assert not quality(d)


def test_cz_separates_active_local_phase_timing_and_leaky_endpoints():
    pairs = (0,1)
    target = logical_cz(4,pairs)
    def endpoint(conditional, amplitude=1.):
        phases = .71*BITS[:,0]-.22*BITS[:,1]+.15*BITS[:,3]+conditional*BITS[:,0]*BITS[:,1]
        return amplitude*np.exp(1j*phases[:,None])*target

    healthy = endpoint(0.)
    assert cz_indicators(healthy,pairs)["phase_warranted"]
    assert not cz_indicators(healthy,pairs)["timing_warranted"]
    angles = cz_phase_angles(healthy,pairs)
    assert angles == pytest.approx([.71,-.22,0.,0.])
    corrected = framed_map(healthy,[0.]*4,0.,angles)
    assert phase_observables(corrected,target,pairs)["spectator_max_absolute_flip_phase_rad"] == pytest.approx(.15)
    assert cz_indicators(endpoint(.24),pairs)["timing_warranted"]
    leaky = endpoint(.24,.98)
    assert not cz_indicators(leaky,pairs)["timing_warranted"]
    with pytest.raises(ValueError,match="no qualified"):
        cz_phase_angles(leaky,pairs)


def test_timing_moves_later_events_and_midpoint_rebases_the_physical_waveform():
    a = json.loads((PRE / "h12_full_h_followup/registration.json").read_text())["controls"]
    order = {(1,False):0,(1,True):1,(3,False):2,(3,True):3}
    edits = [(8.,[.7,-.2,0.,0.]),(-8.,[0.,0.,.25,.15])]
    native = [2.47,2.14,2.53,2.20]
    n01 = [2.]*4
    choices = [MWChoice(-14.)]*4
    c = motif_controls(a,choices,edits,native,n01,order)
    assert c.end_ns == a["end_ns"]
    assert c.flux[1].start_ns == a["flux"][1]["start_ns"]+8.
    assert c.frames[0] == (a["frames"][0][0]+8.,edits[0][1])
    assert c.frames[2] == (a["frames"][2][0],edits[1][1])
    p = c.microwave[2]
    first = IQPulse(**a["microwave"][0])
    assert p.start_ns == a["microwave"][2]["start_ns"]+8.
    assert p.origin_ns == first.origin_ns
    midpoint = p.start_ns+p.duration_ns/2
    assert (2*np.pi*(p.carrier_GHz-native[p.node])*(midpoint-p.origin_ns)+p.phase_offset
            == pytest.approx(first.phase_offset))
    assert control_spec(c)["microwave_charge_coefficient_GHz"][2]["scale"] == first.scale/2
    assert physical_mw(first,choices[0],native[1],n01[1]).carrier_GHz == p.carrier_GHz
    out = waveform(c)
    assert np.max(np.diff(out["time_ns"])) <= .025+1e-12
    k = np.flatnonzero(out["time_ns"] == c.frames[0][0])[0]
    np.testing.assert_allclose(out["frame_offsets_rad"][k],edits[0][1])
    assert np.max(abs(out["charge_coefficient_GHz"][:,0])) == 0.


def test_state_machine_never_starts_motif_when_diagnostics_or_timing_veto(monkeypatch):
    obj = ArchiveCalibration.__new__(ArchiveCalibration)
    a = json.loads((PRE / "h12_full_h_followup/registration.json").read_text())["controls"]
    obj.archive, obj.native, obj.nominal_n01 = a,[2.47,2.14,2.53,2.20],[2.]*4
    obj.timings, obj.remaining = {9: .003}, lambda: 20.
    events = []
    obj.emit = lambda stage, row: events.append((stage,row))
    obj.microwave = lambda name,base: (MWChoice(-14.),"passed")
    monkeypatch.setattr(obj,"cz",lambda i,p: None)
    assert obj.run_stages().startswith("CZ1: diagnostic")
    assert not events
    monkeypatch.setattr(obj,"cz",lambda i,p: (0.,[0.]*4))
    assert obj.run_stages() == "full motif measured forecast does not fit"
    assert len(events) == 1
    assert events[0][1]["admitted"] is False


def test_pair_comparator_receives_the_same_full_selected_family(monkeypatch):
    obj = ArchiveCalibration.__new__(ArchiveCalibration)
    a = json.loads((PRE / "h12_full_h_followup/registration.json").read_text())["controls"]
    obj.archive, obj.native, obj.nominal_n01 = a,[2.47,2.14,2.53,2.20],[2.]*4
    obj.timings, obj.remaining = {9: .001}, lambda: 1400.
    obj.emit = lambda *args: None
    obj.microwave = lambda name,base: (MWChoice(-14.,1.03,.75),"passed")
    monkeypatch.setattr(obj,"cz",lambda i,p: (0.,[0.]*4))
    received = []

    def evolve(tag,ctx,setting,target,active,arm="full"):
        received.append((arm,ctx))
        d = diagnostics(target,target,0.,[0.]*4,[0.]*4,active)
        return target,d,tag

    monkeypatch.setattr(obj,"evolve",evolve)
    assert obj.run_stages() == "same-controls motif contrast diagnostic only; joint motif convergence not tested"
    assert [arm for arm,_ in received] == ["full","no_parasitic"]
    assert received[0][1] is received[1][1]
    assert obj.motif_result["joint_motif_validated"] is False
