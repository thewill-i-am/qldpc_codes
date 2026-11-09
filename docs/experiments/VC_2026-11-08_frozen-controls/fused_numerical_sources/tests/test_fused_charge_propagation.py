import numpy as np
from scipy.linalg import expm

from qldpc_study.hamiltonian import TransmonSystem
from qldpc_study.pulse_calibration import CalibrationContext,IQPulse,PlateauFlux
from qldpc_study.validated_propagation import StableSplit
from qldpc_study.fused_charge_propagation import FusedChargeSplit


def system():
    return TransmonSystem(np.array([[90,-1],[-1,95]])*1e-15,[18,19],3,12)


def test_fused_factor_sequence_agrees_with_unfused_time_dependent_split():
    s=system()
    V=s.computational_embedding()['embedding']
    context=CalibrationContext(0,.6,flux=[PlateauFlux(0,.1,.03,.1,.2)],
        microwave=[IQPulse(1,0,.6,np.pi/2,-np.pi/2,s.modes[1].energies[1],drag_ns=.02,detuning_MHz=.3)],frames=[(.3,[.1,-.2])])
    old=StableSplit(s).evolve(context,.01,V,sample_interval_ns=10)
    new=FusedChargeSplit(s).evolve(context,.01,V)
    assert np.linalg.norm(old['final_states']-new['final_states'],2)<2e-12


def test_fused_static_evolution_converges_to_independent_dense_exponential():
    s=system()
    V=s.computational_embedding()['embedding']
    context=CalibrationContext(0,.2)
    exact=expm(-2j*np.pi*.2*s.sparse_hamiltonian().toarray())@V
    errors=[]
    for dt in (.02,.01):
        W=FusedChargeSplit(s).evolve(context,dt,V)['final_states']
        errors.append(np.linalg.norm(W-exact,2))
        assert np.linalg.norm(W.conj().T@W-np.eye(4),2)<1e-12
    assert errors[1]<errors[0]/10


def test_fused_does_not_repair_nonisometric_inputs():
    s=system()
    V=.8*s.computational_embedding()['embedding']
    W=FusedChargeSplit(s).evolve(CalibrationContext(0,.2),.01,V)['final_states']
    assert np.linalg.norm(W.conj().T@W-.64*np.eye(4),2)<1e-12
