"""Valid CP counterfactuals separating polar coherence and input-dependent loss."""

import itertools
import numpy as np
from scipy.linalg import polar
from .channel_screen import product,pauli_weights


def input_ensemble(n=4):
    states=[np.array([1,0]),np.array([0,1]),np.array([1,1])/np.sqrt(2),np.array([1,-1])/np.sqrt(2),
        np.array([1,1j])/np.sqrt(2),np.array([1,-1j])/np.sqrt(2)]
    names=['0','1','+','-','+i','-i']
    choices=list(itertools.product(range(6),repeat=n))
    return np.column_stack([product([states[i][:,None] for i in choice])[:,0] for choice in choices]),['|'.join(names[i] for i in choice) for choice in choices]


def pauli_probabilities(weights,initial,basis):
    d=len(initial)
    outcomes=np.arange(d)
    flips=np.zeros(d)
    for row in weights:
        mask=0
        for label in row['label']:
            mask=2*mask+int(label in ('XY' if basis=='Z' else 'ZY'))
        flips[mask]+=row['weight']
    return sum(flips[mask]*initial[outcomes^mask] for mask in range(d))


def decompose_reduction(N):
    d=len(N)
    n=int(round(np.log2(d)))
    U,S=polar(N)
    Q=np.eye(d)-N.conj().T@N
    survival=float(np.trace(N.conj().T@N).real/d)
    unitary_weights=pauli_weights(U)
    original_weights=pauli_weights(N)
    psi,labels=input_ensemble(n)
    exact=N@psi
    attenuated=S@psi
    coherent=U@psi
    loss=np.einsum('ij,ij->j',psi.conj(),Q@psi).real
    H=np.array([[1,1],[1,-1]])/np.sqrt(2)
    models={name:[] for name in ('remove_coherence_keep_exact_loss','keep_coherence_uniform_loss','remove_both_polar_model','Pauli_twirl_original_N')}
    references=[]
    for basis,T in (('Z',np.eye(d)),('X',product([H]*n))):
        reference=np.vstack([abs(T@exact)**2,loss])
        references.append(reference)
        initial=abs(T@psi)**2
        exact_loss_incoherent=pauli_probabilities(unitary_weights,abs(T@attenuated)**2,basis)
        models['remove_coherence_keep_exact_loss'].append(np.vstack([exact_loss_incoherent,loss]))
        models['keep_coherence_uniform_loss'].append(np.vstack([survival*abs(T@coherent)**2,np.full(len(labels),1-survival)]))
        models['remove_both_polar_model'].append(np.vstack([survival*pauli_probabilities(unitary_weights,initial,basis),np.full(len(labels),1-survival)]))
        models['Pauli_twirl_original_N'].append(np.vstack([pauli_probabilities(original_weights,initial,basis),np.full(len(labels),1-survival)]))
    rows={}
    for name,predictions in models.items():
        worst=None
        for basis,predicted,reference in zip(('Z','X'),predictions,references):
            difference=abs(predicted-reference)
            outcome,index=np.unravel_index(np.argmax(difference),difference.shape)
            item=dict(maximum_outcome_difference=float(difference.max()),maximum_total_variation=float(.5*difference.sum(axis=0).max()),
                witness_input=labels[index],basis=basis,outcome=int(outcome),maximum_probability_normalization_defect=float(abs(predicted.sum(axis=0)-1).max()))
            if worst is None or item['maximum_outcome_difference']>worst['maximum_outcome_difference']:
                worst=item
        rows[name]=worst
    return dict(polar_reconstruction_error=float(np.linalg.norm(U@S-N,2)),
        polar_unitarity_defect=float(np.linalg.norm(U.conj().T@U-np.eye(d),2)),
        minimum_leakage_effect_eigenvalue=float(np.linalg.eigvalsh(Q).min()),models=rows,
        qualification='Explicit CP counterfactuals, not a unique additive physical-cause decomposition; original Pauli twirl differs from twirling the polar unitary after attenuation')
