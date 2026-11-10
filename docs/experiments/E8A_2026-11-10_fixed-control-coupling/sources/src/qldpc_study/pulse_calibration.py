"""New IQ/flux control variants and cached propagation; historical E5 stays unchanged."""

from collections import OrderedDict
from dataclasses import dataclass
import itertools
import math

import numpy as np
from scipy.linalg import eigh, polar
from scipy.special import erf

from .dynamics import (EvolutionContext, Propagator, map_metrics, phase_diagnostics,
                       logical_rotation, logical_cz, logical_cnot)
from .hamiltonian import apply_local, tensor_operator


@dataclass
class IQPulse:
    node: int
    start_ns: float
    duration_ns: float
    angle: float
    phase: float
    carrier_GHz: float
    scale: float = 1.0
    envelope: str = 'sin2'
    drag_ns: float = 0.0
    detuning_MHz: float = 0.0
    phase_offset: float = 0.0
    origin_ns: float = 0.0

    def shape(self, t):
        x = t-self.start_ns
        T = self.duration_ns
        if not 0 < x < T:
            return 0.0, 0.0
        if self.envelope == 'sin2':
            return np.sin(np.pi*x/T)**2, np.pi/T*np.sin(2*np.pi*x/T)
        if self.envelope == 'hard_gaussian':
            sigma = T/4
            g = np.exp(-.5*((x-T/2)/sigma)**2)
            return g, -(x-T/2)/sigma**2*g
        raise ValueError('Unregistered envelope')

    def area(self):
        T = self.duration_ns
        if self.envelope == 'sin2':
            return T/2
        if self.envelope == 'hard_gaussian':
            return T/4*np.sqrt(2*np.pi)*erf(np.sqrt(2))
        raise ValueError('Unregistered envelope')

    def value(self, t, frame_phase=0.0):
        g, derivative = self.shape(t)
        carrier = (2*np.pi*self.carrier_GHz*(t-self.origin_ns) +
                   2*np.pi*self.detuning_MHz/1000*(t-self.start_ns-self.duration_ns/2))
        phase = carrier+self.phase+self.phase_offset-frame_phase
        a = self.scale*self.angle/(2*np.pi*self.area())
        return a*(g*np.cos(phase)+self.drag_ns*derivative*np.sin(phase))

    def knots(self):
        return [self.start_ns,self.start_ns+self.duration_ns]


@dataclass
class PlateauFlux:
    node: int
    start_ns: float
    amplitude: float
    ramp_ns: float
    hold_ns: float

    @property
    def duration_ns(self):
        return 2*self.ramp_ns+self.hold_ns

    def value(self,t):
        x = t-self.start_ns
        if x <= 0 or x >= self.duration_ns:
            return 0.0
        if x < self.ramp_ns:
            return self.amplitude*np.sin(np.pi*x/(2*self.ramp_ns))**2
        if x <= self.ramp_ns+self.hold_ns:
            return self.amplitude
        return self.amplitude*np.sin(np.pi*(self.duration_ns-x)/(2*self.ramp_ns))**2

    def knots(self):
        return [self.start_ns,self.start_ns+self.ramp_ns,
                self.start_ns+self.ramp_ns+self.hold_ns,self.start_ns+self.duration_ns]


class CalibrationContext(EvolutionContext):
    def boundaries(self):
        values = super().boundaries()
        for pulse in [*self.flux,*self.microwave]:
            if hasattr(pulse,'knots'):
                values += pulse.knots()
        return sorted(set(values))


class CachedPropagator(Propagator):
    """Same split Hamiltonian; cache exact constant local gates, never rounded pulses."""
    def __init__(self,system):
        super().__init__(system)
        self.local_cache = OrderedDict()
        self.frame_offsets = np.zeros(system.nodes)

    def local(self,states,t,dt,context):
        system = self.system
        flux = np.zeros(system.nodes)
        drive = np.zeros(system.nodes)
        for pulse in context.flux:
            flux[pulse.node] += pulse.value(t)
        for pulse in context.microwave:
            value = pulse.value(t,self.frame_offsets[pulse.node])
            drive[pulse.node] += value/system.modes[pulse.node].charge[0,1]
        for i,mode in enumerate(system.modes):
            if flux[i] == 0 and drive[i] == 0:
                phase = np.exp(-2j*np.pi*dt*mode.energies).reshape(
                    tuple(system.levels if k==i else 1 for k in range(system.nodes))+(1,))
                states = (states.reshape((*system.dimensions,states.shape[1]))*phase).reshape(states.shape)
            else:
                key = (i,float(flux[i]),float(dt)) if drive[i] == 0 else None
                gate = self.local_cache.get(key) if key is not None else None
                if gate is None:
                    energies,vectors = eigh(mode.matrix(flux[i],drive[i]),check_finite=False)
                    gate = (vectors*np.exp(-2j*np.pi*dt*energies))@vectors.T
                    if key is not None:
                        self.local_cache[key]=gate
                        if len(self.local_cache)>256:
                            self.local_cache.popitem(last=False)
                states = apply_local(states,gate,i,system.dimensions)
        return states

    def step2(self,states,t,dt,context):
        if self.system.nodes == 1:
            # With no pair interaction the two identical local half gates combine exactly.
            return self.local(states,t+dt/2,dt,context)
        return super().step2(states,t,dt,context)

    def evolve(self,context,dt_ns,embedding=None,target=None,sample_interval_ns=5,**unused):
        system = self.system
        self.frame_offsets = np.zeros(system.nodes)
        if dt_ns<=0 or context.end_ns<=context.start_ns:
            raise ValueError('Positive time step and duration required')
        bits = np.array(list(itertools.product(range(2),repeat=system.nodes)))
        if embedding is None:
            embedding = system.computational_embedding()['embedding']
        states = np.array(embedding,complex,copy=True)
        target = np.eye(len(bits)) if target is None else target
        trace=[]
        def sample(t):
            flux=np.zeros(system.nodes)
            for pulse in context.flux:
                flux[pulse.node]+=pulse.value(t)
            isolated=tensor_operator([mode.spectrum(flux[i])[1][:,:2] for i,mode in enumerate(system.modes)])
            pop=np.linalg.norm(isolated.conj().T@states,'fro')**2/len(bits)
            trace.append(dict(time_ns=float(t),flux_Phi0=flux.tolist(),
                instantaneous_isolated_departure_average=float(np.clip(1-pop,0,1)),
                idle_dressed_departure_average=float(np.clip(1-np.linalg.norm(embedding.conj().T@states,'fro')**2/len(bits),0,1))))
        frame_events={}
        for time,angles in context.frames:
            frame_events.setdefault(time,[]).append(np.asarray(angles))
        def update_frame(t):
            for angles in frame_events.get(t,[]):
                self.frame_offsets[:] += angles
        sample(context.start_ns)
        update_frame(context.start_ns)
        next_sample=context.start_ns+sample_interval_ns
        steps=0
        for low,high in zip(context.boundaries(),context.boundaries()[1:]):
            count=max(1,int(np.ceil((high-low)/dt_ns)))
            dt=(high-low)/count
            for index in range(count):
                states=self.step4(states,low+index*dt,dt,context)
                steps+=1
                now=low+(index+1)*dt
                if now>=next_sample-1e-8:
                    sample(now)
                    next_sample=now+sample_interval_ns
            # Software reference/carrier update only: NO physical-state jump or projection.
            update_frame(high)
        local_energy=sum(bits[:,i]*mode.energies[1] for i,mode in enumerate(system.modes))
        raw=embedding.conj().T@states
        M=np.exp(2j*np.pi*local_energy*(context.end_ns-context.start_ns)-1j*(bits@self.frame_offsets))[:,None]*raw
        sample(context.end_ns)
        return dict(map=M,raw_map=raw,final_states=states,target=target,
            metrics=map_metrics(M,target),phases=phase_diagnostics(M,system.nodes),
            ideal_relative_phases=phase_diagnostics(target.conj().T@M,system.nodes),
            propagated_isometry_defect=float(np.linalg.norm(states.conj().T@states-np.eye(len(bits)),2)),
            trace=trace,steps=steps,frame_offsets_rad=self.frame_offsets.tolist(),
            frame_policy='Carrier-phase tracking and reported logical reference shift; physical state unchanged at virtual-Z events')


def isolated_evolution(system,pulse,dt_ns):
    context=CalibrationContext(0,pulse.duration_ns,microwave=[pulse])
    target=logical_rotation(1,0,pulse.angle,'x' if abs(pulse.phase)<1e-12 else 'y')
    return CachedPropagator(system).evolve(context,dt_ns,target=target,sample_interval_ns=1e9)


def coherent_qubit_diagnostics(M,target):
    U,_=polar(M)
    error=target.conj().T@U
    error*=np.exp(-.5j*np.angle(np.linalg.det(error)))
    angle=2*np.arccos(np.clip(abs(np.trace(error))/2,0,1))
    return dict(polar_coherent_error_angle_rad=float(angle),
        computational_basis_output_populations=(abs(M)**2).tolist(),
        computational_survival_average=float(np.linalg.norm(M,'fro')**2/2),
        polar_note='Polar factor diagnoses coherent error only; overlap/leakage metrics always retain the nonunitary computational map')


def spectator_diagnostics(M,target,pairs):
    bits=np.array(list(itertools.product(range(2),repeat=4)))
    error=target.conj().T@M
    rows=[]
    for pair in pairs:
        spectators=[i for i in range(4) if i not in pair]
        for label in itertools.product(range(2),repeat=2):
            indices=np.flatnonzero(np.all(bits[:,spectators]==label,axis=1))
            block=error[np.ix_(indices,indices)]
            columns=M[:,indices]
            survival=columns.conj().T@columns
            phases=np.angle(np.diag(block))
            rows.append(dict(pair=pair,spectator_input_bits=list(label),
                average_physical_final_leakage=float(np.clip(1-np.trace(survival).real/4,0,1)),
                worst_physical_final_leakage=float(np.clip(1-np.linalg.eigvalsh(survival).min(),0,1)),
                error_sector_return_average=float(np.linalg.norm(block,'fro')**2/4),
                conditional_error_diagonal_phase_rad=float(np.angle(np.exp(1j*(phases[3]-phases[2]-phases[1]+phases[0])))),
                minimum_error_diagonal_magnitude=float(abs(np.diag(block)).min()),
                qualification='Conditioned on spectator INPUT labels in ideal-relative error map; sector loss also includes computational spectator errors, not just physical leakage'))
    return rows
