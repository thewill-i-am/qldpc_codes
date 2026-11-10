"""Continuous physical state/carrier/frame propagation across repeated gate blocks."""

from dataclasses import replace
import itertools
import numpy as np

from .pulse_calibration import CalibrationContext
from .stationary_propagation import StationaryPropagator,SegmentContext
from .fused_charge_propagation import FusedChargeSplit
from .dynamics import map_metrics


def shifted_cycle(base,index,output_angles):
    duration=base.end_ns-base.start_ns
    shift=index*duration
    microwave=[replace(p,start_ns=p.start_ns+shift) for p in base.microwave]
    flux=[replace(p,start_ns=p.start_ns+shift) for p in base.flux]
    frames=[(t+shift,list(angles)) for t,angles in base.frames]
    frames.append((base.end_ns+shift,list(output_angles)))
    return CalibrationContext(base.start_ns+shift,base.end_ns+shift,flux,microwave,frames)


class ContinuousPropagator:
    def __init__(self,system,settings):
        self.system=system
        self.stationary=StationaryPropagator(system,settings)
        self.split=FusedChargeSplit(system)

    def cycle(self,context,states,embedding,dt_ns,offsets,origin_ns,observer=None):
        W=np.array(states,complex,copy=True)
        offsets=np.array(offsets,float,copy=True)
        frames={}
        for t,angles in context.frames:
            frames.setdefault(t,[]).append(np.asarray(angles))
        details=[]
        steps=0
        for low,high in zip(context.boundaries(),context.boundaries()[1:]):
            for angles in frames.get(low,[]):
                offsets+=angles
            flux=self.stationary.constant_flux(context,low,high)
            updated=None
            detail=None
            if flux is not None:
                updated,_,detail=self.stationary.constant_step(W,flux,high-low,embedding,[])
                detail.update(start_ns=low,end_ns=high)
                details.append(detail)
            if updated is None:
                pulses=[replace(p,phase_offset=p.phase_offset-offsets[p.node]) for p in context.microwave]
                sub=SegmentContext(low,high,flux=context.flux,microwave=pulses,frames=[])
                result=self.split.evolve(sub,dt_ns,embedding=W)
                W=result['final_states']
                steps+=result['steps']
            else:
                W=updated
            if observer is not None:
                observer(W,high,'constant' if updated is not None else 'driven_or_ramp')
        for angles in frames.get(context.end_ns,[]):
            offsets+=angles
        bits=np.array(list(itertools.product(range(2),repeat=self.system.nodes)))
        energies=sum(bits[:,i]*mode.energies[1] for i,mode in enumerate(self.system.modes))
        raw=embedding.conj().T@W
        phase=np.exp(2j*np.pi*energies*(context.end_ns-origin_ns)-1j*(bits@offsets))
        M=phase[:,None]*raw
        return dict(states=W,map=M,raw_map=raw,offsets=offsets,phase=phase,steps=steps,stationary_segments=details,
            isometry_defect=float(np.linalg.norm(W.conj().T@W-np.eye(W.shape[1]),2)))


def leakage_diagnosis(states,embedding,levels,labels=12):
    """Separate dressed computational loss from isolated-idle level populations."""
    B=embedding.conj().T@states
    outside=states-embedding@B
    Q=np.eye(states.shape[1])-B.conj().T@B
    values,vectors=np.linalg.eigh(Q)
    witness=vectors[:,-1]
    leaked=outside@witness
    population=abs(leaked)**2
    top=np.argsort(population)[-labels:][::-1]
    average=(abs(outside)**2).sum(axis=1)/states.shape[1]
    shaped=average.reshape((levels,)*4)
    nodes=[]
    for i in range(4):
        marginal=shaped.sum(axis=tuple(j for j in range(4) if j!=i))
        nodes.append(dict(node=i,outside_dressed_subspace_population_by_isolated_idle_level=marginal.tolist()))
    return dict(average_leakage=float(np.trace(Q).real/len(Q)),worst_leakage=float(values[-1]),
        basis_input_leakages=np.real(np.diag(Q)).tolist(),
        worst_input_real=witness.real.tolist(),worst_input_imag=witness.imag.tolist(),
        worst_leaked_isolated_idle_components=[dict(levels=list(map(int,np.unravel_index(index,(levels,)*4))),population=float(population[index])) for index in top],
        nodes=nodes,qualification='Isolated-idle level labels within the component outside the fixed dressed computational subspace; not Duffing occupations or unique causal transition attribution')
