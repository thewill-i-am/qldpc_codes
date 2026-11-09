"""Residual-controlled constant-segment acceleration of the complete retained H."""

from dataclasses import replace
import itertools
import time

import numpy as np
from scipy.linalg import eigh
from scipy.sparse.linalg import eigsh

from .hamiltonian import tensor_operator
from .dynamics import map_metrics,phase_diagnostics
from .pulse_calibration import CalibrationContext,CachedPropagator,PlateauFlux


class SegmentContext(CalibrationContext):
    def boundaries(self):
        # Parent context already split at every pulse/plateau/frame boundary.
        return [self.start_ns,self.end_ns]


class StationaryPropagator:
    def __init__(self,system,settings):
        self.system=system
        self.settings=settings
        self.split=CachedPropagator(system)
        self.spectra={}

    def constant_flux(self,context,low,high):
        flux=np.zeros(self.system.nodes)
        for pulse in context.microwave:
            if low < pulse.start_ns+pulse.duration_ns-1e-9 and high > pulse.start_ns+1e-9:
                return None
        for pulse in context.flux:
            if high <= pulse.start_ns+1e-9 or low >= pulse.start_ns+pulse.duration_ns-1e-9:
                continue
            if getattr(pulse,'amplitude',0)==0:
                continue
            if isinstance(pulse,PlateauFlux) and low>=pulse.start_ns+pulse.ramp_ns-1e-9 and high<=pulse.start_ns+pulse.ramp_ns+pulse.hold_ns+1e-9:
                flux[pulse.node]+=pulse.amplitude
            else:
                return None
        return flux

    def eigensystem(self,flux,count):
        key=(tuple(float(x) for x in flux),count)
        if key not in self.spectra:
            started=time.monotonic()
            H=self.system.sparse_hamiltonian(flux)
            if self.system.dimension<=256:
                values,vectors=eigh(H.toarray(),check_finite=False)
            else:
                count=min(count,self.system.dimension-2)
                values,vectors=eigsh(H,k=count,which='SA',tol=self.settings['eigensolver_tolerance'],
                    v0=np.random.default_rng(73).normal(size=self.system.dimension))
                order=np.argsort(values)
                values,vectors=values[order],vectors[:,order]
            residual=float(np.linalg.norm(H@vectors-vectors*values,'fro'))
            orth=float(np.linalg.norm(vectors.T@vectors-np.eye(len(values)),'fro'))
            self.spectra[key]=(values,vectors,residual,orth,time.monotonic()-started)
        return self.spectra[key]

    def constant_step(self,states,flux,duration,embedding,sample_offsets):
        flux=np.asarray(flux,dtype=float)
        attempts=[]
        for count in self.settings['eigenvector_prefixes']:
            values,Q,residual,orth,cost=self.eigensystem(flux,count)
            amplitudes=Q.T@states
            tail=states-Q@amplitudes
            tail_norm=float(np.linalg.norm(tail,2))
            estimate=2*tail_norm+2*np.pi*duration*residual+4*orth
            detail=dict(prefix=len(values),tail_operator_norm=tail_norm,eigen_residual_Frobenius_GHz=residual,
                orthogonality_Frobenius=orth,computed_state_error_estimate=estimate,eigensystem_build_seconds=cost)
            attempts.append(detail)
            if estimate<=self.settings['maximum_computed_state_error_estimate_per_segment']:
                # Keep ALL of tail. This block unitary is not a truncated/renormalized state.
                def action(t):
                    return Q@(np.exp(-2j*np.pi*values*t)[:,None]*amplitudes)+np.exp(-2j*np.pi*values[-1]*t)*tail
                isolated=tensor_operator([mode.spectrum(flux[i])[1][:,:2] for i,mode in enumerate(self.system.modes)])
                iso_Q=isolated.conj().T@Q
                idle_Q=embedding.conj().T@Q
                iso_tail=isolated.conj().T@tail
                idle_tail=embedding.conj().T@tail
                trace=[]
                for t in sample_offsets:
                    phases=np.exp(-2j*np.pi*values*t)[:,None]*amplitudes
                    tail_phase=np.exp(-2j*np.pi*values[-1]*t)
                    iso=iso_Q@phases+tail_phase*iso_tail
                    idle=idle_Q@phases+tail_phase*idle_tail
                    trace.append(dict(offset_ns=float(t),flux_Phi0=flux.tolist(),
                        instantaneous_isolated_departure_average=float(np.clip(1-np.linalg.norm(iso,'fro')**2/states.shape[1],0,1)),
                        idle_dressed_departure_average=float(np.clip(1-np.linalg.norm(idle,'fro')**2/states.shape[1],0,1))))
                return action(duration),trace,dict(status='ACCELERATED',attempts=attempts,**detail)
        return None,[],dict(status='FALL_BACK_TO_SPLIT',attempts=attempts)

    def evolve(self,context,dt_ns,embedding=None,target=None,sample_interval_ns=10):
        system=self.system
        embedding=system.computational_embedding()['embedding'] if embedding is None else embedding
        states=np.array(embedding,complex,copy=True)
        bits=np.array(list(itertools.product(range(2),repeat=system.nodes)))
        target=np.eye(len(bits)) if target is None else target
        offsets=np.zeros(system.nodes)
        frames={}
        for t,angles in context.frames:
            frames.setdefault(t,[]).append(np.asarray(angles))
        trace=[]
        segments=[]
        steps=0
        bounds=context.boundaries()
        for low,high in zip(bounds,bounds[1:]):
            for angles in frames.get(low,[]):
                offsets+=angles
            flux=self.constant_flux(context,low,high)
            accelerated=False
            if flux is not None:
                samples=list(np.arange(0,high-low,sample_interval_ns))+[high-low]
                updated,section,detail=self.constant_step(states,flux,high-low,embedding,samples)
                detail.update(start_ns=low,end_ns=high)
                segments.append(detail)
                if updated is not None:
                    states=updated
                    trace += [dict(time_ns=low+row.pop('offset_ns'),**row) for row in section]
                    accelerated=True
            if not accelerated:
                pulses=[replace(pulse,phase_offset=pulse.phase_offset-offsets[pulse.node]) for pulse in context.microwave]
                sub=SegmentContext(low,high,flux=context.flux,microwave=pulses,frames=[])
                result=self.split.evolve(sub,dt_ns,embedding=states,target=target,sample_interval_ns=sample_interval_ns)
                states=result['final_states']
                steps+=result['steps']
                for row in result['trace']:
                    item=dict(row)
                    item['segment_initial_subspace_departure_average']=item.pop('idle_dressed_departure_average')
                    # The segment's input embedding is the current isometry, not
                    # the fixed idle embedding; do not mislabel that intermediate quantity.
                    trace.append(item)
        for angles in frames.get(context.end_ns,[]):
            offsets+=angles
        local_energy=sum(bits[:,i]*mode.energies[1] for i,mode in enumerate(system.modes))
        raw=embedding.conj().T@states
        M=np.exp(2j*np.pi*local_energy*(context.end_ns-context.start_ns)-1j*(bits@offsets))[:,None]*raw
        return dict(map=M,raw_map=raw,final_states=states,target=target,metrics=map_metrics(M,target),
            phases=phase_diagnostics(M,system.nodes),ideal_relative_phases=phase_diagnostics(target.conj().T@M,system.nodes),
            propagated_isometry_defect=float(np.linalg.norm(states.conj().T@states-np.eye(len(bits)),2)),
            frame_policy='Same carrier-tracking reference and no physical-state jump as calibrated pulses',
            frame_offsets_rad=offsets.tolist(),trace=trace,split_steps=steps,stationary_segments=segments,
            sum_computed_stationary_error_estimates=sum(row.get('computed_state_error_estimate',0) for row in segments if row['status']=='ACCELERATED'),
            acceleration_scope='FULL retained Hamiltonian eigenspaces, whole orthogonal residual retained; computed finite-model estimate, not certified floating-point/continuum accuracy')
