"""CPTP terminal instruments retaining quantum data, readout records and loss."""

import itertools
import numpy as np
from .hamiltonian import apply_local
from .boundary_channels import level_readout_rotation,ancilla_data_tensor


def data_kraus(states,levels,basis):
    rotated=states
    for node in (0,2):
        rotated=apply_local(rotated,level_readout_rotation(levels,basis),node,(levels,)*4)
    return ancilla_data_tensor(rotated,levels)


def record_weights(levels,leaked_one_probability):
    p1=np.r_[0.,1.,np.full(levels-2,leaked_one_probability)]
    return np.array([np.outer(p1 if a else 1-p1,p1 if b else 1-p1).reshape(-1) for a,b in itertools.product(range(2),repeat=2)])


def retained_indices(levels,cutoff):
    return np.array([a*levels+b for a,b in itertools.product(range(cutoff),repeat=2)])


def compressed_instrument(kraus,weights,levels,cutoff):
    indices=retained_indices(levels,cutoff)
    small=kraus[:,indices,:]
    total=np.einsum('adi,adj->aij',kraus.conj(),kraus,optimize=True)
    retained=np.einsum('adi,adj->aij',small.conj(),small,optimize=True)
    lost=np.einsum('ca,aij->cij',weights,total-retained,optimize=True)
    normalization=np.einsum('ca,aij->ij',weights,retained,optimize=True)+lost.sum(axis=0)
    minimum=min(float(np.linalg.eigvalsh((A+A.conj().T)/2).min()) for A in lost)
    effect=lost.sum(axis=0)
    values,vectors=np.linalg.eigh((effect+effect.conj().T)/2)
    pmax=max(0.,float(values[-1]))
    return small,lost,dict(cutoff=cutoff,minimum_loss_effect_eigenvalue=minimum,
        trace_preservation_defect=float(np.linalg.norm(normalization-np.eye(kraus.shape[-1]),2)),
        worst_omitted_probability=pmax,uniform_trace_distance_bound=float(np.sqrt(pmax)+pmax),
        witness_real=vectors[:,-1].real.tolist(),witness_imag=vectors[:,-1].imag.tolist())


def apply_instrument(kraus,weights,lost,rho):
    output=[]
    for weight,effect in zip(weights,lost):
        density=np.einsum('a,adi,ij,aej->de',weight,kraus,rho,kraus.conj(),optimize=True)
        output.append((density,float(np.trace(effect@rho).real)))
    return output


def quantum_records(kraus,weights,states):
    amplitudes=np.einsum('adi,is->sad',kraus,states,optimize=True)
    return np.array([np.einsum('a,sad,sae->sde',weight,amplitudes,amplitudes.conj(),optimize=True) for weight in weights])
