import numpy as np
from qldpc_study.reset_transfer import composed_effects,quantum_output as original
from qldpc_study.reset_instruments import data_kraus
from qldpc_study.transfer_analysis_contractions import quantum_output


def test_blas_contraction_keeps_complex_records_and_both_loss_flags():
    rng=np.random.default_rng(1087)
    def iso(n,r):
        return np.linalg.qr(rng.normal(size=(n,r))+1j*rng.normal(size=(n,r)))[0]
    K1=data_kraus(iso(81,16),3,'X')
    instrument=composed_effects(K1,iso(9,5),iso(81,5),3,cutoff=2)
    mixed=iso(16,4)
    rho=(mixed*np.array([.1,.2,.3,.4]))@mixed.conj().T
    for a,b in zip(original(instrument,rho),quantum_output(instrument,rho)):
        assert np.max(abs(a-b))<2e-14
