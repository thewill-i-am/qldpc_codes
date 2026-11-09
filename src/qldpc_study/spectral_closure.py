"""Occupation-selected exact spectral sectors plus physical operator images."""

import numpy as np
from scipy.linalg import svd,qr
from scipy.sparse.linalg import eigsh
from .hamiltonian import apply_local
from .pulse_calibration import PlateauFlux


def occupied_modes(vectors,states,tolerance):
    contributions=np.array([np.sum(abs(vectors.conj().T@W)**2,axis=1) for W in states])
    weights=contributions.sum(axis=0)
    order=np.argsort(weights)[::-1]
    totals=np.array([np.linalg.norm(W,'fro')**2 for W in states])
    residual=np.sqrt(np.maximum(0,totals[:,None]-np.cumsum(contributions[:,order],axis=1)))
    valid=np.flatnonzero(np.max(residual,axis=0)<=tolerance)
    count=int(valid[0]+1) if len(valid) else vectors.shape[1]
    chosen=order[:count]
    direct=max(float(np.linalg.norm(W-vectors[:,chosen]@(vectors[:,chosen].conj().T@W),'fro')) for W in states)
    return chosen,direct


def spectral_basis(system,embedding,snapshots,times,flux_pulses,config):
    pulse_objects=[PlateauFlux(**row) for row in flux_pulses]
    settings=[np.zeros(system.nodes)]
    for pulse in pulse_objects:
        point=np.zeros(system.nodes)
        point[pulse.node]=pulse.amplitude
        settings.append(point)
    groups=[[embedding]]+[[] for _ in pulse_objects]
    for W,t in zip(snapshots,times):
        point=np.zeros(system.nodes)
        for pulse in pulse_objects:
            point[pulse.node]+=pulse.value(t)
        index=min(range(len(settings)),key=lambda i:np.linalg.norm(point-settings[i]))
        if np.linalg.norm(point-settings[index])<1e-8:
            groups[index].append(W)
    sectors=[]
    columns=[]
    for flux,states in zip(settings,groups):
        if not states:
            continue
        H=system.sparse_hamiltonian(flux)
        count=min(config['spectral_prefix'],system.dimension-2)
        values,vectors=eigsh(H,k=count,which='SA',tol=1e-12,v0=np.random.default_rng(73).normal(size=system.dimension))
        order=np.argsort(values)
        values,vectors=values[order],vectors[:,order]
        selected,coverage=occupied_modes(vectors,states,config['occupation_projection_tolerance'])
        columns.append(vectors[:,selected])
        sectors.append(dict(flux_Phi0=flux.tolist(),prefix=count,selected_modes=len(selected),
            coverage_Frobenius=coverage,selected_energies_GHz=values[selected].tolist(),
            eigen_residual_Frobenius_GHz=float(np.linalg.norm(H@vectors[:,selected]-vectors[:,selected]*values[selected],'fro'))))
    for node in config['operator_images']['charge_nodes']:
        columns.append(apply_local(embedding,system.modes[node].charge,node,system.dimensions))
    for node in config['operator_images']['cosine_nodes']:
        columns.append(apply_local(embedding,system.modes[node].cosine,node,system.dimensions))
    V,_=qr(embedding,mode='economic',check_finite=False)
    all_columns=np.column_stack(columns)
    residual=all_columns-V@(V.conj().T@all_columns)
    left,values,_=svd(residual,full_matrices=False,check_finite=False)
    keep=values>config['union_orthogonality_cutoff']
    Q,_=qr(np.column_stack([V,left[:,keep]]),mode='economic',check_finite=False)
    stats=dict(rank=Q.shape[1],training_snapshot_operator_error=max(float(np.linalg.norm(W-Q@(Q.conj().T@W),2)) for W in snapshots),
        training_final_state_lower_bound=float(np.linalg.norm(snapshots[-1]-Q@(Q.conj().T@snapshots[-1]),2)),
        initial_embedding_error=float(np.linalg.norm(embedding-Q@(Q.conj().T@embedding),2)),
        singular_values=values.tolist(),spectral_sectors=sectors,
        method='Occupation-selected exact spectral sectors plus charge/cosine images; first-cycle data only, no physical state repair')
    return Q,stats
