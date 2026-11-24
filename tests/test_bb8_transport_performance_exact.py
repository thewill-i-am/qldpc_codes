"""Independent checks for the prepared transport rate contraction."""

from itertools import product

import numpy as np
import pytest
from scipy.linalg import block_diag

from qldpc_study.bb8_transport_performance_exact import PreparedBB8TransportEffects
from qldpc_study.geometry_risk_pipeline import DECODERS


SIZES = [2 ** flags.count(0) for flags in product((0, 1), repeat=4)]


def fixtures():
    rng = np.random.default_rng(171)

    def positive(n):
        M = rng.normal(size=(n, n)) + 1j * rng.normal(size=(n, n))
        return M @ M.conj().T

    effects = {}
    for decoder in DECODERS:
        raw = [positive(n) for n in SIZES]
        effects[decoder] = [F / (1 + np.trace(F).real) for F in raw]
    # Use unique complex blocks and deliberately nonuniform sector masses.
    states = []
    for _ in range(3):
        blocks = [(i + 1) * positive(n) for i, n in enumerate(SIZES)]
        mass = np.trace(block_diag(*blocks)).real
        states.append([b / mass for b in blocks])
    return effects, states


def test_prepared_bb8_exact_rates_match_dense_direct_sum_and_snapshot_effects():
    effects, states = fixtures()
    expected = []
    for blocks in states:
        rho = block_diag(*blocks)
        expected.append([np.trace(rho @ block_diag(*effects[d])).real / np.trace(rho).real for d in DECODERS])

    # A conjugated rather than transposed contraction would pass many purely
    # diagonal tests, but these genuinely complex coherences distinguish it.
    prepared = PreparedBB8TransportEffects(dict(reversed(list(effects.items()))))
    for d in DECODERS:
        effects[d][0][:] = 0
    np.testing.assert_allclose(prepared.rates(states), expected, rtol=0, atol=1e-13)
    np.testing.assert_allclose(prepared.rates(states[1:2]), expected[1:2], rtol=0, atol=1e-13)


@pytest.mark.parametrize('defect,match', [
    ('trace', 'trace'), ('positivity', 'positivity'), ('nonfinite', 'Nonfinite'),
    ('nonhermitian', 'Non-Hermitian'), ('extent', 'Incomplete sector bundle'),
])
def test_prepared_bb8_guards_are_applied_to_every_bundle(defect, match):
    effects, states = fixtures()
    prepared = PreparedBB8TransportEffects(effects)
    bad = states[-1]
    if defect == 'trace':
        bad[-1] += .01
    elif defect == 'positivity':
        bad[0][0, 0] -= 1
        bad[0][1, 1] += 1
    elif defect == 'nonfinite':
        bad[0][0, 0] = np.nan
    elif defect == 'nonhermitian':
        bad[0][0, 1] += .1j
    else:
        bad.pop()
    with pytest.raises(ValueError, match=match):
        prepared.rates(states)


def test_preparation_rejects_nonphysical_effect_and_preserves_rate_guard():
    effects, states = fixtures()
    effects[DECODERS[0]][0] = 1.01 * np.eye(SIZES[0])
    with pytest.raises(ValueError, match='outside'):
        PreparedBB8TransportEffects(effects)
    # An effect tolerated at eigensolver roundoff is not permission to publish
    # or silently clip a negative exact probability.
    effects[DECODERS[0]] = [-1e-12 * np.eye(n) for n in SIZES]
    with pytest.raises(ValueError, match='Invalid exact failure probability'):
        PreparedBB8TransportEffects(effects).rates(states)


def test_identity_and_zero_effects_are_valid_on_probability_boundaries():
    _, states = fixtures()
    effects = {DECODERS[0]: [np.eye(n) for n in SIZES],
               DECODERS[1]: [np.zeros((n, n)) for n in SIZES]}
    values = PreparedBB8TransportEffects(effects).rates(states)
    np.testing.assert_allclose(values, [[1., 0.]] * len(states), rtol=0, atol=1e-15)
