import numpy as np
from scipy.integrate import solve_ivp
from qldpc_study.hamiltonian import TransmonSystem
from qldpc_study.pulse_calibration import CalibrationContext,IQPulse,PlateauFlux
from qldpc_study.coherent_memory_model import CoherentMemoryModel,training_basis


def test_complete_basis_model_agrees_with_direct_schrodinger_equation():
    s=TransmonSystem(np.array([[90,-1],[-1,95]])*1e-15,[18,19],3,12)
    V=s.computational_embedding()['embedding']
    pulse=IQPulse(0,0,.5,.3,0,s.modes[0].energies[1])
    flux=PlateauFlux(1,0,.03,.125,.25)
    base=CalibrationContext(0,.5,microwave=[pulse],flux=[flux])
    rows,_=CoherentMemoryModel(s,np.eye(9)).evolve(base,V,1,[0,0])
    H0=s.sparse_hamiltonian().toarray()
    charge=np.kron(s.modes[0].charge,np.eye(3))/s.modes[0].charge[0,1]
    cosine=np.kron(np.eye(3),s.modes[1].cosine)
    def rhs(t,w):
        return (-2j*np.pi*(H0+pulse.value(t)*charge+s.modes[1].EJ_GHz*(1-np.cos(np.pi*flux.value(t)))*cosine)@w.reshape(9,4)).reshape(-1)
    exact=solve_ivp(rhs,(0,.5),V.reshape(-1),method='DOP853',rtol=1e-12,atol=1e-14).y[:,-1].reshape(9,4)
    assert np.linalg.norm(rows[0]['states']-exact,2)<1e-9
    assert rows[0]['isometry_defect']<1e-9
    original=CoherentMemoryModel(s,np.eye(9))
    bundle=dict(EJ_GHz=original.EJ,n01=original.n01,f01_GHz=original.f01,idle_energies=original.energies,
        cosine_operators=np.array(original.cosines),charge_operators=np.array(original.charges),input_coefficients=original.basis.conj().T@V)
    portable=CoherentMemoryModel.from_reduced_operators(bundle)
    a,_=original.evolve(base,V,3,[.1,-.2])
    b,_=portable.evolve(base,portable.input_embedding,3,[.1,-.2])
    assert max(np.linalg.norm(x['map']-y['map'],2) for x,y in zip(a,b))<1e-10


def test_training_basis_keeps_computational_embedding_and_leakage_direction():
    V=np.eye(8,dtype=complex)[:,:4]
    W=V.copy()
    W[:,0]=np.cos(.2)*V[:,0]+np.sin(.2)*np.eye(8)[:,6]
    Q,stats=training_basis(V,[V,W],5)
    assert stats['training_snapshot_operator_error']<1e-12
    assert stats['initial_embedding_error']<1e-12
    assert np.linalg.norm(Q.conj().T@Q-np.eye(5),2)<1e-12
