from dataclasses import asdict
import numpy as np
from scipy.linalg import expm

from qldpc_study.hamiltonian import TransmonSystem
from qldpc_study.pulse_calibration import CalibrationContext,IQPulse
from qldpc_study.memory_dynamics import ContinuousPropagator,shifted_cycle


def test_shift_preserves_lab_origin_and_pulse_centered_detuning():
    pulse=IQPulse(0,5,2,np.pi,0,2.1,detuning_MHz=.2,origin_ns=5)
    base=CalibrationContext(5,8,microwave=[pulse],frames=[(8,[.2])])
    cycle=shifted_cycle(base,2,[.3])
    assert cycle.start_ns==11 and cycle.end_ns==14
    assert cycle.microwave[0].origin_ns==5
    assert cycle.microwave[0].start_ns==11
    assert cycle.frames==[(14,[.2]),(14,[.3])]


def test_continuous_state_agrees_with_independent_dense_static_evolution():
    s=TransmonSystem(np.array([[90,-1],[-1,95]])*1e-15,[18,19],3,12)
    settings=dict(eigenvector_prefixes=[9],eigensolver_tolerance=1e-12,maximum_computed_state_error_estimate_per_segment=1e-5)
    p=ContinuousPropagator(s,settings)
    V=s.computational_embedding()['embedding']
    W=V.copy()
    offsets=np.zeros(2)
    for cycle in range(3):
        result=p.cycle(CalibrationContext(cycle*.3,(cycle+1)*.3),W,V,.01,offsets,0)
        W=result['states']
        offsets=result['offsets']
    exact=expm(-2j*np.pi*.9*s.sparse_hamiltonian().toarray())@V
    assert np.linalg.norm(W-exact,2)<1e-11
    assert result['isometry_defect']<1e-11
