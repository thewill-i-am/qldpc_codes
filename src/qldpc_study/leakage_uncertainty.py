"""Conditional BB8 CQ bounds and a fail-closed signed contrast ledger."""

from math import fsum, isfinite
from numbers import Real

import numpy as np

from .geometry_risk_pipeline import (
    CONTEXTS, DECODERS, EXACT, GUARD, RATE_ARMS, ROLES, SPACINGS, require,
    required_em_comparisons,
)
from .window_interface import FLAGS, density, split_density

CONTRAST_FLOOR = 4e-4
CONTRAST_FRACTION = .2
SIGNED_E9S_CAP = 4e-4
ANCHOR_METRICS = ('full_cq', 'matched_cq', 'failure_rate', 'signed_contrast')
CONTRASTS = {
    'full_minus_matched': ('full', 'independent_full'),
    'no_parasitic_minus_matched': ('no_parasitic', 'independent_no_parasitic'),
    'full_minus_no_parasitic': ('full', 'no_parasitic'),
    'matched_full_minus_matched_no_parasitic': ('independent_full', 'independent_no_parasitic'),
}
KEYS = tuple((*c, d) for c in CONTEXTS for d in DECODERS)


def _number(x):
    return isinstance(x, Real) and not isinstance(x, (bool, np.bool_)) and isfinite(x)


def _blocks(values):
    values = tuple(values)
    require(len(values) == len(FLAGS), 'Expected all 16 CQ sectors in BB8 FLAGS order')
    result = []
    for flag, value in zip(FLAGS, values, strict=True):
        a = np.asarray(value)
        d = 2 ** (4 - sum(flag))
        require(a.dtype.kind in 'fciub' and a.shape == (d, d) and np.isfinite(a).all(), f'Malformed block {flag}')
        a = a.astype(np.complex128, copy=False)
        require(np.linalg.norm(a - a.conj().T, 2) < EXACT, f'Non-Hermitian block {flag}')
        result.append((a + a.conj().T) * .5)
    return tuple(result)


def _state(values):
    blocks = _blocks(values)
    mass = fsum(np.trace(a).real for a in blocks)
    require(abs(mass - 1.) < GUARD and all(np.linalg.eigvalsh(a)[0] >= -GUARD for a in blocks),
            'CQ state must be positive with unit total mass')
    # Match geometry_risk_exact.rate's normalization across the whole bundle.
    return tuple(a / mass for a in blocks)


def _effect(values):
    blocks = _blocks(values)
    for a in blocks:
        ev = np.linalg.eigvalsh(a)
        require(ev[0] >= -GUARD and ev[-1] <= 1 + GUARD, 'Failure effect must satisfy 0 <= F <= I')
    return blocks


def _distance(a, b):
    return .5 * fsum(float(abs(np.linalg.eigvalsh(x - y)).sum()) for x, y in zip(a, b, strict=True))


def cq_trace_distance(left, right):
    """Half the sum of sector trace norms on the common BB8 CQ coordinates."""
    return _distance(_state(left), _state(right))


def _marginals(blocks):
    a = density(blocks).reshape(9, 9, 9, 9)
    return np.trace(a, axis1=1, axis2=3), np.trace(a, axis1=0, axis2=2)


def _product(blocks, supplied):
    marginals = _marginals(blocks)
    product = tuple(split_density(np.kron(*marginals)))
    if supplied is not None:
        error = _distance(_state(supplied), product)
        require(error < GUARD, 'Supplied matched state is not the full-state pair-marginal product')
    else:
        error = None
    return product, marginals, error


def _expect(effect, a, b):
    return fsum(float(np.trace(e @ (x - y)).real) for e, x, y in zip(effect, a, b, strict=True))


def operational_bound(reference_full, candidate_full, *, aligned, reference_matched=None,
                      candidate_matched=None, reference_effect=None, candidate_effect=None):
    """Bound signed contrast movement for one fixed preparation/continuation.

    The caller must certify common flag and live-qubit coordinates (`aligned=True`).
    Matched states are derived as products and optional supplied states check that
    construction. A candidate effect is optional and its change is charged separately.
    Returned theorem bounds are float evaluations, not machine interval certificates.
    """
    require(aligned is True, 'An aligned CQ coordinate and fixed context attestation is required')
    require(candidate_effect is None or reference_effect is not None, 'Candidate effect requires reference effect')
    ref, cand = _state(reference_full), _state(candidate_full)
    pr, mr, er = _product(ref, reference_matched)
    pc, mc, ec = _product(cand, candidate_matched)
    d_full = _distance(ref, cand)
    d_matched = _distance(pr, pc)
    marginal = [float(.5 * abs(np.linalg.eigvalsh(a - b)).sum()) for a, b in zip(mr, mc, strict=True)]
    require(max(marginal) <= d_full + GUARD and d_matched <= min(1., fsum(marginal)) + GUARD,
            'Tensor/partial-trace contraction check failed')
    gap = [((a - b) - (c - d)) for a, b, c, d in zip(cand, pc, ref, pr, strict=True)]
    # The combined signed difference may cancel even when both states move.
    direct = .5 * fsum(float(abs(np.linalg.eigvalsh(a)).sum()) for a in gap)
    armwise = d_full + d_matched
    fixed = min(2., armwise, direct)
    out = dict(scope='ALIGNED_FIXED_CONTEXT_CQ', arithmetic='FLOAT_EVALUATION_OF_EXACT_STATE_INEQUALITY',
               full_distance=d_full, matched_product_distance=d_matched, pair_marginal_distances=marginal,
               matched_tensor_upper=min(1., fsum(marginal)), full_plus_tensor_upper=d_full + min(1., fsum(marginal)),
               full_plus_matched_upper=armwise, joint_contrast_operator_upper=direct,
               fixed_effect_state_upper=fixed, matched_readback_distances=[er, ec], decoder_effect=None,
               reference_contrast=None, candidate_contrast_fixed_effect=None, fixed_effect_signed_shift=None,
               candidate_contrast=None, total_signed_shift=None, total_shift_upper=None)
    if reference_effect is not None:
        f = _effect(reference_effect)
        r, c = _expect(f, ref, pr), _expect(f, cand, pc)
        require(abs(c - r) <= fixed + GUARD, 'Fixed-effect contrast violates CQ trace bound')
        out.update(reference_contrast=r, candidate_contrast_fixed_effect=c, fixed_effect_signed_shift=c-r,
                   candidate_contrast=c, total_signed_shift=c-r, total_shift_upper=fixed)
        if candidate_effect is not None:
            g = _effect(candidate_effect)
            h = tuple(b - a for a, b in zip(f, g, strict=True))
            ev = [np.linalg.eigvalsh(a) for a in h]
            span = float(max(a[-1] for a in ev) - min(a[0] for a in ev))
            signed = _expect(h, cand, pc)
            decoder_upper = span * _distance(cand, pc)
            delta = _expect(g, cand, pc)
            require(abs(signed) <= decoder_upper + GUARD and abs((delta-c) - signed) <= EXACT,
                    'Decoder-effect decomposition violates oscillation bound')
            out.update(decoder_effect=dict(signed_contrast_shift=signed, spectral_span=span, upper=decoder_upper),
                       candidate_contrast=delta, total_signed_shift=delta-r,
                       total_shift_upper=min(2., fixed + decoder_upper))
    return out


def signed_hull(values):
    """Signed min/max over explicitly supplied values, with zero-touch distinct."""
    values = tuple(values)
    require(all(_number(v) and -1 <= v <= 1 for v in values), 'Invalid signed contrast')
    if not values:
        return None
    lo, hi = float(min(values)), float(max(values))
    sign = ('POSITIVE' if lo > 0 else 'NEGATIVE' if hi < 0 else 'STRADDLES_ZERO' if lo < 0 < hi
            else 'ZERO' if lo == hi == 0 else 'TOUCHES_ZERO')
    return dict(lower=lo, upper=hi, sign=sign, contains_zero=lo <= 0 <= hi,
                strictly_above_absolute_floor=lo > CONTRAST_FLOOR or hi < -CONTRAST_FLOOR)


def qualify_anchor(errors=None, *, identity_transport=False):
    """Summarize max replay errors; an archival codec replay alone is not transport."""
    errors = {} if errors is None else dict(errors)
    require(set(errors) <= set(ANCHOR_METRICS) and all(_number(v) and v >= 0 for v in errors.values()),
            'Unknown or invalid anchor replay metric')
    require(type(identity_transport) is bool, 'Anchor identity attestation must be boolean')
    missing = [k for k in ANCHOR_METRICS if k not in errors]
    failed = [k for k in ANCHOR_METRICS if k in errors and errors[k] > EXACT]
    status = ('FAILED' if failed else 'INCOMPLETE' if missing else
              'IDENTITY_TRANSPORT_QUALIFIED' if identity_transport else 'ARCHIVE_REPLAY_QUALIFIED')
    return dict(status=status, errors={k: float(v) for k, v in errors.items()}, tolerance=EXACT,
                missing=missing, failed=failed, identity_transport=identity_transport and not (missing or failed))


def _grid(rows):
    out = {}
    for row in rows:
        k = tuple(row.get(n) for n in ('basis', 'bridge', 'leaked_one', 'decoder'))
        require(_number(k[2]) and k in KEYS and k not in out, f'Invalid or duplicate context/decoder row: {k}')
        require(all(_number(row.get(a)) and 0 <= row[a] <= 1 for a in RATE_ARMS), f'Invalid rates at {k}')
        rates = {a: float(row[a]) for a in RATE_ARMS}
        for label, (a, b) in CONTRASTS.items():
            if label in row:
                require(_number(row[label]) and abs(row[label] - (rates[a] - rates[b])) <= EXACT,
                        f'Stale signed contrast {label} at {k}')
        out[k] = rates
    return out


def _contrasts(row):
    return {label: row[a] - row[b] for label, (a, b) in CONTRASTS.items()} if row is not None else None


def _labels(labels):
    out = tuple(labels)
    require(all(isinstance(x, str) and x and x.strip() == x and x != 'reference' for x in out)
            and len(set(out)) == len(out), 'Invalid or duplicate comparison label')
    return out


def _movement(left, right):
    if left is None or right is None:
        return None
    a, b = _contrasts(right), _contrasts(left)
    return dict(rate_shifts={k: right[k] - left[k] for k in RATE_ARMS},
                contrast_shifts={k: a[k] - b[k] for k in CONTRASTS})


def _numerical_status(delta, margin):
    # E8A/E8V implementation admits equality at the floor; VC/ML use strict >.
    if delta is None:
        return 'MISSING_REFERENCE'
    if abs(delta) < CONTRAST_FLOOR:
        return 'BELOW_DECLARED_FLOOR'
    if margin is None:
        return 'MISSING_TIME_OR_BASIS'
    return 'WORKING_NUMERICALLY_RESOLVED' if margin <= CONTRAST_FRACTION * abs(delta) else 'REFERENCE_MARGIN_LIMITATION'


def build_ledger(rates, *, spacing_um, anchor_errors=None, identity_transport=False,
                 required_conventions=None, conventions=None, qualified_conventions=(),
                 em=None, em_provenance_pass=False):
    """Build the registered BB8 ledger from geometry_risk_exact.rate_row grids.

    `rates` maps numerical role to rows. `conventions` and `em` each map a
    registered label to reference-role rows. Missing labels/rows stay missing.
    Only upstream-qualified, same-context variants belong in a qualified family.
    No family or historical arithmetic in this ledger authorizes spacing.
    """
    require(_number(spacing_um) and spacing_um in SPACINGS, 'Point is outside registered spacing grid')
    require(type(em_provenance_pass) is bool, 'EM provenance attestation must be boolean')
    require(set(rates) <= set(ROLES), 'Unknown numerical role')
    required = None if required_conventions is None else _labels(required_conventions)
    declared = set(required or ())
    em_labels = required_em_comparisons(spacing_um)
    conventions, em = dict(conventions or {}), dict(em or {})
    require(set(conventions) <= declared and set(em) <= set(em_labels), 'Unregistered comparison input')
    qualified = set(_labels(qualified_conventions))
    require(qualified <= set(conventions), 'Cannot qualify a comparison with no data grid')
    anchor = qualify_anchor(anchor_errors, identity_transport=identity_transport)
    grids = {k: _grid(rates.get(k, ())) for k in ROLES}
    conv = {k: _grid(v) for k, v in conventions.items()}
    em_grid = {k: _grid(v) for k, v in em.items()}
    rows = []
    for key in KEYS:
        ref = grids['reference'].get(key)
        t, b = (grids[k].get(key) for k in ('time', 'basis'))
        # First-to-second orientations are explicit; all historical margins use abs.
        time_move, basis_move = _movement(t, ref), _movement(t, b)
        deltas = _contrasts(ref)
        margins = None if time_move is None or basis_move is None else {
            k: fsum(abs(m['rate_shifts'][a]) for m in (time_move, basis_move) for a in pair)
            for k, pair in CONTRASTS.items()
        }
        observed = {k: _contrasts(g[key]) for k, g in conv.items() if key in g}
        missing = [k for k in (required or ()) if k not in observed]
        unqualified = sorted(set(observed) - qualified)
        family_complete = bool(required and not missing and not unqualified and deltas is not None)
        hulls = {}
        for label in CONTRASTS:
            vals = {k: r[label] for k, r in observed.items()}
            if deltas is not None:
                vals['reference'] = deltas[label]
            h = signed_hull(vals.values())
            signed = h['sign'] if (family_complete and anchor['identity_transport'] and h is not None
                                   and h['sign'] in ('POSITIVE', 'NEGATIVE')) else None
            hulls[label] = dict(values=vals, observed_hull=h, complete_family_hull=h if family_complete else None,
                                qualified_family_sign=signed)
        em_moves = {k: _movement(ref, g[key]) for k, g in em_grid.items() if key in g}
        em_missing = [k for k in em_labels if k not in em_moves]
        em_complete = bool(not em_missing and ref is not None and em_provenance_pass)
        dyn = None if margins is None else fsum(abs(m['contrast_shifts']['full_minus_matched'])
                                                 for m in (time_move, basis_move))
        em_margin = (fsum(abs(m['contrast_shifts']['full_minus_matched']) for m in em_moves.values())
                     if em_complete else None)
        total_rates = (None if dyn is None or em_margin is None else {
            a: fsum(abs(m['rate_shifts'][a]) for m in (time_move, basis_move, *em_moves.values())) for a in RATE_ARMS
        })
        upper = None if total_rates is None else fsum((deltas['full_minus_matched'], dyn, em_margin))
        other = grids['reference'].get((*key[:3], 'BP_LSD' if key[-1] == 'BP_OSD' else 'BP_OSD'))
        decoder_swap = (_movement(ref, other) if key[-1] == 'BP_OSD' else _movement(other, ref))
        rows.append(dict(basis=key[0], bridge=key[1], leaked_one=key[2], decoder=key[3],
                         reference_rates=ref, reference_contrasts=deltas,
                         historical_e8_resolution={k: _numerical_status(deltas[k] if deltas else None,
                                                                       margins[k] if margins else None)
                                                   for k in CONTRASTS},
                         strict_reference_floor=None if deltas is None else
                         {k: abs(v) > CONTRAST_FLOOR for k, v in deltas.items()},
                         e8_armwise_margins=margins, time=time_move, basis_variation=basis_move,
                         decoder_lsd_minus_osd=decoder_swap, response_hypothesis=key[1:3], sampled_uncertainty=None,
                         convention=dict(missing=missing, unqualified=unqualified, complete=family_complete, hulls=hulls),
                         em=dict(movements=em_moves, missing=em_missing, complete=em_complete),
                         historical_e9s_observed=dict(dynamics_contrast_margin=dyn, em_contrast_margin=em_margin,
                             summed_arm_rate_margins=total_rates, working_signed_upper=upper,
                             numerical_and_signed_cap_pass=(None if upper is None else
                                 max(total_rates.values()) <= 2e-4 and dyn <= 4e-5 and em_margin <= 4e-5
                                 and upper <= SIGNED_E9S_CAP))))
    return dict(schema='BB8_LEAKAGE_UNCERTAINTY_V1', scope='DIAGNOSTIC_ONLY', spacing_um=int(spacing_um),
                anchor=anchor, required_em=list(em_labels), required_conventions=required,
                convention_registration_complete=bool(required), rows=rows,
                spacing_admitted=False, safe_spacing_um=None, distance_factor_two_threshold_um=None)
