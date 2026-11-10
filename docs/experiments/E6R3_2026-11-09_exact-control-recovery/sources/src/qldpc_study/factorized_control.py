"""Exact pair factorization only when the four cross-pair coefficients are zero."""

import copy
from dataclasses import replace
import numpy as np
from .stationary_propagation import StationaryPropagator,SegmentContext
from .fused_charge_propagation import FusedChargeSplit


def pair_system(system,nodes):
    local=copy.copy(system)
    local.nodes=2
    local.dimensions=(system.levels,)*2
    local.dimension=system.levels**2
    local.modes=[system.modes[i] for i in nodes]
    local.inverse=system.inverse[np.ix_(nodes,nodes)].copy()
    local.C=np.linalg.inv(local.inverse)
    local.couplings_GHz=system.couplings_GHz[np.ix_(nodes,nodes)].copy()
    local.charge_diagonalization=[system.charge_diagonalization[i] for i in nodes]
    local.interaction_eigenvalues=local.couplings_GHz[1,0]*np.outer(local.charge_diagonalization[0][0],local.charge_diagonalization[1][0])
    local._sparse_interaction=None
    local._logical=None
    return local


def evolve_factorized(system,context,states,dt,offsets,settings,force_split=False):
    pairs=((0,1),(2,3))
    assert system.nodes==4
    assert all(system.couplings_GHz[i,j]==0 for i in pairs[0] for j in pairs[1]),'Factorization forbidden with any cross-pair interaction'
    unitaries=[]
    details=[]
    steps=0
    boundaries=context.boundaries()
    for nodes in pairs:
        local=pair_system(system,nodes)
        split=FusedChargeSplit(local)
        stationary=StationaryPropagator(local,settings)
        U=np.eye(local.dimension,dtype=complex)
        embedding=U.copy()
        local_offsets=np.array(offsets)[list(nodes)].copy()
        for low,high in zip(boundaries,boundaries[1:]):
            for t,angles in context.frames:
                if t==low:
                    local_offsets+=np.asarray(angles)[list(nodes)]
            microwave=[replace(p,node=nodes.index(p.node),phase_offset=p.phase_offset-local_offsets[nodes.index(p.node)]) for p in context.microwave if p.node in nodes]
            flux=[replace(p,node=nodes.index(p.node)) for p in context.flux if p.node in nodes]
            sub=SegmentContext(low,high,flux=flux,microwave=microwave,frames=[])
            value=stationary.constant_flux(sub,low,high)
            updated=None
            if value is not None and not force_split:
                updated,_,detail=stationary.constant_step(U,value,high-low,embedding,[])
                detail.update(pair=list(nodes),start_ns=low,end_ns=high)
                details.append(detail)
            if updated is None:
                result=split.evolve(sub,dt,embedding=U)
                U=result['final_states']
                steps+=result['steps']
            else:
                U=updated
        unitaries.append(U)
    n=system.levels**2
    W=np.einsum('ai,bj,ijr->abr',unitaries[0],unitaries[1],states.reshape(n,n,-1),optimize=True).reshape(system.dimension,-1)
    final=np.array(offsets,float,copy=True)
    for t,angles in context.frames:
        if context.start_ns<=t<=context.end_ns:
            final+=angles
    return dict(states=W,unitaries=unitaries,offsets=final,stationary_segments=details,steps=steps,
        isometry_defect=float(np.linalg.norm(W.conj().T@W-np.eye(W.shape[1]),2)),
        scope='Exact H01 tensor I + I tensor H23 factorization of the already defined no-parasitic Hamiltonian; original modes and coefficients copied exactly, all retained pair levels propagated.')
