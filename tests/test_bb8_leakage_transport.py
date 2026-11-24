from pathlib import Path

import numpy as np
import pytest
from scipy.linalg import polar

from qldpc_study.leakage_transport import (AnchoredTransport, DirectRotation, LabeledFrame,
                                          LocalBasisAlignment, align_label_phases, bare_frame,
                                          physical_frame, physical_transport)
from qldpc_study.window_codec_stable import port_states as legacy_port_states
from qldpc_study.window_interface import FLAGS, channels, sector_kraus


ROOT = Path(__file__).resolve().parents[1]


def _adj(x):
    return x.conj().T


def _op(x):
    return np.linalg.norm(x, 2)


def _orth(rng, dim, cols):
    return np.linalg.qr(rng.normal(size=(dim, cols)) + 1j * rng.normal(size=(dim, cols)))[0]


def _tilt(a, outside, angle):
    b = a.copy()
    b[:, 0] = np.cos(angle) * a[:, 0] + np.sin(angle) * outside
    return b


def test_direct_rotation_matches_dense_polar_and_adjoint():
    rng = np.random.default_rng(4)
    Q = _orth(rng, 13, 8)
    A = Q[:, :4]
    theta = np.array([0., 1e-11, .31, 1.52])
    B = A * np.cos(theta) + Q[:, 4:] * np.sin(theta)
    B = B @ _orth(rng, 4, 4)
    p, q = A @ _adj(A), B @ _adj(B)
    eye = np.eye(len(Q))
    expected, _ = polar(q @ p + (eye - q) @ (eye - p))
    step = DirectRotation(A, B)
    x = _orth(rng, 13, 9)
    np.testing.assert_allclose(step.apply(x), expected @ x, atol=5e-14, rtol=0)
    np.testing.assert_allclose(step.adjoint(step.apply(x)), x, atol=5e-14, rtol=0)
    np.testing.assert_allclose(DirectRotation(B, A).apply(x), step.adjoint(x), atol=5e-14, rtol=0)
    np.testing.assert_allclose(DirectRotation(A, A @ _orth(rng, 4, 4)).apply(x), x, atol=5e-14, rtol=0)
    np.testing.assert_array_equal(DirectRotation(A, A).apply(x[:, 0]), x[:, 0])
    # Rotating a full ambient frame leaves the projector and direct transport unchanged.
    assert _op(DirectRotation(np.eye(4), _orth(rng, 4, 4)).apply(np.eye(4)) - np.eye(4)) < 5e-14


def test_near_singular_step_fails_closed_but_can_be_subdivided():
    A = bare_frame(3)
    outside = np.eye(81)[:, 2]
    endpoint = _tilt(A, outside, np.pi/2)
    with pytest.raises(ValueError, match='overlap is singular or below floor'):
        AnchoredTransport(A, 3, [endpoint])
    with pytest.raises(ValueError, match='below floor'):
        DirectRotation(A, _tilt(A, outside, np.pi/2 - 1e-8))
    path = AnchoredTransport(A, 3, [_tilt(A, outside, np.pi/4), endpoint])
    np.testing.assert_allclose(path.to_anchor(endpoint), A, atol=2e-14, rtol=0)
    np.testing.assert_allclose(path.from_anchor(path.to_anchor(outside)), outside, atol=2e-14, rtol=0)


def test_thin_transport_at_14641_dimensions():
    # Analytic planar rotation at L11, including the explicit direction on the
    # complement. No dense identity or full-span test oracle at this dimension.
    anchor = bare_frame(11)
    outside = np.zeros(len(anchor))
    outside[2] = 1.
    angle = .37
    target = _tilt(anchor, 1j * outside, angle)
    t = AnchoredTransport(anchor, 11, [target])
    expected = np.cos(angle) * outside - 1j * np.sin(angle) * anchor[:, 0]
    np.testing.assert_allclose(t.to_bare(outside), expected, atol=5e-14, rtol=0)
    np.testing.assert_allclose(t.from_bare(expected), outside, atol=5e-14, rtol=0)


def test_path_holonomy_label_covariance_and_complement_dependence():
    rng = np.random.default_rng(2)
    A = bare_frame(3)
    outside1, outside2 = np.eye(81)[:, [2, 5]].T
    # Both legs pivot through a common computational label. Noncoplanar paths
    # can differ on the complement even though the labels are fixed exactly.
    B = _tilt(A, outside1, .26)
    C = _tilt(A, 1j * outside2, .4)
    direct = AnchoredTransport(A, 3, [C])
    subdivided = AnchoredTransport(A, 3, [_tilt(A, 1j * outside2, .2), C])
    bowed = AnchoredTransport(A, 3, [B, C])
    loop = AnchoredTransport(A, 3, [B, C, A])
    retraced = AnchoredTransport(A, 3, [B, C, B, A])
    x = _orth(rng, 81, 8)
    for transport in (direct, subdivided, bowed, loop, retraced):
        np.testing.assert_allclose(transport.to_bare(transport.embedding), A, atol=3e-14, rtol=0)
        np.testing.assert_allclose(transport.from_bare(transport.to_bare(x)), x, atol=3e-14, rtol=0)
        np.testing.assert_allclose(transport.to_bare(transport.from_bare(x)), x, atol=3e-14, rtol=0)
        np.testing.assert_allclose(transport.parallel_backward(transport.parallel_forward(x)), x, atol=3e-14, rtol=0)
    assert _op(direct.to_bare(x) - subdivided.to_bare(x)) < 5e-14
    assert _op(direct.to_bare(x) - bowed.to_bare(x)) > .01
    assert _op(loop.to_bare(x) - x) > .01
    assert _op(retraced.to_bare(x) - x) < 5e-14
    assert not loop.exact_anchor

    # Explicit endpoint phase/permutation choices survive arbitrary changes
    # to the internal bases, including a non-diagonal complex unitary.
    D = _orth(rng, 16, 16)
    labeled = LabeledFrame(C, D)
    reference = AnchoredTransport(A, 3, [B, labeled])
    relabeled_frame = labeled.relabel(_orth(rng, 16, 16))
    relabeled = AnchoredTransport(A, 3, [LabeledFrame(B).relabel(_orth(rng, 16, 16)), relabeled_frame])
    assert _op(reference.holonomy - np.eye(16)) > .5
    assert _op(reference.holonomy - relabeled.holonomy) < 5e-14
    assert _op(reference.to_bare(x) - relabeled.to_bare(x)) < 5e-14
    np.testing.assert_allclose(relabeled_frame.to_labels(_adj(relabeled_frame.basis) @ x),
                               _adj(relabeled_frame.in_labels) @ x, atol=3e-14, rtol=0)
    np.testing.assert_allclose(relabeled_frame.from_labels(relabeled_frame.to_labels(x[:16])),
                               x[:16], atol=3e-14, rtol=0)


def test_label_guards_and_state_independent_bare_alignment():
    A = bare_frame(3)
    phase = np.exp(1j * np.linspace(-2., 2., 16))
    aligned = align_label_phases(A, A * phase)
    np.testing.assert_allclose(aligned.in_labels, A, atol=2e-15, rtol=0)
    with pytest.raises(ValueError, match='Ambiguous label'):
        align_label_phases(A, A[:, np.roll(np.arange(16), 1)])
    with pytest.raises(ValueError, match='must be unitary'):
        LabeledFrame(A, 2 * np.eye(16))
    with pytest.raises(ValueError, match='not an isometry'):
        DirectRotation(A, A * 2)

    rng = np.random.default_rng(17)
    factors = [_orth(rng, 3, 3) for _ in range(4)]
    local = LocalBasisAlignment(3, factors)
    dense = np.kron(np.kron(np.kron(*factors[:2]), factors[2]), factors[3])
    endpoint = _tilt(A, np.eye(81)[:, 2], .37)
    transport = AnchoredTransport(A, 3, [endpoint], endpoint_alignment=local)
    x = _orth(rng, 81, 16)
    np.testing.assert_allclose(local.apply(x), dense @ x, atol=2e-15, rtol=0)
    np.testing.assert_allclose(transport.embedding, _adj(dense) @ endpoint, atol=2e-15, rtol=0)
    bare_probe = np.eye(81)[:, 26]
    physical_probe = transport.from_bare(bare_probe)
    np.testing.assert_allclose(_adj(physical_probe) @ x, _adj(bare_probe) @ transport.to_bare(x), atol=2e-15, rtol=0)
    port, checks = transport.port_states(x, (1j * _adj(transport.embedding)) @ x)
    assert max(checks.values()) < 5e-14
    np.testing.assert_allclose(_adj(A) @ port, (1j * _adj(transport.embedding)) @ x, atol=3e-14, rtol=0)
    # Computational survival and total complement weight are independent of
    # how the port splits the complement across the other 15 sectors.
    G = sum(_adj(k.reshape(-1, 16)) @ k.reshape(-1, 16)
            for flag in FLAGS[1:] for k in [sector_kraus(port, 3, flag)])
    leakage = x - transport.embedding @ (_adj(transport.embedding) @ x)
    assert _op(G - _adj(leakage) @ leakage) < 5e-14


def test_physical_embeddings_reject_unresolved_labels(monkeypatch):
    from qldpc_study.geometry_risk_physics import make_model
    from qldpc_study.geometry_risk_pipeline import NOMINAL, load

    C = np.asarray(load(ROOT / NOMINAL)['C_F'])
    nominal = make_model(C, 3)
    changed = make_model(C * 1.005, 3)
    frame, alignment, tracking = physical_frame(changed, nominal, local_alignment='charge_polar', phase_alignment='nominal')
    assert tracking['minimum_dressed_label_gap_GHz'] > 1e-9
    assert min(tracking['minimum_local_singular_values']) > .99
    assert _op(alignment.adjoint(frame.basis) - changed.computational_embedding()['embedding']) < 1e-13
    # Model the case where overlaps alone label two exactly degenerate vectors.
    data = dict(changed.computational_embedding())
    gaps = (data['energies_GHz'][0],) * 16
    monkeypatch.setattr(changed, 'computational_embedding', lambda: dict(data, energies_GHz=gaps))
    monkeypatch.setattr('qldpc_study.geometry_risk_physics.embedding', lambda *_: (data['embedding'], tracking))
    with pytest.raises(ValueError, match='unresolved dressed labels'):
        physical_frame(changed, nominal)


def test_legacy_synthetic_anchor_is_exact():
    rng = np.random.default_rng(19)
    A = _orth(rng, 81, 16)
    W = _orth(rng, 81, 16)
    M = np.exp(.21j) * _adj(A) @ W
    t = AnchoredTransport(A, 3, [A.copy()])
    port, checks = t.port_states(W, M)
    old, expected_checks = legacy_port_states(W, A, M, 3)
    assert t.exact_anchor and checks == expected_checks
    np.testing.assert_array_equal(t.to_anchor(W), W)
    np.testing.assert_array_equal(port, old)
    np.testing.assert_allclose(t.to_bare(A), bare_frame(3), atol=2e-14, rtol=0)
    np.testing.assert_allclose(t.from_bare(t.to_bare(W)), W, atol=2e-14, rtol=0)


def test_archived_anchor_all_six_roles():
    from qldpc_study.geometry_risk_archive import History
    from qldpc_study.geometry_risk_pipeline import EXACT, ROLES

    history = History(ROOT)
    try:
        sources = history.nominal_sources()
    except FileNotFoundError:
        pytest.skip('Historical ML cycle/process bulk states unavailable')
    assert len(sources) == 6
    for (arm, role), (endpoint, process, _) in sources.items():
        levels, _ = ROLES[role]
        with np.load(endpoint, allow_pickle=False) as data:
            V, W, M = (data[key] for key in ('embedding', 'states', 'computational_map'))
        transport = AnchoredTransport(V, levels)
        port, _ = transport.port_states(W, M)
        old, _ = legacy_port_states(W, V, M, levels)
        np.testing.assert_array_equal(port, old, err_msg=f'{arm}/{role}')
        blocks, _ = channels(port, levels)
        linear = transport.to_bare(V @ M + (W - V @ (_adj(V) @ W)))
        assert _op(linear - port) < EXACT
        with np.load(process, allow_pickle=False) as saved:
            if 'port_states' in saved:
                assert np.linalg.norm(port - saved['port_states']) <= EXACT
            for flags, block in zip(FLAGS, blocks):
                key = 'J_' + ''.join(map(str, flags))
                np.testing.assert_allclose(block, saved[key], atol=EXACT, rtol=0, err_msg=f'{arm}/{role}/{key}')


def test_physical_transport_uses_exact_nominal_frames():
    from qldpc_study.geometry_risk_physics import make_model
    from qldpc_study.geometry_risk_pipeline import NOMINAL, load

    C = np.asarray(load(ROOT / NOMINAL)['C_F'])
    nominal = make_model(C, 3)
    same = make_model(C.copy(), 3)
    V = nominal.computational_embedding()['embedding'].copy()
    # Preserve the accepted saved representative rather than silently replacing
    # it with a technically close rebuilt representative.
    V[:, 0] *= np.exp(4e-12j)
    anchored, _ = physical_transport(nominal, [same], V, local_alignment='charge_polar', phase_alignment='nominal')
    assert anchored.exact_anchor
    np.testing.assert_array_equal(anchored.embedding, V)
    bad = V.copy()
    bad[:, 0] *= -1
    with pytest.raises(ValueError, match='does not reproduce the archive'):
        physical_transport(nominal, [], bad)
