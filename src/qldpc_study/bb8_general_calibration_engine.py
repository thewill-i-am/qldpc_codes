"""Bounded matrix-driven local search and physical-column BB8 chronology."""

from collections import OrderedDict
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
import math
import time

import numpy as np
from scipy.optimize import brentq

from .bb8_cz_composition import offsets_through, project, target as motif_target
from .bb8_cz_search import PlateauSpectrum, ShapedFlux, fit_active
from .bb8_general_calibration import (CUTOFF, EMBEDDING_POLICY, FAMILY, FRAME_KEY, GATES, MW_NAMES,
                                      PAIRS, PROOF_NUMERICS, risk_admission)
from .bb8_recalibration import MWChoice, phase_observables, physical_mw
from .dynamics import logical_cz, logical_rotation, map_difference, map_metrics
from .fused_charge_propagation import FusedChargeSplit
from .geometry_risk_pipeline import number, require, signature, validate_matrix
from .hamiltonian import TransmonSystem
from .pulse_calibration import CalibrationContext, IQPulse
from .stationary_propagation import SegmentContext, StationaryPropagator


class BudgetStop(RuntimeError):
    pass


class WallBudget:
    def __init__(self, end):
        self.end = end
        self.observed = {}

    def guard(self, kind, L, units):
        # Cold host forecast (split seconds/step; complete parity solve seconds).
        base = {'split': .0015*(L/4)**4, 'spectrum': .03*(L/4)**12,
                'setup': .3*(L/4)**6, 'scan': .001*(L/4)**4}[kind]
        estimate = max(base, self.observed.get((kind, L), 0)) * units
        if time.monotonic() + 1.5*estimate + 2 >= self.end:
            raise BudgetStop(f'{kind}: L{L}, {units} units; conservative forecast {1.5*estimate:.2f}s does not fit')

    def record(self, kind, L, units, elapsed):
        self.observed[kind, L] = max(self.observed.get((kind, L), 0), elapsed/units)


def matrix_system(doc, levels, arm):
    """Build H from the actual unmodified SI capacitance (never from its archive label)."""
    require(arm in ('full', 'no_parasitic') and doc['cutoff'] == CUTOFF and
            doc['CJ_F'] == doc['idle_flux_Phi0'] == 0 and doc['terminal_order'] == ['X0', 'D4', 'X1', 'D5']
            and doc['em']['terminal_order'] == doc['terminal_order'], 'Unsupported BB8 model contract')
    em = doc['em']
    payload = {k: em[k] for k in ('C_F', 'C_inverse_per_F')}
    require(signature(payload) == em['matrix_payload_sha256'], 'Matrix payload digest differs')
    validated = validate_matrix(em)
    EJ = doc['EJ_GHz']
    require(len(EJ) == 4 and all(number(x) and x > 0 for x in EJ), 'Invalid EJ')
    return TransmonSystem(validated['C'], EJ, levels, CUTOFF,
                          pair_mask=None if arm == 'full' else PAIRS)


def pack_map(M):
    return dict(real=M.real.tolist(), imag=M.imag.tolist())


def unpack_map(doc):
    M = np.empty(np.shape(doc['real']), dtype=np.complex128)
    M.real, M.imag = doc['real'], doc['imag']
    return M


def defect(W):
    return float(np.linalg.norm(W.conj().T @ W - np.eye(16), 2))


def columns_sha256(W):
    """Digest of the shaped, big-endian-label column matrix in C-order complex128 LE."""
    return sha256(f'{W.shape}:complex128-le-c\n'.encode() + np.asarray(W, dtype='<c16').tobytes()).hexdigest()


@dataclass(frozen=True)
class FullIdleReference:
    vectors: np.ndarray
    energies_GHz: tuple[float, ...]
    minimum_assignment_weight: float

    @classmethod
    def from_full(cls, system):
        dressed = system.computational_embedding()
        V = dressed['embedding']
        # Back with immutable bytes, not a writeable view with a mutable owner.
        exact = np.frombuffer(np.asarray(V, dtype='<c16').tobytes(), dtype='<c16').reshape(V.shape)
        require(defect(exact) <= GATES['isometry'], 'Full-arm reference isometry failed')
        return cls(exact, tuple(dressed['energies_GHz']), dressed['minimum_assignment_weight'])


def physical_waveform(wave):
    """Canonical semantics, also accepting the legacy spelling for pinned frozen-only replay."""
    frame = FRAME_KEY if FRAME_KEY in wave else 'common_frame_GHz'
    require(set(wave) == {'family', 'start_ns', 'end_ns', 'origin_ns', frame,
                         'microwave_charge_coefficient_GHz', 'flux_Phi0', 'frame_events_rad'},
            'Unexpected waveform specification')
    return {k: v for k, v in wave.items() if k not in ('family', frame)} | {FRAME_KEY: wave[frame]}


def shared_native_difference(a, b):
    return dict(map_difference(a, b), scope='Same full-arm native frame; one Hilbert–Schmidt global phase aligned')


def gate_metrics(M, ideal, active, kind, iso):
    m = map_metrics(M, ideal)
    checks = dict(overlap=m['average_target_overlap'] >= GATES['overlap'],
                  mean_leakage=m['average_final_leakage'] <= GATES['leakage'],
                  worst_leakage=m['worst_final_leakage'] <= GATES['leakage'],
                  isometry=iso <= GATES['isometry'])
    phase = None
    burden = [(1-m['average_target_overlap'])/(1-GATES['overlap']),
              m['average_final_leakage']/GATES['leakage'], m['worst_final_leakage']/GATES['leakage']]
    if kind != 'motif':
        phase = phase_observables(M, ideal, active)
        phase_limit = GATES['phase_rad']
        spread = phase['spectator_conditional_spread_rad']
        checks.update(relative_diagonal=phase['min_ideal_relative_diagonal'] >= GATES['min_diagonal'],
                      spectator_phase=spread <= phase_limit)
        burden.append(spread/phase_limit)
        if kind == 'cz':
            active_error = max(map(abs, phase['conditional_pair_error_rad'][f'{active[0]}-{active[1]}']))
            ret = phase['phase_free_basis_return']
            checks.update(active_phase=active_error <= phase_limit, basis_return=ret >= GATES['basis_return'])
            burden.extend((active_error/phase_limit, (1-ret)/(1-GATES['basis_return']),
                           (1-phase['min_ideal_relative_diagonal'])/(1-GATES['min_diagonal'])))
    return dict(metrics=m, phase=phase, checks=checks, passed=all(checks.values()),
                utilization=max(burden), maximum_isometry_defect=iso)


def key(row):
    return (not row['passed'], row['utilization'], -row['metrics']['average_target_overlap'], row['job'])


def spec(context, frequency, origin):
    return dict(family=FAMILY, start_ns=context.start_ns, end_ns=context.end_ns,
                origin_ns=origin, **{FRAME_KEY: list(frequency)},
                microwave_charge_coefficient_GHz=[asdict(p) for p in context.microwave],
                flux_Phi0=[asdict(p) for p in context.flux],
                frame_events_rad=[[t, list(a)] for t, a in context.frames])


def context_from_spec(wave):
    return CalibrationContext(wave['start_ns'], wave['end_ns'],
                              [ShapedFlux(**p) for p in wave['flux_Phi0']],
                              [IQPulse(**p) for p in wave['microwave_charge_coefficient_GHz']],
                              wave['frame_events_rad'])


def compile_motif(template, mw_winners, cz_winners, choice, frame):
    """Compile consecutive physical pulses; carry only newly selected active local Zs."""
    origin = now = template['start_ns']
    events = template['events']
    idle = events[1]['external_slot_local_idle_end_ns'] - events[1]['external_slot_local_idle_start_ns']
    pulses, flux, frames = [], [], []
    for i, pair in enumerate(PAIRS):
        for j in range(4):
            if j == 2:
                picked = cz_winners[i]['waveform']
                cz = replace(ShapedFlux(**picked['flux_Phi0'][0]), start_ns=now)
                require(cz.node == pair[0], 'Wrong selected flux terminal')
                flux.append(cz)
                now += cz.duration_ns
                frames.append((now, picked['frame_events_rad'][0][1]))
            mw = mw_winners[MW_NAMES[2*i+j%2]]['waveform']
            p = IQPulse(**mw['microwave_charge_coefficient_GHz'][0])
            require(p.node == pair[1] and p.origin_ns == origin, 'Wrong selected IQ terminal or origin')
            # Re-anchor detuned carriers at the shifted midpoint against the SAME frame.
            p = replace(p, start_ns=now, phase_offset=p.phase_offset -
                        2*np.pi*(p.carrier_GHz-frame[p.node])*(now-p.start_ns))
            pulses.append(p)
            now += p.duration_ns
        event = events[0 if i == 0 else 2]
        last = template['microwave'][4*i+3]
        settle = event['end_ns'] - (last['start_ns'] + last['duration_ns'])
        require(settle >= 0 and idle+choice.slot_idle_delta_ns >= 0, 'Negative chronological idle')
        now += settle
        if i == 0:
            now += idle + choice.slot_idle_delta_ns
    return CalibrationContext(origin, now, flux, pulses, frames)


class Kernel:
    def __init__(self, system, budget, full_reference):
        self.system, self.budget = system, budget
        self.split = FusedChargeSplit(system)
        self.reference = full_reference
        self.V = self.reference.vectors
        require(self.V.shape == (system.dimension, 16) and not self.V.flags.writeable,
                'Full-arm reference does not match physical model dimension')
        self.spectra = OrderedDict()

    def run_timed(self, kind, units, evaluate):
        L = self.system.levels
        self.budget.guard(kind, L, units)
        t0 = time.monotonic()
        result = evaluate()
        self.budget.record(kind, L, units, time.monotonic()-t0)
        return result

    def spectrum(self, flux):
        key = tuple(flux)
        if key not in self.spectra:
            if len(self.spectra) >= (1 if self.system.levels >= 8 else 3):
                self.spectra.popitem(last=False)
            self.spectra[key] = self.run_timed('spectrum', 1, lambda: PlateauSpectrum(self.system, flux))
        self.spectra.move_to_end(key)
        return self.spectra[key]

    def split_step(self, lo, hi, context, offset, dt, W):
        sub = SegmentContext(lo, hi, context.flux, context.microwave, [(lo, offset)])
        steps = math.ceil((hi-lo)/dt)
        return self.run_timed('split', steps, lambda: self.split.evolve(sub, dt, embedding=W))

    def evolve(self, wave, numerics, *, save_columns=False):
        context = context_from_spec(wave)
        # Sealed split takes an n01-normalized IQ scale and divides it by n01.
        # The authoritative wave stores the coefficient of physical charge n_i.
        context.microwave = [replace(p, scale=p.scale*self.system.modes[p.node].charge[0,1])
                             for p in context.microwave]
        W = self.V.copy()
        audit = dict(policy=EMBEDDING_POLICY, prepared_columns_sha256=columns_sha256(W))
        bounds, trace = context.boundaries(), []
        for lo, hi in zip(bounds, bounds[1:]):
            constant = StationaryPropagator.constant_flux(self, context, lo, hi)
            if constant is not None:
                s = self.spectrum(constant)
                error = s.error_estimate(hi-lo)
                require(error <= 1e-6, 'Complete stationary eigensystem error bound exceeded')
                W = s.action(W, hi-lo)
                detail = dict(method='complete_retained_eigensystem', error_estimate=error, split_steps=0)
            else:
                evolved = self.split_step(lo, hi, context, offsets_through(context, lo), numerics.dt_ns, W)
                W = evolved['final_states']
                detail = dict(method='fused_charge_split', split_steps=evolved['steps'])
            err = defect(W)
            require(np.isfinite(W).all() and err <= GATES['isometry'], 'Physical-column isometry guard failed')
            raw = self.V.conj().T @ W
            metrics = map_metrics(raw, np.eye(16))
            trace.append(dict(start_ns=lo, end_ns=hi, isometry_defect=err, **detail,
                              mean_leakage=metrics['average_final_leakage'],
                              worst_leakage=metrics['worst_final_leakage']))
        audit.update(projected_onto_columns_sha256=columns_sha256(self.V),
                     endpoint_columns_sha256=columns_sha256(W))
        if save_columns:
            audit.update(reference_columns=pack_map(self.V), endpoint_columns=pack_map(W))
        return project(raw, wave[FRAME_KEY], context.end_ns, wave['origin_ns'],
                       offsets_through(context, context.end_ns), start_ns=context.start_ns,
                       start_offsets=np.zeros(4)), trace, audit


class Search:
    def __init__(self, handoff, ledger, protocol, budget):
        self.doc, self.ledger = handoff.document(), ledger
        self.protocol, self.budget, self.kernels = protocol, budget, {}
        self.template = self.doc['template']
        self.origin = self.template['start_ns']
        self.primary = protocol.primary if protocol is not None else PROOF_NUMERICS

    def kernel(self, numerics, arm='full'):
        key = numerics.levels, arm
        if key not in self.kernels:
            full = self.kernel(numerics, 'full') if arm == 'no_parasitic' else None
            self.budget.guard('setup', numerics.levels, 1)
            t0 = time.monotonic()
            system = matrix_system(self.doc, numerics.levels, arm)
            if full is not None:
                require(all(np.array_equal(a.charge, b.charge) for a, b in zip(system.modes, full.system.modes, strict=True)),
                        'Pair mask unexpectedly changed the physical drive coordinates')
            reference = FullIdleReference.from_full(system) if full is None else full.reference
            self.kernels[key] = Kernel(system, self.budget, reference)
            self.budget.record('setup', numerics.levels, 1, time.monotonic()-t0)
        return self.kernels[key]

    def prepare(self):
        def derive():
            k = self.kernel(self.primary)
            e = np.asarray(k.reference.energies_GHz)
            return dict(**{FRAME_KEY: (e[[8,4,2,1]]-e[0]).tolist()},
                        n01=[float(mode.charge[0,1]) for mode in k.system.modes],
                        full_idle_assignment_weight=k.reference.minimum_assignment_weight,
                        full_idle_columns_sha256=columns_sha256(k.V))
        static = self.ledger.evaluate(dict(operation='idle_full_reference', L=self.primary.levels), derive)
        self.frame, self.n01 = static[FRAME_KEY], static['n01']
        return static

    def explicit(self, wave, numerics, arm, ideal, active, kind, *, save_columns=False):
        physical = dict(operation='explicit', arm=arm, numerics=asdict(numerics), waveform=wave,
                        target=kind, active=list(active), cutoff=CUTOFF, embedding_policy=EMBEDDING_POLICY)

        def run():
            t0 = time.monotonic()
            k = self.kernel(numerics, arm)
            M, trace, audit = k.evolve(wave, numerics, save_columns=save_columns)
            return dict(**gate_metrics(M, ideal, active, kind, max(t['isometry_defect'] for t in trace)),
                        arm=arm, numerics=asdict(numerics), waveform=wave, waveform_sha256=signature(wave),
                        physical_waveform_sha256=signature(physical_waveform(wave)), embedding=audit,
                        map=pack_map(M), intervals=trace, seconds=time.monotonic()-t0,
                        full_idle_assignment_weight=k.reference.minimum_assignment_weight)
        return self.ledger.evaluate(physical, run)

    @staticmethod
    def verify_pair(full, pair):
        a, b = full['embedding'], pair['embedding']
        require((full['arm'], pair['arm']) == ('full', 'no_parasitic') and
                full['numerics'] == pair['numerics'] and full['waveform'] == pair['waveform'] and
                full['waveform_sha256'] == pair['waveform_sha256'] == signature(full['waveform']) and
                full['physical_waveform_sha256'] == pair['physical_waveform_sha256'] ==
                signature(physical_waveform(full['waveform'])) and
                a['policy'] == b['policy'] == EMBEDDING_POLICY and
                a['prepared_columns_sha256'] == b['prepared_columns_sha256'] ==
                a['projected_onto_columns_sha256'] == b['projected_onto_columns_sha256'],
                'Counterfactual changed waveform, preparation, projection or numerical role')
        return a['prepared_columns_sha256']

    def replay_frozen_proof(self, parent):
        """No search; propagate only the original selection in both arms with shared V."""
        ref = self.prepare()
        legacy = parent['frozen']['waveform']
        semantics = physical_waveform(legacy)
        require(np.max(np.abs(np.asarray(semantics[FRAME_KEY])-self.frame)) <= 1e-12,
                'Frozen native frame does not belong to the verified full idle reference')
        # Only the family and field name change; retain exact serialized frequencies and IQ phase law.
        wave = dict(family=FAMILY, **semantics)
        require(physical_waveform(wave) == semantics, 'Legacy frozen physical waveform changed')
        ideal = motif_target()
        freeze = dict(parent=parent['provenance'], waveform=wave, waveform_sha256=signature(wave),
                      physical_waveform_sha256=signature(semantics),
                      full_idle_columns_sha256=ref['full_idle_columns_sha256'])
        self.ledger.event('frozen-motif', freeze)
        full, pair = (self.explicit(wave, self.primary, arm, ideal, range(4), 'motif', save_columns=True)
                      for arm in ('full', 'no_parasitic'))
        basis = self.verify_pair(full, pair)
        require(basis == ref['full_idle_columns_sha256'], 'Actual column reference differs from full idle receipt')
        proof = {}
        context = context_from_spec(wave)
        for row in (full, pair):
            audit = row['embedding']
            V, W = (unpack_map(audit[k]) for k in ('reference_columns', 'endpoint_columns'))
            require(V.shape == W.shape == (self.primary.levels**4, 16) and
                    columns_sha256(V) == basis and columns_sha256(W) == audit['endpoint_columns_sha256'] and
                    max(defect(V), defect(W)) <= GATES['isometry'], 'Stored columns failed exact proof readback')
            rebuilt = project(V.conj().T @ W, wave[FRAME_KEY], context.end_ns, wave['origin_ns'],
                              offsets_through(context, context.end_ns), start_ns=context.start_ns,
                              start_offsets=np.zeros(4))
            error = float(np.linalg.norm(rebuilt-unpack_map(row['map']), 2))
            require(error <= 1e-12, 'Published map differs from shared-V projection of physical columns')
            proof[row['arm']] = dict(job=row['job'], map_readback_error=error, gate_passed=row['passed'],
                                     metrics=row['metrics'], endpoint_columns_sha256=audit['endpoint_columns_sha256'],
                                     prepared_columns_sha256=audit['prepared_columns_sha256'],
                                     projected_onto_columns_sha256=audit['projected_onto_columns_sha256'])
        out = dict(family=FAMILY, archive_provenance_only=self.doc['em']['archive'],
                   matrix_payload_sha256=self.doc['em']['matrix_payload_sha256'],
                   full_idle_columns_sha256=basis, **{FRAME_KEY: wave[FRAME_KEY]},
                   frozen=freeze, arms=proof, status='VERIFIED_SHARED_NATIVE_PROPAGATION',
                   contrast=shared_native_difference(unpack_map(full['map']), unpack_map(pair['map'])),
                   validation=dict(status='WITHHELD_PRIMARY_GATES' if not full['passed'] else
                                          'WITHHELD_NO_PROOF_PROFILE_HOLDOUTS'))
        return dict(out, risk_admission=risk_admission(out))

    def microwave(self, i):
        base = IQPulse(**self.template['microwave'][(i//2)*4 + i%2])
        ideal = logical_rotation(4, base.node, base.angle, 'x' if i%2 else 'y')
        rows = []
        for offset in self.protocol.carrier_offsets_MHz:
            choice = MWChoice(1000*(self.frame[base.node]-base.carrier_GHz)+offset)
            pulse = physical_mw(base, choice, self.frame[base.node], self.n01[base.node])
            wave = spec(CalibrationContext(pulse.start_ns, pulse.start_ns+pulse.duration_ns,
                                          microwave=[pulse]), self.frame, self.origin)
            rows.append(self.explicit(wave, self.primary, 'full', ideal, (base.node,), 'mw'))
        return rows, min(rows, key=key)

    def cz_screen(self, old, pair, recipe):
        first, last, step = self.protocol.hold_ns_first_last_step
        ideal = logical_cz(4, pair)
        physical = dict(operation='complete_retained_projected_cz_screen', pair=list(pair),
                        numerics=asdict(self.primary), recipe=asdict(recipe), holds=[first, last, step])

        def run():
            k = self.kernel(self.primary)
            node, other = pair

            def detuning(flux):
                e = k.system.modes[node].spectrum(flux)[0]
                return 1000*(e[2]-e[1]-k.system.modes[other].energies[1])

            sought = detuning(old['amplitude']) + recipe.detuning_delta_MHz
            if (detuning(0.)-sought)*(detuning(.3)-sought) > 0:
                return dict(status='NO_ROOT_IN_REGISTERED_FLUX_DOMAIN', detuning_MHz=sought)
            amplitude = brentq(lambda a: detuning(a)-sought, 0., .3, xtol=1e-14)
            pulse = ShapedFlux(node, old['start_ns'], amplitude, recipe.ramp_ns, 0., recipe.shape)
            flux = np.zeros(4)
            flux[node] = amplitude
            s = k.spectrum(flux)
            require(np.max(abs(k.V.imag)) <= 1e-12 and s.error_estimate(last) <= 1e-6,
                    'Projected screen requires a real idle gauge and verified stationary eigensystem')
            # Equal meshes for symmetric edges: for real H and symmetric time stepping,
            # V† U_fall = (U_rise V)^T. Verify this against explicit propagation below.
            local = replace(pulse, start_ns=0.)
            A = k.split_step(0., pulse.ramp_ns, CalibrationContext(0., pulse.duration_ns, flux=[local]),
                             np.zeros(4), self.primary.dt_ns, k.V.real)['final_states']
            iso = defect(A)
            require(iso <= GATES['isometry'], 'Rise isometry failed')
            holds = list(range(first, last+1, step))
            k.budget.guard('scan', self.primary.levels, len(holds))
            tick = time.monotonic()
            best, panel, ix = None, [], 0
            for maps in s.projected(A, holds):
                for raw in maps:
                    hold = holds[ix]
                    ix += 1
                    p = replace(pulse, hold_ns=float(hold))
                    end = p.start_ns+p.duration_ns
                    framed = project(raw, self.frame, end, self.origin, np.zeros(4),
                                     start_ns=p.start_ns, start_offsets=np.zeros(4))
                    angles = fit_active(framed[None], ideal, pair)[0]
                    M = project(raw, self.frame, end, self.origin, angles,
                                start_ns=p.start_ns, start_offsets=np.zeros(4))
                    g = gate_metrics(M, ideal, pair, 'cz', iso)
                    rank = (not g['passed'], g['utilization'], -g['metrics']['average_target_overlap'], hold)
                    panel.append([hold, g['utilization'], g['metrics']['average_target_overlap'],
                                  g['metrics']['worst_final_leakage']])
                    if best is None or rank < best[0]:
                        wave = spec(CalibrationContext(p.start_ns, end, flux=[p], frames=[(end, angles)]),
                                    self.frame, self.origin)
                        best = rank, wave, M
            k.budget.record('scan', self.primary.levels, len(holds), time.monotonic()-tick)
            return dict(status='PROJECTED_WINNER_PENDING_EXPLICIT', waveform=best[1], map=pack_map(best[2]),
                        amplitude_Phi0=amplitude, detuning_MHz=sought, panel=panel)
        return self.ledger.evaluate(physical, run)

    def cz(self, i):
        pair, old = PAIRS[i], self.template['flux'][i]
        rows, screens = [], []
        for recipe in self.protocol.cz:
            screen = self.cz_screen(old, pair, recipe)
            screens.append(dict(job=screen['job'], status=screen['status'],
                                hold_count=len(screen.get('panel', []))))
            if 'waveform' not in screen:
                continue
            row = self.explicit(screen['waveform'], self.primary, 'full', logical_cz(4, pair), pair, 'cz')
            shortcut = map_difference(unpack_map(screen['map']), unpack_map(row['map']))
            # Initial eligibility is always explicit. A failed directional shortcut
            # invalidates this proposal for qualification (but retains diagnostics).
            ok = shortcut['global_phase_aligned_operator_norm'] <= 5e-10
            rows.append(dict(row, projected_job=screen['job'], shortcut_check=dict(shortcut, passed=ok),
                             passed=row['passed'] and ok))
        return screens, rows, min(rows, key=key) if rows else None

    def convergence(self, base, ideal, active, kind):
        checks = {}
        for role, setting in self.protocol.holdouts():
            chk = self.explicit(base['waveform'], setting, base['arm'], ideal, active, kind)
            require(chk['waveform_sha256'] == base['waveform_sha256'], 'Holdout waveform is not frozen')
            diff = shared_native_difference(unpack_map(base['map']), unpack_map(chk['map']))
            movement = max(abs(base['metrics'][k]-chk['metrics'][k]) for k in
                           ('average_final_leakage', 'worst_final_leakage'))
            numerical = max(diff['global_phase_aligned_operator_norm'], movement) <= GATES['movement']
            checks[role] = dict(job=chk['job'], **diff, leakage_movement=movement,
                                embedding=chk['embedding'], engineering_gate=chk['passed'], passed=numerical and
                                (chk['arm'] == 'no_parasitic' or chk['passed']))
        return checks

    @staticmethod
    def brief(row):
        return {k: v for k, v in row.items() if k not in ('map', 'intervals')}

    def run(self):
        out = dict(family=FAMILY, matrix_payload_sha256=self.doc['em']['matrix_payload_sha256'],
                   archive_provenance_only=self.doc['em']['archive'], diagnostic_protocol=self.protocol.diagnostic,
                   warm_start=dict(status='NOT_RUN', classes={}), cz=dict(status='NOT_RUN', pairs={}),
                   optimize_motif=dict(status='NOT_RUN', full_trials=[]),
                   validation=dict(status='NOT_RUN'))
        stage = 'warm_start'
        try:
            self._run(out)
        except BudgetStop as exc:
            stage = next((k for k in ('warm_start', 'cz', 'optimize_motif', 'validation')
                          if out[k]['status'] == 'RUNNING'), stage)
            out[stage].update(status='STOPPED_BUDGET', detail=str(exc))
        out['risk_admission'] = risk_admission(out)
        return out

    def _run(self, out):
        out['warm_start']['status'] = 'RUNNING'
        out['idle_reference'] = self.prepare()
        mw, cz = {}, []
        for i, name in enumerate(MW_NAMES):
            rows, mw[name] = self.microwave(i)
            out['warm_start']['classes'][name] = dict(trials=[self.brief(r) for r in rows], winner=mw[name]['job'])
        out['warm_start']['status'] = ('LOCAL_PRIMARY_GATES_PASS' if all(r['passed'] for r in mw.values())
                                       else 'COMPLETED_WITH_MW_GATE_FAILURES')
        out['cz']['status'] = 'RUNNING'
        for i in range(2):
            screens, rows, winner = self.cz(i)
            out['cz']['pairs'][f'CZ{i+1}'] = dict(screens=screens, explicit=[self.brief(r) for r in rows],
                                                  winner=winner['job'] if winner is not None else None)
            cz.append(winner)
        cz_ok = all(r is not None and r['passed'] for r in cz)
        local_ok = cz_ok and all(r['passed'] for r in mw.values())
        out['cz']['status'] = 'LOCAL_PRIMARY_GATES_PASS' if cz_ok else 'COMPLETED_WITH_CZ_GATE_FAILURES'
        opt = out['optimize_motif']
        val = out['validation']
        if any(r is None for r in cz) or not (local_ok or self.protocol.diagnostic):
            opt['status'] = 'WITHHELD_LOCAL_SELECTION_GATES'
            val['status'] = 'WITHHELD_NO_FROZEN_MOTIF'
            return
        opt['status'] = 'RUNNING'
        full_rows = []
        ideal = motif_target()
        for choice in self.protocol.motif:
            context = compile_motif(self.template, mw, cz, choice, self.frame)
            wave = spec(context, self.frame, self.origin)
            row = self.explicit(wave, self.primary, 'full', ideal, range(4), 'motif')
            full_rows.append(row)
            opt['full_trials'].append(dict(choice=asdict(choice), **self.brief(row)))
        full = min(full_rows, key=key)
        freeze = dict(full_job=full['job'], waveform=full['waveform'], waveform_sha256=full['waveform_sha256'],
                      parent_local_jobs=[r['job'] for r in (*mw.values(), *cz)])
        self.ledger.event('frozen-motif', freeze)
        opt.update(frozen=freeze)
        if not (full['passed'] or self.protocol.diagnostic):
            opt['status'] = 'COMPLETED_FULL_MOTIF_GATE_FAILURE'
            val['status'] = 'WITHHELD_FULL_MOTIF_GATE'
            return
        pair = self.explicit(freeze['waveform'], self.primary, 'no_parasitic', ideal, range(4), 'motif')
        self.verify_pair(full, pair)
        opt.update(status='COMPLETED_SAME_WAVEFORM_PAIR', counterfactual=self.brief(pair),
                   contrast=shared_native_difference(unpack_map(full['map']), unpack_map(pair['map'])))
        if not local_ok or not full['passed'] or self.protocol.diagnostic:
            val.update(status='WITHHELD_PRIMARY_GATES' if not (local_ok and full['passed']) else
                       'WITHHELD_DIAGNOSTIC_PROTOCOL', local_primary_pass=local_ok,
                       full_motif_primary_pass=full['passed'])
            return
        val.update(status='RUNNING', checks={})
        for i, (name, r) in enumerate(mw.items()):
            p = IQPulse(**r['waveform']['microwave_charge_coefficient_GHz'][0])
            U = logical_rotation(4, p.node, p.angle, 'x' if i%2 else 'y')
            val['checks'][name] = self.convergence(r, U, (p.node,), 'mw')
        for i, (r, active) in enumerate(zip(cz, PAIRS, strict=True), 1):
            val['checks'][f'CZ{i}'] = self.convergence(r, logical_cz(4, active), active, 'cz')
        for r in (full, pair):
            val['checks'][r['arm']] = self.convergence(r, ideal, range(4), 'motif')
        for role, _ in self.protocol.holdouts():
            a, b = (val['checks'][arm][role]['embedding'] for arm in ('full', 'no_parasitic'))
            require(a['prepared_columns_sha256'] == b['prepared_columns_sha256'] ==
                    a['projected_onto_columns_sha256'] == b['projected_onto_columns_sha256'],
                    f'{role}: comparator differs in preparation or projection')
        passed = all(v['passed'] for roles in val['checks'].values() for v in roles.values())
        val['status'] = ('FROZEN_FULL_AND_COUNTERFACTUAL_NUMERICS_PASS' if passed else
                         'COMPLETED_HOLDOUT_GATES_FAILED')
