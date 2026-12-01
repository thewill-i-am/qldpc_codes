"""BB8 absolute-clock schedule and full-state chronological propagation."""

from dataclasses import asdict, replace
from itertools import product
import math
import time

import numpy as np

from .bb8_recalibration import physical_mw, MWChoice, phase_observables
from .dynamics import logical_cnot, map_difference, map_metrics
from .fused_charge_propagation import FusedChargeSplit
from .pulse_calibration import CalibrationContext, IQPulse, PlateauFlux
from .stationary_propagation import SegmentContext, StationaryPropagator


BITS = np.array(list(product(range(2), repeat=4)))
PAIRS = ((0, 1), (2, 3))
TERMINALS = ("X0", "D4", "X1", "D5")
MW_NAMES = ("D4_Ry90", "D4_Rx180", "D5_Ry90", "D5_Rx180")
ISO_LIMIT = 1e-9
CLOCK_TOL = 1e-9


def need(condition, message):
    if not condition:
        raise ValueError(message)


def target():
    return logical_cnot(4, 2, 3) @ logical_cnot(4, 0, 1)


def clock_equal(a, b):
    return abs(a-b) <= CLOCK_TOL


def archive_context(best):
    """Deserialize the ML result itself (not an upstream approximate recipe)."""
    mw = [IQPulse(**p) for p in best["microwave"]]
    flux = [PlateauFlux(**p) for p in best["flux"]]
    events = best["events"]
    first, idle, second = events
    lo, hi = first["start_ns"], second["end_ns"]
    frames = [(t, tuple(a)) for t, a in best["frames"]]
    need(len(mw) == 8 and len(flux) == 2 and len(frames) == 4 and
         clock_equal(hi-lo, best["physical_duration_ns"]) and
         all(p.origin_ns == lo for p in mw), "invalid ML pulse counts or origin")
    for i, (event, pair, cz) in enumerate(zip((first, second), PAIRS, flux, strict=True)):
        a, b, c, d = mw[4*i:4*i+4]
        need(tuple(event["physical_pair"]) == tuple(event["local_pair"]) == pair and cz.node == pair[0] and
             all(p.node == pair[1] and p.duration_ns == 80 for p in (a,b,c,d)) and
             (a.angle,b.angle,c.angle,d.angle) == (np.pi/2,np.pi,np.pi/2,np.pi) and
             event["start_ns"] == a.start_ns and event["cz_start_ns"] == cz.start_ns and
             event["cz_end_ns"] == c.start_ns == frames[2*i][0] and event["end_ns"] == frames[2*i+1][0] and
             all(clock_equal(x, y) for x, y in ((a.start_ns+80,b.start_ns), (b.start_ns+80,cz.start_ns),
                (cz.start_ns+cz.duration_ns,c.start_ns), (c.start_ns+80,d.start_ns),
                (d.start_ns+90,event["end_ns"]))), "invalid archived pair chronology")
    need(idle == {"external_slot_local_idle_start_ns": first["end_ns"],
                  "external_slot_local_idle_end_ns": second["start_ns"]} and
         clock_equal(second["start_ns"]-first["end_ns"], 150), "wrong slot idle")
    frames.append((hi, tuple(best["output_calibration_angles_rad"])))
    return CalibrationContext(lo, hi, flux, mw, frames)


def fixed_charge_context(archive, nominal_n01):
    return replace(archive, microwave=[replace(p, scale=p.scale/nominal_n01[p.node]) for p in archive.microwave])


def selected_microwaves(archive, published):
    """Check the published analytic charge drives against the actual deserialized ML pulses."""
    out = published["outcome"]
    native = out["native_h12_full_idle_dressed_frame_GHz"]
    normalizer = published["worker"]["h2_n01"]
    records = out["selected_microwave"]
    need(set(records) == set(MW_NAMES), "expected four Campaign II microwave classes")
    for name, p in zip(MW_NAMES, archive.microwave[0:2]+archive.microwave[4:6], strict=True):
        record = records[name]
        spec = record["controls"]
        held = record["holdouts"]
        want = physical_mw(p, MWChoice(**record["choice"]), native[p.node], normalizer[p.node])
        need(record["passed"] and len(held) == 3 and all(h["quality"] and h["passed"] for h in held) and
             spec["microwave_charge_coefficient_GHz"] == [asdict(want)] and
             spec["start_ns"] == p.start_ns and spec["end_ns"] == p.start_ns+p.duration_ns and
             not spec["frame_events_rad"] and not spec["flux_Phi0"], f"invalid selected-control receipt: {name}")
    return records


def assemble(archive, published, replacements):
    """Replace both CZs; shift only downstream starts, carrying the fixed phase ledger.

    A replacement is (analytic pulse at arbitrary start, two active Z angles).
    Non-CZ and final frame events retain their angles and are moved with the clock.
    """
    need(len(replacements) == 2, "one waveform per intended pair is required")
    records = selected_microwaves(archive, published)
    out = published["outcome"]
    native = out["native_h12_full_idle_dressed_frame_GHz"]
    normalizer = published["worker"]["h2_n01"]
    flux, mw, frames = [], [], []
    now = archive.start_ns
    gap = archive.microwave[4].start_ns-archive.frames[1][0]
    for i, ((wave, angles), pair) in enumerate(zip(replacements, PAIRS, strict=True)):
        need(wave.node == pair[0] and math.isfinite(wave.duration_ns) and wave.duration_ns > 0 and
             len(angles) == 2 and np.isfinite(angles).all(), "invalid pair CZ or nonlocal fit")
        for j, p in enumerate(archive.microwave[i*4:i*4+4]):
            if j == 2:
                pulse = replace(wave, start_ns=now)
                flux.append(pulse)
                now += pulse.duration_ns
                z = [0.]*4
                for axis, angle in zip(pair, angles, strict=True):
                    z[axis] = angle
                frames.append((now, tuple(z)))
            name = MW_NAMES[2*i+j%2]
            # Midpoint anchor is Campaign II's deterministic law, not a new fit.
            mw.append(physical_mw(replace(p, start_ns=now), MWChoice(**records[name]["choice"]),
                                  native[p.node], normalizer[p.node]))
            now += p.duration_ns
        settle = archive.frames[2*i+1][0]-(p.start_ns+p.duration_ns)
        now += settle
        frames.append((now, archive.frames[2*i+1][1]))
        if i == 0:
            now += gap
    frames.append((now, archive.frames[-1][1]))
    return CalibrationContext(archive.start_ns, now, flux, mw, frames)


def offsets_through(context, at_ns):
    angle = np.zeros(4)
    for t, a in context.frames:
        if t <= at_ns:
            angle += a
    return angle


def phase(frequency, t, origin, offset):
    return np.exp(1j*(BITS @ (2*np.pi*(t-origin)*np.asarray(frequency)-offset)))


def project(raw, frequency, end_ns, origin, end_offsets, *, start_ns=None, start_offsets=None):
    """D(end) raw D(start)^*; compatible intermediate reference changes telescope."""
    M = phase(frequency, end_ns, origin, end_offsets)[:, None]*raw
    if start_ns is not None:
        M = M*phase(frequency, start_ns, origin, start_offsets).conj()[None, :]
    return M


def projected_product(local_maps):
    """Chronological product of unrenormalized same-frame logical contractions."""
    M = np.eye(16, dtype=complex)
    for local in local_maps:
        local = np.asarray(local)
        need(local.shape == (16,16) and np.isfinite(local).all() and
             np.linalg.norm(local, 2) <= 1+ISO_LIMIT, "invalid local computational contraction")
        M = local @ M
    return M


def return_witness(before, after):
    """A contraction product after a cut cannot increase survival on any input."""
    g0, g1 = (m.conj().T @ m for m in (before, after))
    spectrum, vectors = np.linalg.eigh(g1-g0)
    psi = vectors[:, -1]
    a, b = (float(np.linalg.norm(m @ psi)) for m in (before, after))
    return dict(maximum_survival_gain=float(spectrum[-1]),
                witness_probability_before=a*a, witness_probability_after=b*b,
                operator_norm_lower_bound_any_projected_continuation=max(0., b-a),
                witness=dict(real=psi.real.tolist(), imag=psi.imag.tolist()))


def compare(a, b, ideal):
    difference = map_difference(a, b)
    difference["scope"] = "One Hilbert–Schmidt global phase aligned; interpretation depends on map provenance"
    return dict(map_difference=difference, reference=map_metrics(a, ideal), projection=map_metrics(b, ideal))


def chronological(system, V, context, dt_ns, frequencies, settings, emit, guard):
    """Run all sixteen columns; projection is used only for readout.

    The clock is split at control knots. The callback enforces measured budgets
    before every stationary solve and/or split fallback; it may raise to stop.
    """
    need(system.nodes == 4 and V.shape == (system.dimension, 16) and 0 < dt_ns < math.inf and
         np.isfinite(V).all() and np.linalg.norm(V.conj().T@V-np.eye(16), 2) <= ISO_LIMIT,
         "invalid full-state inputs")
    stat, split = StationaryPropagator(system, settings), FusedChargeSplit(system)
    W = V.copy()
    bounds = context.boundaries()
    U = target()
    rows = []
    for i, (lo, hi) in enumerate(zip(bounds, bounds[1:]), 1):
        t0 = time.monotonic()
        offset = offsets_through(context, lo)
        setting = stat.constant_flux(context, lo, hi)
        detail, updated, steps = None, None, 0
        if setting is not None:
            guard(lo, hi, "stationary", 0)
            updated, _, detail = stat.constant_step(W, setting, hi-lo, V, [])
        if updated is None:
            steps = math.ceil((hi-lo)/dt_ns)
            guard(lo, hi, "split", steps)
            # Using SegmentContext leaves the absolute IQ carrier and the
            # detuning midpoint clock untouched. Frame events never rotate W.
            sub = SegmentContext(lo, hi, context.flux, context.microwave, [(lo, offset)])
            evolved = split.evolve(sub, dt_ns, embedding=W)
            updated, steps = evolved["final_states"], evolved["steps"]
        W = updated
        iso = float(np.linalg.norm(W.conj().T@W-np.eye(16), 2)) if np.isfinite(W).all() else math.inf
        need(iso <= ISO_LIMIT, f"isometry guard failed at {hi} ns: {iso}")
        end_offset = offsets_through(context, hi)
        raw = V.conj().T @ W
        frames = {key: project(raw, freq, hi, context.start_ns, end_offset) for key, freq in frequencies.items()}
        row = dict(interval=i, start_ns=lo, end_ns=hi, input_offsets_rad=offset.tolist(),
                   output_offsets_rad=end_offset.tolist(), split_steps=steps, stationary=detail,
                   seconds=time.monotonic()-t0, isometry_defect=iso,
                   leakage={k: v for k,v in map_metrics(raw, U).items() if k.endswith("_leakage")})
        emit(row, dict(states=W, embedding=V, raw_map=raw, bits=BITS, target=U,
                       endpoint_ns=hi, frame_offsets_rad=end_offset,
                       **{f"{key}_map": matrix for key, matrix in frames.items()}))
        rows.append(row)
    return dict(duration_ns=context.end_ns-context.start_ns, endpoint_ns=context.end_ns,
                max_isometry_defect=max(r["isometry_defect"] for r in rows),
                stationary_error_estimate_sum=sum((r["stationary"] or {}).get("computed_state_error_estimate", 0.) for r in rows),
                metrics={key: map_metrics(m, U) for key, m in frames.items()},
                phases={key: [phase_observables(m, U, pair) for pair in PAIRS] for key, m in frames.items()},
                boundaries=rows)
