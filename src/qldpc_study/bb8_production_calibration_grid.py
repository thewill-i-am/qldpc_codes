"""Frozen V2 numerical contract and measured target-host resource forecast."""

from dataclasses import asdict, replace
import math
import os
import platform
import socket
import time

import numpy as np
import scipy

from .bb8_cz_search import PlateauSpectrum
from .bb8_general_calibration import AS_BYTES, CUTOFF, Numerics
from .bb8_general_calibration_engine import BudgetStop, WallBudget, context_from_spec
from .bb8_joint_composite import ProjectedHold2
from .bb8_production_calibration_engine import PROFILES, compound_metrics, constant_field, wave_context
from .dynamics import logical_cz
from .geometry_risk_pipeline import number, require
from .pulse_calibration import CalibrationContext, IQPulse


GRID = 'BB8_V_L7_L9_N22_CROSSED_V1'
PROFILE = replace(PROFILES['bounded'], primary=Numerics(7, .025), refinement_levels=9, refinement_dt_ns=.0125)
UNITS = ('setup', 'split', 'spectrum', 'action', 'scan')
PROBE_STEPS = 16
PROBE_HOLDS = (8., 12., 16., 24.)
PROBE_FLUX = (.09, .13)
SAFETY_FACTOR = 1.75
RECEIPT_RESERVE_S = 35


def numerics(role):
    return asdict(PROFILE.numerics('primary' if role == 'training' else role))


def grid_contract():
    return dict(grid=GRID, charge_cutoff=CUTOFF, numerics={role: numerics(role) for role in
                ('training', 'primary', 'time_refinement', 'basis_refinement', 'joint_refinement')})


def probe_contract():
    return dict(samples_per_operation=2, flux_Phi0=list(PROBE_FLUX), split_steps=PROBE_STEPS,
                projected_hold_times_ns=list(PROBE_HOLDS), operations=list(UNITS), candidate_waveform=False)


def host():
    return dict(hostname=socket.gethostname(), machine=platform.machine(), python=platform.python_version(),
                numpy=np.__version__, scipy=scipy.__version__, address_space_bytes=AS_BYTES, numeric_threads=1,
                cpu_affinity=sorted(os.sched_getaffinity(0)))


def workload(handoff, role, freeze=None):
    n = numerics(role)
    mesh = n['dt_ns']
    template = handoff.document()['template']
    work = {a: dict.fromkeys(UNITS, 0) for a in (('full',) if role == 'training' else ('full', 'no_parasitic'))}
    for row in work.values():
        row['setup'] = 1

    def charge(arm, ctx):
        bounds = ctx.boundaries()
        for lo, hi in zip(bounds, bounds[1:]):
            if constant_field(ctx, lo, hi) is None:
                work[arm]['split'] += math.ceil((hi-lo)/mesh)
            else:
                # Treat every stationary interval as a cold solve, even if the
                # in-process cache can reuse an identical flux.
                work[arm]['spectrum'] += 1
                work[arm]['action'] += 1

    if role != 'training':
        require(freeze is not None, 'Frozen role work count needs the selected waveform')
        motif = wave_context(freeze['waveform'])
        for arm in work:
            charge(arm, motif)
        for pulse, event in zip(motif.flux, motif.frames, strict=True):
            charge('full', CalibrationContext(pulse.start_ns, pulse.end_ns, [pulse], frames=[event]))
        for entry in freeze['local_microwave'].values():
            charge('full', context_from_spec(entry['waveform']))
        return work

    p = PROFILE
    full = work['full']
    iq = [math.ceil(pulse['duration_ns']/mesh)+1 for pulse in template['microwave']]
    require(len(iq) == 8, 'Unexpected training IQ template')
    full['split'] = sum(iq[i] for i in (0, 1, 4, 5))*len(p.carrier_offsets_MHz)
    starts = len(p.fractions)+len(p.direct_hold_grid_ns[0])
    points = len(p.fractions)*len(p.hold2_offsets_ns)+math.prod(map(len, p.direct_hold_grid_ns))
    edge_cost = []
    for recipe in p.recipes:
        rise, jump, fall = (math.ceil(d/mesh)+1 for d in recipe.edges_ns)
        total = rise+jump+fall
        edge_cost.append(total)
        full['split'] += 2*(rise+fall+(starts+1)*jump+p.finalists_per_recipe*total)
        full['spectrum'] += 2*(2+2*p.finalists_per_recipe)
        full['action'] += 2*(starts+1+2*p.finalists_per_recipe)
        full['scan'] += 2*points
    full['split'] += len(p.slot_idle_deltas_ns)*(sum(iq)+2*max(edge_cost))
    for unit in ('spectrum', 'action'):
        full[unit] += 8*len(p.slot_idle_deltas_ns)
    return work


def estimate(units, samples):
    require(units.keys() == samples.keys(), 'Benchmark arms differ from dispatched work')
    for a, values in samples.items():
        require(values.keys() == set(UNITS) and all(isinstance(v, list) and len(v) == 2 and
                all(number(s) and s > 0 for s in v) for v in values.values()), f'Missing real timing samples: {a}')
    return math.ceil(RECEIPT_RESERVE_S + SAFETY_FACTOR * sum(
        count*max(samples[a][k]) for a, work in units.items() for k, count in work.items()))


def measure(search, role, budget, arms):
    """Two cold timings per distinct operation/arm, with no candidate evolution."""
    n = PROFILE.numerics('primary' if role == 'training' else role)
    rows, p = {}, (0, 1)
    ideal = logical_cz(4, p)
    for arm in arms:
        samples = rows[arm] = {k: [] for k in UNITS}

        def timed(kind, count, call):
            budget.guard(kind, n.levels, count)
            tick = time.monotonic()
            out = call()
            samples[kind].append((time.monotonic()-tick)/count)
            budget.record(kind, n.levels, count, time.monotonic()-tick)
            return out

        for j, flux in enumerate(PROBE_FLUX):
            search.kernels.clear()
            kernel = timed('setup', 1, lambda: search.kernel(n, arm))
            field = [flux, 0., 0., 0.]
            spec = timed('spectrum', 1, lambda: PlateauSpectrum(kernel.system, field))
            W = timed('action', 1, lambda: spec.action(kernel.V, PROBE_HOLDS[j]))
            duration = PROBE_STEPS*n.dt_ns
            # Non-candidate short IQ load at fixed nonzero flux, with no frozen
            # waveform or archive prefix in the benchmark.
            class ProbeFlux:
                node = 0

                def value(self, t):
                    return flux + .007*t/duration

            pulse = IQPulse(1, 0., duration, math.pi/2, .4, float(kernel.reference.energies_GHz[4]))
            ctx = CalibrationContext(0., duration, [ProbeFlux()], [pulse])
            timed('split', PROBE_STEPS, lambda: kernel.split_step(0., duration, ctx, np.zeros(4), n.dt_ns, W))

            def scan():
                panels = [ProjectedHold2(e+spec.center, Q.T@W[idx], (Q.T@kernel.V[idx]).conj().T)
                          for idx, e, Q in spec.blocks]
                for M in sum(q.maps(PROBE_HOLDS) for q in panels):
                    compound_metrics(M, ideal, p, 'cz', 0.)
            timed('scan', len(PROBE_HOLDS), scan)
            del spec, kernel, W
    return rows


class MeasuredBudget(WallBudget):
    def __init__(self, end, measured=False):
        super().__init__(end)
        self.measured = measured

    def guard(self, kind, L, units):
        # Only a short measurement may start cold. These floors are not a
        # production forecast; the independently measured samples seed work.
        floor = 0. if self.measured else {'setup': 4., 'split': .02, 'spectrum': 32. if L == 9 else 3.,
                                          'action': .12, 'scan': .05}[kind]
        estimate_s = SAFETY_FACTOR*units*max(floor, self.observed.get((kind, L), 0.))
        if time.monotonic()+estimate_s+2 >= self.end:
            raise BudgetStop(f'{kind}: {estimate_s:.3f}s does not fit')
