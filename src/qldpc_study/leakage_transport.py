"""Thin, legacy-anchored transport of the BB8 computational complement."""

from itertools import product

import numpy as np

from .geometry_risk_pipeline import EXACT, GUARD, require
from .hamiltonian import apply_local
from .window_codec_stable import port_states as _legacy_port_states


def _adj(x):
    return x.conj().T


def _norm(x):
    return float(np.linalg.norm(x, 2))


def _array(x, name, ndim=2):
    x = np.asarray(x)
    require(x.ndim == ndim and x.size and x.dtype.kind in 'iufc' and np.isfinite(x).all(),
            f'{name} must be a finite numeric array of rank {ndim}')
    return x


def _unitary(x, rank, name):
    x = _array(x, name)
    require(x.shape == (rank, rank) and _norm(_adj(x) @ x - np.eye(rank)) < GUARD,
            f'{name} must be unitary')
    return x


def _frame(x):
    x = _array(x, 'Computational frame')
    require(x.shape[1] <= min(x.shape[0], 16), 'Expected at most 16 computational columns')
    require(_norm(_adj(x) @ x - np.eye(x.shape[1])) < GUARD, 'Computational frame is not an isometry')
    return x


def _freeze(x):
    x = np.array(x, copy=True)
    x.setflags(write=False)
    return x


def _columns(x, dimension):
    x = np.asarray(x)
    require(x.ndim in (1, 2), 'Expected a vector or a column block')
    vector = x.ndim == 1
    x = _array(x[:, None] if vector else x, 'Columns')
    require(x.shape[0] == dimension, 'Column block has incorrect ambient dimension')
    return x, vector


def _return(x, vector):
    return x[:, 0] if vector else x


def bare_frame(levels):
    """Bare binary label frame in the legacy four-mode tensor ordering."""
    require(isinstance(levels, (int, np.integer)) and levels >= 2, 'Invalid number of retained levels')
    rows = np.ravel_multi_index(tuple(zip(*product(range(2), repeat=4))), (levels,) * 4)
    frame = np.zeros((levels**4, 16), complex)
    frame[rows, np.arange(16)] = 1
    return frame


class LabeledFrame:
    """A basis and a unitary from fixed output labels to its coefficients.

    ``relabel(R)`` represents the same labeled vectors in basis ``basis @ R``.
    An actual change of output labels is instead an explicit change of ``labels``.
    """

    def __init__(self, basis, labels=None):
        self.basis = _freeze(_frame(basis))
        rank = self.basis.shape[1]
        self.labels = _freeze(np.eye(rank) if labels is None else _unitary(labels, rank, 'Label map'))
        self._identity = np.array_equal(self.labels, np.eye(rank))

    @property
    def in_labels(self):
        return self.basis if self._identity else self.basis @ self.labels

    def relabel(self, change):
        change = _unitary(change, self.basis.shape[1], 'Basis change')
        return LabeledFrame(self.basis @ change, _adj(change) @ self.labels)

    def to_labels(self, coefficients):
        """Convert coefficients (e.g. rows of an output map) to fixed labels."""
        x, vector = _columns(coefficients, self.basis.shape[1])
        return _return(x.copy() if self._identity else _adj(self.labels) @ x, vector)

    def from_labels(self, coefficients):
        """Convert fixed label coefficients to coefficients in ``basis``."""
        x, vector = _columns(coefficients, self.basis.shape[1])
        return _return(x.copy() if self._identity else self.labels @ x, vector)


def align_label_phases(reference, basis, *, minimum_weight=.5):
    """Align already assigned columns to positive reference overlap; never mix labels."""
    reference, basis = _frame(reference), _frame(basis)
    require(reference.shape == basis.shape, 'Label frames have different dimensions')
    require(.5 <= minimum_weight < 1, 'Invalid phase alignment weight floor')
    overlap = _adj(reference) @ basis
    weights = abs(overlap)**2
    diagonal = overlap.diagonal()
    require(np.array_equal(weights.argmax(axis=0), np.arange(len(diagonal)))
            and np.min(abs(diagonal)**2) > minimum_weight, 'Ambiguous label continuation for phase alignment')
    return LabeledFrame(basis, np.diag(diagonal.conj() / abs(diagonal)))


class DirectRotation:
    """Kato/direct rotation from source to target, identity off their joint span.

    Uses only ambient-by-at-most-32 arrays and a small unitary core. An overlap
    below the singular-value floor is a failed step, not a request to choose an
    arbitrary rotation; insert an explicit intermediate frame to retry.
    """

    def __init__(self, source, target, *, min_overlap=1e-6):
        source, target = _frame(source), _frame(target)
        require(source.shape == target.shape, 'Projector frames have different dimensions')
        require(0 < min_overlap < 1, 'Invalid projector overlap floor')
        self.dimension, rank = source.shape
        self._span = self._delta = None
        if np.array_equal(source, target):
            self.diagnostics = dict(minimum_overlap=1., maximum_sine=0., unitarity_defect=0., mapping_defect=0.)
            return

        left, cosines, right_h = np.linalg.svd(_adj(source) @ target, full_matrices=False)
        minimum = float(cosines[-1])
        require(minimum > min_overlap, f'Projector overlap is singular or below floor: {minimum:.6g} <= {min_overlap:.6g}')
        a, b = source @ left, target @ _adj(right_h)
        q = b - a * cosines
        # R - I = [a q] K [a q]^*. Use ||b-a||^2/2 for 1-cos to avoid
        # cancellation and never divide by sin(theta) at intersections.
        k = np.zeros((2*rank, 2*rank))
        k[:rank, :rank] = np.diag(-.5 * np.sum(abs(b - a)**2, axis=0))
        k[rank:, :rank] = np.eye(rank)
        k[:rank, rank:] = -np.eye(rank)
        k[rank:, rank:] = np.diag(-1 / (1 + cosines))
        span, r = np.linalg.qr(np.concatenate((a, q), axis=1), mode='reduced')
        delta = r @ k @ _adj(r)
        core = np.eye(len(delta)) + delta
        defect = _norm(_adj(core) @ core - np.eye(len(core)))
        mapped = a + span @ (delta @ (_adj(span) @ a))
        mapping = _norm(mapped - b)
        require(max(defect, mapping) < GUARD, 'Direct rotation failed unitary or projector mapping guard')
        self._span, self._delta = _freeze(span), _freeze(delta)
        self.diagnostics = dict(minimum_overlap=minimum, maximum_sine=_norm(q),
                                unitarity_defect=defect, mapping_defect=mapping)

    def _apply(self, x, inverse):
        x, vector = _columns(x, self.dimension)
        if self._span is None:
            return _return(x.copy(), vector)
        delta = _adj(self._delta) if inverse else self._delta
        return _return(x + self._span @ (delta @ (_adj(self._span) @ x)), vector)

    def apply(self, columns):
        return self._apply(columns, False)

    def adjoint(self, columns):
        return self._apply(columns, True)


class LocalBasisAlignment:
    """Tensor product of local unitaries, from endpoint to common coordinates."""

    def __init__(self, levels, factors=None):
        require(isinstance(levels, (int, np.integer)) and levels >= 2, 'Invalid number of retained levels')
        self.levels = levels
        if factors is None:
            self.factors = None
        else:
            factors = tuple(factors)
            require(len(factors) == 4, 'Expected four local unitaries')
            factors = tuple(_freeze(_unitary(f, levels, 'Local basis alignment')) for f in factors)
            self.factors = None if all(np.array_equal(f, np.eye(levels)) for f in factors) else factors

    @property
    def is_identity(self):
        return self.factors is None

    def _apply(self, columns, inverse):
        x, vector = _columns(columns, self.levels**4)
        if self.factors is None:
            return _return(x.copy(), vector)
        for i, factor in enumerate(self.factors):
            x = apply_local(x, _adj(factor) if inverse else factor, i, (self.levels,) * 4)
        return _return(x, vector)

    def apply(self, columns):
        return self._apply(columns, False)

    def adjoint(self, columns):
        return self._apply(columns, True)


class LegacyAnchorCodec:
    """State-independent unitary underlying ``window_codec_stable.port_states``."""

    def __init__(self, archive_embedding, levels):
        self.bare = _freeze(bare_frame(levels))
        archive_embedding = _frame(archive_embedding)
        frame = archive_embedding.astype(np.result_type(archive_embedding, np.float64), copy=True)
        require(frame.shape == self.bare.shape, 'Archive embedding does not match the BB8 bare frame')
        rows = np.argmax(self.bare, axis=0)
        updates = []
        for i, row in enumerate(rows):
            # Match the archived stable rank-one construction and skip rule.
            v = frame[:, i].copy()
            v[rows[:i]] = 0
            v /= np.linalg.norm(v)
            delta = self.bare[:, i].astype(frame.dtype) - v
            norm2 = float(np.vdot(delta, delta).real)
            if norm2 < 1e-24:
                continue
            denominator = -norm2/2 + 1j*v[row].imag
            require(abs(abs(1 + norm2/denominator)**2 - 1) < GUARD,
                    'Legacy rank-one update is not unitary')
            if frame.dtype.kind != 'c':
                denominator = denominator.real
            frame += delta[:, None] * (delta.conj() @ frame)[None, :] / denominator
            updates.append((_freeze(delta), denominator))
        self.assignment_defect = _norm(frame - self.bare)
        require(self.assignment_defect < GUARD, 'Legacy anchor basis assignment failed')
        self._updates = tuple(updates)

    def _apply(self, columns, inverse):
        x, vector = _columns(columns, self.bare.shape[0])
        x = x.astype(np.result_type(x, *(d for d, _ in self._updates)), copy=True)
        updates = reversed(self._updates) if inverse else self._updates
        for delta, denominator in updates:
            x += delta[:, None] * (delta.conj() @ x)[None, :] / (np.conj(denominator) if inverse else denominator)
        return _return(x, vector)

    def apply(self, columns):
        return self._apply(columns, False)

    def adjoint(self, columns):
        return self._apply(columns, True)


class AnchoredTransport:
    """Decode endpoint columns using an archived BB8 complement and a path.

    ``path`` omits the archive anchor and supplies common-coordinate frames.
    Frames can be raw arrays in fixed labels or ``LabeledFrame`` instances.
    ``endpoint_alignment``, when supplied, maps the endpoint's native coordinates
    into the common space. The path's final frame must *already* be in common
    coordinates. ``port_states`` accepts native endpoint columns and fixed-label M.
    """

    def __init__(self, archive_embedding, levels, path=(), *, endpoint_alignment=None, min_overlap=1e-6):
        require(0 < min_overlap < 1, 'Invalid projector overlap floor')
        self.anchor = _freeze(_frame(archive_embedding))
        self.legacy = LegacyAnchorCodec(self.anchor, levels)
        self.levels = levels
        self.alignment = LocalBasisAlignment(levels) if endpoint_alignment is None else endpoint_alignment
        require(isinstance(self.alignment, LocalBasisAlignment) and self.alignment.levels == levels,
                'Endpoint alignment does not match retained levels')
        require(path is not None, 'Expected an iterable of path frames')
        previous = self.anchor
        target = LabeledFrame(previous)
        parallel = self.anchor
        steps = []
        for frame in path:
            target = frame if isinstance(frame, LabeledFrame) else LabeledFrame(frame)
            step = DirectRotation(previous, target.basis, min_overlap=min_overlap)
            steps.append(step)
            parallel = step.apply(parallel)
            previous = target.basis
        self.steps = tuple(steps)
        self.target = target  # common coordinates
        self.exact_anchor = (all(step._span is None for step in self.steps) and target._identity
                             and self.alignment.is_identity)
        self.embedding = (self.anchor if self.exact_anchor else _freeze(self.alignment.adjoint(target.in_labels)))
        H = np.eye(16) if self.exact_anchor else _adj(target.in_labels) @ parallel
        defect = _norm(_adj(H) @ H - np.eye(16))
        residual = _norm(parallel - target.in_labels @ H)
        require(max(defect, residual) < GUARD, 'Path holonomy failed unitary or endpoint mapping guard')
        self.holonomy = _freeze(H)
        self.diagnostics = dict(exact_anchor=self.exact_anchor, holonomy_unitarity_defect=defect,
                                holonomy_mapping_defect=residual, legacy_assignment_defect=self.legacy.assignment_defect,
                                steps=[dict(step.diagnostics) for step in self.steps])

    def _parallel(self, columns, inverse):
        x, vector = _columns(columns, self.anchor.shape[0])
        steps = reversed(self.steps) if inverse else self.steps
        for step in steps:
            x = step.adjoint(x) if inverse else step.apply(x)
        return _return(x.copy() if not self.steps else x, vector)

    def parallel_forward(self, columns):
        """Uncorrected projector-path transport in common coordinates."""
        return self._parallel(columns, False)

    def parallel_backward(self, columns):
        """Adjoint of uncorrected transport in reverse step order."""
        return self._parallel(columns, True)

    def _correct(self, columns, inverse):
        x, vector = _columns(columns, self.anchor.shape[0])
        H = _adj(self.holonomy) if inverse else self.holonomy
        if self.exact_anchor:
            return _return(x.copy(), vector)
        return _return(x + self.anchor @ ((H - np.eye(16)) @ (_adj(self.anchor) @ x)), vector)

    def to_anchor(self, columns):
        """Endpoint native to archive physical coordinates, including label correction."""
        return self._correct(self.parallel_backward(self.alignment.apply(columns)), False)

    def from_anchor(self, columns):
        """Adjoint of ``to_anchor``; archive physical to endpoint native coordinates."""
        return self.alignment.adjoint(self.parallel_forward(self._correct(columns, True)))

    def to_bare(self, columns):
        """Apply the complete codec without replacing the computational amplitude."""
        return self.legacy.apply(columns if self.exact_anchor else self.to_anchor(columns))

    def from_bare(self, columns):
        """Adjoint codec; also pulls bare effect vectors back to endpoint coordinates."""
        x = self.legacy.adjoint(columns)
        return x if self.exact_anchor else self.from_anchor(x)

    def port_states(self, states, computational_map):
        """Replace only the computational amplitude by the fixed-label map, then decode."""
        W, M = _array(states, 'States'), _array(computational_map, 'Computational map')
        V = self.embedding
        require(W.shape == V.shape and M.shape == (16, 16), 'Incorrect BB8 port input shape')
        require(_norm(_adj(W) @ W - np.eye(16)) < GUARD, 'Endpoint states are not an isometry')
        if self.exact_anchor:
            # Use the historical operation order at the nominal archive anchor.
            dtype = np.result_type(W, V, M, 1j)
            return _legacy_port_states(W.astype(dtype, copy=False), V.astype(dtype, copy=False),
                                       M.astype(dtype, copy=False), self.levels)
        framed = V @ M + (W - V @ (_adj(V) @ W))
        port = self.to_bare(framed)
        checks = dict(codec_assignment_defect=_norm(self.to_bare(V) - self.legacy.bare),
                      port_map_defect=_norm(_adj(self.legacy.bare) @ port - M),
                      isometry_defect=_norm(_adj(port) @ port - np.eye(16)))
        require(max(checks.values()) < GUARD, 'Transported port failed assignment, map, or isometry guard')
        return port, checks


def physical_frame(system, nominal, *, local_alignment='bare', phase_alignment='legacy',
                   min_local_overlap=.5, min_label_gap_GHz=GUARD):
    """Build a guarded frame in a fixed nominal space from a full model.

    ``bare`` identifies equal retained-level indices. ``charge_polar`` uses
    four unitarized charge-coordinate overlaps. Neither is an actual evolution.
    ``nominal`` phase alignment uses positive common-frame label overlap; the
    default ``legacy`` keeps the eigenvectors' positive native bare pivots.
    """
    from .geometry_risk_physics import embedding

    require(system.dimensions == nominal.dimensions == (nominal.levels,) * 4
            and system.charge_cutoff == nominal.charge_cutoff, 'Incompatible physical bases')
    require(local_alignment in ('bare', 'charge_polar') and phase_alignment in ('legacy', 'nominal'),
            'Unknown local alignment or phase convention')
    require(0 < min_local_overlap < 1 and np.isfinite(min_label_gap_GHz) and min_label_gap_GHz >= GUARD,
            'Invalid physical basis guard')
    # Check dressed-label separation in addition to the existing bare overlap,
    # nominal charge-coordinate continuation and sparse eigen-residual guards.
    V, tracking = embedding(system, nominal)
    for model in (nominal,) if system is nominal else (nominal, system):
        data = model.computational_embedding()
        gap = float(np.min(np.diff(np.sort(data['energies_GHz']))))
        require(gap > min_label_gap_GHz and gap > 2 * tracking['eigensolver_residual_GHz'],
                'Degenerate or numerically unresolved dressed labels')
        require(min(np.min(np.diff(mode.energies)) for mode in model.modes) > min_label_gap_GHz,
                'Degenerate or numerically unresolved local labels')
    factors, minima = [], []
    if local_alignment == 'charge_polar' and system is not nominal:
        for a, b in zip(nominal.modes, system.modes):
            left, singular, right_h = np.linalg.svd(_adj(a.charge_vectors) @ b.charge_vectors)
            minimum = float(singular[-1])
            require(minimum > min_local_overlap, 'Charge-basis overlap is singular or below floor')
            minima.append(minimum)
            factors.append(left @ right_h)
    alignment = LocalBasisAlignment(nominal.levels, factors or None)
    common = alignment.apply(V)
    labels = (align_label_phases(nominal.computational_embedding()['embedding'], common)
              if phase_alignment == 'nominal' and system is not nominal else LabeledFrame(common))
    return labels, alignment, dict(tracking, local_alignment=local_alignment, phase_alignment=phase_alignment,
                                   minimum_local_singular_values=minima,
                                   minimum_dressed_label_gap_GHz=gap)


def physical_transport(nominal, systems, archive_embedding, *, local_alignment='bare',
                       phase_alignment='legacy', min_overlap=1e-6, min_local_overlap=.5,
                       min_label_gap_GHz=GUARD):
    """Return ``(transport, tracking)`` from prebuilt full physical path models.

    ``systems`` is ordered, omitting the nominal model at the start. An explicit
    identical nominal point keeps the archive bytes; it can also end a loop.
    For legacy full/no-parasitic comparisons use the same *full* embeddings.
    """
    options = dict(local_alignment=local_alignment, phase_alignment=phase_alignment,
                   min_local_overlap=min_local_overlap, min_label_gap_GHz=min_label_gap_GHz)
    first, alignment, report = physical_frame(nominal, nominal, **options)
    archive_embedding = _frame(archive_embedding)
    require(first.basis.shape == archive_embedding.shape and _norm(first.basis - archive_embedding) <= EXACT,
            'Physical nominal embedding does not reproduce the archive anchor')
    frames, tracking = [], [report]
    for system in systems:
        if (system.dimensions == nominal.dimensions and system.charge_cutoff == nominal.charge_cutoff
                and np.array_equal(system.C, nominal.C) and np.array_equal(system.couplings_GHz, nominal.couplings_GHz)
                and [m.EJ_GHz for m in system.modes] == [m.EJ_GHz for m in nominal.modes]):
            alignment = LocalBasisAlignment(nominal.levels)
            frames.append(LabeledFrame(archive_embedding))
            tracking.append(dict(report))
        else:
            frame, alignment, here = physical_frame(system, nominal, **options)
            frames.append(frame)
            tracking.append(here)
    transport = AnchoredTransport(archive_embedding, nominal.levels, frames,
                                  endpoint_alignment=alignment, min_overlap=min_overlap)
    return transport, tracking
