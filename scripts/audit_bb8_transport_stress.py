#!/usr/bin/env python3
"""Independent BB8 leakage-transport stress audit (static and synthetic only)."""

import argparse
import hashlib
import importlib
import itertools
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

THREADS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
           "BLIS_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")
MEMORY = 3 * 1024**3
if __name__ == "__main__":  # Set the hard cap before numerical libraries initialize.
    for key in THREADS:
        os.environ[key] = "1"
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    cap = min(x for x in (MEMORY, soft, hard) if x != resource.RLIM_INFINITY)
    resource.setrlimit(resource.RLIMIT_AS, (cap, cap))

import numpy as np
import scipy
from scipy.optimize import linear_sum_assignment
from scipy.sparse.linalg import LinearOperator, eigsh

ROOT = Path(__file__).resolve().parents[1]
REGISTRATION = ROOT / "docs/experiments/BB8_2026-11-24_leakage-transport/stress/registration.json"
REG = json.loads(REGISTRATION.read_text())
TOL = REG["checks"]["operator_abs"]
PROB_TOL = REG["checks"]["probability_and_cp_abs"]
FLAGS = tuple(itertools.product((0, 1), repeat=4))
BITS = np.array(FLAGS)


def adj(a):
    return a.conj().T


def norm(a):
    return float(np.linalg.norm(a, 2))


def need(ok, message):
    if not ok:
        raise ValueError(message)


def limited(value, bound, name):
    need(0 <= value <= bound, f"{name}: {value} exceeds {bound}")
    return float(value)


def projector(v, x):
    return v @ (adj(v) @ x)


def polar_factor(a):
    left, singular, right = np.linalg.svd(a, full_matrices=False)
    return left @ right, singular


def dense_rotation(old, new):
    """Full polar SVD oracle, only for tiny physical fixture spaces."""
    d = old.shape[0]
    need(d <= REG["limits"]["full_dense_physical_dimension_max"], "dense oracle restricted to tiny spaces")
    p, q, identity = old @ adj(old), new @ adj(new), np.eye(d)
    rotation, sv = polar_factor(q @ p + (identity - q) @ (identity - p))
    need(sv[-1] > REG["checks"]["dense_cut_minimum_overlap"], "angular cut: nonunique polar factor")
    return rotation


def series_rotation(old, new, x):
    """Apply the same polar via a convergent polynomial in (Q-P)^2.

    No principal vectors or ambient square arrays; unrelated implementation
    to the dense SVD oracle. Binomial tail at ||Q-P||^2<=1/4 is < 8e-11.
    """
    minimum = np.linalg.svd(adj(old) @ new, compute_uv=False)[-1]
    need(minimum >= np.sqrt(3) / 2, f"outside series angular margin: s_min={minimum}")

    def delta(y):
        return projector(new, y) - projector(old, y)

    term = y = x
    for k in range(1, 17):
        term = ((2*k-1)/(2*k)) * delta(delta(term))
        y = y + term
    p = projector(old, y)
    return projector(new, p) + (y - p) - projector(new, y - p)


def path_action(frames, x, rotate=series_rotation):
    for old, new in zip(frames, frames[1:]):
        x = rotate(old, new, x)
    return x


def tiny_loop(steps):
    theta = REG["fixtures"]["tiny"]["angle"]
    c, s = np.cos(theta), np.sin(theta)
    base = np.eye(5, dtype=complex)
    frame = [np.column_stack((c*base[:, 0] + s*phase*base[:, 1], base[:, 2]))
             for phase in np.exp(2j*np.pi*np.arange(steps+1)/steps)]
    frame[-1] = frame[0].copy()
    comp = -s*base[:, 0] + c*base[:, 1]
    basis = np.column_stack((frame[0][:, 0], comp, base[:, 2:]))
    step_phase = np.exp(-2j*np.pi/steps)
    a, b = c*c + s*s*step_phase, s*s + c*c*step_phase
    discrete = (basis * [(a/abs(a))**steps, (b/abs(b))**steps, 1, 1, 1]) @ adj(basis)
    limit = (basis * [np.exp(-2j*np.pi*s*s), np.exp(2j*np.pi*s*s), 1, 1, 1]) @ adj(basis)
    return frame, discrete, limit


def tiny_checks():
    config = REG["fixtures"]["tiny"]
    rng = np.random.default_rng(config["seed"])
    ident = np.eye(config["dimension"], dtype=complex)
    measures = {}
    for steps in config["steps"]:
        frames, closed, limit = tiny_loop(steps)
        rotate = lambda a, b, x: dense_rotation(a, b) @ x
        forward = path_action(frames, ident, rotate)
        reverse = path_action(frames[::-1], forward, rotate)
        need(norm(forward - ident) > REG["checks"]["nonidentity_holonomy_min"], "closed path incorrectly trivial")
        measures[steps] = dict(
            analytic_error=limited(norm(forward - closed), TOL, "closed-form discrete holonomy"),
            continuum_error=norm(forward - limit),
            reverse_error=limited(norm(reverse - ident), TOL, "reverse cancellation"),
            series_error=limited(norm(path_action(frames, ident) - forward), TOL, "matrix-free vs dense oracle"),
        )
    lo, hi = REG["checks"]["analytic_step_error_ratio"]
    errors = [row["continuum_error"] for row in measures.values()]
    ratios = [a/b for a, b in zip(errors, errors[1:])]
    need(all(lo <= r <= hi for r in ratios), f"wrong smooth-loop refinement ratios: {ratios}")

    old, new = frames[:2]
    expected = dense_rotation(old, new)
    gauges = {
        "phase": (np.diag(np.exp(1j*np.array([0.42, -2.54]))), np.diag([-1j, 1.])),
        "permutation": (np.eye(2)[::-1], np.eye(2)),
        "degenerate_U2": tuple(np.linalg.qr(rng.normal(size=(2, 2)) + 1j*rng.normal(size=(2, 2)))[0] for _ in range(2)),
    }
    # Build actual degenerate Hamiltonians H=3(I-P) and verify the rotated
    # columns remain exact zero-eigenvalue frames.
    h_old, h_new = (3 * (ident - frame @ adj(frame)) for frame in (old, new))
    gauge_errors = {}
    for name, (u, v) in gauges.items():
        a, b = old @ u, new @ v
        limited(max(norm(h_old @ a), norm(h_new @ b)), TOL, "degenerate eigenbasis residual")
        gauge_errors[name] = limited(norm(dense_rotation(a, b) - expected), TOL, name)

    old = ident[:, :2]
    cosine, singular = config["angle_cut_cosines"]
    near = np.column_stack((cosine * ident[:, 0] + np.sqrt(1-cosine**2)*ident[:, 2], ident[:, 1]))
    rotation = dense_rotation(old, near)
    near_error = limited(norm(rotation @ old - near), TOL, "near cut signed branch")
    cut = np.column_stack((singular * ident[:, 0] + ident[:, 2], ident[:, 1]))
    try:
        dense_rotation(old, cut)
    except ValueError as exc:
        need("angular cut" in str(exc), "wrong rejection at angular cut")
    else:
        raise AssertionError("oracle accepted singular rotation")
    return dict(scope=config["status"], steps=measures, refinement_ratios=ratios,
                gauge_errors=gauge_errors, near_cut_error=near_error, exact_cut="REJECTED_AS_REQUIRED")


def input_path(name, optional=False):
    return sealed_path(REG["inputs"][name], optional)


def sealed_path(entry, optional=False):
    path = ROOT / entry["path"]
    if optional and not path.is_file():
        return None
    with path.open("rb") as stream:
        need(hashlib.file_digest(stream, "sha256").hexdigest() == entry["sha256"], f"digest mismatch: {path}")
    return path


def capacitances():
    a, b = (json.loads(input_path(name).read_text()) for name in ("h2", "h12"))
    need(a["terminal_order"] == REG["fixtures"]["static"]["terminal_order"], "nominal terminal order")
    return np.array(a["C_F"]), np.array(b["matrix"]["C_F"])


def local_action(x, op, levels, axis):
    """Apply one small tensor factor; accepts a vector or a rectangular batch."""
    tensor = x.reshape((levels,)*4 + x.shape[1:])
    return np.moveaxis(np.tensordot(op, tensor, axes=(1, axis)), 0, axis).reshape(x.shape)


def static_frame(matrix, levels):
    """Independent matrix-free eigensolve in projected charge-operator eigenbasis."""
    from qldpc_study.hamiltonian import TransmonSystem

    config = REG["fixtures"]["static"]
    model = TransmonSystem(matrix, config["EJ_GHz"], levels, config["charge_cutoff"])
    rotations = [u for _, u in model.charge_diagonalization]
    local = [u.T @ (m.energies[:, None] * u) for u, m in zip(rotations, model.modes)]
    diag = model.interaction_eigenvalues.ravel()

    def action(x):
        y = diag.reshape((-1,) + (1,) * (x.ndim-1)) * x
        for i, op in enumerate(local):
            y += local_action(x, op, levels, i)
        return y

    d = levels**4
    H = LinearOperator((d, d), dtype=float, matvec=action, rmatvec=action, matmat=action)
    energies, states = eigsh(H, k=config["eigsh_count"], which="SA", tol=1e-12,
                            v0=np.random.default_rng(REG["fixtures"]["tiny"]["seed"]).normal(size=d))
    isolated = states
    for axis, u in enumerate(rotations):
        isolated = local_action(isolated, u, levels, axis)
    at = np.ravel_multi_index(BITS.T, (levels,)*4)
    rows, columns = linear_sum_assignment(-abs(isolated[at])**2)
    need(np.array_equal(rows, np.arange(16)), "incomplete computational assignment")
    pivots = isolated[at, columns]
    weight = float(np.min(abs(pivots)**2))
    need(weight > REG["checks"]["bare_weight_min"] and max(energies[columns]) < max(energies),
         f"static assignment unresolved: minimum weight {weight}")
    frame = (isolated[:, columns] * np.sign(pivots)).astype(complex)
    residual = limited(norm(action(states[:, columns]) - states[:, columns] * energies[columns]),
                       REG["checks"]["eigensolver_residual_GHz_max"], "eigensolver residual")
    limited(norm(adj(frame) @ frame - np.eye(16)), TOL, "static frame isometry")
    return model, frame, dict(dimension=d, eigensolver_residual_GHz=residual, minimum_bare_weight=weight)


def common_frame(anchor, point, vectors):
    """Nearest-unitary finite carrier, with explicit truncation metric."""
    factors, losses = local_factors(anchor, point)
    result = vectors
    for axis, factor in enumerate(factors):
        result = local_action(result, factor, anchor.levels, axis)
    return result, losses


def local_factors(anchor, point):
    values = [polar_factor(adj(left.charge_vectors) @ right.charge_vectors)
              for left, right in zip(anchor.modes, point.modes)]
    return [f for f, _ in values], [float(max(0., 1-sv[-1]**2)) for _, sv in values]


def probe_states(n):
    """Disjoint support across inputs, correlated leakage across intended pairs."""
    w = np.zeros((n**4, 16), complex)
    angles = np.linspace(.12, .47, 16)
    amplitudes = [np.cos(angles), .34*np.sin(angles), .48j*np.sin(angles),
                  np.exp(.42j)*np.sqrt(1-.34**2-.48**2)*np.sin(angles)]
    for (a, b), amp in zip(((0, 0), (1, 0), (0, 1), (1, 1)), amplitudes):
        digits = BITS + np.array([2*a, 0, 2*b, 0])
        w[np.ravel_multi_index(digits.T, (n,)*4), np.arange(16)] = amp
    return w


def probe_pairs():
    pure = [np.array([1, .4j, -.21, .35+.54j]), np.array([.31j, .51, -.62j, 1])]
    return tuple(.7*np.outer(v, v.conj())/np.vdot(v, v).real + .3*np.eye(4)/4 for v in pure)


def probe_density():
    return np.kron(*probe_pairs())


def historical_codec(w, v, levels):
    from qldpc_study.window_codec_stable import port_states

    return port_states(w, v, adj(v) @ w, levels)[0]


def kraus_oracle(w, n, f):
    # Explicit coordinate enumeration, independent of sector_kraus tensor transposes.
    digits = np.array(list(itertools.product(*(range(2, n) if x else range(2) for x in f))))
    live, env = np.flatnonzero(~np.asarray(f, dtype=bool)), np.flatnonzero(f)
    l = digits[:, live] @ (2 ** np.arange(len(live)-1, -1, -1))
    e = (digits[:, env]-2) @ ((n-2) ** np.arange(len(env)-1, -1, -1))
    k = np.empty(((n-2)**len(env), 2**len(live), w.shape[1]), complex)
    k[e, l] = w[np.ravel_multi_index(digits.T, (n,)*4)]
    return k


def sector_rows(f):
    return [np.ravel_multi_index(d, (3,)*4)
            for d in itertools.product(*((2,) if bit else (0, 1) for bit in f))]


def reference_blocks(w, n, rho):
    effects, blocks, mixed = [], [], np.zeros((81, 81), complex)
    for f in FLAGS:
        k = kraus_oracle(w, n, f)
        effects.append(np.einsum("eoi,eoj->ij", k.conj(), k))
        blocks.append(np.einsum("eoi,ij,epj->op", k, rho, k.conj(), optimize=True))
        rows = sector_rows(f)
        mixed[np.ix_(rows, rows)] = blocks[-1]
    marginals = [np.trace(mixed.reshape(9, 9, 9, 9), axis1=i, axis2=i+2) for i in (1, 0)]
    matched = np.kron(*marginals)
    marginal_error = limited(max(norm(np.trace(matched.reshape(9, 9, 9, 9), axis1=i, axis2=i+2)-m)
                                 for i, m in zip((1, 0), marginals)), PROB_TOL, "full flagged pair marginals")
    match_blocks = [matched[np.ix_(sector_rows(f), sector_rows(f))] for f in FLAGS]
    return effects, blocks, match_blocks, marginal_error


def interface_audit(w, n, survival):
    """Kraus/Choi, projector and complete matched flagged-pair controls."""
    from qldpc_study.window_interface import apply_channels, channels

    rho = probe_density()
    choi, cp = channels(w, n)
    from_choi = apply_channels(choi, rho)
    effects, blocks, match_blocks, marginal_error = reference_blocks(w, n, rho)
    no_flags = limited(norm(effects[0] - survival), PROB_TOL, "independent survival operator")
    cp_error = limited(max(norm(a-b) for a, b in zip(from_choi, blocks)), PROB_TOL, "Kraus vs Choi")
    tp = limited(norm(sum(effects)-np.eye(16)), PROB_TOL, "trace preservation")
    min_positive = min(float(np.linalg.eigvalsh(a)[0]) for a in effects)
    limited(max(0., -min_positive), PROB_TOL, "sector effect positivity")
    return dict(survival_operator_error=no_flags, kraus_choi_error=cp_error, trace_preservation_error=tp,
                minimum_effect_eigenvalue=min_positive, complete_matched_marginal_error=marginal_error,
                minimum_choi_eigenvalue=cp["minimum_Choi_eigenvalue"],
                correlated_vs_matched_flag_TV=.5*sum(abs(np.trace(a-b).real) for a, b in zip(blocks, match_blocks)),
                both_pair_leakage_excess=sum(float(np.trace(a-b).real) for f, a, b in zip(FLAGS, blocks, match_blocks)
                                             if any(f[:2]) and any(f[2:])),
                effects=exact_effect_audit(w, n, rho, blocks, match_blocks)), effects


def exact_effect_audit(w, n, rho, blocks, matched):
    path = input_path("exact_effects_optional", optional=True)
    if path is None:
        return dict(status="NOT RUN", reason="sealed historical decoder effects absent")
    report = {}
    with np.load(path, allow_pickle=False) as archive:
        for decoder in REG["inputs"]["exact_effects_optional"]["decoders"]:
            pulled = np.zeros((16, 16), complex)
            sector_traces, match_traces = [], []
            off_diagonal = 0.
            for j, (f, a, b) in enumerate(zip(FLAGS, blocks, matched)):
                F = archive[f"{decoder}_s{j}"]
                need(F.shape == a.shape, "archived effect shapes disagree with flag ordering")
                vals = np.linalg.eigvalsh(F)
                limited(max(0, -vals[0], vals[-1]-1, norm(F-adj(F))), PROB_TOL, "decoder effect [0,I]")
                off_diagonal = max(off_diagonal, norm(F-np.diag(F.diagonal())))
                sector_traces.append(np.trace(a @ F))
                match_traces.append(np.trace(b @ F))
                k = kraus_oracle(w, n, f)
                pulled += np.einsum("eoi,op,epj->ij", k.conj(), F, k, optimize=True)
            value = sum(sector_traces)
            rate, match = float(value.real), float(sum(match_traces).real)
            need(0 <= rate <= 1 and 0 <= match <= 1, "invalid exact contractions")
            err = limited(abs(value-np.trace(rho @ pulled)), PROB_TOL, "exact failure effect pullback")
            report[decoder] = dict(correlated=rate, matched=match, correlated_minus_matched=rate-match,
                                   contraction_error=err, maximum_sector_off_diagonal_norm=off_diagonal)
    return dict(status="PASS_DIAGNOSTIC_SYNTHETIC_INPUT", context=REG["inputs"]["exact_effects_optional"]["context"],
                decoders=report)


def static_checks():
    levels = REG["fixtures"]["static"]["levels"]
    c2, c12 = capacitances()
    a, v, stats_a = static_frame(c2, levels)
    b, q_raw, stats_b = static_frame(c12, levels)
    q, defects = common_frame(a, b, q_raw)
    w = probe_states(levels)
    back = series_rotation(q, v, w)
    port = historical_codec(back, v, levels)
    audit, _ = interface_audit(port, levels, adj(w) @ projector(q, w))
    h2, _ = interface_audit(historical_codec(w, v, levels), levels, adj(w) @ projector(v, w))
    return dict(scope=REG["fixtures"]["static"]["status"], h2=stats_a, h12=stats_b,
                local_charge_overlap_norm_loss=defects,
                minimum_overlap=float(np.linalg.svd(adj(v) @ q, compute_uv=False)[-1]),
                anchor_identity_error=limited(norm(series_rotation(v, v, w)-w), TOL, "anchor identity"),
                reverse_error=limited(norm(series_rotation(v, q, back)-w), TOL, "static reverse"),
                endpoint_projector_intertwining=limited(norm(projector(v, back)-series_rotation(q, v, projector(q, w))),
                                                        TOL, "static intertwining"),
                h2_interface=h2, h12_transported_interface=audit)


def loop_frames():
    cfg = REG["fixtures"]["capacitance_loop"]
    levels, finest = cfg["levels"], max(cfg["steps"])
    base, other = capacitances()
    delta = np.array(cfg["D_fF"])*1e-15
    matrices = [base + ((1-np.cos(t))/2)*(other-base) + np.sin(t)*delta
                for t in 2*np.pi*np.arange(finest)/finest]
    a, v, base_stats = static_frame(base, levels)
    frames, losses, stats = [v], [], [base_stats]
    for m in matrices[1:]:
        b, raw, row = static_frame(m, levels)
        frame, loss = common_frame(a, b, raw)
        frames.append(frame)
        losses.extend(loss)
        stats.append(row)
    return frames + [v.copy()], losses, stats


def capacitance_loop_checks():
    cfg = REG["fixtures"]["capacitance_loop"]
    levels = cfg["levels"]
    frames, losses, stats = loop_frames()
    w = probe_states(levels)
    v = frames[0]
    survival = adj(w) @ projector(v, w)
    _, reference = interface_audit(historical_codec(w, v, levels), levels, survival)
    rows, outputs = {}, {}
    for n in cfg["steps"]:
        path = frames[::(len(frames)-1)//n]
        out = path_action(path, w)
        port = historical_codec(out, v, levels)
        audit, effects = interface_audit(port, levels, survival)
        rows[n] = dict(output_change=norm(out-w),
                       max_sector_effect_operator_change=max(norm(a-b) for a, b in zip(reference, effects)),
                       reverse_error=limited(norm(path_action(path[::-1], out)-w), TOL, "capacitance loop reverse"),
                       interface=audit)
        outputs[n] = out
    finest = outputs[max(cfg["steps"])]
    for n, row in rows.items():
        row["distance_to_finest_observed"] = norm(outputs[n]-finest)
    return dict(scope=cfg["status"], maximum_local_norm_loss=max(losses),
                maximum_eigensolver_residual_GHz=max(s["eigensolver_residual_GHz"] for s in stats),
                minimum_bare_weight=min(s["minimum_bare_weight"] for s in stats), steps=rows)


def require_rejection(action, match):
    try:
        action()
    except ValueError as exc:
        need(match.lower() in str(exc).lower(), f"unexpected failure: {exc}")
        return str(exc)
    raise AssertionError(f"required rejection missing: {match}")


def direct_integration(transport):
    config = REG["fixtures"]["tiny"]
    rng = np.random.default_rng(config["seed"])
    ident = np.eye(config["dimension"], dtype=complex)
    rotate = lambda a, b, x: transport.DirectRotation(a, b).apply(x)
    rows = {}
    for steps in config["steps"]:
        frames, discrete, _ = tiny_loop(steps)
        changed = [v @ np.linalg.qr(rng.normal(size=(2, 2))+1j*rng.normal(size=(2, 2)))[0] for v in frames]
        forward = path_action(frames, ident, rotate)
        rows[steps] = dict(
            analytic_error=limited(norm(forward-discrete), TOL, "production vs analytic"),
            dense_polar_error=limited(max(norm(rotate(a, b, ident)-dense_rotation(a, b))
                                          for a, b in zip(frames, frames[1:])), TOL, "production step vs full polar"),
            gauge_error=limited(norm(path_action(changed, ident, rotate)-forward), TOL, "independent U(2) gauges"),
            reverse_error=limited(norm(path_action(frames[::-1], forward, rotate)-ident), TOL, "production reverse"),
            vector_adjoint_error=limited(np.linalg.norm(transport.DirectRotation(*frames[:2]).adjoint(ident[:, 0])
                                                       - adj(dense_rotation(*frames[:2]))[:, 0]), TOL, "vector adjoint"))
    source = ident[:, :2]
    cosine = config["angle_cut_cosines"][0]
    endpoint = lambda c: np.column_stack((c*ident[:, 0]+np.sqrt(1-c*c)*ident[:, 2], ident[:, 1]))
    near, cut, middle = endpoint(cosine), endpoint(0), endpoint(np.sqrt(.5))
    return dict(scope=config["status"], steps=rows,
                near_cut_dense_error=limited(norm(rotate(source, near, ident)-dense_rotation(source, near)), TOL, "near cut"),
                exact_cut=require_rejection(lambda: rotate(source, cut, ident), "singular"),
                stricter_floor=require_rejection(lambda: transport.DirectRotation(source, near, min_overlap=1e-4), "below floor"),
                bridge_error=limited(norm(path_action([source, middle, cut], source, rotate)-cut), TOL, "declared cut bridge"))


def port_oracle(anchor, common_columns, path, M, n):
    from qldpc_study.window_codec_stable import port_states

    back = path_action(path[::-1], common_columns)
    return port_states(back, anchor, M, n)[0]


def max_bundle_difference(xs, ys):
    need(len(xs) == len(ys), "mismatched sector counts")
    return max(norm(a-b) for a, b in zip(xs, ys))


def archive_anchor_integration(transport):
    from qldpc_study.window_codec_stable import port_states

    reg = json.loads(REGISTRATION.with_name("integration_registration.json").read_text())
    source = sealed_path(reg["optional_archived_anchor"], optional=True)
    if source is None:
        return dict(status="NOT RUN", reason="sealed ML nominal binary archive absent")
    with np.load(source, allow_pickle=False) as archive:
        w, v, M = (archive[k] for k in ("states", "embedding", "computational_map"))
    n = REG["fixtures"]["static"]["levels"]
    expected = port_states(w, v, M, n)[0]
    out, _ = transport.AnchoredTransport(v, n).port_states(w, M)
    return dict(scope="SEALED_NOMINAL_READ_ONLY", archive_operator_error=limited(norm(out-expected), TOL, "archived nominal codec"),
                bitwise_equal=bool(np.array_equal(out, expected)))


def integrated_static(transport, observables):
    n = REG["fixtures"]["static"]["levels"]
    ca, cb = capacitances()
    a, v, _ = static_frame(ca, n)
    b, raw, _ = static_frame(cb, n)
    q, _ = common_frame(a, b, raw)
    factors, _ = local_factors(a, b)
    w = probe_states(n)
    common_w, _ = common_frame(a, b, w)
    phases = np.array([.42, -1.1, .7, .14])
    M = np.exp(1j * (BITS @ phases))[:, None] * (adj(raw) @ w)
    dressed = adj(M) @ M
    result = dict(scope=REG["fixtures"]["static"]["status"])
    if transport is None:
        result["anchored"] = dict(status="NOT RUN", reason="leakage_transport unavailable")
    else:
        align = transport.LocalBasisAlignment(n, factors)
        t = transport.AnchoredTransport(v, n, [q], endpoint_alignment=align)
        out, _ = t.port_states(w, M)
        expected = port_oracle(v, common_w, [v, q], M, n)
        gauge = np.eye(16)[:, ::-1] * np.exp(1j*np.arange(16)*.2)
        tg = transport.AnchoredTransport(v, n, [transport.LabeledFrame(q).relabel(gauge)], endpoint_alignment=align)
        anchored = dict(
            independent_port_error=limited(norm(out-expected), TOL, "h12 anchored independent port"),
            native_roundtrip_error=limited(norm(t.from_bare(t.to_bare(w))-w), TOL, "native port inverse"),
            label_adapter_error=limited(norm(tg.port_states(w, M)[0]-out), TOL, "explicit same-label adapter"),
        )
        anchored["interface"], transported_effects = interface_audit(out, n, dressed)
        result["anchored"] = dict(status="PASS", **anchored)
    if observables is None:
        result["bare"] = dict(status="NOT RUN", reason="leakage_observables unavailable")
    else:
        p, choi, cp = observables.bare_instrument(w, n, output_phases_rad=phases)
        indices = np.array(np.unravel_index(np.arange(len(w)), (n,)*4)).T
        phase_oracle = w * np.exp(1j*((indices == 1) @ phases))[:, None]
        phase_error = limited(norm(p-phase_oracle), TOL, "bare phase tensor convention")
        rho = probe_density()
        effects, blocks, matched, _ = reference_blocks(phase_oracle, n, rho)
        corr, ind = observables.matched_pair_reduction(choi, probe_pairs())[0]
        numerical = dict(flag_effect_error=limited(max_bundle_difference(observables.flag_effects(choi), effects), PROB_TOL, "bare flag effects"),
                         correlated_error=limited(max_bundle_difference(corr, blocks), PROB_TOL, "bare correlated blocks"),
                         matched_error=limited(max_bundle_difference(ind, matched), PROB_TOL, "bare complete matched blocks"))
        report = observables.survival_comparison(w, raw, n)
        gap = norm(effects[0]-dressed)
        limited(abs(report["survival_effect_gap"]-gap), PROB_TOL, "tight survival difference")
        local = observables.track_local_modes([m.charge_vectors for m in a.modes], [m.charge_vectors for m in b.modes])
        if transport is not None:
            report["max_sector_effect_convention_gap"] = max_bundle_difference(transported_effects, effects)
        result["bare"] = dict(status="PASS", phase_error=phase_error, **numerical, survival_comparison=report,
                              minimum_local_track_weight=min(m["minimum_label_weight"] for m in local),
                              cp=cp, effects=exact_effect_audit(phase_oracle, n, rho, blocks, matched))
    return result


def integrated_loop(transport):
    cfg = REG["fixtures"]["capacitance_loop"]
    n = cfg["levels"]
    frames, _, _ = loop_frames()
    v = frames[0]
    w = probe_states(n)
    M = adj(v) @ w
    base = port_oracle(v, w, [v], M, n)
    rows = {}
    for steps in cfg["steps"]:
        path = frames[::(len(frames)-1)//steps]
        t = transport.AnchoredTransport(v, n, path[1:])
        raw = path_action(path, w)
        port = t.port_states(w, M)[0]
        rows[steps] = dict(raw_path_error=limited(norm(t.parallel_forward(w)-raw), TOL, "raw path"),
                           label_fixed_port_error=limited(norm(port-port_oracle(v, w, path, M, n)), TOL, "label-fixed path"),
                           reverse_error=limited(norm(t.parallel_backward(raw)-w), TOL, "raw path adjoint"),
                           port_change_at_same_endpoint=norm(port-base), computational_holonomy=norm(t.holonomy-np.eye(16)))
    return dict(scope=cfg["status"], steps=rows)


def bare_environment_integration(observables):
    n = REG["fixtures"]["capacitance_loop"]["levels"]
    w = probe_states(n)
    theta = .7
    # Mix two orthogonal leaked levels across the traced environment, not the live space.
    u = np.eye(n, dtype=complex)
    u[2:4, 2:4] = [[np.cos(theta), 1j*np.sin(theta)], [1j*np.sin(theta), np.cos(theta)]]
    plain, base, _ = observables.bare_instrument(w, n)
    _, env, _ = observables.bare_instrument(local_action(w, u, n, 0), n)
    phased, phase, _ = observables.bare_instrument(w, n, output_phases_rad=[.3, .6, 1.2, -.7])
    effect_gap = max_bundle_difference(observables.flag_effects(base), observables.flag_effects(phase))
    coherent_change = max_bundle_difference([a.reshape(a.shape[0]*16, -1) for a in base],
                                            [a.reshape(a.shape[0]*16, -1) for a in phase])
    need(coherent_change > .1, "phase effect hidden by a diagonal-only fixture")
    rho = probe_density()
    _, blocks0, matched0, _ = reference_blocks(plain, n, rho)
    _, blocks1, matched1, _ = reference_blocks(phased, n, rho)
    before = exact_effect_audit(plain, n, rho, blocks0, matched0)
    after = exact_effect_audit(phased, n, rho, blocks1, matched1)
    shifts = {d: row["correlated"]-before["decoders"][d]["correlated"]
              for d, row in after.get("decoders", {}).items()}
    diagonality = {d: row["maximum_sector_off_diagonal_norm"] for d, row in after.get("decoders", {}).items()}
    Xfirst = np.kron([[0, 1], [1, 0]], np.eye(8))
    diagnostic = (np.eye(16) + Xfirst)/2  # Synthetic positive no-flag effect, zero in leaked sectors.
    coherent_effect_shift = float(np.trace((blocks1[0]-blocks0[0]) @ diagnostic).real)
    return dict(scope="NONPHYSICAL_SYNTHETIC",
                environment_choi_error=limited(max(float(np.max(abs(a-b))) for a, b in zip(base, env)), PROB_TOL,
                                               "orthogonal environment unitary"),
                phase_flag_error=limited(effect_gap, PROB_TOL, "live phases commute with flags"),
                phase_choi_change=coherent_change,
                phase_exact_effect_status=after["status"], phase_exact_correlated_shifts=shifts,
                exact_maximum_sector_off_diagonal_norm=diagonality, synthetic_X_effect_shift=coherent_effect_shift,
                invalid_isometry=require_rejection(lambda: observables.bare_instrument(.9*w, n), "not isometric"))


def optional_module(name):
    full = "qldpc_study." + name
    try:
        return importlib.import_module(full)
    except ModuleNotFoundError as exc:
        if exc.name != full:
            raise
        return None


def integration_cases(tiny_only):
    transport = optional_module("leakage_transport")
    obs = optional_module("leakage_observables")

    def missing(module):
        return lambda: dict(status="NOT RUN", reason=f"{module} module unavailable")

    records = {"direct": (lambda: direct_integration(transport)) if transport else missing("leakage_transport"),
               "bare_environment": (lambda: bare_environment_integration(obs)) if obs else missing("leakage_observables")}
    if not tiny_only:
        records.update(archive_anchor=(lambda: archive_anchor_integration(transport)) if transport else missing("leakage_transport"),
                       static=(lambda: integrated_static(transport, obs)) if transport or obs else missing("both production"),
                       capacitance_loop=(lambda: integrated_loop(transport)) if transport else missing("leakage_transport"))
    return records


def collect(cases):
    rows = {}
    for name, case in cases.items():
        before = time.monotonic()
        try:
            rows[name] = {"status": "PASS", **case()}
        except Exception as exc:
            rows[name] = dict(status="FAIL", error=repr(exc), traceback=traceback.format_exc())
        rows[name]["seconds"] = time.monotonic()-before
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tiny-only", action="store_true")
    parser.add_argument("--integration-only", action="store_true")
    args = parser.parse_args()
    cases = {"tiny": tiny_checks}
    if not args.tiny_only:
        cases.update(static=static_checks, capacitance_loop=capacitance_loop_checks)
    stage = "reference"
    if args.integration_only:
        stage, cases = "integration", integration_cases(args.tiny_only)
    report = collect(cases)
    print(json.dumps({stage: report, **dict(python=sys.version.split()[0], numpy=np.__version__, scipy=scipy.__version__,
                          threads={key: os.environ[key] for key in THREADS},
                          address_space_bytes=resource.getrlimit(resource.RLIMIT_AS)[0],
                          peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)}, indent=2, allow_nan=False))
    return int(any(row["status"] == "FAIL" for row in report.values()))


if __name__ == "__main__":
    raise SystemExit(main())
