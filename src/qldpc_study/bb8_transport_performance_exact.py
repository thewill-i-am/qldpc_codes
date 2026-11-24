"""Prepared exact contractions for BB8's 16 flagged density blocks.

This consumes already-resolved sector effects. It does not compile/reorder
decoder records, make an off-support completion, or evaluate a matrix norm.
"""

import numpy as np

from .geometry_risk_pipeline import DECODERS, EXACT, GUARD, require
from .window_interface import FLAGS

_DIMENSIONS = tuple(2 ** (4 - sum(flag)) for flag in FLAGS)
_WIDTH = sum(n * n for n in _DIMENSIONS)


def _layout():
    """Group equal-sized sectors for batched Hermitian eigensolves."""
    position = 0
    groups, offsets = [], [None] * len(FLAGS)
    for dim in sorted(set(_DIMENSIONS), reverse=True):
        start = position
        count = 0
        for sector, n in enumerate(_DIMENSIONS):
            if n == dim:
                offsets[sector] = position
                position += n * n
                count += 1
        groups.append((slice(start, position), count, dim))
    traces = [offset + np.arange(n) * (n + 1) for offset, n in zip(offsets, _DIMENSIONS)]
    return tuple(groups), tuple(offsets), np.concatenate(traces), np.cumsum([0, *_DIMENSIONS[:-1]])


_GROUPS, _OFFSETS, _DIAGONAL, _TRACE_STARTS = _layout()


def _pack(bundles, *, transpose=False):
    packed = np.empty((len(bundles), _WIDTH), dtype=np.complex128)
    for row, blocks in zip(packed, bundles):
        require(len(blocks) == len(FLAGS), 'Incomplete sector bundle')
        for block, n, offset in zip(blocks, _DIMENSIONS, _OFFSETS):
            block = np.asarray(block)
            require(block.shape == (n, n) and block.dtype.kind in 'fciub', 'Malformed sector block')
            row[offset:offset + n * n] = (block.T if transpose else block).reshape(-1)
    require(np.isfinite(packed).all(), 'Nonfinite sector block')
    return packed


class PreparedBB8TransportEffects:
    """Snapshot one exact context's effects; return rates in DECODERS order.

    ``rates`` accepts an ordered, non-empty sequence of complete flagged-state
    bundles, each in FLAGS order. Each state is still checked on each call.
    Only immutable effect layout/validation and same-state checks across
    decoders are reused. Callers must independently certify record/domain and
    context identity (e.g. by using ``geometry_risk_exact.exact_context``).
    """

    def __init__(self, effects):
        require(set(effects) == set(DECODERS), 'Incomplete decoder effects')
        packed = _pack([effects[d] for d in DECODERS], transpose=True)
        for span, count, dim in _GROUPS:
            matrices = packed[:, span].reshape(len(DECODERS), count, dim, dim)
            defect = np.linalg.norm(matrices - matrices.swapaxes(-1, -2).conj(), 2, axis=(-2, -1))
            require((defect < EXACT).all(), 'Non-Hermitian decoder effect')
            eig = np.linalg.eigvalsh(matrices)
            require(eig.min() > -GUARD and eig.max() < 1 + GUARD, 'Failure effect outside [0,I]')
        packed.flags.writeable = False
        self._packed_transposes = packed

    def rates(self, bundles):
        require(len(bundles) > 0, 'No state bundles')
        packed = _pack(bundles)
        sector_traces = np.add.reduceat(packed[:, _DIAGONAL].real, _TRACE_STARTS, axis=1)
        mass = sector_traces.sum(axis=1)
        require((np.abs(mass - 1) < GUARD).all(), 'Malformed flagged state trace')
        for span, count, dim in _GROUPS:
            matrices = packed[:, span].reshape(len(bundles), count, dim, dim)
            require(np.max(np.abs(matrices - matrices.swapaxes(-1, -2).conj())) < EXACT,
                    'Non-Hermitian flagged state')
            require(np.linalg.eigvalsh(matrices).min() >= -GUARD, 'Malformed flagged state positivity')
        # trace(rho @ F) is the sum of rho[i,j] * F[j,i], without conjugation.
        values = np.einsum('bp,dp->bd', packed, self._packed_transposes).real / mass[:, None]
        # A different summation order can put a boundary value (e.g. F=I)
        # just outside [0,1]. Let the original evaluator decide these cases;
        # do not relax its guard or clip a genuinely invalid probability.
        outside = ~((0 <= values) & (values <= 1))
        if outside.any():
            from .geometry_risk_exact import rate

            for row, decoder in np.argwhere(outside):
                original = [self._packed_transposes[decoder, offset:offset + n * n].reshape(n, n).T
                            for n, offset in zip(_DIMENSIONS, _OFFSETS)]
                values[row, decoder] = rate(bundles[row], original)
        require(((0 <= values) & (values <= 1)).all(), 'Invalid exact failure probability')
        return values
