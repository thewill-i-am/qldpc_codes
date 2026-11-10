import numpy as np
from qldpc_study.reset_transfer import prepare_reset_data,composed_effects,quantum_output,output_distance
from qldpc_study.reset_instruments import data_kraus


def test_reset_prepare_composition_preserves_records_and_quantum_data():
    # Identity evolution, |+> reset ancillas: final X record must be 00.
    Q=np.eye(4)
    W2=prepare_reset_data(Q,2)
    K1=data_kraus(np.eye(16),2,'X')
    instrument=composed_effects(K1,Q,W2,2)
    rng=np.random.default_rng(22)
    psi=rng.normal(size=16)+1j*rng.normal(size=16)
    psi/=np.linalg.norm(psi)
    rho=np.outer(psi,psi.conj())
    density,first,second=quantum_output(instrument,rho)
    # Independent first measurement contraction, then exact data preservation.
    for c in range(4):
        expected=K1[c]@rho@K1[c].conj().T
        assert np.allclose(density[c,0],expected)
    assert np.max(abs(density[:,1:]))<1e-14
    assert np.max(abs(first))+np.max(abs(second))<1e-14
    probability=np.einsum('ceij,ji->ce',instrument['joint'],rho).real
    assert np.allclose(probability,np.trace(density,axis1=-2,axis2=-1).real)
    assert instrument['checks']['normalization_defect']<1e-14


def test_input_compression_keeps_missing_second_record_as_separate_flag():
    Q=np.eye(4)[:,:2]
    instrument=composed_effects(data_kraus(np.eye(16),2,'X'),Q,prepare_reset_data(Q,2),2)
    psi=np.eye(16)[:,5]  # |0,1,0,1>: data |11>, wholly outside Q.
    rho=np.outer(psi,psi)
    density,first,second=quantum_output(instrument,rho)
    assert np.allclose(first,np.full(4,.25))
    assert np.max(abs(density))+np.max(abs(second))<1e-14
    exact=composed_effects(data_kraus(np.eye(16),2,'X'),np.eye(4),prepare_reset_data(np.eye(4),2),2)
    distance=output_distance(quantum_output(exact,rho),(density,first,second),np.arange(4),np.arange(4),4)
    assert abs(distance-1)<1e-14
