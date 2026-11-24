"""BB8 endpoint occupation in the declared isolated-level product coordinates.

Rows of W are lexicographic isolated-mode levels in (X0, D4, X1, D5)
order. Input columns are the existing 16 logical preparation coordinates.
There is no dressed-coordinate completion in this instrument.
"""

import numpy as np

from .geometry_risk_pipeline import GUARD, require
from .window_interface import FLAGS, apply_channels, channels, density, pair_channels, sector_indices, split_density


def _isometry(states, name, shape=None):
    W = np.asarray(states)
    require(W.ndim == 2 and W.shape[1] > 0 and (shape is None or W.shape == shape)
            and W.dtype.kind in 'fci' and np.isfinite(W).all(), f'Malformed {name}')
    defect = float(np.linalg.norm(W.conj().T @ W - np.eye(W.shape[1]), 2))
    require(defect < GUARD, f'{name} is not isometric')
    return W, defect


def _shape(levels):
    require(isinstance(levels, (int, np.integer)) and levels >= 2, 'Expected at least two isolated levels per site')
    return (int(levels)**4, 16)


def _real_four(values, name):
    values = np.asarray(values)
    require(values.shape == (4,) and values.dtype.kind in 'fiu' and np.isfinite(values).all(),
            f'Expected four finite real {name} in physical site order')
    return values.astype(float, copy=False)


def archived_live_phases(*, duration_ns, offsets_rad, nominal_f01_GHz):
    """Explicitly reuse the archive's relative |1> phases on bare live sites.

    This is the angle in geometry_risk_physics._demodulate, interpreted here
    in *bare* binary coordinates. Keep f01 nominal when comparing geometries.
    It specifies an output basis convention, not a physical pulse.
    """
    duration = np.asarray(duration_ns)
    require(duration.shape == () and duration.dtype.kind in 'fiu' and np.isfinite(duration) and duration > 0,
            'Expected a positive finite endpoint duration in ns')
    angles = (2 * np.pi * _real_four(nominal_f01_GHz, 'nominal GHz frequencies') * float(duration)
              - _real_four(offsets_rad, 'virtual-Z offsets in radians'))
    return _real_four(angles, 'output phases in radians')


def bare_instrument(states, levels, *, output_phases_rad=None):
    """Return (readout_states, Choi blocks in FLAGS order, checks).

    On each site measure P0=|0><0|+|1><1| and P1=I-P0. Their products
    commute. In each sector keep the quantum state of the unflagged sites in
    original relative order and trace over *orthogonal* flagged-level labels.
    The blocks are subnormalized; their sum of traces is one. Choi layout is
    (live out, logical in, live out, logical in) as in window_interface.

    None means identity on the live space. If declared, apply diag(1,e^{iθ})
    on each live qubit; the tensor extension to flagged levels is identity.
    The phase commutes with all flags and cannot alter any sector probability.
    No projection or repair of the input isometry is performed. The returned
    readout_states may alias the input when phases are omitted.
    """
    W, defect = _isometry(states, 'endpoint', _shape(levels))
    angles = None
    if output_phases_rad is not None:
        angles = _real_four(output_phases_rad, 'output phases in radians')
        W = np.array(W, dtype=complex, order='C', copy=True)
        view = W.reshape((levels,)*4 + (16,))
        for axis, factor in enumerate(np.exp(1j * angles)):
            index = [slice(None)] * 5
            index[axis] = 1
            view[tuple(index)] *= factor
    blocks, report = channels(W, levels)
    return W, blocks, dict(**report, endpoint_isometry_defect=defect,
                           output_phases_rad=None if angles is None else angles.tolist())


def _choi_blocks(choi_blocks):
    blocks = tuple(np.asarray(J) for J in choi_blocks)
    sizes = [2**(4-sum(f)) for f in FLAGS]
    require(len(blocks) == len(FLAGS) and all(J.shape == (d, 16, d, 16) and J.dtype.kind in 'fciu'
            and np.isfinite(J).all() for J, d in zip(blocks, sizes)), 'Malformed flagged Choi bundle')
    return blocks


def flag_effects(choi_blocks):
    """Logical-input effects E_s with p_s(rho)=Tr(E_s rho), in FLAGS order."""
    return [np.einsum('oioj->ji', J) for J in _choi_blocks(choi_blocks)]


def matched_pair_reduction(choi_blocks, sigma):
    """Reduce to ((correlated, matched), checks) for the actual product input.

    Matched channels are each obtained by inserting the *other* pair's 4x4
    density and tracing its complete output including flags. The product of
    the two CPTP channels agrees in full flagged output marginals at
    sigma[0] ⊗ sigma[1], not on arbitrary inputs. Pair Choi matrices themselves
    are available via window_interface.pair_channels(choi_blocks, *sigma).
    """
    blocks = _choi_blocks(choi_blocks)
    sigma = tuple(np.asarray(s) for s in sigma)
    require(len(sigma) == 2, 'Expected two pair preparations')
    for s in sigma:
        require(s.shape == (4, 4) and s.dtype.kind in 'fciu' and np.isfinite(s).all()
                and np.linalg.norm(s - s.conj().T, 2) < GUARD and abs(np.trace(s) - 1) < GUARD
                and np.linalg.eigvalsh(s).min() >= -GUARD, 'Invalid pair density')
    correlated = apply_channels(blocks, np.kron(*sigma))
    pair, cp = pair_channels(blocks, *sigma)
    outputs = [np.einsum('oipj,ij->op', J, s, optimize=True) for J, s in zip(pair, sigma)]
    matched = split_density(np.kron(*outputs))
    diff = (density(correlated) - density(matched)).reshape(9, 9, 9, 9)
    error = max(float(np.linalg.norm(np.trace(diff, axis1=i, axis2=i+2), 2)) for i in range(2))
    require(error < GUARD, 'Complete flagged pair marginals disagree')
    return (correlated, matched), dict(marginal_error=error, pair_channel=cp)


def survival_comparison(states, embedding, levels):
    """Compare P_bare vs P_dressed no-flag effects and certify a probability bound.

    For equal-rank projectors, ||P_bare-P_dressed|| = ||(I-P_bare)V||.
    The norm of W†(P_bare-P_dressed)W is the tight absolute probability
    bound on input states of this W, up to its numerical isometry error.
    Neither quantity bounds general live-state or decoder differences.
    """
    W, defect = _isometry(states, 'endpoint', _shape(levels))
    V, _ = _isometry(embedding, 'dressed embedding', W.shape)
    binary = sector_indices(FLAGS[0], base=levels)
    outside = np.ones(len(V), dtype=bool)
    outside[binary] = False
    projector_gap = float(np.linalg.norm(V[outside], 2)) if np.any(outside) else 0.

    def effect(M):
        return M.conj().T @ M

    def leakage(E):
        return dict(average=float(1 - np.trace(E).real / 16), worst=float(1 - np.linalg.eigvalsh(E)[0]))

    bare, dressed = effect(W[binary]), effect(V.conj().T @ W)
    lo, hi = np.linalg.eigvalsh(bare - dressed)[[0, -1]]
    gap = float(max(abs(lo), abs(hi)))
    require(gap <= (1 + defect) * projector_gap + 3*GUARD, 'Survival effect exceeds projector bound')
    return dict(bare_leakage=leakage(bare), dressed_leakage=leakage(dressed),
                bare_leakage_on_idle_dressed_inputs=leakage(effect(V[binary])),
                ambient_projector_gap=projector_gap, survival_effect_gap=gap,
                bare_minus_dressed_survival_range=[float(lo), float(hi)])


def track_local_modes(reference_charge_vectors, endpoint_charge_vectors):
    """Audit common isolated labels in the same ordered local charge grids.

    Accept four matrices of orthonormal charge-basis columns on each side.
    A common-label squared overlap >1/2 ensures no other retained column can
    tie that label in either direction. Different cutoffs are rejected; a
    different number of retained levels is allowed. Report phase differences
    and binary projector gaps; never relabel, align or project endpoint rows.
    """
    refs, ends = tuple(reference_charge_vectors), tuple(endpoint_charge_vectors)
    require(len(refs) == len(ends) == 4, 'Expected four isolated modes in BB8 site order')
    records = []
    for i, (R, T) in enumerate(zip(refs, ends)):
        R, _ = _isometry(R, f'reference charge vectors at site {i}')
        T, _ = _isometry(T, f'endpoint charge vectors at site {i}')
        common = min(R.shape[1], T.shape[1])
        require(R.shape[0] == T.shape[0] and common >= 2, 'Incompatible local charge grids or level count')
        overlap = np.diag(R[:, :common].conj().T @ T[:, :common])
        minimum = float(np.min(abs(overlap)**2))
        require(minimum > .5, f'Ambiguous isolated-level continuation at site {i}')
        R0, T0 = R[:, :2], T[:, :2]
        records.append(dict(common_levels=common, minimum_label_weight=minimum,
                            live_gauge_offsets_rad=np.angle(overlap[:2]).tolist(),
                            binary_projector_gap=float(np.linalg.norm(T0 - R0 @ (R0.conj().T @ T0), 2))))
    return records
