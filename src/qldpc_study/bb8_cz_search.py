"""Bounded BB8 Campaign III standalone full-H CZ search.

Frequencies are H/h in GHz; times are ns. A projected screen reuses the
complete retained spectrum, not a reduced state model. Finalists always use
explicit state propagation through both ramps and the complete plateau.
"""

from collections import OrderedDict
from dataclasses import asdict, dataclass, replace
import hashlib
import json
import math
import time

import numpy as np
from scipy.linalg import eigh
from scipy.optimize import brentq

from .bb8_recalibration import BITS, diagnostics, framed_map
from .dynamics import logical_cz, map_difference, map_metrics
from .fused_charge_propagation import FusedChargeSplit
from .hamiltonian import TransmonSystem
from .pulse_calibration import PlateauFlux
from .stationary_propagation import SegmentContext


FAMILY = "h12_p3_cz_flux_search_v1"
PAIRS = ((0, 1), (2, 3))
PLAN = {
    "levels_and_dt_ns": {"benchmark": [[5, .1], [7, .05], [9, .025]],
                         "screen": [5, .1], "promotion": [7, .05], "finalist": [9, .025]},
    "charge_cutoff": 22, "maximum_attempts": 1, "maximum_active_seconds": 3600,
    "stage_deadlines_from_launch_s": {"benchmark": 200, "screen": 1250, "promotion": 2200, "finalist": 3580},
    "max_jobs": {"benchmark": 3, "screen": 32, "promotion": 12, "finalist": 6},
    "crossing_detuning_delta_MHz": [0, 4, 8, 12, 20, 32, 50, 70, 100, -3, -6, -9],
    # (energy change from archive, time of EACH edge, edge shape); interleave pairs.
    "screen_recipes": [[4, 40, "sin2"], [0, 60, "sin2"], [8, 60, "sin2"],
                       [12, 40, "sin2"], [20, 60, "sin2"], [-3, 80, "sin2"],
                       [0, 80, "quintic"], [8, 100, "quintic"], [32, 80, "sin2"],
                       [-6, 100, "sin2"], [4, 120, "quintic"], [50, 100, "sin2"],
                       [-9, 120, "sin2"], [70, 100, "quintic"], [100, 80, "sin2"],
                       [12, 120, "sin2"]],
    "hold_ns_max": 1200, "screen_increment_ns": .5, "promotion_increment_ns": 1.,
    "fine_step_ns": .05, "fine_window_ns": 1., "fine_seeds_per_scan": 12, "seed_separation_ns": 3.,
    "max_promoted_edge_families_per_pair": 6, "max_finalists_per_pair": 3,
    "gate": {"isometry": 1e-9, "overlap": .99, "leakage": .001},
    "parity_off_block_fro_limit_GHz": 1e-10, "plateau_state_error_limit": 1e-6,
    "row_check_limit": 5e-10, "forecast_multiplier": 1.5, "budget_guard_seconds": 12,
    "phase_fit_nodes": "active pair only; one fit on L7 selection, frozen before L9",
    "fallback": "If row verification fails, use explicit three-segment full-H runs on a finite 3-point hold grid.",
    "fallback_hold_fractions": [.5, 1., 1.5],
}


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


@dataclass
class ShapedFlux(PlateauFlux):
    """Symmetric flux edge, with the same knots and stationary physics as PlateauFlux."""
    shape: str = "sin2"

    def __post_init__(self):
        if (self.shape not in ("sin2", "quintic") or not 0 <= self.amplitude <= .3 or
                not self.ramp_ns > 0 or not self.hold_ns >= 0 or
                not math.isfinite(self.start_ns + self.duration_ns)):
            raise ValueError("invalid registered flux pulse")

    def value(self, t):
        if self.shape == "sin2":
            return super().value(t)
        u = min(t-self.start_ns, self.start_ns+self.duration_ns-t)/self.ramp_ns
        if u <= 0:
            return 0.
        if u >= 1:
            return self.amplitude
        return self.amplitude*u**3*(10+u*(-15+6*u))


def local_amplitude_grid(C, EJ, archive, limits):
    """Solve the local |20>-|11> change, in energy, before driven work."""
    system = TransmonSystem(C, EJ, 15, PLAN["charge_cutoff"])
    grids = []
    for pair, old in zip(PAIRS, archive["flux"], strict=True):
        node, data = pair
        if node != old["node"] or not limits[0] <= old["amplitude"] <= limits[1]:
            raise ValueError("archived CZ pulse mismatch")
        def detuning(a):
            en = system.modes[node].spectrum(a)[0]
            return en[2]-en[1]-system.modes[data].energies[1]
        seed = old["amplitude"]
        ref = detuning(seed)
        grid = {}
        for delta in PLAN["crossing_detuning_delta_MHz"]:
            a = seed if delta == 0 else brentq(lambda a: detuning(a)-ref-delta/1000, *limits, xtol=1e-14)
            grid[str(delta)] = {"amplitude_Phi0": a, "local_20_minus_11_MHz": 1000*detuning(a)}
        grids.append(dict(pair=list(pair), archived=old, energy_grid=grid))
    return grids


class Registry:
    """Unique attempted dynamics; role/parent provenance is recorded but not identity."""

    def __init__(self, model, archived, emit):
        self.model = model
        self.archive = {self.key(spec) for spec in archived}
        self.claimed = set()
        self.emit = emit

    def key(self, spec):
        # Deliberately excludes evaluator name, target frame and selection phases.
        return digest(dict(model=self.model, dynamics=spec))

    def claim(self, spec, role, parent=None):
        key = self.key(spec)
        if key in self.archive or key in self.claimed:
            return None
        self.claimed.add(key)
        self.emit("claim-"+key, dict(candidate_digest=key, role=role, parent=parent, dynamics=spec))
        return key


class PlateauSpectrum:
    """Complete real eigenspectrum in global charge-parity blocks.

    Only roundoff-sized off-block entries may be separated; both blocks are
    kept. Residual and orthogonality receipts are evaluated at construction.
    """

    def __init__(self, system, flux):
        started = time.monotonic()
        H = system.sparse_hamiltonian(flux)
        parity = np.indices(system.dimensions).sum(axis=0).ravel() % 2
        coo = H.tocoo()
        off = float(np.linalg.norm(coo.data[parity[coo.row] != parity[coo.col]]))
        if off > PLAN["parity_off_block_fro_limit_GHz"]:
            raise ArithmeticError(f"global parity is not invariant: {off}")
        self.blocks = []
        residual, orth = 0., 0.
        center = float(H.diagonal().mean())
        self.center = center
        for sector in (0, 1):
            indices = np.flatnonzero(parity == sector)
            block = H[indices][:, indices]
            dense = block.toarray()
            dense.flat[::len(indices)+1] -= center
            e, Q = eigh(dense, overwrite_a=True, check_finite=False, driver="evd")
            residual += float(np.linalg.norm(block@Q-Q*(e+center), 'fro'))
            orth += float(np.linalg.norm(Q.T@Q-np.eye(len(e)), 'fro'))
            self.blocks.append((indices, e, Q))
        self.receipt = dict(dimension=system.dimension, block_dimensions=[len(b[0]) for b in self.blocks],
                            centered_GHz=center, off_block_fro_GHz=off, residual_fro_GHz=residual,
                            orthogonality_fro=orth, build_seconds=time.monotonic()-started)

    def error_estimate(self, hold):
        r = self.receipt
        return float(2*np.pi*hold*(r["residual_fro_GHz"]+r["off_block_fro_GHz"])+4*r["orthogonality_fro"])

    def action(self, A, hold):
        result = np.empty_like(A, dtype=complex)
        for idx, e, Q in self.blocks:
            result[idx] = Q@(np.exp(-2j*np.pi*hold*e)[:, None]*(Q.T@A[idx]))
        return result*np.exp(-2j*np.pi*hold*self.center)

    def projected(self, A, holds, batch=32):
        # B = Ufall† V = A* for a real H and mirrored time-symmetric splitting.
        # The positive-pivot physical V only has roundoff-sized imaginary parts.
        coeff = [Q.T@A[idx] for idx, _, Q in self.blocks]
        rows = [(X[:, :, None]*X[:, None, :]).reshape(len(X), -1) for X in coeff]
        holds = np.asarray(holds)
        for start in range(0, len(holds), batch):
            t = holds[start:start+batch]
            maps = sum(np.exp(-2j*np.pi*t[:, None]*e)@R for (_, e, _), R in zip(self.blocks, rows))
            yield maps.reshape(len(t), 16, 16)*np.exp(-2j*np.pi*t*self.center)[:, None, None]


class Predictor:
    def __init__(self, C, EJ, level, dt):
        self.L, self.dt = level, dt
        self.system = TransmonSystem(C, EJ, level, PLAN["charge_cutoff"])
        self.split = FusedChargeSplit(self.system)
        # Computational embedding has deterministic positive bare pivots.
        complex_v = self.system.computational_embedding()["embedding"]
        if np.max(abs(complex_v.imag)) > 1e-12:
            raise ArithmeticError("idle embedding not real in positive-pivot gauge")
        self.V = complex_v.real
        self.cache = OrderedDict()

    def spectrum(self, pulse):
        key = (pulse.node, pulse.amplitude)
        if key not in self.cache:
            while len(self.cache) >= (1 if self.L == 9 else 3):
                self.cache.popitem(last=False)
            flux = np.zeros(4)
            flux[pulse.node] = pulse.amplitude
            self.cache[key] = PlateauSpectrum(self.system, flux)
        self.cache.move_to_end(key)
        return self.cache[key]

    @staticmethod
    def defect(W):
        return float(np.linalg.norm(W.conj().T@W-np.eye(16), 2))

    def edge(self, pulse, states, fall=False):
        # Use local time and the identical grid for either edge, independent of hold.
        # Do not infer an absolute-time grid size from cancellation of timestamps.
        ramp = pulse.ramp_ns
        if not fall:
            local = replace(pulse, start_ns=0., hold_ns=ramp)
        else:
            local = replace(pulse, start_ns=-2*ramp, hold_ns=ramp)
        return self.split.evolve(SegmentContext(0., ramp, flux=[local]), self.dt, embedding=states)["final_states"]

    def explicit(self, pulse, rise=None):
        s = self.spectrum(pulse)
        if s.error_estimate(pulse.hold_ns) > PLAN["plateau_state_error_limit"]:
            raise ArithmeticError("complete plateau eigensystem exceeded error budget")
        A = self.edge(pulse, self.V) if rise is None else rise
        B = s.action(A, pulse.hold_ns)
        W = self.edge(pulse, B, fall=True)
        return self.V.T@W, (A, B, W)

    def benchmark(self, pulse):
        t = time.monotonic()
        A = self.edge(pulse, self.V)
        edge_seconds = time.monotonic()-t
        t = time.monotonic()
        s = self.spectrum(pulse)
        setup = time.monotonic()-t
        t = time.monotonic()
        projected = next(s.projected(A, [pulse.hold_ns]))[0]
        M, states = self.explicit(pulse, rise=A)
        direct_seconds = time.monotonic()-t
        t = time.monotonic()
        for _ in s.projected(A, np.arange(128)/4):
            pass
        scan_seconds = time.monotonic()-t
        error = float(np.linalg.norm(projected-M, 2))
        defect = max(self.defect(state) for state in states)
        return dict(ramp_seconds=edge_seconds, plateau_setup_seconds=setup, plateau_cache=s.receipt,
                    direct_fall_and_hold_seconds=direct_seconds, scan_128_seconds=scan_seconds,
                    map_operator_error=error, isometry_max=defect,
                    shortcut_verified=error <= PLAN["row_check_limit"] and defect <= PLAN["gate"]["isometry"])


def fit_active(maps, target, pair):
    """Vectorized coordinate fit maximizing the trace magnitude (two active output Zs)."""
    d = np.diagonal(maps, axis1=-2, axis2=-1)*np.diag(target).conj()
    theta = np.zeros((len(maps), 4))
    for _ in range(6):
        for node in pair:
            one = BITS[:, node] == 1
            # Exact coordinate maximum |a + exp(-i*theta) b|.
            angle = np.angle(d[:, one].sum(axis=1)*d[:, ~one].sum(axis=1).conj())
            d[:, one] *= np.exp(-1j*angle[:, None])
            theta[:, node] += angle
    return np.angle(np.exp(1j*theta))


def screen_metrics(raw, holds, pulse, pair, native, origin):
    duration = 2*pulse.ramp_ns + np.asarray(holds)
    elapsed = pulse.start_ns-origin
    rate = 2*np.pi*(BITS@native)
    M = (np.exp(1j*(duration[:, None]+elapsed)*rate)[:, :, None]*raw*
         np.exp(-1j*elapsed*rate)[None, None, :])
    target = logical_cz(4, pair)
    angle = fit_active(M, target, pair)
    M *= np.exp(-1j*(angle@BITS.T))[:, :, None]
    singular = np.linalg.svd(M, compute_uv=False)
    n2 = (singular**2).sum(axis=1)
    overlap = (n2+abs(np.einsum('ii,kii->k', target.conj(), M))**2)/(16*17)
    avg = np.clip(1-n2/16, 0, 1)
    worst = np.clip(1-singular[:, -1]**2, 0, 1)
    return np.column_stack((overlap, avg, worst)), angle


def rank(metrics, duration):
    overlap, avg, worst = metrics
    g = PLAN["gate"]
    violation = max((g["overlap"]-overlap)/(1-g["overlap"]), avg/g["leakage"]-1,
                    worst/g["leakage"]-1, 0.)
    return float(violation), -float(overlap), float(worst), float(avg), float(duration)


def endpoint_diagnostics(pred, pulse, pair, native, common, origin, offsets, raw, states):
    target = logical_cz(4, pair)
    trace = []
    for name, elapsed, W in zip(("after_rise", "after_hold", "after_fall"),
                                (pulse.ramp_ns, pulse.ramp_ns+pulse.hold_ns, pulse.duration_ns), states):
        M = pred.V.T@W
        leakage = map_metrics(M, target)
        trace.append(dict(boundary=name, time_ns=pulse.start_ns+elapsed,
                          isometry_defect=pred.defect(W), mean_leakage=leakage["average_final_leakage"],
                          worst_leakage=leakage["worst_final_leakage"],
                          per_input_idle_departure=np.clip(1-(abs(M)**2).sum(axis=0), 0, 1).tolist()))
    elapsed = pulse.start_ns-origin
    d = diagnostics(raw, target, pulse.duration_ns, native, common, pair, offsets, elapsed)
    g = PLAN["gate"]
    m = d["native"]
    gate = (max(t["isometry_defect"] for t in trace) <= g["isometry"] and
            m["average_target_overlap"] >= g["overlap"] and
            max(m["average_final_leakage"], m["worst_final_leakage"]) <= g["leakage"])
    return d, trace, gate, framed_map(raw, native, pulse.duration_ns, offsets, start_since_origin_ns=elapsed)


class Search:
    def __init__(self, registration, C, EJ, emit, launched):
        self.reg, self.C, self.EJ, self.emit, self.launched = registration, C, EJ, emit, launched
        self.origin = registration["origin_ns"]
        self.native = np.asarray(registration["native_frame_GHz"])
        self.common = np.asarray(registration["common_frame_GHz"])
        self.registry = Registry(registration["model"], registration["archived_dynamics"], emit)
        self.bench, self.count, self.stops = {}, dict.fromkeys(PLAN["max_jobs"], 0), []
        self.point_ids = set()

    def fits(self, role, seconds):
        return (self.count[role] < PLAN["max_jobs"][role] and
                time.monotonic()-self.launched + PLAN["forecast_multiplier"]*seconds +
                PLAN["budget_guard_seconds"] < PLAN["stage_deadlines_from_launch_s"][role])

    def spec(self, pulse, pred, scan=False):
        waveform = asdict(pulse)
        if scan:
            del waveform["hold_ns"]
        return dict(flux=waveform, levels=pred.L, dt_ns=pred.dt, scan=scan)

    def do_benchmark(self):
        row = self.reg["grid"][0]
        pulse = ShapedFlux(row["archived"]["node"], row["archived"]["start_ns"],
                           row["energy_grid"]["4"]["amplitude_Phi0"], 2., 3.75, "quintic")
        for level, dt in PLAN["levels_and_dt_ns"]["benchmark"]:
            if not self.fits("benchmark", 6.):
                self.stops.append(f"benchmark L{level} not admitted by deadline")
                break
            t = time.monotonic()
            pred = Predictor(self.C, self.EJ, level, dt)
            key = self.registry.claim(self.spec(pulse, pred), "benchmark")
            if not key:
                raise RuntimeError("duplicate benchmark")
            self.count["benchmark"] += 1
            row = pred.benchmark(pulse)
            row.update(candidate_digest=key, flux=asdict(pulse), levels=level, dt_ns=dt,
                       total_seconds=time.monotonic()-t)
            self.bench[level] = row
            self.emit(f"benchmark-L{level}", row)
            del pred

    def select_seeds(self, holds, metrics, ramp):
        # Two routes survive: gate-aware rank and minimum coherent-input leakage.
        first = sorted(range(len(holds)), key=lambda i: rank(metrics[i], holds[i]+2*ramp))
        second = sorted(first, key=lambda i: metrics[i, 2])
        selected = []
        for a, b in zip(first, second):
            for i in (a, b):
                if all(abs(holds[j]-holds[i]) >= PLAN["seed_separation_ns"] for j in selected):
                    selected.append(i)
                    if len(selected) == PLAN["fine_seeds_per_scan"]:
                        return selected
        return selected

    def scan(self, pred, pulse, pair, role, parent=None):
        bench = self.bench[pred.L]
        shortcut = bench["shortcut_verified"]
        step = PLAN[f"{role}_increment_ns"]
        edge_s = bench["ramp_seconds"]*pulse.ramp_ns/2
        new_peak = (pulse.node, pulse.amplitude) not in pred.cache
        upper_points = math.ceil(PLAN["hold_ns_max"]/step)+1 + PLAN["fine_seeds_per_scan"]*(1+2*math.ceil(
            PLAN["fine_window_ns"]/PLAN["fine_step_ns"]))
        hold_s = (bench["scan_128_seconds"]+.08)*upper_points/128 if shortcut else 5*edge_s
        forecast = edge_s + hold_s + (bench["plateau_setup_seconds"] if new_peak else 0.) + 1.
        note = dict(role=role, pair=pair, flux=asdict(pulse), forecast_seconds=forecast)
        if not self.fits(role, forecast):
            self.stops.append(dict(reason="count or measured deadline", **note))
            return None
        key = self.registry.claim(self.spec(pulse, pred, True), role, parent)
        if key is None:
            self.stops.append(dict(reason="archive or duplicate", **note))
            return None
        self.count[role] += 1
        t = time.monotonic()
        A = pred.edge(pulse, pred.V)
        iso = pred.defect(A)
        if iso > PLAN["gate"]["isometry"]:
            raise ArithmeticError("rise failed isometry check")
        spectrum = pred.spectrum(pulse)
        if spectrum.error_estimate(PLAN["hold_ns_max"]) > PLAN["plateau_state_error_limit"]:
            raise ArithmeticError("plateau spectrum outside screening numerical budget")
        target = logical_cz(4, pair)
        def evaluate(holds):
            ids = []
            for hold in holds:
                p = replace(pulse, hold_ns=float(hold))
                cid = self.registry.key(self.spec(p, pred))
                if cid in self.point_ids or cid in self.registry.archive or cid in self.registry.claimed:
                    raise RuntimeError(f"duplicate hold {cid}")
                ids.append(cid)
                self.point_ids.add(cid)
            if shortcut:
                maps = np.concatenate(list(spectrum.projected(A, holds)))
            else:
                maps = []
                for h in holds:
                    raw, states = pred.explicit(replace(pulse, hold_ns=float(h)), A)
                    if max(map(pred.defect, states)) > PLAN["gate"]["isometry"]:
                        raise ArithmeticError("explicit scan point failed isometry")
                    maps.append(raw)
                maps = np.asarray(maps)
            metrics, angle = screen_metrics(maps, holds, pulse, pair, self.native, self.origin)
            return metrics, angle, maps, ids

        if shortcut:
            holds = np.unique(np.r_[np.arange(0., PLAN["hold_ns_max"]+step*.01, step), pulse.hold_ns])
        else:
            holds = np.minimum(PLAN["hold_ns_max"], pulse.hold_ns*np.asarray(PLAN["fallback_hold_fractions"]))
        metrics, angles, maps, ids = evaluate(holds)
        coarse_n = len(holds)
        if shortcut:
            fstep = PLAN["fine_step_ns"]
            seeds = self.select_seeds(holds, metrics, pulse.ramp_ns)
            n = round(PLAN["fine_window_ns"]/fstep)
            fine = np.round((np.round(holds[seeds]/fstep)[:, None]+np.arange(-n, n+1))*fstep, 10).ravel()
            fine = np.setdiff1d(fine[(fine>=0.) & (fine<=PLAN["hold_ns_max"])], holds)
            if len(fine):
                m2, a2, maps2, ids2 = evaluate(fine)
                holds, metrics, angles = np.r_[holds, fine], np.r_[metrics, m2], np.r_[angles, a2]
                maps, ids = np.r_[maps, maps2], ids+ids2
        best = min(range(len(holds)), key=lambda i: rank(metrics[i], holds[i]+2*pulse.ramp_ns))
        low = min(range(len(holds)), key=lambda i: metrics[i, 2])
        def point(i):
            p = replace(pulse, hold_ns=float(holds[i]))
            return dict(candidate_digest=ids[i], parent=key, flux=asdict(p), fit_output_Z_rad=angles[i].tolist(),
                        metrics=dict(zip(("average_target_overlap", "average_final_leakage", "worst_final_leakage"),
                                         metrics[i].tolist())), rank=rank(metrics[i], p.duration_ns))
        primary, leakage = point(best), point(low)
        pp = ShapedFlux(**primary["flux"])
        diagnostic = diagnostics(maps[best], target, pp.duration_ns, self.native, self.common, pair,
                                 angles[best], pp.start_ns-self.origin)
        receipt = dict(**note, candidate_digest=key, parent=parent, shortcut=shortcut, best=primary,
                       lowest_worst_leakage=leakage, best_diagnostics=diagnostic, hold_points=len(holds),
                       coarse_hold_points=coarse_n, rise_isometry_defect=iso, plateau=spectrum.receipt,
                       plateau_state_error_estimate=spectrum.error_estimate(float(max(holds))),
                       seconds=time.monotonic()-t)
        self.emit("scan-"+key, receipt, dict(hold_ns=holds, metrics_overlap_avg_worst=metrics,
                  fitted_output_Z_rad=angles, point_digest=np.asarray(ids), best_raw_map=maps[best]))
        return receipt

    def finalist(self, pred, pair, selected):
        pulse = ShapedFlux(**selected["flux"])
        bench = self.bench[pred.L]
        forecast = 2*max(bench["ramp_seconds"], bench["direct_fall_and_hold_seconds"])*pulse.ramp_ns/2 + (
            bench["plateau_setup_seconds"] if (pulse.node, pulse.amplitude) not in pred.cache else 0.) + 4
        if not self.fits("finalist", forecast):
            self.stops.append(dict(role="finalist", reason="count or measured deadline", pair=pair,
                                   parent=selected["candidate_digest"], forecast_seconds=forecast))
            return None
        key = self.registry.claim(self.spec(pulse, pred), "finalist", selected["candidate_digest"])
        if not key:
            raise RuntimeError("duplicate finalist")
        self.count["finalist"] += 1
        t = time.monotonic()
        offsets = selected["fit_output_Z_rad"]
        frozen = dict(family=FAMILY, flux=asdict(pulse), terminal_pair=pair, origin_ns=self.origin,
                      native_frame_GHz=self.native.tolist(), common_frame_GHz=self.common.tolist(),
                      frame_events_rad=[[pulse.start_ns+pulse.duration_ns, offsets]],
                      selection_point_digest=selected["candidate_digest"], model=self.reg["model"],
                      outside_window_flux_Phi0=0., no_microwave=True,
                      start_since_origin_ns=pulse.start_ns-self.origin)
        fd = digest(frozen)
        self.emit("frozen-"+key, dict(candidate_digest=key, controls_sha256=fd, controls=frozen,
                                    frozen_before_explicit=True))
        raw, states = pred.explicit(pulse)
        s = pred.spectrum(pulse)
        # Candidate-level check in addition to the timed synthetic hold benchmark.
        row_delta = None
        if bench["shortcut_verified"]:
            projected = next(s.projected(states[0], [pulse.hold_ns]))[0]
            row_delta = float(np.linalg.norm(raw-projected, 2))
            if row_delta > PLAN["row_check_limit"]:
                self.stops.append(dict(role="finalist", candidate_digest=key,
                                       reason="candidate row mismatch; no further projected finalists"))
        d, trace, gate, native = endpoint_diagnostics(pred, pulse, pair, self.native, self.common, self.origin,
                                                       offsets, raw, states)
        common = framed_map(raw, self.common, pulse.duration_ns, offsets,
                            start_since_origin_ns=pulse.start_ns-self.origin)
        for fraction in (.25, .5, .75):
            W = s.action(states[0], pulse.hold_ns*fraction)
            leak = map_metrics(pred.V.T@W, logical_cz(4, pair))
            trace.append(dict(boundary="hold_sample", time_ns=pulse.start_ns+pulse.ramp_ns+pulse.hold_ns*fraction,
                              mean_leakage=leak["average_final_leakage"], worst_leakage=leak["worst_final_leakage"],
                              isometry_defect=pred.defect(W)))
        trace.sort(key=lambda row: row["time_ns"])
        gate = gate and max(row["isometry_defect"] for row in trace) <= PLAN["gate"]["isometry"]
        leak_witness = np.linalg.svd(raw)[2][-1].conj()
        result = dict(candidate_digest=key, controls_sha256=fd, controls=frozen, levels=pred.L, dt_ns=pred.dt,
                      scopes=["all six couplings", "all 16 columns", "explicit rise, complete plateau, explicit fall"],
                      primary_engineering_gate_passed=gate, independent_holdout_status="NOT RUN",
                      selection_metrics=selected["metrics"], diagnostics=d, trace=trace,
                      plateau=s.receipt, plateau_state_error_estimate=s.error_estimate(pulse.hold_ns),
                      row_vs_explicit_operator_norm=row_delta, seconds=time.monotonic()-t)
        self.emit("finalist-"+key, result, dict(raw_map=raw, native_map=native, common_map=common,
                  after_rise=states[0], after_hold=states[1], after_fall=states[2], idle_embedding=pred.V,
                  maximum_leakage_input=leak_witness))
        return result

    @staticmethod
    def by_pair_rank(rows, low=False):
        return sorted(rows, key=lambda r: (r["lowest_worst_leakage"]["metrics"]["worst_final_leakage"]
                                           if low else r["best"]["rank"], r["candidate_digest"]))

    def run(self):
        self.do_benchmark()
        if not all(x in self.bench for x in (5, 7, 9)):
            return dict(count=self.count, stops=self.stops, chosen={}, status="BENCHMARK BUDGET STOP")
        pred = Predictor(self.C, self.EJ, *PLAN["levels_and_dt_ns"]["screen"])
        screened = [[], []]
        for delta, edge, shape in PLAN["screen_recipes"]:
            for i, pair in enumerate(PAIRS):
                g = self.reg["grid"][i]
                pulse = ShapedFlux(pair[0], g["archived"]["start_ns"], g["energy_grid"][str(delta)]["amplitude_Phi0"],
                                   float(edge), g["archived"]["hold_ns"], shape)
                row = self.scan(pred, pulse, pair, "screen")
                if row:
                    screened[i].append(row)
        del pred
        pred = Predictor(self.C, self.EJ, *PLAN["levels_and_dt_ns"]["promotion"])
        promote, promoted = [[], []], [[], []]
        for i in range(2):
            # Alternate gate-aware and worst-leakage routes; neither can monopolize the shortlist.
            for matches in zip(self.by_pair_rank(screened[i]), self.by_pair_rank(screened[i], True)):
                for match in matches:
                    if match not in promote[i] and len(promote[i]) < PLAN["max_promoted_edge_families_per_pair"]:
                        promote[i].append(match)
        for j in range(PLAN["max_promoted_edge_families_per_pair"]):
            for i, pair in enumerate(PAIRS):
                if j < len(promote[i]):
                    old = promote[i][j]
                    row = self.scan(pred, ShapedFlux(**old["best"]["flux"]), pair, "promotion", old["candidate_digest"])
                    if row:
                        promoted[i].append(row)
        del pred
        pred = Predictor(self.C, self.EJ, *PLAN["levels_and_dt_ns"]["finalist"])
        final = [self.by_pair_rank(rows)[:PLAN["max_finalists_per_pair"]] for rows in promoted]
        raw = [[], []]
        for j in range(PLAN["max_finalists_per_pair"]):
            for i, pair in enumerate(PAIRS):
                if j < len(final[i]):
                    row = self.finalist(pred, pair, final[i][j]["best"])
                    if row:
                        raw[i].append(row)
        def raw_rank(row):
            d = row["diagnostics"]["native"]
            p = ShapedFlux(**row["controls"]["flux"])
            return (not row["primary_engineering_gate_passed"], *rank(
                [d[x] for x in ("average_target_overlap", "average_final_leakage", "worst_final_leakage")],
                p.duration_ns), row["candidate_digest"])
        chosen = {f"CZ{i+1}": min(rows, key=raw_rank)["candidate_digest"] for i, rows in enumerate(raw) if rows}
        return dict(count=self.count, projected_points=len(self.point_ids), chosen=chosen, stops=self.stops,
                    status="RAW L9 SELECTION ONLY", finalists=[[r["candidate_digest"] for r in rows] for rows in raw])
