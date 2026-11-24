"""Local flagged-leakage/Pauli screen; no claim of BB8 detector validation.

The instrument measures computational return versus an erasure flag. It retains
input-dependent loss via Q=I-M†M. It is not a memoryless physical model across
rounds: discarded leakage coherences and leaked-state return require new checks.
"""

import itertools
import numpy as np


def product(operators):
    result=np.array([[1.0+0j]])
    for operator in operators:
        result=np.kron(result,operator)
    return result


def pauli_weights(error_map):
    d=len(error_map)
    n=int(round(np.log2(d)))
    if error_map.shape!=(2**n,2**n):
        raise ValueError('A square qubit computational map is required')
    I=np.eye(2,dtype=complex)
    X=np.array([[0,1],[1,0]],complex)
    Y=np.array([[0,-1j],[1j,0]],complex)
    Z=np.diag([1,-1]).astype(complex)
    rows=[]
    for label in itertools.product(range(4),repeat=n):
        P=product([[I,X,Y,Z][i] for i in label])
        rows.append(dict(label=''.join('IXYZ'[i] for i in label),weight=float(abs(np.trace(P@error_map)/d)**2)))
    return rows


def leakage_effect(error_map,tolerance=1e-9):
    Q=np.eye(len(error_map))-error_map.conj().T@error_map
    eigenvalues,eigenvectors=np.linalg.eigh(Q)
    if eigenvalues.min() < -tolerance:
        raise ValueError('Computational map is not contractive within its numerical guard')
    # Q is kept without clipping or state/map renormalization. A tiny negative
    # eigenvalue is reported as numerical uncertainty, not silently repaired.
    return Q,dict(minimum_eigenvalue=float(eigenvalues.min()),maximum_eigenvalue=float(eigenvalues.max()),
        average_loss=float(np.trace(Q).real/len(Q)),PSD_status='PASS' if eigenvalues.min()>=0 else 'WITHIN_NUMERICAL_GUARD_ONLY',
        worst_loss_witness_real=eigenvectors[:,-1].real.tolist(),worst_loss_witness_imag=eigenvectors[:,-1].imag.tolist())


def flagged_choi(error_map):
    d=len(error_map)
    Q,_=leakage_effect(error_map)
    K=np.vstack([error_map,np.zeros((1,d))])
    vector=K.reshape(-1,order='F')
    J=np.outer(vector,vector.conj())
    flag=np.arange(d)*(d+1)+d
    J[np.ix_(flag,flag)]+=Q.T
    trace=np.trace(J.reshape(d,d+1,d,d+1),axis1=1,axis2=3)
    return J,dict(minimum_Choi_eigenvalue=float(np.linalg.eigvalsh(J).min()),
        trace_preservation_defect=float(np.linalg.norm(trace-np.eye(d),2)),
        convention='Unnormalized input-major Choi; output is d computational states plus one measured erasure flag; no state or channel renormalization')


def apply_flagged_channel(error_map,rho):
    d=len(error_map)
    if rho.shape!=(d,d):
        raise ValueError('Input density matrix has incompatible support')
    Q,_=leakage_effect(error_map)
    output=np.zeros((d+1,d+1),complex)
    output[:d,:d]=error_map@rho@error_map.conj().T
    output[d,d]=np.trace(Q@rho)
    return output


def local_screen(error_map):
    d=len(error_map)
    n=int(round(np.log2(d)))
    Q,leakage=leakage_effect(error_map)
    weights=pauli_weights(error_map)
    survival=sum(row['weight'] for row in weights)
    assert abs(survival-np.trace(error_map.conj().T@error_map).real/d)<1e-12
    H=np.array([[1,1],[1,-1]],complex)/np.sqrt(2)
    transforms={'Z':np.eye(d),'X':product([H]*n)}
    flip_weights={basis:np.zeros(d) for basis in transforms}
    for row in weights:
        for basis in transforms:
            mask=0
            for label in row['label']:
                mask=2*mask+int(label in ('XY' if basis=='Z' else 'ZY'))
            flip_weights[basis][mask]+=row['weight']
    states=[np.array([1,0],complex),np.array([0,1],complex),np.array([1,1],complex)/np.sqrt(2),
        np.array([1,-1],complex)/np.sqrt(2),np.array([1,1j],complex)/np.sqrt(2),np.array([1,-1j],complex)/np.sqrt(2)]
    names=['0','1','+','-','+i','-i']
    rows=[]
    reference=[]
    reduced=[]
    outcomes=np.arange(d)
    for indices in itertools.product(range(6),repeat=n):
        psi=product([states[i][:,None] for i in indices])[:,0]
        v=error_map@psi
        loss=float(np.vdot(psi,Q@psi).real)
        for basis,T in transforms.items():
            actual=np.r_[abs(T@v)**2,loss]
            initial=abs(T@psi)**2
            approximate=np.r_[sum(flip_weights[basis][mask]*initial[outcomes^mask] for mask in range(d)),1-survival]
            difference=abs(actual-approximate)
            rows.append(dict(input='|'.join(names[i] for i in indices),basis=basis,
                total_variation=float(.5*difference.sum()),maximum_outcome_difference=float(difference.max()),
                reference_leakage=loss,pauli_leakage=1-survival))
            reference.append(actual)
            reduced.append(approximate)
    return dict(leakage=leakage,pauli_weights=weights,rows=rows,
        maximum_total_variation=max(row['total_variation'] for row in rows),
        maximum_outcome_difference=max(row['maximum_outcome_difference'] for row in rows),
        state_dependent_leakage_witness_lower_bound=leakage['maximum_eigenvalue']-leakage['average_loss'],
        reference_probabilities=np.array(reference),reduced_probabilities=np.array(reduced))
