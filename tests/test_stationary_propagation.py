import numpy as np
from scipy.linalg import expm

from qldpc_study.hamiltonian import TransmonSystem
from qldpc_study.pulse_calibration import IQPulse,PlateauFlux,CalibrationContext,CachedPropagator
from qldpc_study.stationary_propagation import StationaryPropagator


def settings(prefixes=None):
    return dict(eigenvector_prefixes=[128] if prefixes is None else prefixes,
        eigensolver_tolerance=1e-12,maximum_computed_state_error_estimate_per_segment=1e-5)


def test_constant_full_basis_step_matches_dense_exponential():
    model=TransmonSystem([[150e-15,-2e-15],[-2e-15,160e-15]],[18,23],3,8)
    embedding=model.computational_embedding()['embedding']
    prop=StationaryPropagator(model,settings())
    state,trace,report=prop.constant_step(embedding,[.1,0],30,embedding,[0,15,30])
    exact=expm(-2j*np.pi*30*model.sparse_hamiltonian([.1,0]).toarray())@embedding
    assert np.linalg.norm(state-exact,2)<1e-11
    assert report['status']=='ACCELERATED'
    assert np.linalg.norm(state.conj().T@state-np.eye(4),2)<1e-11


def test_orthogonal_residual_is_preserved_not_dropped_or_normalized():
    model=TransmonSystem([[150e-15]],[18],3,8)
    prop=StationaryPropagator(model,settings())
    # Deliberately supply only two exact eigenvectors and a tiny third-state tail.
    values,Q=np.linalg.eigh(model.sparse_hamiltonian().toarray())
    prop.eigensystem=lambda flux,count:(values[:2],Q[:,:2],0.,0.,0.)
    W=np.eye(3,2,dtype=complex)
    W[:,0]=[np.sqrt(1-1e-12),0,1e-6]
    state,_,report=prop.constant_step(W,[0],20,W,[0,20])
    assert abs(np.linalg.norm(state[:,0])-1)<1e-13
    assert abs(state[2,0])>0
    exact=expm(-2j*np.pi*20*model.sparse_hamiltonian().toarray())@W
    assert np.linalg.norm(state-exact,2)<=report['computed_state_error_estimate']+1e-12


def test_piecewise_fallback_preserves_carrier_frames_and_state_continuity():
    model=TransmonSystem([[150e-15,-2e-15],[-2e-15,160e-15]],[18,23],3,8)
    context=CalibrationContext(0,3,flux=[PlateauFlux(0,0,.1,.5,1)],
        microwave=[IQPulse(1,2,1,np.pi/2,-np.pi/2,model.modes[1].energies[1],.7,'sin2',.1,.2)],
        frames=[(2,[.2,-.1])])
    reference=CachedPropagator(model).evolve(context,.01,sample_interval_ns=10)
    actual=StationaryPropagator(model,settings([])).evolve(context,.01,sample_interval_ns=10)
    assert np.max(abs(reference['final_states']-actual['final_states']))<1e-10
    assert np.max(abs(reference['map']-actual['map']))<1e-10


def test_large_unresolved_tail_forces_original_integrator_fallback():
    model=TransmonSystem([[150e-15]],[18],3,8)
    prop=StationaryPropagator(model,settings())
    values,Q=np.linalg.eigh(model.sparse_hamiltonian().toarray())
    prop.eigensystem=lambda flux,count:(values[:1],Q[:,:1],0.,0.,0.)
    result,_,report=prop.constant_step(np.eye(3,2),[0],20,np.eye(3,2),[])
    assert result is None
    assert report['status']=='FALL_BACK_TO_SPLIT'
