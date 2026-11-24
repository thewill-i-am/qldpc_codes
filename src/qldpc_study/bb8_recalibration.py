"""Staged *full-arm* warm start for the archived BB8 h12 two-CNOT motif."""

from dataclasses import asdict, dataclass, replace
from itertools import product
import math
import time

import numpy as np

from .dynamics import logical_cnot, logical_cz, logical_rotation, map_difference, map_metrics
from .fused_charge_propagation import FusedChargeSplit
from .hamiltonian import TransmonSystem
from .pulse_calibration import CalibrationContext, IQPulse, PlateauFlux
from .stationary_propagation import SegmentContext, StationaryPropagator


FAMILY = "h12_p3_recalibrated_full_selected_v1"
PAIRS = ((0, 1), (2, 3))
BITS = np.asarray(list(product(range(2), repeat=4)))
BASE = (5, .025)
HOLDOUTS = ((5, .0125), (7, .025), (7, .0125))
CZ_BASE, CZ_CHECK = (7, .025), (9, .0125)
PLAN = {
    "mw_order": ["D4_Ry90", "D4_Rx180", "D5_Ry90", "D5_Rx180"],
    "carrier_shift_bounds_MHz": [-25, 25], "carrier_offsets_from_idle_seed_MHz": [0, -1, 1],
    "scale_factor_bounds": [.94, 1.06], "scale_factor_trials": [.97, 1.03],
    "drag_delta_bounds_ns": [-1, 1], "drag_delta_trials_ns": [-.75, .75],
    "cz_hold_offsets_ns": [-8, 8], "cz_local_phase_bounds_rad": [-math.pi, math.pi],
    "cz_timing_requires_worst_leakage_at_most": .003, "cz_timing_requires_basis_return_at_least": .995,
    "cz_entangling_error_max_rad": .10, "overlap_min": .99, "leakage_max": .001,
    "spectator_conditional_spread_max_rad": .10, "working_isometry_max": 1e-9,
    "selection_min_overlap_improvement": 2e-5, "validation_map_norm_max": 2e-4,
    "validation_leakage_movement_max": 2e-5, "primary_levels_dt_ns": BASE,
    "local_holdout_levels_dt_ns": HOLDOUTS, "cz_primary_levels_dt_ns": CZ_BASE,
    "cz_check_levels_dt_ns": CZ_CHECK, "motif_levels_dt_ns": CZ_CHECK,
    "charge_cutoff": 22, "max_new_mw_trials": 28, "max_mw_holdouts": 12,
    "max_cz_propagations": 8, "max_full_motif_primary_arms": 2,
    "max_propagations": 50, "max_attempts": 1,
    "forecast_safety_factor": 1.50, "mw_holdout_wall_floor_seconds": 180,
    "motif_stationary_allowance_seconds": 150, "deadline_guard_seconds": 12,
}


class BudgetStop(RuntimeError):
    """Current stage cannot fit without spending its held-out allocation."""


@dataclass(frozen=True)
class MWChoice:
    carrier_shift_MHz: float
    scale_factor: float = 1.
    drag_delta_ns: float = 0.


def choose_mw(base, f_native, evaluate):
    """One coordinate at a time, retaining the incumbent and never rerunning it."""
    seed = 1000*(f_native-base.carrier_GHz)
    incumbent = None
    for name, centers, bounds in (
        ("carrier_shift_MHz", [seed+d for d in PLAN["carrier_offsets_from_idle_seed_MHz"]],
         PLAN["carrier_shift_bounds_MHz"]),
        ("scale_factor", PLAN["scale_factor_trials"], PLAN["scale_factor_bounds"]),
        ("drag_delta_ns", PLAN["drag_delta_trials_ns"], PLAN["drag_delta_bounds_ns"]),
    ):
        prior = incumbent
        for value in dict.fromkeys(float(np.clip(v, *bounds)) for v in centers):
            if name == "carrier_shift_MHz" and abs(value) < 1e-10:
                continue  # never repropagate the archived fixed carrier point
            choice = MWChoice(value) if prior is None else replace(prior[0], **{name: value})
            if prior is not None and choice == prior[0]:
                continue
            metrics = evaluate(name, choice)
            score = metrics["average_target_overlap"]
            if max(metrics["average_final_leakage"], metrics["worst_final_leakage"]) > PLAN["leakage_max"]:
                continue
            # Compare with the pre-stage incumbent, not the previous sibling;
            # within the eligible siblings pick the maximum (first exact tie).
            eligible = prior is None or score > prior[1]+PLAN["selection_min_overlap_improvement"]
            if eligible and (incumbent is None or score > incumbent[1]):
                incumbent = choice, score
        if incumbent is None:
            break
    return incumbent[0] if incumbent is not None else None


def physical_mw(base, choice, f_native, normalizer):
    """Return a pulse whose value is the coefficient of n_i (GHz).

    A carrier trial anchors its phase at the pulse midpoint to the same idle
    reference. The deterministic phase term is not a second fit coordinate.
    """
    carrier = base.carrier_GHz + choice.carrier_shift_MHz/1000
    midpoint = base.start_ns + base.duration_ns/2
    return replace(base, carrier_GHz=carrier, scale=base.scale*choice.scale_factor/normalizer,
                   drag_ns=base.drag_ns+choice.drag_delta_ns,
                   phase_offset=base.phase_offset-2*np.pi*(carrier-f_native)*(midpoint-base.origin_ns))


def framed_map(raw, frequency, elapsed_ns, offsets=None, *, start_since_origin_ns=0.):
    offsets = np.zeros(4) if offsets is None else np.asarray(offsets)
    rate = 2*np.pi*(BITS@np.asarray(frequency))
    return (np.exp(1j*(rate*(elapsed_ns+start_since_origin_ns)-BITS@offsets))[:, None]*raw*
            np.exp(-1j*rate*start_since_origin_ns)[None, :])


def wrapped(value):
    return float(np.angle(np.exp(1j*value)))


def phase_observables(M, target, active):
    """Idle-labeled ideal-relative phases; pair contrasts remove single Zs."""
    diagonal = np.diag(target.conj().T@M)
    phases = np.angle(diagonal)
    defined = bool(min(abs(diagonal)) >= .5)
    singles, contrasts = {}, {}
    for a in range(4):
        zero = np.flatnonzero(BITS[:, a] == 0)
        singles[str(a)] = [wrapped(phases[i+2**(3-a)]-phases[i]) for i in zero]
        for b in range(a+1, 4):
            u, v = 2**(3-a), 2**(3-b)
            zero2 = np.flatnonzero((BITS[:, a] == 0) & (BITS[:, b] == 0))
            contrasts[f"{a}-{b}"] = [wrapped(phases[i+u+v]-phases[i+u]-phases[i+v]+phases[i]) for i in zero2]
    spectator = [k for k in range(4) if k not in active]
    spread = max((abs(wrapped(a-b)) for k in spectator for a in singles[str(k)]
                  for b in singles[str(k)]), default=0.)
    return dict(phase_qualified=defined, min_ideal_relative_diagonal=float(min(abs(diagonal))),
                single_flip_phase_rad=singles, conditional_pair_error_rad=contrasts,
                spectator_conditional_spread_rad=spread,
                spectator_max_absolute_flip_phase_rad=max((abs(a) for k in spectator for a in singles[str(k)]), default=0.),
                phase_free_basis_return=float(np.mean(abs(diagonal)**2)))


def diagnostics(raw, target, duration, native, common, active, offsets=None, start_since_origin_ns=0.):
    A, B = (framed_map(raw, f, duration, offsets, start_since_origin_ns=start_since_origin_ns)
            for f in (native, common))
    return dict(native=map_metrics(A, target), common=map_metrics(B, target),
                native_phases=phase_observables(A, target, active),
                common_phases=phase_observables(B, target, active),
                same_solution_reference_difference=map_difference(B, A),
                native_minus_common_frame_phase_wrapped_rad=[wrapped(x) for x in
                    2*np.pi*duration*(np.asarray(native)-np.asarray(common))])


def quality(diagnostic):
    m, p = diagnostic["native"], diagnostic["native_phases"]
    return (m["average_target_overlap"] >= PLAN["overlap_min"] and
            max(m["average_final_leakage"], m["worst_final_leakage"]) <= PLAN["leakage_max"] and
            p["phase_qualified"] and
            p["spectator_conditional_spread_rad"] <= PLAN["spectator_conditional_spread_max_rad"])


def numerical_check(prior, checked, target):
    diff = map_difference(prior, checked)
    a, b = (map_metrics(x, target) for x in (prior, checked))
    movement = max(abs(a[k]-b[k]) for k in ("average_final_leakage", "worst_final_leakage"))
    return dict(**diff, leakage_movement_abs_max=movement,
                passed=diff["global_phase_aligned_operator_norm"] <= PLAN["validation_map_norm_max"] and
                       movement <= PLAN["validation_leakage_movement_max"])


def cz_indicators(raw, pair):
    p = phase_observables(raw, logical_cz(4, pair), pair)
    leakage = map_metrics(raw, logical_cz(4, pair))["worst_final_leakage"]
    err = max(abs(a) for a in p["conditional_pair_error_rad"][f"{pair[0]}-{pair[1]}"])
    healthy = p["phase_qualified"] and p["phase_free_basis_return"] >= PLAN["cz_timing_requires_basis_return_at_least"]
    return dict(worst_leakage=leakage, phase_free_basis_return=p["phase_free_basis_return"],
                active_pair_error_max_rad=err,
                timing_warranted=healthy and leakage <= PLAN["cz_timing_requires_worst_leakage_at_most"] and
                    err > PLAN["cz_entangling_error_max_rad"],
                phase_warranted=healthy and leakage <= PLAN["leakage_max"] and
                    err <= PLAN["cz_entangling_error_max_rad"])


def cz_phase_angles(M, pair):
    """Fit only the two active local references; all spectator phases remain."""
    if not cz_indicators(M, pair)["phase_warranted"]:
        raise ValueError("CZ has no qualified phase-only correction")
    p = phase_observables(M, logical_cz(4, pair), pair)
    return [float(np.angle(np.mean(np.exp(1j*np.asarray(p["single_flip_phase_rad"][str(i)])))))
            if i in pair else 0. for i in range(4)]


def motif_controls(archive, choices, cz_edits, native, nominal_n01, order):
    """Assemble selected controls once; keep relative ordering and the 540 ns origin."""
    flux = [PlateauFlux(**p) for p in archive["flux"]]
    cz_ends = [p.start_ns+p.duration_ns for p in flux]
    def shift(t):
        return t+sum(d for end,(d,_) in zip(cz_ends,cz_edits) if t >= end-1e-9)
    def assemble_mw(p):
        i = order[(p.node, p.angle > 2.)]
        return physical_mw(replace(p, start_ns=shift(p.start_ns)), choices[i], native[p.node], nominal_n01[p.node])
    frames = [(shift(t), next((angles for end,(_,angles) in zip(cz_ends,cz_edits) if abs(t-end)<1e-9), a))
              for t,a in archive["frames"]]
    frames.append((shift(archive["end_ns"]), archive["output_calibration_angles_rad"]))
    return CalibrationContext(archive["start_ns"], shift(archive["end_ns"]),
        [replace(p,start_ns=shift(p.start_ns),hold_ns=p.hold_ns+d) for p,(d,_) in zip(flux,cz_edits)],
        [assemble_mw(IQPulse(**p)) for p in archive["microwave"]], frames)


def control_spec(context):
    return dict(family=FAMILY, microwave_charge_coefficient_GHz=[asdict(p) for p in context.microwave],
                flux_Phi0=[asdict(p) for p in context.flux], frame_events_rad=context.frames,
                start_ns=context.start_ns, end_ns=context.end_ns)


def waveform(context, max_dt_ns=.025):
    """Sample the recorded analytic control, with independent frame-event knots."""
    times = np.unique(np.r_[np.linspace(context.start_ns, context.end_ns,
        math.ceil((context.end_ns-context.start_ns)/max_dt_ns)+1), context.boundaries()])
    iq, flux, frames = (np.zeros((len(times), 4)) for _ in range(3))
    for t,a in context.frames:
        frames[times >= t] += a
    for pulse in context.microwave:
        idx = np.flatnonzero((times > pulse.start_ns) & (times < pulse.start_ns+pulse.duration_ns))
        iq[idx,pulse.node] += [pulse.value(times[i], frames[i,pulse.node]) for i in idx]
    for pulse in context.flux:
        idx = np.flatnonzero((times > pulse.start_ns) & (times < pulse.start_ns+pulse.duration_ns))
        flux[idx,pulse.node] += [pulse.value(times[i]) for i in idx]
    return dict(time_ns=times, charge_coefficient_GHz=iq, flux_Phi0=flux, frame_offsets_rad=frames)


class ArchiveCalibration:
    """Finite stage machine. Only this class propagates; emit() checkpoints every trial."""

    def __init__(self, C, EJ, archive, common, nominal_n01, settings, emit, remaining):
        self.C, self.EJ, self.archive = C, EJ, archive
        self.common, self.nominal_n01 = common, nominal_n01
        self.settings, self.emit, self.remaining = settings, emit, remaining
        self.systems, self.timings, self.count = {}, {}, 0
        self.selected, self.cz_selected, self.motif_result = {}, {}, None
        self.reserve = PLAN["mw_holdout_wall_floor_seconds"]
        system = self.system(BASE[0], "full")[0]
        energies = system.computational_embedding()["energies_GHz"]
        self.native = (energies[[8,4,2,1]]-energies[0]).tolist()

    def system(self, level, arm):
        key = (level,arm)
        if key not in self.systems:
            if arm not in ("full", "no_parasitic"):
                raise ValueError("unregistered arm")
            sys = TransmonSystem(self.C, self.EJ, level, PLAN["charge_cutoff"],
                pair_mask=None if arm == "full" else PAIRS)
            self.systems[key] = sys, FusedChargeSplit(sys), StationaryPropagator(sys,self.settings)
        return self.systems[key]

    def seconds_per_step(self, L):
        if L in self.timings:
            return self.timings[L]
        if not self.timings:
            return .01*(L/5)**4
        level = min(self.timings, key=lambda i: abs(i-L))
        return self.timings[level]*max(1., (L/level)**4)

    def fits(self, seconds, reserve=0.):
        return PLAN["forecast_safety_factor"]*seconds+reserve+PLAN["deadline_guard_seconds"] < self.remaining()

    def evolve(self, tag, context, numerics, target, active, arm="full", reserve=0., metadata=None):
        L, dt = numerics
        if not self.fits(80/dt*self.seconds_per_step(L), reserve):
            raise BudgetStop(f"{tag}: no measured time for a trial and the registered reserve")
        if self.count >= PLAN["max_propagations"]:
            raise ValueError("trial cap reached")
        self.count += 1
        t0 = time.monotonic()
        system, split, stat = self.system(L, arm)
        dressed = system.computational_embedding()
        V, W = dressed["embedding"], dressed["embedding"].copy()
        offsets = np.zeros(4)
        pulses = [replace(p,scale=p.scale*system.modes[p.node].charge[0,1]) for p in context.microwave]
        c = replace(context,microwave=pulses)
        bounds = c.boundaries()
        details = []
        for lo,hi in zip(bounds,bounds[1:]):
            for t,a in c.frames:
                if lo == t:
                    offsets += a
            flux = stat.constant_flux(c, lo, hi)
            started = time.monotonic()
            result, acc = None, None
            if flux is not None:
                result,_,acc = stat.constant_step(W, flux, hi-lo, V, [])
            steps = 0
            if result is None:
                if not self.fits((hi-lo)/dt*self.seconds_per_step(L), reserve):
                    self.emit(f"{tag}-interrupted",dict(start_ns=lo,end_ns=hi,acceleration=acc,completed_intervals=details))
                    raise BudgetStop(f"{tag}: remaining unaccelerated segment exceeds budget")
                sub = SegmentContext(lo, hi, c.flux, pulses,
                    [(lo, offsets.copy())])
                tick = time.monotonic()
                out = split.evolve(sub, dt, embedding=W)
                result,steps = out["final_states"],out["steps"]
                self.timings[L] = max(self.timings.get(L,0.),(time.monotonic()-tick)/steps)
            W = result
            defect = float(np.linalg.norm(W.conj().T@W-np.eye(16),2))
            if not np.isfinite(W).all() or defect > PLAN["working_isometry_max"]:
                raise ValueError(f"{tag}: full-state isometry check failed")
            leakage = map_metrics(V.conj().T@W, np.eye(16))
            details.append(dict(start_ns=lo,end_ns=hi,seconds=time.monotonic()-started,steps=steps,
                constant_H=acc,isometry_defect=defect,average_leakage=leakage["average_final_leakage"],
                worst_leakage=leakage["worst_final_leakage"]))
        for t,a in c.frames:
            if c.end_ns == t:
                offsets += a
        raw = V.conj().T@W
        duration = c.end_ns-c.start_ns
        since_origin = c.start_ns-self.archive["start_ns"]
        native = framed_map(raw,self.native,duration,offsets,start_since_origin_ns=since_origin)
        d = diagnostics(raw,target,duration,self.native,self.common,active,offsets,since_origin)
        row = dict(tag=tag, arm=arm, levels=L, cutoff=PLAN["charge_cutoff"],dt_ns=dt,
            seconds=time.monotonic()-t0,assignment_weight=dressed["minimum_assignment_weight"],
            controls=control_spec(context), intervals=details, metrics=d, metadata=metadata)
        self.emit(tag,row,dict(raw_map=raw,native_map=native,target=target))
        return native,d,tag

    def microwave(self, name, base):
        node = base.node
        target = logical_rotation(4,node,base.angle,"y" if base.angle < 2. else "x")
        def context(choice):
            return CalibrationContext(base.start_ns,base.start_ns+base.duration_ns,
                microwave=[physical_mw(base,choice,self.native[node],self.nominal_n01[node])])
        trials = {}
        def evaluate(factor, choice):
            reserve = max(self.reserve, PLAN["forecast_safety_factor"]*sum(
                base.duration_ns/dt*self.seconds_per_step(L) for L,dt in HOLDOUTS))
            trials[choice] = self.evolve(f"{name}-trial-{len(trials)+1}", context(choice), BASE,
                target,[node],reserve=reserve,metadata=dict(factor=factor,choice=asdict(choice),
                                                           validation_reserve_seconds=reserve))
            return trials[choice][1]["native"]
        choice = choose_mw(base,self.native[node],evaluate)
        if choice is None:
            return None, "no_leakage_feasible_microwave_candidate"
        M, d, tag = trials[choice]
        checks = []
        selected = self.selected[name] = dict(choice=asdict(choice), primary=tag, primary_metrics=d,
            controls=control_spec(context(choice)),holdouts=checks, passed=False)
        self.emit(f"{name}-frozen",selected,waveform(context(choice)))
        # All holdouts test the exact frozen winner; never feed back into selection.
        for i, setting in enumerate(HOLDOUTS):
            B, diag, label = self.evolve(f"{name}-validation-{i+1}",context(choice),setting,target,[node])
            checks.append(dict(trial=label, quality=quality(diag), **numerical_check(M,B,target)))
        selected["passed"] = quality(d) and all(c["quality"] and c["passed"] for c in checks)
        self.emit(f"{name}-decision",selected)
        return (choice,"passed") if selected["passed"] else (None,"microwave_gate_or_numerical_validation_failed")

    def cz(self, i, original):
        pair = PAIRS[i]
        name = f"CZ{i+1}"
        target = logical_cz(4,pair)
        def context(delta):
            p = replace(original,hold_ns=original.hold_ns+delta)
            return CalibrationContext(p.start_ns,p.start_ns+p.duration_ns,flux=[p])
        def run(label,delta,setting,reserve=0.):
            M,d,t = self.evolve(f"{name}-{label}",context(delta),setting,target,pair,reserve=reserve,
                               metadata=dict(hold_delta_ns=delta))
            return M,t,cz_indicators(M,pair)
        M,tag,initial = run("diagnostic",0.,CZ_BASE)
        delta, chosen = 0., initial
        tried = []
        if initial["timing_warranted"]:
            for i,change in enumerate(PLAN["cz_hold_offsets_ns"]):
                B,lab,q = run(f"timing-{i+1}",change,CZ_BASE,reserve=self.reserve)
                tried.append(dict(trial=lab,hold_delta_ns=change,**q))
                if q["phase_warranted"] and (not chosen["phase_warranted"] or
                        q["active_pair_error_max_rad"] < chosen["active_pair_error_max_rad"]):
                    M,tag,delta,chosen = B,lab,change,q
        angles = cz_phase_angles(M,pair) if chosen["phase_warranted"] else None
        decision = self.cz_selected[name] = dict(initial=initial,timing_trials=tried,selected=tag,
            hold_delta_ns=delta, phase_angles_rad=angles, passed=False)
        self.emit(f"{name}-frozen",decision,waveform(context(delta)))
        B,lab,q = run("validation",delta,CZ_CHECK)
        decision["validation"] = dict(trial=lab,**q,**numerical_check(M,B,target))
        def phased_ok(X):
            P = framed_map(X,[0.]*4,0.,angles)
            return quality(dict(native=map_metrics(P,target),native_phases=phase_observables(P,target,pair)))
        decision["passed"] = bool(angles is not None and q["phase_warranted"] and
            decision["validation"]["passed"] and phased_ok(M) and phased_ok(B))
        self.emit(f"{name}-decision",decision)
        return (delta,angles) if decision["passed"] else None

    def run(self):
        stop = "no_motif"
        try:
            stop = self.run_stages()
        except BudgetStop as exc:
            stop = str(exc)
        return dict(family=FAMILY, stop=stop, propagation_count=self.count,
                    selected_microwave=self.selected, cz=self.cz_selected, motif=self.motif_result,
                    native_h12_full_idle_dressed_frame_GHz=self.native, archived_frame_GHz=self.common,
                    measured_split_seconds_per_step=self.timings)

    def run_stages(self):
        choices = []
        order = {(1,False):0,(1,True):1,(3,False):2,(3,True):3}
        first = [next(IQPulse(**p) for p in self.archive["microwave"] if order[(p["node"],p["angle"]>2.)]==i)
                 for i in range(4)]
        for name,base in zip(PLAN["mw_order"],first):
            choice, status = self.microwave(name,base)
            if choice is None:
                return f"{name}: {status}"
            choices.append(choice)
        cz_edits = []
        for i,p in enumerate(self.archive["flux"]):
            edit = self.cz(i,PlateauFlux(**p))
            if edit is None:
                return f"CZ{i+1}: diagnostic or validation gate failed; motif withheld"
            cz_edits.append(edit)
        ctx = motif_controls(self.archive,choices,cz_edits,self.native,self.nominal_n01,order)
        L,dt = CZ_CHECK
        driven = sum(p.duration_ns for p in ctx.microwave)+sum(2*p.ramp_ns for p in ctx.flux)
        forecast = driven/dt*self.seconds_per_step(L)+PLAN["motif_stationary_allowance_seconds"]
        admitted = L in self.timings and self.fits(forecast)
        self.emit("motif-admission",dict(measured_driven_seconds_per_step=self.timings.get(L),
            driven_and_ramp_ns=driven, forecast_seconds=PLAN["forecast_safety_factor"]*forecast,
            remaining_wall_seconds=self.remaining(), admitted=admitted))
        if not admitted:
            return "full motif measured forecast does not fit"
        spec = control_spec(ctx)
        self.emit("motif-frozen",spec,waveform(ctx))
        target = logical_cnot(4,2,3)@logical_cnot(4,0,1)
        full,d,_ = self.evolve("motif-full",ctx,CZ_CHECK,target,range(4))
        self.motif_result = dict(full=d, pair=None, joint_motif_validated=False)
        if not quality(d) or not self.fits(forecast):
            return "full motif diagnostic only; gate or pair-time admission failed"
        # The exact same immutable control spec and full-arm frequency frame go to the comparator.
        other,diff,_ = self.evolve("motif-no_parasitic",ctx,CZ_CHECK,target,range(4),arm="no_parasitic")
        self.motif_result["pair"] = dict(metrics=diff, difference=map_difference(full,other))
        return "same-controls motif contrast diagnostic only; joint motif convergence not tested"
