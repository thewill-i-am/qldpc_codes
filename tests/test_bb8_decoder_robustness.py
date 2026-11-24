"""Guard signed contrasts, the decoder domain, and the independent risk contraction."""

from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import bb8_decoder_robustness as audit


def test_metrics_keep_sign_arm_specific_zero_and_inclusive_factor_two():
    row = audit.process_metrics(.12, .2, .06, .19, .05)
    assert row['full_minus_matched'] == pytest.approx(-.08)
    assert row['correlated_factor_two'] and not row['matched_independent_factor_two']
    assert row['correlated_ratio_to_own_zero'] == pytest.approx(2)
    assert row['matched_independent_ratio_to_own_zero'] == pytest.approx(.2 / .19)
    assert row['correlated_minus_ideal'] == pytest.approx(.07)
    zero = audit.process_metrics(.06, .19, .06, .19, .05)
    assert zero['full_minus_matched'] == pytest.approx(-.13)
    assert zero['correlated_ratio_to_own_zero'] == zero['matched_independent_ratio_to_own_zero'] == 1
    with pytest.raises(ValueError, match='denominator'):
        audit.process_metrics(.1, .1, .06, 0, .05)


@pytest.fixture
def domain_fixture():
    support = (audit.IDS & 1) == 0
    osd = np.zeros(audit.WORDS, dtype=np.uint8)
    lsd = osd.copy()
    lsd[2] = 1
    native = np.where(support, lsd, np.uint8(255))
    return support, dict(osd=osd, lsd=lsd, native_lsd=native, reachable=support.copy(),
                         different_syndromes=np.array([2], dtype=np.uint16))


@pytest.mark.parametrize(('field', 'index', 'value', 'message'), [
    ('native_lsd', 1, 0, 'sentinel'),
    ('native_lsd', 2, 0, 'Native/extension'),
    ('lsd', 1, 3, 'off-support completion'),
    ('reachable', 1, True, 'support mismatch'),
])
def test_table_sentinel_and_extension_are_distinct(domain_fixture, field, index, value, message):
    support, store = domain_fixture
    tables, disagreements = audit.validate_tables(store, support)
    assert disagreements == 1 and list(tables[:, 2]) == [0, 1]
    store[field][index] = value
    with pytest.raises(ValueError, match=message):
        audit.validate_tables(store, support)


def test_known_xor_sector_compares_full_joint_forward_sum_and_support(domain_fixture):
    support, store = domain_fixture
    tables, _ = audit.validate_tables(store, support)
    # Independently enumerate two Born outcomes and a 25% joint detector/logical flip.
    flip = 2 + audit.WORDS
    kernel = dict(converter_masks=np.uint64(1) << np.arange(18, dtype=np.uint64),
                  quantum_masks=np.array([0, flip], dtype=np.uint64), record_count=18,
                  uniform=[], groups=[], independent=[(flip, .25)],
                  projectors=np.array([np.diag([1., 0.]), np.diag([0., 1.])]))
    block = np.array([[.6, .1j], [-.1j, .4]])
    sector = audit.sector_response(kernel, tables, support, 1e-10)
    vector = np.zeros(audit.JOINT_SIZE)
    vector[0] = .6 * .75 + .4 * .25
    vector[flip] = .4 * .75 + .6 * .25
    joint, _ = audit.joint_matrix(vector, support, 1e-10)
    expected = [.45, 0.]
    assert audit.decoded_joint_rates(joint, tables) == pytest.approx(expected)
    assert audit.recontract([sector], [block], 1e-10) == pytest.approx(expected)
    alternative = tables.copy()
    alternative[1, ~support] = 3
    assert audit.recontract([audit.sector_response(kernel, alternative, support, 1e-10)], [block], 1e-10) == pytest.approx(expected)
    vector[0] -= .01
    vector[1] = .01
    with pytest.raises(ValueError, match='support'):
        audit.joint_matrix(vector, support, 1e-10)
    kernel['independent'] = [(1, .25)]
    with pytest.raises(ValueError, match='outside native support'):
        audit.sector_response(kernel, tables, support, 1e-10)


def test_declared_floor_does_not_turn_exact_small_values_into_resolved_effects():
    admission = dict(resolved_contrast_floor=4e-4, contrast_fraction=.2)
    assert audit.contrast_status(1e-5, 0, admission) == 'BELOW_DECLARED_FLOOR'
    assert audit.contrast_status(-5e-4, 2e-4, admission) == 'REFERENCE_MARGIN_LIMITATION'
    assert audit.contrast_status(-5e-4, 1e-5, admission) == 'WORKING_NUMERICALLY_RESOLVED'


def test_noise_law_handles_fair_and_more_likely_than_not_flips():
    bits = audit.WORDS
    words = np.array([2, bits, bits * 2])
    law = audit.noise_distribution(words, [.75, .5, 1.], [4, 4])
    # 4 and the logical low bit are fair; the logical high bit always flips.
    expected = np.zeros(audit.JOINT_SIZE)
    for fair in (0, 4, bits, bits | 4):
        expected[bits * 2 | fair] = .25 / 4
        expected[bits * 2 | fair | 2] = .75 / 4
    assert law == pytest.approx(expected)


@pytest.mark.parametrize(('basis', 'circuit_name', 'disagreements'), [
    ('x', 'primary_circuit.stim', 5998), ('z', 'z_basis_circuit.stim', 6025),
])
def test_sealed_e8v_decisions_match_corrected_stim_domain(basis, circuit_name, disagreements):
    circuit = audit.stim.Circuit.from_file(str(audit.QUALIFICATION / circuit_name))
    support, certificate = audit.reachable_syndromes(circuit)
    with np.load(audit.RECORD / f'decisions_{basis}.npz') as saved:
        _, differing = audit.validate_tables(saved, support)
    assert certificate['rank'] == 15 and support.sum() == 32768
    assert differing == disagreements
