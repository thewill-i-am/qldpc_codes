import numpy as np
from qldpc_study.hamiltonian import TransmonSystem
from qldpc_study.coupling_sweep import scaled_system,CROSS_PAIRS


def test_scaled_hamiltonian_endpoints_and_affine_coefficients_preserve_local_modes():
    C=np.diag([90,88,93,89])*1e-15
    for i,j,value in ((0,1,3),(2,3,4),(0,2,.4),(0,3,.5),(1,2,.6),(1,3,.3)):
        C[i,j]=C[j,i]=-value*1e-15
    nominal=TransmonSystem(C,[24,18,25,19],3,12)
    control=TransmonSystem(C,[24,18,25,19],3,12,[(0,1),(2,3)])
    before=nominal.couplings_GHz.copy(); flux=[.04,0,.02,0]
    H0=control.sparse_hamiltonian(flux).toarray(); H1=nominal.sparse_hamiltonian(flux).toarray()
    for value in (0.,.25,.5,.75,1.):
        model=scaled_system(nominal,value)
        assert all(a is b for a,b in zip(model.modes,nominal.modes))
        assert np.array_equal(np.diag(model.inverse),np.diag(nominal.inverse))
        assert np.linalg.norm(model.sparse_hamiltonian(flux).toarray()-(H0+value*(H1-H0)),2)<1e-12
        assert np.linalg.eigvalsh(model.inverse).min()>0
    assert np.array_equal(nominal.couplings_GHz,before)
