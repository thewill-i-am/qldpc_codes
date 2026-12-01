"""Campaign V two-plateau search on the sealed Campaign IV matrix solver."""

from dataclasses import asdict, dataclass, replace
from itertools import product
import math
import time

import numpy as np
from scipy.optimize import brentq, linear_sum_assignment

from .bb8_cz_composition import BITS, offsets_through, project, target
from .bb8_cz_search import fit_active
from .bb8_general_calibration import CUTOFF, EMBEDDING_POLICY, GATES, MW_NAMES, PAIRS, Numerics
from .bb8_general_calibration_engine import (Kernel, Search, columns_sha256, defect,
                                             gate_metrics, key, pack_map, shared_native_difference, unpack_map)
from .bb8_joint_composite import CompositeFluxPulse, CompositePulseSpec, ProjectedHold2
from .dynamics import logical_cz, logical_rotation
from .geometry_risk_pipeline import require, signature
from .pulse_calibration import CalibrationContext, IQPulse


FAMILY = 'BB8_V_MATRIX_BOUND_TWO_PLATEAU_V1'
PHASE_POLICY = 'PRIMARY_FULL_LOCAL_ACTIVE_Z_AT_CZ_FALL_ONLY'
ARMS = ('full', 'no_parasitic')
ROLES = ('primary', 'time_refinement', 'basis_refinement', 'joint_refinement')
MAP_LIMIT = 5e-10
STATIONARY_LIMIT = 1e-6
WAVE_LIMITS = dict(max_abs_peak_Phi0=.3, max_abs_slew_Phi0_per_ns=.12, max_duration_ns=1650.)


@dataclass(frozen=True)
class Recipe:
    detuning_MHz: tuple[float, float]
    edges_ns: tuple[float, float, float]


@dataclass(frozen=True)
class Profile:
    primary: Numerics
    refinement_levels: int
    refinement_dt_ns: float
    carrier_offsets_MHz: tuple[float, ...] = (0., -1.)
    recipes: tuple[Recipe, ...] = (Recipe((26., 13.), (8., .75, 6.)), Recipe((19., 34.), (6., 1.25, 9.)))
    fractions: tuple[float, ...] = (.2, .4, .6, .8)
    hold2_offsets_ns: tuple[float, ...] = (-16., -4., 0., 4., 16.)
    hold_ns_bounds: tuple[float, float] = (8., 1600.)
    direct_hold_grid_ns: tuple[tuple[float, ...], tuple[float, ...]] = ((80., 180., 320.), (90., 230., 430.))
    finalists_per_recipe: int = 2
    slot_idle_deltas_ns: tuple[float, ...] = (0., -5.)

    def numerics(self, role):
        require(role in ROLES, 'Unknown numerical role')
        return Numerics(self.refinement_levels if role in ROLES[2:] else self.primary.levels,
                        self.refinement_dt_ns if role in (ROLES[1], ROLES[3]) else self.primary.dt_ns)


PROFILES = {'archive-demo': Profile(Numerics(4, .125), 5, .0625),
            'bounded': Profile(Numerics(5, .0625), 7, .03125)}
ARCHIVE_CONTINUATION = replace(PROFILES['archive-demo'], recipes=(Recipe((53., 40.), (8., .75, 6.)),
                                                               Recipe((46., 64.), (6., 1.25, 9.))))


class StageStop(RuntimeError):
    def __init__(self, code, detail):
        super().__init__(detail)
        self.code = code


def wave_spec(context, frame, origin):
    return dict(family=FAMILY, phase_policy=PHASE_POLICY, start_ns=context.start_ns, end_ns=context.end_ns,
                origin_ns=origin, frequencies_GHz=list(frame), flux_Phi0=[asdict(p) for p in context.flux],
                microwave_charge_coefficient_GHz=[asdict(p) for p in context.microwave],
                frame_events_rad=[[t, list(a)] for t, a in context.frames])


def wave_context(wave):
    require(wave['family'] == FAMILY and wave['phase_policy'] == PHASE_POLICY, 'Unsupported waveform semantics')
    flux = [CompositePulseSpec(**p['spec']).pulse(p['node'], p['start_ns']) for p in wave['flux_Phi0']]
    ctx = CalibrationContext(wave['start_ns'], wave['end_ns'], flux,
                             [IQPulse(**p) for p in wave['microwave_charge_coefficient_GHz']], wave['frame_events_rad'])
    require(all(0 <= p.node < 4 and ctx.start_ns <= p.start_ns < p.end_ns <= ctx.end_ns for p in flux),
            'Bad composite clock')
    require(len(ctx.frames) == len(flux), 'Expected one active-only event per fall')
    for p, (t, angles) in zip(flux, ctx.frames, strict=True):
        p.check_limits(**WAVE_LIMITS)
        require(p.node in (0, 2) and t == p.knots()[-1] and len(angles) == 4
                and all(math.isfinite(a) and (j in (p.node, p.node+1) or a == 0)
                        for j, a in enumerate(angles)), 'Invalid active-only CZ phase event')
    return ctx


def binding_frames(wave):
    ctx = wave_context(wave)
    spec = dict(origin_ns=wave['origin_ns'], endpoint_ns=ctx.end_ns,
                frequencies_GHz=wave['frequencies_GHz'], offsets_rad=offsets_through(ctx, ctx.end_ns).tolist())
    # Native is defined once at full-arm primary. Common uses that same registered
    # reference; refinement roles do not get to remove a new drift by a refit.
    return dict(native=spec, common=dict(spec))


def readout(raw, wave, frame):
    return project(raw, frame['frequencies_GHz'], frame['endpoint_ns'], frame['origin_ns'], frame['offsets_rad'],
                   start_ns=wave['start_ns'], start_offsets=np.zeros(4))


def compound_metrics(M, ideal, active, kind, iso):
    row = gate_metrics(M, ideal, active, kind, iso)
    if kind == 'cz':
        absolute = row['phase']['spectator_max_absolute_flip_phase_rad'] / GATES['phase_rad']
        row['checks']['spectator_absolute_phase'] = absolute <= 1
        row['passed'] &= absolute <= 1
        row['utilization'] = max(row['utilization'], absolute)
    return row


def constant_field(context, lo, hi):
    if any(p.start_ns < hi and p.knots()[-1] > lo for p in context.microwave):
        return None
    field = [0.]*4
    for pulse in context.flux:
        flux = pulse.constant_flux_on(lo, hi)
        if flux is None:
            return None
        field[pulse.node] += flux
    return field


class ProductionKernel(Kernel):
    def march(self, wave, numerics):
        ctx = wave_context(wave)
        ctx.microwave = [replace(p, scale=p.scale*self.system.modes[p.node].charge[0, 1]) for p in ctx.microwave]
        W, trace = self.V, []
        bounds = ctx.boundaries()
        for lo, hi in zip(bounds, bounds[1:]):
            field, before = constant_field(ctx, lo, hi), offsets_through(ctx, lo)
            if field is None:
                out = self.split_step(lo, hi, ctx, before, numerics.dt_ns, W)
                W, steps, error = out['final_states'], out['steps'], None
            else:
                s = self.spectrum(field)
                error = s.error_estimate(hi-lo)
                if error > STATIONARY_LIMIT:
                    raise StageStop('STOPPED_STATIONARY_CERTIFICATE', str(error))
                W, steps = s.action(W, hi-lo), 0
            iso = check_columns(W)
            raw = self.V.conj().T @ W
            survival = np.sum(abs(raw)**2, axis=0)
            trace.append(dict(start_ns=lo, end_ns=hi, stationary_flux_Phi0=field, split_steps=steps,
                              stationary_error_bound=error, isometry_defect=iso,
                              offsets_in_rad=before.tolist(), offsets_out_rad=offsets_through(ctx, hi).tolist(),
                              mean_basis_leakage=float(1-survival.mean()), worst_basis_leakage=float(1-survival.min())))
        return W, trace


def check_columns(W):
    iso = defect(W) if np.isfinite(W).all() else math.inf
    if iso > GATES['isometry']:
        raise StageStop('STOPPED_ISOMETRY', f'column defect {iso}')
    return iso


@dataclass(frozen=True)
class Edge:
    """One independently timed quintic edge, in an arbitrary direction."""
    node: int
    duration_ns: float
    left: float
    right: float
    start_ns = 0.

    def knots(self):
        return [0., self.duration_ns]

    def value(self, t):
        u = min(1., max(0., t/self.duration_ns))
        if u > .5:
            v = 1-u
            return self.right + (self.left-self.right)*v**3*(10-15*v+6*v*v)
        return self.left + (self.right-self.left)*u**3*(10-15*u+6*u*u)


def edge_step(k, node, dt, duration, left, right, W):
    edge = Edge(node, duration, left, right)
    return k.split_step(0., duration, CalibrationContext(0., duration, flux=[edge]), np.zeros(4), dt, W)['final_states']


def landing(k, pair, recipe):
    """Invert C-dependent isolated detuning; full H is used in the hold search."""
    node, other = pair
    xm, dm = k.system.modes[node], k.system.modes[other]

    def detuning(phi):
        e = xm.spectrum(phi)[0]
        return float(1000*(e[2]-e[1]-dm.energies[1]))

    domain = (0., WAVE_LIMITS['max_abs_peak_Phi0'])
    sample = [detuning(p) for p in np.linspace(*domain, 17)]
    if not all(a > b for a, b in zip(sample, sample[1:])) or not all(
            sample[-1] < d < sample[0] for d in (0., *recipe.detuning_MHz)):
        return dict(status='REJECTED_LANDING_DOMAIN', detuning_endpoints_MHz=[sample[0], sample[-1]])
    crossing, a, b = (brentq(lambda p: detuning(p)-d, *domain, xtol=1e-14)
                      for d in (0., *recipe.detuning_MHz))
    return dict(status='C_DERIVED_LANDING', isolated_crossing_Phi0=crossing, plateaus_Phi0=[a, b],
                obtained_detuning_MHz=[detuning(a), detuning(b)], detuning_endpoints_MHz=[sample[0], sample[-1]])


def phase_rate(s, W, pair):
    """Seed the finite panel only; assignment never truncates the contraction."""
    energies = np.concatenate([e for _, e, _ in s.blocks])
    weights = np.vstack([abs(Q.T @ W[idx])**2 for idx, _, Q in s.blocks])
    i, j = linear_sum_assignment(-weights)
    mapped = energies[i[np.argsort(j)]]
    a, b = (8 >> ax for ax in pair)
    z = np.flatnonzero((BITS[:, pair[0]] == 0) & (BITS[:, pair[1]] == 0))
    rate = -2*np.pi*(mapped[z+a+b] - mapped[z+a] - mapped[z+b] + mapped[z])
    return float(np.median(rate)), float(weights[i, j].min())


def candidate_rank(row):
    return (not row['passed'], row['utilization'], -row['metrics']['average_target_overlap'], row['holds_ns'])


class ProductionSearch(Search):
    def kernel(self, numerics, arm='full'):
        # Use the sealed matrix_system, charge coordinates, budget, and full
        # reference factory. Only the interval dispatcher is new.
        prior = super().kernel(numerics, arm)
        if not isinstance(prior, ProductionKernel):
            prior = ProductionKernel(prior.system, prior.budget, prior.reference)
            self.kernels[numerics.levels, arm] = prior
        return prior

    def __init__(self, handoff, ledger, profile, budget, endpoint_writer):
        super().__init__(handoff, ledger, profile, budget)
        self.endpoint_writer = endpoint_writer
        self.stage = 'idle_reference'

    def explicit(self, wave, numerics, arm, ideal, active, kind, *, role=None):
        if wave['family'] != FAMILY:  # sealed MW search, same solver and one immutable job registry
            return super().explicit(wave, numerics, arm, ideal, active, kind)
        physical = dict(operation='chronological_columns', arm=arm, numerics=asdict(numerics), waveform=wave,
                        target=kind, active=list(active), charge_cutoff=CUTOFF, embedding_policy=EMBEDDING_POLICY,
                        role=role)

        def run():
            started = time.monotonic()
            k = self.kernel(numerics, arm)
            W, trace = k.march(wave, numerics)
            raw = k.V.conj().T @ W
            frames = binding_frames(wave)
            native, common = (readout(raw, wave, frames[f]) for f in ('native', 'common'))
            arrays = dict(states=W, embedding=k.V, bits=BITS, endpoint_ns=np.asarray(wave['end_ns']),
                          raw_map=raw, native_map=native, common_map=common, target=ideal)
            endpoint = self.endpoint_writer(physical, frames, arrays) if role is not None else None
            return dict(**compound_metrics(native, ideal, active, kind, max(t['isometry_defect'] for t in trace)),
                        arm=arm, numerics=asdict(numerics), waveform_sha256=signature(wave), endpoint=endpoint,
                        embedding=dict(policy=EMBEDDING_POLICY, prepared_columns_sha256=columns_sha256(k.V),
                                       projected_onto_columns_sha256=columns_sha256(k.V), endpoint_columns_sha256=columns_sha256(W)),
                        map=pack_map(native), raw_map=pack_map(raw), intervals=trace, seconds=time.monotonic()-started)
        return self.ledger.evaluate(physical, run)

    def screen(self, pair, recipe, start):
        return self.ledger.evaluate(dict(operation='matrix_composite_complete_projected_panel', pair=list(pair),
                                         recipe=asdict(recipe), numerics=asdict(self.primary), start_ns=start),
                                    lambda: self._screen(pair, recipe, start))

    def _screen(self, pair, recipe, start):
        k = self.kernel(self.primary)
        found = landing(k, pair, recipe)
        if found['status'] != 'C_DERIVED_LANDING':
            return dict(status=found['status'], landing=found, candidates=[])
        a, b = found['plateaus_Phi0']
        rise, jump, fall = recipe.edges_ns
        node, dt = pair[0], self.primary.dt_ns
        sa, sb = (k.spectrum([x if j == node else 0. for j in range(4)]) for x in (a, b))
        err = sum(s.error_estimate(self.protocol.hold_ns_bounds[1]) for s in (sa, sb))
        if err > STATIONARY_LIMIT:
            raise StageStop('STOPPED_STATIONARY_CERTIFICATE', f'panel combined bound {err}')
        A = edge_step(k, node, dt, rise, 0., a, k.V)
        # Independently shaped reversed *fall*, not a copy of the rise.
        # For real symmetric H the reverse-time-order unitary is the transpose;
        # propagating V* yields B via transpose, including a complex idle gauge.
        D = edge_step(k, node, dt, fall, 0., b, k.V.conj())
        iso = max(check_columns(A), check_columns(D))
        ra, wa = phase_rate(sa, A, pair)
        rb, wb = phase_rate(sb, D, pair)

        def jumped(ta):
            first = sa.action(A, ta)
            after = edge_step(k, node, dt, jump, a, b, first)
            return after, max(iso, check_columns(first), check_columns(after))

        def panel(after):
            return [ProjectedHold2(e+sb.center, Q.T @ after[idx], (Q.T @ D[idx]).T)
                    for idx, e, Q in sb.blocks]

        after0, _ = jumped(0.)
        phase0 = (D.T @ after0).diagonal()
        z = np.flatnonzero((BITS[:, pair[0]] == 0) & (BITS[:, pair[1]] == 0))
        u, v = (8 >> ax for ax in pair)
        zero_rad = float(np.angle(np.sum(phase0[z+u+v]*phase0[z]*np.conj(phase0[z+u]*phase0[z+v]))))
        guidance = dict(rates_rad_per_ns=[ra, rb], weights=[wa, wb], zero_hold_phase_rad=zero_rad,
                        spectra=[sa.receipt, sb.receipt], combined_error_bound=err)
        use_ridge = ra*rb > 0 and min(abs(ra), abs(rb)) >= 1e-4
        guidance['phase_ridge_used'] = use_ridge
        first, max_total = self.protocol.hold_ns_bounds
        ideal = logical_cz(4, pair)
        grid = set(product(*self.protocol.direct_hold_grid_ns))
        if use_ridge:
            goal = math.copysign(np.pi, ra)-zero_rad
            grid.update((round(8*f*goal/ra)/8, round(8*((1-f)*goal/rb+d))/8)
                        for f, d in product(self.protocol.fractions, self.protocol.hold2_offsets_ns))
        groups = {}
        for ta, tb in sorted(grid):
            if min(ta, tb) < first or ta+tb > max_total:
                continue
            groups.setdefault(ta, []).append(tb)
        rows = []
        for ta, tbs in groups.items():
            after, prep_iso = jumped(ta)
            k.budget.guard('scan', k.system.levels, len(tbs))
            tick = time.monotonic()
            maps = sum(p.maps(tbs) for p in panel(after))
            for tb, raw in zip(tbs, maps, strict=True):
                pulse = CompositePulseSpec(a, b, rise, ta, jump, tb, fall).pulse(node, start)
                end = pulse.knots()[-1]
                framed = project(raw, self.frame, end, self.origin, np.zeros(4), start_ns=start, start_offsets=np.zeros(4))
                angles = fit_active(framed[None], ideal, pair)[0]
                wave = wave_spec(CalibrationContext(start, end, flux=[pulse], frames=[(end, angles)]), self.frame, self.origin)
                M = readout(raw, wave, binding_frames(wave)['native'])
                rows.append(dict(holds_ns=[ta, tb], waveform=wave, projected_map=pack_map(M),
                                 **compound_metrics(M, ideal, pair, 'cz', prep_iso)))
            k.budget.record('scan', k.system.levels, len(tbs), time.monotonic()-tick)
        return dict(status='PANEL_COMPLETE' if rows else 'REJECTED_EMPTY_HOLD_PANEL', landing=found,
                    guidance=guidance, candidates=rows)

    def cz(self, i):
        pair, panels, confirmed = PAIRS[i], [], []
        start = round(self.template['flux'][i]['start_ns'], 8)
        for recipe in self.protocol.recipes:
            screen = self.screen(pair, recipe, start)
            pool = screen['candidates']
            ranked = sorted(range(len(pool)), key=lambda ix: candidate_rank(pool[ix]))
            # Explicitly verify the best guard objective and a distinct leakage objective.
            choices = ranked[:1]
            if len(ranked) > 1 and self.protocol.finalists_per_recipe == 2:
                choices.append(min(ranked[1:], key=lambda ix: (pool[ix]['metrics']['worst_final_leakage'], ix)))
            panels.append(dict(job=screen['job'], status=screen['status'], landing=screen['landing'],
                               count=len(pool), finalist_indices=choices))
            for ix in choices:
                prop = pool[ix]
                row = self.explicit(prop['waveform'], self.primary, 'full', logical_cz(4, pair), pair, 'cz', role=ROLES[0])
                delta = float(np.linalg.norm(unpack_map(row['map'])-unpack_map(prop['projected_map']), 2))
                confirmed.append(dict(row, waveform=prop['waveform'], panel=screen['job'], index=ix,
                                      projected_forward_error=delta, projection_pass=delta <= MAP_LIMIT))
        eligible = [r for r in confirmed if r['projection_pass']]
        return panels, confirmed, min(eligible, key=key) if eligible else None

    def compile(self, mw, cz, delta):
        now, pulses, flux, frames = self.origin, [], [], []
        e0, idle, e1 = self.template['events']
        gap = round(idle['external_slot_local_idle_end_ns']-idle['external_slot_local_idle_start_ns'], 8)
        for i, event in enumerate((e0, e1)):
            for j in range(4):
                if j == 2:
                    local = wave_context(cz[i]['waveform'])
                    pulse = replace(local.flux[0], start_ns=now)
                    flux.append(pulse)
                    now = pulse.knots()[-1]
                    frames.append((now, local.frames[0][1]))
                p = IQPulse(**mw[MW_NAMES[2*i+j%2]]['waveform']['microwave_charge_coefficient_GHz'][0])
                pulses.append(replace(p, start_ns=now, phase_offset=p.phase_offset-
                                      2*np.pi*(p.carrier_GHz-self.frame[p.node])*(now-p.start_ns)))
                now += p.duration_ns
            old = self.template['microwave'][4*i+3]
            settle = round(event['end_ns']-(old['start_ns']+old['duration_ns']), 8)
            require(settle >= 0 and gap+delta >= 0, 'Invalid slot idle or settling')
            now += settle + (gap+delta if i == 0 else 0.)
        return wave_spec(CalibrationContext(self.origin, now, flux, pulses, frames), self.frame, self.origin)

    @staticmethod
    def brief(row):
        return {k: v for k, v in row.items() if k not in ('map', 'raw_map', 'intervals', 'waveform')}

    def paired(self, wave, numerics, role, full=None):
        rows = dict(full=full if full is not None else
                    self.explicit(wave, numerics, 'full', target(), range(4), 'motif', role=role),
                    no_parasitic=self.explicit(wave, numerics, 'no_parasitic', target(), range(4), 'motif', role=role))
        self.check_pair(rows)
        return rows

    @staticmethod
    def check_pair(rows):
        full, control = (rows[arm] for arm in ARMS)
        a, b = (r['embedding'] for r in (full, control))
        require(full['waveform_sha256'] == control['waveform_sha256'] and full['numerics'] == control['numerics']
                and a['prepared_columns_sha256'] == b['prepared_columns_sha256'] ==
                a['projected_onto_columns_sha256'] == b['projected_onto_columns_sha256'],
                'Comparator changed full-derived preparation/readout or waveform')

    def primary_search(self, out, reuse=None):
        cz = []
        if reuse is None:
            out['idle_reference'] = self.prepare()
            self.stage = 'microwave'
            mw = {}
            for i, name in enumerate(MW_NAMES):
                rows, mw[name] = self.microwave(i)
                out['microwave'][name] = dict(trials=[self.brief(r) for r in rows], winner=mw[name]['job'])
        else:
            out['idle_reference'], out['microwave'], mw = (reuse[k] for k in ('idle_reference', 'microwave', 'jobs'))
            out['reused_from'] = reuse['completion']
            self.frame = out['idle_reference']['shared_native_frame_GHz']
            require(columns_sha256(self.kernel(self.primary).V) == out['idle_reference']['full_idle_columns_sha256'],
                    'Continuation does not use the same full-derived idle coordinates')
        self.stage = 'compound_cz'
        for i in range(2):
            panels, rows, winner = self.cz(i)
            out['cz'][f'CZ{i+1}'] = dict(panels=panels, explicit=[self.brief(r) for r in rows],
                                        winner=winner['job'] if winner else None)
            cz.append(winner)
        if not all(cz):
            raise StageStop('STOPPED_NO_EXPLICIT_CZ', 'At least one pair had no confirmed full-spectrum finalist')
        self.stage = 'chronology_full_selection'
        motifs = []
        for delta in self.protocol.slot_idle_deltas_ns:
            wave = self.compile(mw, cz, delta)
            row = self.explicit(wave, self.primary, 'full', target(), range(4), 'motif', role=ROLES[0])
            motifs.append((row, wave, delta))
            out['motif_trials'].append(dict(slot_idle_delta_ns=delta, **self.brief(row)))
        full, wave, delta = min(motifs, key=lambda item: key(item[0]))
        freeze = dict(waveform=wave, waveform_sha256=signature(wave), frames=binding_frames(wave),
                      selection_job=full['job'], slot_idle_delta_ns=delta,
                      local_primary_pass=all(r['passed'] for r in (*mw.values(), *cz)),
                      local_cz={f'CZ{i+1}': dict(job=r['job'], waveform=r['waveform'], passed=r['passed'])
                                for i, r in enumerate(cz)},
                      local_microwave={n: dict(job=r['job'], waveform=r['waveform'], passed=r['passed']) for n, r in mw.items()})
        self.ledger.event('frozen', freeze)
        out['frozen'] = freeze
        self.stage = 'chronology_frozen_pair'
        arms = self.paired(wave, self.primary, ROLES[0], full=full)
        out['arms'] = {arm: self.brief(row) for arm, row in arms.items()}
        out['contrast'] = shared_native_difference(*(unpack_map(arms[arm]['map']) for arm in ARMS))
        out['status'] = ('PRIMARY_GATES_PASS_AWAITING_INDEPENDENT_ROLES' if freeze['local_primary_pass'] and all(r['passed'] for r in arms.values())
                         else 'PAIRED_DIAGNOSTIC_PRIMARY_GATES_FAILED')

    def refine(self, out, parent, role):
        self.stage = 'frozen_role'
        require(role in ROLES[1:] and self.protocol.numerics(role) != self.primary, 'Invalid independent role')
        freeze = parent['frozen']
        wave, numerics = freeze['waveform'], self.protocol.numerics(role)
        require(signature(wave) == freeze['waveform_sha256'] and freeze['frames'] == binding_frames(wave), 'Freeze changed')
        out['frozen'] = freeze
        for i, pair in enumerate(PAIRS, 1):
            name = f'CZ{i}'
            local = freeze['local_cz'][name]['waveform']
            row = self.explicit(local, numerics, 'full', logical_cz(4, pair), pair, 'cz', role=role)
            out['cz'][name] = self.brief(row)
        # Local MW numerics also stay frozen; no carrier/phase training here.
        for i, name in enumerate(MW_NAMES):
            local = freeze['local_microwave'][name]['waveform']
            p = IQPulse(**local['microwave_charge_coefficient_GHz'][0])
            ideal = logical_rotation(4, p.node, p.angle, 'x' if i%2 else 'y')
            out['microwave'][name] = self.brief(self.explicit(local, numerics, 'full', ideal, (p.node,), 'mw'))
        rows = self.paired(wave, numerics, role)
        movement = {}
        for arm, row in rows.items():
            baseline = parent['primary_jobs'][arm]
            if numerics.levels == self.primary.levels:
                require(row['embedding']['prepared_columns_sha256'] == baseline['embedding']['prepared_columns_sha256'],
                        'Same-level role changed full-derived idle coordinates')
            delta = shared_native_difference(unpack_map(baseline['map']), unpack_map(row['map']))
            leak = max(abs(row['metrics'][k]-baseline['metrics'][k]) for k in ('average_final_leakage', 'worst_final_leakage'))
            movement[arm] = dict(delta, leakage_movement=leak,
                                 passed=max(leak, delta['global_phase_aligned_operator_norm']) <= GATES['movement'])
        out['movement'] = movement
        out['arms'] = {arm: self.brief(row) for arm, row in rows.items()}
        out['status'] = ('ROLE_CHECKS_PASS' if all(x['passed'] for x in rows.values()) and all(x['passed'] for x in movement.values())
                         and all(x['passed'] for x in [*out['cz'].values(), *out['microwave'].values()])
                         else 'ROLE_CHECKS_FAILED')
