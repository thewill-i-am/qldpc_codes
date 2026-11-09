import numpy as np
from qldpc_study.reduction_diagnostics import decompose_reduction


def test_coherent_rotation_is_detected_without_inventing_loss_error():
    result=decompose_reduction(np.diag(np.exp(1j*np.array([-.1,.1]))))
    assert result['models']['remove_coherence_keep_exact_loss']['maximum_outcome_difference']>.09
    assert result['models']['keep_coherence_uniform_loss']['maximum_outcome_difference']<1e-12


def test_state_dependent_attenuation_is_separated_from_unitary_coherence():
    result=decompose_reduction(np.diag([1,np.sqrt(.9)]))
    assert result['models']['remove_coherence_keep_exact_loss']['maximum_outcome_difference']<1e-12
    assert result['models']['keep_coherence_uniform_loss']['maximum_outcome_difference']>=.05-1e-12
    for row in result['models'].values():
        assert row['maximum_probability_normalization_defect']<1e-12
