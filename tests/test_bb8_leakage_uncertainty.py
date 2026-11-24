import numpy as np
import pytest

from qldpc_study.geometry_risk_pipeline import CONTEXTS, DECODERS, point_decision, required_em_comparisons
from qldpc_study.leakage_uncertainty import (
    ANCHOR_METRICS, CONTRAST_FLOOR, build_ledger, cq_trace_distance, operational_bound,
    qualify_anchor, signed_hull,
)
from qldpc_study.window_interface import FLAGS, split_density


def diagonal_cq(entries):
    labels = np.zeros(81)
    for digits, value in entries.items():
        labels[np.ravel_multi_index(digits, (3,) * 4)] = value
    return split_density(np.diag(labels))


def logical_event():
    # Failure whenever the two pairs' first live bits disagree.
    flag = (0, 0, 0, 0)
    ops = [np.zeros((2 ** (4 - sum(f)),) * 2) for f in FLAGS]
    ops[FLAGS.index(flag)] = np.diag([b[0] != b[2] for b in FLAGS]).astype(float)
    return ops


def grid(full=.0625, product=.0625):
    return [dict(basis=b, bridge=h, leaked_one=p, decoder=d, ideal=.05,
                 full=full, independent_full=product, no_parasitic=.055, independent_no_parasitic=.054)
            for b, h, p in CONTEXTS for d in DECODERS]


def test_trace_bound_requires_both_arms_and_combined_operator_can_be_tighter():
    a, b, c, d = (0, 0, 0, 0), (0, 0, 1, 0), (1, 0, 0, 0), (1, 0, 1, 0)
    state = diagonal_cq({a: 1.})
    other = diagonal_cq({a: .75, d: .25})
    product = diagonal_cq({a: .5625, b: .1875, c: .1875, d: .0625})
    out = operational_bound(state, other, aligned=True, reference_matched=state,
                            candidate_matched=product, reference_effect=logical_event())
    assert out['full_distance'] == .25
    assert out['pair_marginal_distances'] == [.25, .25]
    assert out['matched_product_distance'] == .4375
    assert out['matched_tensor_upper'] == .5
    # Using D(full) alone would miss this change; the block trace bound is tight.
    assert out['fixed_effect_signed_shift'] == -.375
    assert out['fixed_effect_state_upper'] == .375
    with pytest.raises(ValueError, match='pair-marginal product'):
        operational_bound(state, other, aligned=True, candidate_matched=other)


def test_movement_between_flag_sectors_is_not_postselected():
    a = diagonal_cq({(0, 0, 0, 0): 1.})
    b = diagonal_cq({(2, 0, 0, 0): .25, (0, 0, 0, 0): .75})
    assert cq_trace_distance(a, b) == .25
    # Both states are themselves products, so changes cancel in the contrast.
    assert operational_bound(a, b, aligned=True)['fixed_effect_state_upper'] == 0.
    with pytest.raises(ValueError, match='aligned'):
        operational_bound(a, b, aligned=False)
    with pytest.raises(ValueError, match='unit total mass'):
        cq_trace_distance(a, [2 * op for op in b])


def test_decoder_effect_is_separate_and_signed_and_keeps_full_product_fixed():
    rho = diagonal_cq({(0, 0, 0, 0): .75, (1, 0, 1, 0): .25})
    f = logical_event()
    g = [np.eye(len(x)) - x for x in f]
    out = operational_bound(rho, rho, aligned=True, reference_effect=f, candidate_effect=g)
    assert out['fixed_effect_state_upper'] == out['fixed_effect_signed_shift'] == 0
    assert out['reference_contrast'] == -.375
    assert out['candidate_contrast'] == .375
    assert out['decoder_effect'] == dict(signed_contrast_shift=.75, spectral_span=2., upper=.75)
    assert out['total_shift_upper'] == .75
    with pytest.raises(ValueError, match='Failure effect'):
        operational_bound(rho, rho, aligned=True, reference_effect=[2 * x for x in f])


def test_zero_touch_and_incomplete_variant_family_veto_sign_even_if_observed():
    proofs = dict.fromkeys(ANCHOR_METRICS, 0.)
    rates = dict(reference=grid(.063, .0625))
    variations = {'transport': grid(.062, .0625), 'bare': grid(.063, .0625)[1:]}
    led = build_ledger(rates, spacing_um=100, anchor_errors=proofs, identity_transport=True,
                       required_conventions=('transport', 'bare'), conventions=variations,
                       qualified_conventions=('transport', 'bare'))
    row, row2 = led['rows'][:2]
    hull = row['convention']['hulls']['full_minus_matched']
    assert hull['observed_hull']['sign'] == 'STRADDLES_ZERO'
    assert row['convention']['missing'] == ['bare']
    assert hull['complete_family_hull'] is None
    assert row2['convention']['complete'] is True
    assert row2['convention']['hulls']['full_minus_matched']['qualified_family_sign'] is None
    assert signed_hull([1e-3, 0.])['sign'] == 'TOUCHES_ZERO'
    assert signed_hull([0.])['sign'] == 'ZERO'
    assert not signed_hull([CONTRAST_FLOOR])['strictly_above_absolute_floor']


def test_anchor_brackets_observed_sign_but_archival_readback_alone_is_not_transport():
    err = dict.fromkeys(ANCHOR_METRICS, 0.)
    kw = dict(spacing_um=120, anchor_errors=err, required_conventions=('bare',),
              conventions={'bare': grid(.0631, .0625)}, qualified_conventions=('bare',))
    r = {'reference': grid(.063, .0625)}
    h = lambda x: x['rows'][0]['convention']['hulls']['full_minus_matched']
    assert h(build_ledger(r, **kw))['qualified_family_sign'] is None
    assert h(build_ledger(r, identity_transport=True, **kw))['qualified_family_sign'] == 'POSITIVE'
    assert qualify_anchor({'full_cq': 1e-5}, identity_transport=True)['status'] == 'FAILED'
    assert qualify_anchor({'full_cq': 0.}, identity_transport=True)['status'] == 'INCOMPLETE'
    assert build_ledger(r, **kw)['rows'][0]['historical_e9s_observed']['working_signed_upper'] is None


def test_e9s_keeps_signed_cap_and_e8_uses_different_armwise_margin():
    a, b, c = grid(.06, .061), grid(.06001, .06101), grid(.06002, .06102)
    em = {label: a for label in required_em_comparisons(100)}
    ledger = build_ledger(dict(reference=a, time=b, basis=c), spacing_um=100, em=em, em_provenance_pass=True)
    row = ledger['rows'][0]
    old = point_decision(a, b, c, em, gate_pass=False, interface_pass=False,
                         required_em=tuple(em), em_provenance_pass=True)['comparisons'][0]
    assert row['e8_armwise_margins']['full_minus_matched'] == pytest.approx(4e-5)
    s = row['historical_e9s_observed']
    assert s['dynamics_contrast_margin'] == pytest.approx(0.)
    assert s['working_signed_upper'] == old['working_upper_contrast'] == pytest.approx(-.001)
    assert s['numerical_and_signed_cap_pass'] is True  # Negative stays negative.
    assert ledger['spacing_admitted'] is False
    assert build_ledger(dict(reference=a, time=b, basis=c), spacing_um=100, em=em)['rows'][0][
        'historical_e9s_observed']['working_signed_upper'] is None


def test_reject_duplicate_unregistered_and_tampered_rows():
    original = grid()
    with pytest.raises(ValueError, match='duplicate'):
        build_ledger(dict(reference=[*original, original[0]]), spacing_um=100)
    with pytest.raises(ValueError, match='Unregistered'):
        build_ledger(dict(reference=original), spacing_um=100, conventions={'unknown': original})
    original[0]['full_minus_matched'] = .01
    with pytest.raises(ValueError, match='Stale signed contrast'):
        build_ledger(dict(reference=original), spacing_um=100)
