import numpy as np

from qldpc_study.channel_screen import leakage_effect,local_screen,pauli_weights,flagged_choi,apply_flagged_channel


def test_exact_pauli_map_has_exact_local_predictions():
    X=np.array([[0,1],[1,0]],complex)
    screen=local_screen(np.sqrt(.97)*X)
    assert screen['maximum_total_variation']<1e-14
    assert abs(screen['leakage']['average_loss']-.03)<1e-14
    assert abs(sum(row['weight'] for row in pauli_weights(X))-1)<1e-14


def test_state_dependent_leakage_is_not_renormalized():
    M=np.diag([1,np.sqrt(.9)])
    Q,diagnosis=leakage_effect(M)
    assert np.allclose(Q,np.diag([0,.1]))
    screen=local_screen(M)
    assert abs(diagnosis['average_loss']-.05)<1e-14
    assert screen['maximum_outcome_difference']>=.05-1e-14
    assert abs(screen['state_dependent_leakage_witness_lower_bound']-.05)<1e-14


def test_informationally_complete_inputs_detect_coherent_error():
    M=np.diag(np.exp(1j*np.array([-.1,.1])))
    screen=local_screen(M)
    assert screen['maximum_outcome_difference']>.09
    assert screen['leakage']['maximum_eigenvalue']<1e-14


def test_flagged_instrument_is_CP_TP_with_input_dependent_loss():
    M=np.diag([1,np.sqrt(.9)])
    J,checks=flagged_choi(M)
    assert checks['minimum_Choi_eigenvalue']>-1e-14
    assert checks['trace_preservation_defect']<1e-14
    # The flag block must retain different loss on |0> and |1>, not its average.
    assert np.allclose(J[np.ix_([2,5],[2,5])],np.diag([0,.1]))
    rho=np.array([[.5,.5j],[-.5j,.5]])
    output=apply_flagged_channel(M,rho)
    assert abs(np.trace(output)-1)<1e-14
    assert abs(output[2,2]-.05)<1e-14
    assert abs(output[0,1]-.5j*np.sqrt(.9))<1e-14
