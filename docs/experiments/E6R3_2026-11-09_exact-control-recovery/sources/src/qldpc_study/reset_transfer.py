"""Reachable-data interfaces and loss-preserving composition after ancilla reset."""

import numpy as np
from .reset_instruments import data_kraus,record_weights,retained_indices


def lift_data_columns(Q,low,high):
    out=np.zeros((high,high,Q.shape[1]),complex)
    out[:low,:low]=Q.reshape(low,low,-1)
    return out.reshape(high*high,-1)


def prepare_reset_data(Q,levels):
    """Physical reset-ground ancillas followed by ideal lab-frame H01, no dressing."""
    W=np.zeros((levels,levels,levels,levels,Q.shape[1]),complex)
    data=Q.reshape(levels,levels,-1)
    for a in (0,1):
        for b in (0,1):
            W[a,:,b,:,:]=data/2
    return W.reshape(levels**4,-1)


def compression_effect(K,Q):
    coefficients=np.einsum('dr,adi->ari',Q.conj(),K,optimize=True)
    residual=K-np.einsum('dr,ari->adi',Q,coefficients,optimize=True)
    per_ancilla=np.einsum('adi,adj->aij',residual.conj(),residual,optimize=True)
    effect=per_ancilla.sum(axis=0)
    pmax=max(0.,float(np.linalg.eigvalsh((effect+effect.conj().T)/2)[-1]))
    return coefficients,per_ancilla,dict(worst_probability=pmax,bound=float(np.sqrt(pmax)+pmax))


def composed_effects(K1,Q,W2,levels,rank=None,cutoff=None):
    """Two classical X records plus explicit first-input and second-output flags.

    The first flag has no fabricated second measurement record. Output tensors
    are used for probabilities and direct quantum-record evaluation separately.
    """
    Q=Q if rank is None else Q[:,:rank]
    W2=W2 if rank is None else W2[:,:rank]
    A,omitted,input_check=compression_effect(K1,Q)
    w1=record_weights(round(np.sqrt(K1.shape[0])),.5)
    K2=data_kraus(W2,levels,'X')
    w2=record_weights(levels,.5)
    indices=np.arange(levels**2) if cutoff is None else retained_indices(levels,cutoff)
    small=K2[:,indices,:]
    total2=np.einsum('bdr,bds->brs',K2.conj(),K2,optimize=True)
    kept2=np.einsum('bdr,bds->brs',small.conj(),small,optimize=True)
    output_lost=np.einsum('eb,brs->ers',w2,total2-kept2,optimize=True)
    first_lost=np.einsum('ca,aij->cij',w1,omitted,optimize=True)
    first_density=np.einsum('ca,ari,asj->crsij',w1,A,A.conj(),optimize=True)
    # Effects are indexed initial input bra,ket; first_density stores ket,bra.
    second_effect=np.einsum('eb,brs->ers',w2,total2,optimize=True)
    joint=np.einsum('ers,csrji->ceij',second_effect,first_density,optimize=True)
    second_lost=np.einsum('ers,csrji->ceij',output_lost,first_density,optimize=True)
    effect=second_lost.sum(axis=(0,1))
    pmax=max(0.,float(np.linalg.eigvalsh((effect+effect.conj().T)/2)[-1]))
    check=dict(input_bound=input_check['bound'],input_probability=input_check['worst_probability'],
        output_probability=pmax,output_bound=float(np.sqrt(pmax)+pmax),
        normalization_defect=float(np.linalg.norm(joint.sum(axis=(0,1))+first_lost.sum(axis=0)-np.eye(16),2)))
    check['total_bound']=check['input_bound']+check['output_bound']
    return dict(A=A,K2=small,w1=w1,w2=w2,first_lost=first_lost,second_lost=second_lost,joint=joint,checks=check,indices=indices)


def quantum_output(instrument,rho):
    A=instrument['A']
    intermediate=np.einsum('ca,ari,ij,asj->crs',instrument['w1'],A,rho,A.conj(),optimize=True)
    K=instrument['K2']
    density=np.einsum('eb,bdr,crs,bfs->cedf',instrument['w2'],K,intermediate,K.conj(),optimize=True)
    first=np.einsum('cij,ji->c',instrument['first_lost'],rho).real
    second=np.einsum('ceij,ji->ce',instrument['second_lost'],rho).real
    return density,first,second


def output_distance(left,right,left_indices,right_indices,dimension):
    def padded(density,indices):
        out=np.zeros((4,4,dimension,dimension),complex)
        out[:,:,indices[:,None],indices[None,:]]=density
        return out
    a,fa,sa=left
    b,fb,sb=right
    delta=padded(a,np.asarray(left_indices))-padded(b,np.asarray(right_indices))
    return float(.5*(np.abs(np.linalg.eigvalsh(delta)).sum()+abs(fa-fb).sum()+abs(sa-sb).sum()))
