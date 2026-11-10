"""Complex coherent branches and both distinct loss locations must agree directly."""

import numpy as np
from qldpc_study.reset_instruments import data_kraus,record_weights
from qldpc_study.reset_transfer import composed_effects,quantum_output


def test_two_record_composition_matches_explicit_branch_sum_with_both_flags():
    rng=np.random.default_rng(716)
    def isometry(rows,columns):
        return np.linalg.qr(rng.normal(size=(rows,columns))+1j*rng.normal(size=(rows,columns)))[0]
    W1=isometry(81,16)
    Q=isometry(9,4)
    W2=isometry(81,4)
    K1=data_kraus(W1,3,'X')
    K2=data_kraus(W2,3,'X')
    weights=record_weights(3,.5)
    instrument=composed_effects(K1,Q,W2,3,cutoff=2)
    state=isometry(16,1)[:,0]
    rho=np.outer(state,state.conj())
    density,first,second=quantum_output(instrument,rho)
    indices=[0,1,3,4]
    expected=np.zeros_like(density)
    missing_first=np.zeros(4)
    missing_second=np.zeros((4,4))
    for a in range(9):
        original=K1[a]@state
        retained=Q.conj().T@original
        for c in range(4):
            missing_first[c]+=weights[c,a]*(np.vdot(original,original)-np.vdot(retained,retained)).real
        for b in range(9):
            final=K2[b]@retained
            kept=final[indices]
            for c in range(4):
                for e in range(4):
                    weight=weights[c,a]*weights[e,b]
                    expected[c,e]+=weight*np.outer(kept,kept.conj())
                    missing_second[c,e]+=weight*(np.vdot(final,final)-np.vdot(kept,kept)).real
    assert np.allclose(density,expected,atol=1e-13)
    assert np.allclose(first,missing_first,atol=1e-13)
    assert np.allclose(second,missing_second,atol=1e-13)
    probabilities=np.einsum('ceij,ji->ce',instrument['joint'],rho).real
    assert np.allclose(probabilities,np.trace(density,axis1=-2,axis2=-1).real+second,atol=1e-13)
    assert abs(np.trace(density,axis1=-2,axis2=-1).real.sum()+first.sum()+second.sum()-1)<1e-13
