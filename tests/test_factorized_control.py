import numpy as np
from qldpc_study.hamiltonian import TransmonSystem
from qldpc_study.factorized_control import evolve_factorized,pair_system
from qldpc_study.fused_charge_propagation import FusedChargeSplit
from qldpc_study.pulse_calibration import CalibrationContext,IQPulse


def test_factorization_preserves_complex_entangled_states_pulse_time_and_frames():
    C=np.diag([90,88,93,89])*1e-15
    C[0,1]=C[1,0]=-3e-15
    C[2,3]=C[3,2]=-4e-15
    system=TransmonSystem(C,[24,18,25,19],3,12,[(0,1),(2,3)])
    pulses=[IQPulse(i,11,2,np.pi/2,.23,system.modes[i].energies[1],.9,'sin2',.01,.2,.1,4) for i in (1,3)]
    context=CalibrationContext(11,13,microwave=pulses,frames=[(11,[.2,.1,-.2,.3])])
    rng=np.random.default_rng(817)
    initial=np.linalg.qr(rng.normal(size=(81,7))+1j*rng.normal(size=(81,7)))[0]
    expected=FusedChargeSplit(system).evolve(context,.01,embedding=initial)['final_states']
    actual=evolve_factorized(system,context,initial,.01,np.zeros(4),{},force_split=True)
    assert np.linalg.norm(actual['states']-expected,2)<2e-11
    local=pair_system(system,(0,1))
    assert local.modes[0] is system.modes[0]
    assert np.array_equal(local.couplings_GHz,system.couplings_GHz[:2,:2])


def test_factorization_rejects_cross_pair_coupling():
    import pytest
    C=np.diag([90,88,93,89])*1e-15
    C[0,2]=C[2,0]=-1e-15
    system=TransmonSystem(C,[24,18,25,19],2,8)
    with pytest.raises(AssertionError,match='Factorization forbidden'):
        evolve_factorized(system,CalibrationContext(0,1),np.eye(16),.01,np.zeros(4),{})
