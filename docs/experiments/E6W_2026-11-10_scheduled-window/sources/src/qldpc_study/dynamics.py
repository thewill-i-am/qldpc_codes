"""Unitary multilevel propagation and leakage-aware computational-map diagnostics."""

from dataclasses import dataclass, field
import itertools

import numpy as np
from scipy.linalg import eigh
from scipy.special import erf

from .hamiltonian import apply_local, tensor_operator


@dataclass
class FluxPulse:
    node: int
    start_ns: float
    duration_ns: float
    amplitude: float

    def value(self, t):
        x = (t-self.start_ns)/self.duration_ns
        return self.amplitude*np.sin(np.pi*x)**2 if 0 < x < 1 else 0.0


@dataclass
class MicrowavePulse:
    node: int
    start_ns: float
    duration_ns: float
    angle: float
    phase: float
    carrier_GHz: float
    scale: float = 1.0
    origin_ns: float = 0.0

    def envelope_integral(self):
        sigma = self.duration_ns/4
        return sigma*np.sqrt(2*np.pi)*erf(self.duration_ns/(2*np.sqrt(2)*sigma))

    def value(self, t):
        x = t-self.start_ns
        if not 0 < x < self.duration_ns:
            return 0.0
        envelope = np.exp(-.5*((x-self.duration_ns/2)/(self.duration_ns/4))**2)
        amplitude = self.scale*self.angle/(2*np.pi*self.envelope_integral())
        return amplitude*envelope*np.cos(2*np.pi*self.carrier_GHz*(t-self.origin_ns)+self.phase)


@dataclass
class EvolutionContext:
    start_ns: float
    end_ns: float
    flux: list = field(default_factory=list)
    microwave: list = field(default_factory=list)
    frames: list = field(default_factory=list)  # (absolute time, local relative-phase corrections)
    name: str = 'context'

    def boundaries(self):
        values = [self.start_ns, self.end_ns]
        for pulse in [*self.flux, *self.microwave]:
            values += [pulse.start_ns, pulse.start_ns+pulse.duration_ns]
        values += [time for time, _ in self.frames]
        if min(values) < self.start_ns or max(values) > self.end_ns:
            raise ValueError("Control lies outside the evolution window")
        return sorted(set(values))


def logical_rotation(nodes, target, angle, axis):
    if axis not in ('x', 'y'):
        raise ValueError("Expected x or y axis")
    pauli = np.array([[0, 1], [1, 0]], complex) if axis == 'x' else np.array([[0, -1j], [1j, 0]])
    rotation = np.cos(angle/2)*np.eye(2)-1j*np.sin(angle/2)*pauli
    return tensor_operator([rotation if i == target else np.eye(2) for i in range(nodes)])


def logical_cz(nodes, pair):
    bits = np.array(list(itertools.product(range(2), repeat=nodes)))
    return np.diag((-1.)**(bits[:, pair[0]]*bits[:, pair[1]])).astype(complex)


def logical_cnot(nodes, control, target):
    bits = list(itertools.product(range(2), repeat=nodes))
    output = np.zeros((len(bits), len(bits)), complex)
    for column, bit in enumerate(bits):
        changed = list(bit)
        changed[target] ^= bit[control]
        output[bits.index(tuple(changed)), column] = 1
    return output


def average_overlap(computational_map, target):
    """Haar-average target-state overlap, including lost computational population."""
    M = np.asarray(computational_map)
    d = M.shape[0]
    return float((np.linalg.norm(M, 'fro')**2 + abs(np.trace(target.conj().T @ M))**2)/(d*(d+1)))


def map_metrics(M, target):
    d = M.shape[0]
    survival = M.conj().T @ M
    eigenvalues = np.linalg.eigvalsh(survival)
    return dict(average_target_overlap=average_overlap(M, target),
        entanglement_overlap=float(abs(np.trace(target.conj().T @ M))**2/d**2),
        average_final_leakage=float(np.clip(1-np.trace(survival).real/d, 0, 1)),
        worst_final_leakage=float(np.clip(1-eigenvalues.min(), 0, 1)),
        max_basis_population_transfer=float(np.max(abs(M-np.diag(np.diag(M)))**2)),
        computational_trace_preservation_defect=float(np.linalg.norm(survival-np.eye(d), 2)),
        leakage_policy='No projection renormalization; loss from the idle-dressed computational subspace is retained')


def phase_diagnostics(M, nodes):
    bits = list(itertools.product(range(2), repeat=nodes))
    diagonal = np.diag(M)
    phases = np.angle(diagonal)
    result = {}
    for i in range(nodes):
        for j in range(i):
            a = bits.index(tuple(int(k == i) for k in range(nodes)))
            b = bits.index(tuple(int(k == j) for k in range(nodes)))
            both = bits.index(tuple(int(k in (i, j)) for k in range(nodes)))
            phase = np.angle(np.exp(1j*(phases[both]-phases[a]-phases[b]+phases[0])))
            result[f'{j}-{i}'] = dict(ground_spectator_diagonal_phase_rad=float(phase),
                minimum_relevant_diagonal_magnitude=float(min(abs(diagonal[[0, a, b, both]]))),
                note='Conditional diagonal-map diagnostic; not a complete gate metric in the presence of leakage/exchange')
    return result


def align_global(first, second):
    overlap = np.vdot(first, second)
    return second*np.exp(-1j*np.angle(overlap)) if overlap else second


def map_difference(first, second):
    aligned = align_global(first, second)
    return dict(global_phase_aligned_operator_norm=float(np.linalg.norm(aligned-first, 2)),
        max_entry_absolute_difference=float(abs(aligned-first).max()),
        scope='Endpoint computational maps in the same isolated local rotating frame; one global phase aligned')


class Propagator:
    def __init__(self, system):
        self.system = system
        self.phase_cache = {}
        self.idle_gate_cache = {}

    def local(self, states, t, dt, context):
        system = self.system
        flux = np.zeros(system.nodes)
        drive = np.zeros(system.nodes)
        for pulse in context.flux:
            flux[pulse.node] += pulse.value(t)
        for pulse in context.microwave:
            drive[pulse.node] += pulse.value(t)/system.modes[pulse.node].charge[0, 1]
        for i, mode in enumerate(system.modes):
            if flux[i] == 0 and drive[i] == 0:
                key = (i, dt)
                if key not in self.idle_gate_cache:
                    self.idle_gate_cache[key] = np.exp(-2j*np.pi*dt*mode.energies).reshape(
                        tuple(system.levels if k == i else 1 for k in range(system.nodes))+(1,))
                states = (states.reshape((*system.dimensions, states.shape[1]))*self.idle_gate_cache[key]).reshape(states.shape)
            else:
                energies, vectors = eigh(mode.matrix(flux[i], drive[i]), check_finite=False)
                gate = (vectors*np.exp(-2j*np.pi*dt*energies)) @ vectors.T
                states = apply_local(states, gate, i, system.dimensions)
        return states

    def interaction(self, states, dt):
        system = self.system
        if not np.any(system.couplings_GHz):
            return states
        if dt not in self.phase_cache:
            self.phase_cache[dt] = np.exp(-2j*np.pi*dt*system.interaction_eigenvalues).reshape(-1, 1)
        for i, (_, vectors) in enumerate(system.charge_diagonalization):
            states = apply_local(states, vectors.T, i, system.dimensions)
        states *= self.phase_cache[dt]
        for i, (_, vectors) in enumerate(system.charge_diagonalization):
            states = apply_local(states, vectors, i, system.dimensions)
        return states

    def step2(self, states, t, dt, context):
        states = self.local(states, t+dt/2, dt/2, context)
        states = self.interaction(states, dt)
        return self.local(states, t+dt/2, dt/2, context)

    def step4(self, states, t, dt, context):
        a = 1/(2-2**(1/3))
        b = 1-2*a
        states = self.step2(states, t, a*dt, context)
        states = self.step2(states, t+a*dt, b*dt, context)
        return self.step2(states, t+(a+b)*dt, a*dt, context)

    def evolve(self, context, dt_ns, embedding=None, target=None, sample_interval_ns=5, method='yoshida4'):
        system = self.system
        if dt_ns <= 0 or context.end_ns <= context.start_ns:
            raise ValueError("Positive time step and duration required")
        info = system.computational_embedding()
        embedding = info['embedding'] if embedding is None else np.asarray(embedding)
        states = embedding.copy()
        if states.shape != (system.dimension, 2**system.nodes):
            raise ValueError("Expected the complete computational-input isometry")
        target = np.eye(states.shape[1]) if target is None else target
        trace = []
        def sample(t):
            flux = np.zeros(system.nodes)
            for pulse in context.flux:
                flux[pulse.node] += pulse.value(t)
            isolated = tensor_operator([mode.spectrum(flux[i])[1][:, :2] for i, mode in enumerate(system.modes)])
            projected = isolated.conj().T @ states
            trace.append(dict(time_ns=float(t), flux_Phi0=flux.tolist(),
                instantaneous_isolated_basis_leakage_average=float(np.clip(1-np.linalg.norm(projected, 'fro')**2/projected.shape[1], 0, 1)),
                idle_dressed_departure_average=float(np.clip(1-np.linalg.norm(embedding.conj().T @ states, 'fro')**2/states.shape[1], 0, 1))))
        sample(context.start_ns)
        next_sample = context.start_ns+sample_interval_ns
        step = self.step4 if method == 'yoshida4' else self.step2 if method == 'strang2' else None
        if step is None:
            raise ValueError("Unknown integration method")
        boundaries = context.boundaries()
        frames = {}
        for time, angles in context.frames:
            frames.setdefault(time, []).append(np.asarray(angles))
        bits = info['bits']
        def apply_frames(t, states):
            for angles in frames.get(t, []):
                phase = np.exp(-1j*(bits @ angles))
                amplitudes = embedding.conj().T @ states
                states = states + embedding @ ((phase-1)[:, None]*amplitudes)
            return states
        states = apply_frames(context.start_ns, states)
        steps = 0
        for low, high in zip(boundaries, boundaries[1:]):
            count = max(1, int(np.ceil((high-low)/dt_ns)))
            dt = (high-low)/count
            for index in range(count):
                t = low+index*dt
                states = step(states, t, dt, context)
                steps += 1
                now = low+(index+1)*dt
                if now >= next_sample-1e-9:
                    sample(now)
                    next_sample = now+sample_interval_ns
            states = apply_frames(high, states)
        # Single-qubit reference frame removes known isolated idle precession ONLY.
        # It does not remove static ZZ, exchange or spectator-conditioned phases.
        local_energies = sum(bits[:, i]*mode.energies[1] for i, mode in enumerate(system.modes))
        raw_map = embedding.conj().T @ states
        rotating_map = np.exp(2j*np.pi*local_energies*(context.end_ns-context.start_ns))[:, None]*raw_map
        sample(context.end_ns)
        norm_defect = float(np.linalg.norm(states.conj().T @ states-np.eye(states.shape[1]), 2))
        return dict(map=rotating_map, raw_map=raw_map, final_states=states,
            metrics=map_metrics(rotating_map, target), phases=phase_diagnostics(rotating_map, system.nodes),
            trace=trace, propagated_isometry_defect=norm_defect, steps=steps,
            dt_ns=dt_ns, method=method,
            peak_sampled_instantaneous_leakage=max(row['instantaneous_isolated_basis_leakage_average'] for row in trace),
            intermediate_leakage_note='Sampled population outside instantaneous isolated-node binary subspace; includes dressing and intended avoided-crossing excursions. Idle-dressed departure is a separate diagnostic. Peak is sampled, not a continuous-time bound.')
