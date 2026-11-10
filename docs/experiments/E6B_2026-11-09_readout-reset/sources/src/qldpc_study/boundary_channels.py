"""Explicit multilevel readout/reset hypotheses for E6 boundary validation."""

import itertools
import numpy as np
from scipy.linalg import eigvalsh,qr
from .hamiltonian import apply_local
from .channel_screen import product


def level_readout_rotation(levels,basis):
    U=np.eye(levels)
    if basis=='X':
        U[:2,:2]=np.array([[1,1],[1,-1]])/np.sqrt(2)
    elif basis!='Z':
        raise ValueError('Readout basis must be X or Z')
    return U


def level_pattern_effects(W,levels,basis,leaked_one_probability):
    """Pull back a complete isolated-level binary POVM to the input space."""
    dimensions=(levels,)*4
    R=level_readout_rotation(levels,basis)
    rotated=W
    for axis in range(4):
        rotated=apply_local(rotated,R,axis,dimensions)
    p1=np.r_[0.,1.,np.full(levels-2,leaked_one_probability)]
    effects=[]
    for bits in itertools.product(range(2),repeat=4):
        weights=product([(p1 if bit else 1-p1)[:,None] for bit in bits])[:,0].real
        effects.append(rotated.conj().T@(weights[:,None]*rotated))
    return np.array(effects)


def readout_effects(W,V,logical_map,levels,basis,leaked_one_probability,family):
    B=V.conj().T@W
    leakage=W-V@B
    if family=='direct_isolated_levels':
        # Extend the calibrated logical reference by identity on its orthogonal
        # complement, then apply the declared physical-level POVM.
        return level_pattern_effects(V@logical_map+leakage,levels,basis,leaked_one_probability)
    if family!='dephased_dressed_comp_and_leak':
        raise ValueError('Unknown boundary hypothesis')
    H=np.array([[1,1],[1,-1]])/np.sqrt(2)
    T=product([H]*4) if basis=='X' else np.eye(16)
    amplitudes=T@logical_map
    comp=np.array([np.outer(row.conj(),row) for row in amplitudes])
    return comp+level_pattern_effects(leakage,levels,basis,leaked_one_probability)


def effect_probabilities(effects,states):
    return np.einsum('is,oij,js->so',states.conj(),effects,states,optimize=True).real


def reduced_product_effects(effects,spectator_states=None):
    """Genuine product POVM, matching one-bit Choi marginals by convention."""
    n=4
    labels=np.array(list(itertools.product(range(2),repeat=n)))
    local=[]
    nonsignalling=[]
    for i in range(n):
        pair=[]
        for bit in (0,1):
            marginal=effects[labels[:,i]==bit].sum(axis=0)
            if spectator_states is None:
                weighted=marginal/8
            else:
                weighted=marginal@product([np.eye(2) if j==i else spectator_states[j] for j in range(4)])
            tensor=weighted.reshape((2,)*8)
            remaining=list(range(n))
            for axis in reversed(range(n)):
                if axis==i:
                    continue
                pos=remaining.index(axis)
                tensor=np.trace(tensor,axis1=pos,axis2=pos+len(remaining))
                remaining.pop(pos)
            one=(tensor+tensor.conj().T)/2
            pair.append(one)
            lifted=product([one if j==i else np.eye(2) for j in range(n)])
            nonsignalling.append(float(np.linalg.norm(marginal-lifted,2)))
        local.append(pair)
    independent=np.array([product([local[i][bit] for i,bit in enumerate(bits)]) for bits in labels])
    return independent,dict(local_effects_real=np.real(local).tolist(),local_effects_imag=np.imag(local).tolist(),
        maximum_spectator_dependent_marginal_operator_norm=max(nonsignalling),
        convention=('One-bit quantum-to-classical Choi marginals with all other INPUT qubits maximally mixed' if spectator_states is None else 'Fixed product spectator preparation, same linear product POVM throughout this context')+'; not guaranteed operational marginal equality for arbitrary other inputs')


def ancilla_data_tensor(W,levels):
    # Input columns are retained. Axes become ancilla0,ancilla2,data1,data3,input.
    return W.reshape((levels,)*4+(W.shape[1],)).transpose(0,2,1,3,4).reshape(levels**2,levels**2,W.shape[1])


def lift_levels(W,source_levels,target_levels):
    lifted=np.zeros((target_levels,)*4+(W.shape[1],),complex)
    lifted[:source_levels,:source_levels,:source_levels,:source_levels,:]=W.reshape((source_levels,)*4+(W.shape[1],))
    return lifted.reshape(target_levels**4,W.shape[1])


def lift_data_density(rho,source_levels,target_levels):
    lifted=np.zeros((len(rho),target_levels,target_levels,target_levels,target_levels),complex)
    lifted[:,:source_levels,:source_levels,:source_levels,:source_levels]=rho.reshape(len(rho),source_levels,source_levels,source_levels,source_levels)
    return lifted.reshape(len(rho),target_levels**2,target_levels**2)


def reset_data_density_for_states(W,levels,inputs):
    tensor=ancilla_data_tensor(W,levels)
    amplitudes=np.einsum('adi,is->sad',tensor,inputs,optimize=True)
    return np.einsum('sad,sae->sde',amplitudes,amplitudes.conj(),optimize=True)


def trace_distances(rho,sigma):
    difference=rho-sigma
    return .5*np.sum(abs(eigvalsh(difference,check_finite=False)),axis=-1)


def partial_reset_columns(W,levels):
    """Nine Kraus images, keeping coherences inside each ancilla leaked block."""
    shaped=W.reshape((levels,)*4+(W.shape[1],))
    images=[]
    for a,b in itertools.product(range(3),repeat=2):
        image=np.zeros_like(shaped)
        source0=slice(2,None) if a==2 else a
        source2=slice(2,None) if b==2 else b
        target0=slice(2,None) if a==2 else 0
        target2=slice(2,None) if b==2 else 0
        image[target0,:,target2,:,:]=shaped[source0,:,source2,:,:]
        images.append(image.reshape(W.shape))
    return np.array(images)


def low_rank_trace_distance(left,right):
    """Half trace norm of LL†-RR† via thin QR, without a D² density array."""
    columns=np.column_stack([left,right])
    _,R=qr(columns,mode='economic',check_finite=False)
    signs=np.r_[np.ones(left.shape[1]),-np.ones(right.shape[1])]
    small=(R*signs[None,:])@R.conj().T
    return float(.5*np.sum(abs(np.linalg.eigvalsh((small+small.conj().T)/2))))


def reset_closure(W,Vmodel,levels,family):
    if family=='all_levels_to_ground':
        tensor=ancilla_data_tensor(W,levels)
        # Ground ancillas: physical states |0,d1,0,d3>.
        reader=Vmodel.reshape((levels,)*4+(Vmodel.shape[1],))[0,:,0,:,:].reshape(levels**2,Vmodel.shape[1]).conj().T
        projected=np.einsum('rd,adi->ari',reader,tensor,optimize=True)
        inside=np.einsum('ari,arj->ij',projected.conj(),projected,optimize=True)
    elif family=='reset_01_preserve_leaked_block':
        images=partial_reset_columns(W,levels)
        inside=np.zeros((W.shape[1],W.shape[1]),complex)
        for image in images:
            projected=Vmodel.conj().T@image
            inside+=projected.conj().T@projected
    else:
        raise ValueError('Unknown reset family')
    escape=W.conj().T@W-inside
    eigenvalues=np.linalg.eigvalsh((escape+escape.conj().T)/2)
    return escape,dict(average_escape_probability=float(np.trace(escape).real/W.shape[1]),
        worst_escape_probability=float(eigenvalues[-1]),minimum_escape_eigenvalue=float(eigenvalues[0]))
