import numpy as np

from qldpc_study.codes import bb8, css_distance, nullspace, rref
from qldpc_study.experiment import sample_errors, wilson, zz_probability


def test_bb8_css_dimension_distance_and_weights():
    hx, hz = bb8()
    assert hx.shape == hz.shape == (4, 8)
    assert not np.any((hx @ hz.T) % 2)
    assert 8 - len(rref(hx)[1]) - len(rref(hz)[1]) == 2
    assert css_distance(hx, hz) == 2
    assert np.all(hx.sum(axis=1) == 4)
    assert np.all(hz.sum(axis=1) == 4)


def test_stabilizer_membership_distinguishes_an_undetected_logical():
    hx, hz = bb8()
    witnesses = nullspace(hz)
    assert not np.any((hz @ witnesses.T) % 2)
    # Kernel(Hx) contains both stabilizers and nontrivial logical Z operators.
    undetected = nullspace(hx)
    assert np.any((undetected @ witnesses.T) % 2)


def test_correlated_and_independent_controls_have_equal_marginals():
    p, q, shots = 0.03, 0.15, 50000
    correlated = sample_errors(2, p, q, "correlated", shots, 10)
    independent = sample_errors(2, p, q, "matched_independent", shots, 11)
    expected = p + q - 2 * p * q
    assert np.all(np.abs(correlated.mean(axis=0) - expected) < 0.01)
    assert np.all(np.abs(independent.mean(axis=0) - expected) < 0.01)
    assert np.cov(correlated.T)[0, 1] > 0.08
    assert abs(np.cov(independent.T)[0, 1]) < 0.01


def test_zero_noise_and_zz_limits():
    assert not sample_errors(8, 0, 0, "correlated", 100, 4).any()
    assert zz_probability(0, 20e-9) == 0
    assert np.isclose(zz_probability(np.pi / 20e-9, 20e-9), 1)
    lo, hi = wilson(0, 100)
    assert np.isclose(lo, 0) and 0.03 < hi < 0.04
