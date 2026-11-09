import numpy as np
from scipy.linalg import expm

from qldpc_study.hamiltonian import TransmonSystem
from qldpc_study.pulse_calibration import CalibrationContext,IQPulse,CachedPropagator
from qldpc_study.validated_propagation import StableSplit


def system():
    return TransmonSystem(np.array([[90,-1],[-1,95]])*1e-15,[18,19],3,12)


def test_stable_interaction_against_dense_exponential():
    s=system()
    p=StableSplit(s)
    rng=np.random.default_rng(14)
    states=rng.normal(size=(9,4))+1j*rng.normal(size=(9,4))
    H=s.couplings_GHz[0,1]*np.kron(s.modes[0].charge,s.modes[1].charge)
    expected=expm(-2j*np.pi*.17*H)@states
    assert np.linalg.norm(p.interaction(states.copy(),.17)-expected,2)<1e-12


def test_stable_time_dependent_map_matches_existing_kernel():
    s=system()
    pulse=IQPulse(1,0,2,np.pi/2,-np.pi/2,s.modes[1].energies[1],drag_ns=.2,detuning_MHz=.3)
    context=CalibrationContext(0,2,microwave=[pulse],frames=[(1,[.1,-.2])])
    old=CachedPropagator(s).evolve(context,.01,sample_interval_ns=10)
    new=StableSplit(s).evolve(context,.01,sample_interval_ns=10)
    assert np.linalg.norm(old['final_states']-new['final_states'],2)<1e-11
    assert new['propagated_isometry_defect']<1e-11


def test_local_gate_preserves_nonunit_input_norm_without_repair():
    s=system()
    states=np.eye(9,dtype=complex)[:,:4]*.91
    pulse=IQPulse(0,0,2,np.pi,0,s.modes[0].energies[1])
    context=CalibrationContext(0,2,microwave=[pulse])
    p=StableSplit(s)
    initial=states.conj().T@states
    for _ in range(100):
        states=p.local(states,.5,.003,context)
    assert np.linalg.norm(states.conj().T@states-initial,2)<1e-12
    assert abs(np.linalg.norm(states[:,0])-.91)<1e-12
