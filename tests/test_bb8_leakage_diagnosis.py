from pathlib import Path

import numpy as np
import pytest


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def diagnosis():
    from importlib.util import module_from_spec, spec_from_file_location

    spec = spec_from_file_location('bb8_leakage_diagnosis', ROOT / 'scripts/diagnose_bb8_leakage_labels.py')
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_legacy_l3_switch_passes_isometry_but_smaller_step_stops(diagnosis):
    zero, rotated, smaller = diagnosis.legacy_counterexample()
    assert zero['flag_probabilities'] == {'1000': 1.}
    assert rotated['status'] == 'PASS'
    assert rotated['flag_probabilities']['0100'] == pytest.approx(.9999999999995, abs=2e-15, rel=0)
    assert rotated['flag_probabilities']['1000'] < 1e-20
    assert rotated['input_0000_computational_survival'] == pytest.approx(5e-13, rel=1e-12, abs=0)
    assert rotated['projector_distance_from_bare'] == pytest.approx(1e-6, abs=1e-15, rel=0)
    assert rotated['channel']['trace_preservation_defect'] < 1e-9
    assert rotated['channel']['minimum_Choi_eigenvalue'] > -1e-9
    assert smaller['status'] == 'CODEC_GUARD_STOP'


def test_real_directional_limit_and_continuous_rotation(diagnosis):
    eps = -1e-7
    W, V, B, direction = diagnosis.l3_fixture(eps)
    H = diagnosis.l3_completion(eps, reflected=True)
    R = diagnosis.l3_completion(eps)
    H_limit = np.eye(81) - 2 * np.outer(direction, direction)
    np.testing.assert_allclose(H @ V, B, atol=1e-15, rtol=0)
    np.testing.assert_allclose(R @ V, B, atol=1e-15, rtol=0)
    assert np.linalg.norm(H - H_limit, 2) < 2e-7
    assert np.linalg.norm(R - np.eye(81), 2) < 2e-7
    assert np.linalg.norm(H - R, 2) == pytest.approx(2., abs=1e-15, rel=0)
    np.testing.assert_allclose(H_limit @ W[:, 0], -diagnosis.ket((0, 2, 0, 0)), atol=1e-15, rtol=0)


def test_same_physical_endpoint_and_pullback_flags(diagnosis):
    ports, W, G, checks = diagnosis.same_endpoint()
    assert max(checks['legacy_inverse_endpoint_error'], checks['rotation_inverse_endpoint_error']) < 1e-10
    assert checks['common_raw_map_error'] < 1e-10
    assert checks['common_leakage_effect_error'] < 1e-10
    # One fixed coordinate flag has two different physical pullbacks.
    z = diagnosis.ket((2, 0, 0, 0))
    assert abs(z @ ports['rotation'][:, 0]) ** 2 > 1 - 1e-12
    assert abs(z @ ports['legacy'][:, 0]) ** 2 < 1e-20
    # The same physical event *with* its transformed effect does agree.
    assert abs((G @ z) @ ports['legacy'][:, 0]) ** 2 == pytest.approx(abs(z @ ports['rotation'][:, 0]) ** 2, abs=1e-12, rel=0)
    assert np.array_equal(W[:, 0], z)


def test_frozen_z_dark_continuation_and_matched_controls(diagnosis):
    e7 = ROOT / 'results/e7/E7R_2026-11-10_record-aligned-pilot'
    e8 = ROOT / 'results/e8/E8V_2026-11-10_reachable-decoder-comparison'
    if not e7.is_dir() or not e8.is_dir():
        pytest.skip('Sealed E7R kernels and E8V effects are local bulk archives')
    result = diagnosis.run_diagnosis(ROOT, contexts=(('z', 'dark', 0.),))
    assert result['new_propagations'] == result['new_shots'] == 0
    actual, witness = result['contexts']
    assert actual['preparation'] == 'frozen_prefix'
    assert actual['physical_trace'] == pytest.approx(1.)
    assert actual['arms']['legacy']['correlated']['rates'] == pytest.approx(
        {'BP_OSD': .7761158051998902, 'BP_LSD': .7760304319135278}, abs=1e-10, rel=0)
    assert actual['arms']['rotation']['matched']['rates'] == pytest.approx(
        {'BP_OSD': .6901942335721536, 'BP_LSD': .6901802104225042}, abs=1e-10, rel=0)
    assert actual['legacy_minus_rotation']['correlated']['detector_TV'] == pytest.approx(.20566999407145106, abs=1e-10, rel=0)
    for d in ('BP_OSD', 'BP_LSD'):
        assert actual['arms']['legacy']['correlation_contrast'][d] > .078
        assert -4e-6 < actual['arms']['rotation']['correlation_contrast'][d] < 0
    assert witness['preparation'] == 'witness_0000'
    assert witness['legacy_minus_rotation']['correlated']['detector_TV'] == pytest.approx(.8284033316074257, abs=1e-10, rel=0)
    for row in actual, witness:
        assert max(row['common_continuation'].values()) < 1e-10
        assert row['effect_joint_error'] < 1e-10
        for c in ('legacy', 'rotation'):
            assert row['controls'][c]['pair_marginal_error'] < 1e-10
    assert witness['arms']['legacy']['correlation_contrast'] == {'BP_OSD': 0., 'BP_LSD': 0.}
