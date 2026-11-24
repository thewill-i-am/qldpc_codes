import numpy as np
import pytest

from qldpc_study.leakage_observables import (archived_live_phases, bare_instrument, flag_effects, matched_pair_reduction,
                                            survival_comparison, track_local_modes)
from qldpc_study.window_interface import FLAGS, apply_channels, density, pair_channels


def _index(levels, digits):
    return np.ravel_multi_index(digits, (levels,) * 4)


def _binary_endpoint(levels):
    W = np.zeros((levels**4, 16), complex)
    for j, bits in enumerate(FLAGS):
        W[_index(levels, bits), j] = 1
    return W


def test_measurement_traces_two_flagged_modes_and_keeps_live_coherence():
    W = _binary_endpoint(4)
    W[0, 0] = 1 / np.sqrt(2)
    for digits, value in (((2, 0, 2, 0), 1), ((2, 1, 2, 0), 1j), ((3, 0, 3, 0), -1), ((3, 1, 3, 0), 1)):
        W[_index(4, digits), 0] = value / np.sqrt(8)
    sigma = np.diag([1.] + [0.] * 15)
    _, J, checks = bare_instrument(W, 4)
    blocks = apply_channels(J, sigma)
    sector = FLAGS.index((1, 0, 1, 0))
    wanted = np.zeros((4, 4), complex)
    wanted[np.ix_([0, 2], [0, 2])] = [[1/4, (-1-1j)/8], [(-1+1j)/8, 1/4]]
    np.testing.assert_allclose(blocks[sector], wanted, atol=1e-14)
    traces = np.zeros(16)
    traces[[0, sector]] = .5
    np.testing.assert_allclose([np.trace(a) for a in blocks], traces, atol=1e-14)
    assert checks['trace_preservation_defect'] < 1e-14 and checks['minimum_Choi_eigenvalue'] > -1e-14
    # Both physical flagged sites get phase conventions too; neither can
    # affect this sector. Ordering places the site-1 bit before site 3.
    _, phased, _ = bare_instrument(W, 4, output_phases_rad=(.4, np.pi/2, -.7, -.2))
    wanted[0, 2] *= -1j
    wanted[2, 0] *= 1j
    np.testing.assert_allclose(apply_channels(phased, sigma)[sector], wanted, atol=1e-14)
    np.testing.assert_allclose(flag_effects(phased), flag_effects(J), atol=1e-14)
    assert W[_index(4, (2, 1, 2, 0)), 0] == 1j / np.sqrt(8)


def test_declared_archive_phase_sign_and_all_live_at_two_levels():
    f01 = (.25, 1., 1.75, .5)
    offsets = (.1, .4, -.2, .3)
    phases = archived_live_phases(duration_ns=2, offsets_rad=offsets, nominal_f01_GHz=f01)
    W = _binary_endpoint(2)
    _, J, report = bare_instrument(W, 2, output_phases_rad=phases)
    bits = np.asarray(FLAGS)
    scale = np.exp(2j*np.pi*(bits @ f01)*2 - 1j*(bits @ offsets))
    v = np.ones(16) / 4
    blocks = apply_channels(J, np.outer(v, v))
    np.testing.assert_allclose(blocks[0], np.outer(scale*v, (scale*v).conj()), atol=1e-14)
    assert all(np.count_nonzero(x) == 0 for x in blocks[1:])
    assert report['output_phases_rad'] == list(phases)


def test_matched_pair_is_cptp_and_matches_complete_preparation_marginals():
    W = _binary_endpoint(3)
    W[0, 0] = W[_index(3, (2, 0, 2, 0)), 0] = 1/np.sqrt(2)
    _, J, _ = bare_instrument(W, 3)
    s0 = np.diag([1., 0, 0, 0])
    (correlated, matched), checks = matched_pair_reduction(J, (s0, s0))
    both = FLAGS.index((1, 0, 1, 0))
    left, right = (FLAGS.index(f) for f in ((1, 0, 0, 0), (0, 0, 1, 0)))
    expected = np.zeros(16)
    expected[[0, both]] = .5
    np.testing.assert_allclose([np.trace(a) for a in correlated], expected, atol=1e-14)
    expected[[0, left, right, both]] = .25
    np.testing.assert_allclose([np.trace(a) for a in matched], expected, atol=1e-14)
    assert checks['marginal_error'] < 1e-14
    for cp in checks['pair_channel']:
        assert cp['trace_preservation_defect'] < 1e-14 and cp['minimum_Choi_eigenvalue'] > -1e-14

    # A different spectator state changes the left map. Use a complex
    # spectator coherence and verify the actual marginal of a pure output.
    v = np.array([1, 1j, 0, 0]) / np.sqrt(2)
    s1 = np.outer(v, v.conj())
    (corr1, match1), _ = matched_pair_reduction(J, (s0, s1))
    left1 = np.trace(density(match1).reshape(9, 9, 9, 9), axis1=1, axis2=3)
    np.testing.assert_allclose(left1, np.diag([.75, 0, 0, 0, 0, 0, .25, 0, 0]), atol=1e-14)
    right1 = np.trace(density(corr1).reshape(9, 9, 9, 9), axis1=0, axis2=2)
    matched_right1 = np.trace(density(match1).reshape(9, 9, 9, 9), axis1=0, axis2=2)
    np.testing.assert_allclose(matched_right1, right1, atol=1e-14)
    assert abs(matched_right1[0, 1] + 1j / np.sqrt(8)) < 1e-14
    pair, _ = pair_channels(J, s0, s1)
    np.testing.assert_allclose(pair[0][:, 0, :, 0], left1, atol=1e-14)


def test_ambiguity_bound_can_be_tight_but_idle_leakage_is_quadratic():
    V = _binary_endpoint(3)
    theta = .16
    outside = _index(3, (0, 2, 0, 0))
    V[0, 0], V[outside, 0] = np.cos(theta), np.sin(theta)
    report = survival_comparison(V, V, 3)
    assert report['dressed_leakage']['worst'] == pytest.approx(0, abs=1e-14)
    assert report['bare_leakage']['worst'] == pytest.approx(np.sin(theta)**2)
    assert report['bare_leakage']['average'] == pytest.approx(np.sin(theta)**2 / 16)
    assert report['ambient_projector_gap'] == pytest.approx(np.sin(theta))
    assert report['survival_effect_gap'] == pytest.approx(np.sin(theta)**2)
    # Span the maximizing eigenvector of the projector difference as a
    # reachable input. The ambient gap bound is then attained.
    W = _binary_endpoint(3)
    bare = np.diag([1., 0.])
    d = V[[0, outside], 0]
    _, ev = np.linalg.eigh(bare - np.outer(d, d.conj()))
    W[[0, outside], 0] = ev[:, -1]
    report = survival_comparison(W, V, 3)
    assert report['bare_minus_dressed_survival_range'][1] == pytest.approx(np.sin(theta))


def test_mode_tracking_reports_live_gauge_and_rejects_interchanged_labels():
    reference = np.eye(4)[:, :3]
    endpoint = np.eye(4, dtype=complex)
    endpoint[:, 1] *= np.exp(.37j)
    records = track_local_modes([reference] * 4, [endpoint] * 4)
    assert all(r['common_levels'] == 3 and r['binary_projector_gap'] < 1e-14 for r in records)
    assert records[2]['live_gauge_offsets_rad'] == pytest.approx([0., .37])
    with pytest.raises(ValueError, match='Ambiguous.*site 2'):
        track_local_modes([reference] * 4, [endpoint, endpoint, endpoint[:, [0, 2, 1, 3]], endpoint])


def test_instrument_refuses_nonisometric_or_implicitly_complex_frame_data():
    W = _binary_endpoint(3)
    with pytest.raises(ValueError, match='isometric'):
        bare_instrument(.99*W, 3)
    with pytest.raises(ValueError, match='finite real'):
        bare_instrument(W, 3, output_phases_rad=(0, 0, 0, .1j))
