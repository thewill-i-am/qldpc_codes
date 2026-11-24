import importlib.util
from pathlib import Path

import numpy as np
import pytest


SPEC = importlib.util.spec_from_file_location(
    'bb8_audit', Path(__file__).resolve().parents[1] / 'scripts/audit_bb8_pre_em_evidence.py')
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def test_xor_character_with_duplicate_factors_and_a_fair_bit():
    # 3 toggles with P(odd)=.9*.75+.1*.25=.7; 2 is independently fair.
    cells = np.arange(4)
    chi = audit.noise_character(np.array([3, 3]), [.9, .25], [2], cells)
    np.testing.assert_allclose(audit.walsh(chi)/4, [.15, .35, .15, .35], atol=1e-15)
    assert audit.span([3, 2, 1, 0]) == {0, 1, 2, 3}


def test_frozen_converter_baseline_and_tables():
    report, tables = audit.baseline_and_domain(audit.Evidence(audit.ROOT))
    for basis, osd_rate, different in [('x', .0773750395594883, 5998), ('z', .07748304780178203, 6025)]:
        assert report[basis]['parity_check_masks_hex'] == ['0xffff']
        assert report[basis]['baseline_rates'][0] == pytest.approx(osd_rate, abs=1e-12)
        assert report[basis]['table_disagreements'] == different
        _, reach, osd, lsd, _, p = tables[basis]
        assert reach[0] and not reach[1] and reach[3]
        alt = np.where(reach, lsd, (osd+1) % 4)
        actual = p[audit.LOGICAL != lsd[audit.SYNDROME]].sum()
        assert p[audit.LOGICAL != alt[audit.SYNDROME]].sum() == pytest.approx(actual, abs=1e-15)


def test_twirl_of_deterministic_pauli_keeps_explicit_erasure():
    # The identity channel with survival 0.8 must produce the original X/Z
    # distribution times .8 plus the explicit flag, not a renormalized return.
    reference, twirled, _, weights, loss = audit.vc_probabilities(np.sqrt(.8)*np.eye(16))
    np.testing.assert_allclose(reference, twirled, atol=1e-14)
    np.testing.assert_allclose(reference[:,:,16], .2, atol=1e-14)
    np.testing.assert_allclose(reference.sum(axis=-1), 1, atol=1e-14)
    np.testing.assert_allclose(loss, .2*np.eye(16), atol=1e-14)
    assert weights[0] == pytest.approx(.8)
    assert not weights[1:].any()


def test_failure_is_preserved_in_both_screen_families():
    report = audit.pauli_audit(audit.Evidence(audit.ROOT))
    full = report['VC']['candidate_e6']['arms']['full']
    assert full['witness'] == dict(basis='X', input='+|-|-|-i', outcome='0111')
    assert full['relative_failures'] == 19787
    assert full['maximum_absolute'] > report['absolute_tolerance']
    assert report['ML']['status'] == 'PAULI_CONTEXT_FAILURE'
    assert report['ML']['models']['polar_loss']['absolute_failed_contexts'] == 10
