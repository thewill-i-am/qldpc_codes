#!/usr/bin/env python3
"""Read-only L3 codec diagnosis using the corrected frozen BB8 continuation."""

import os

# Set before importing NumPy/SciPy so direct CLI invocations are also bounded.
if __name__ == '__main__':
    for variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'BLIS_NUM_THREADS'):
        os.environ[variable] = '1'

import argparse
import json
from pathlib import Path
import sys

import numpy as np
import stim

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from qldpc_study.e7_sampler import exact_distribution, load_kernels, noise_characteristic
from qldpc_study.geometry_risk_archive import History
from qldpc_study.geometry_risk_exact import circuit, decoder_tables, exact_context, joint_rate, rate
from qldpc_study.geometry_risk_physics import process_states
from qldpc_study.geometry_risk_pipeline import CONTEXTS, DECODERS, EXACT, load, require, sha
from qldpc_study.window_codec_stable import port_states
from qldpc_study.window_interface import FLAGS, channels, physical_blocks


LEVELS = 3
EPSILON = 1e-6
ARM_NAMES = ('correlated', 'matched')
SYNDROMES = np.arange(1 << 16)


def norm(matrix):
    return float(np.linalg.norm(matrix, 2))


def ket(digits):
    v = np.zeros(LEVELS**4)
    v[np.ravel_multi_index(digits, (LEVELS,) * 4)] = 1.
    return v


def l3_fixture(epsilon):
    """Return (W, V, B, d) in tensor order (X0,D4,X1,D5); W is epsilon-independent."""
    B = np.column_stack([ket(bits) for bits in FLAGS])
    a, b = ket((2, 0, 0, 0)), ket((0, 2, 0, 0))
    d = (a + b) / np.sqrt(2.)
    W, V = B.astype(complex), B.astype(complex)
    W[:, 0] = a
    V[:, 0] = np.cos(epsilon) * B[:, 0] + np.sin(epsilon) * d
    return W, V, B, d


def l3_completion(epsilon, *, reflected=False):
    """Analytic plane rotation, or analytic active Householder branch (away from zero)."""
    _, _, B, d = l3_fixture(epsilon)
    e = B[:, 0]
    E, D = np.outer(e, e), np.outer(d, d)
    ed, de = np.outer(e, d), np.outer(d, e)
    c, s = np.cos(epsilon), np.sin(epsilon)
    if reflected:
        return np.eye(len(e)) + (c - 1) * E - (c + 1) * D + s * (ed + de)
    return np.eye(len(e)) + (c - 1) * (E + D) + s * (ed - de)


def flag_masses(blocks):
    return {''.join(map(str, flags)): float(np.trace(block).real) for flags, block in zip(FLAGS, blocks)}


def legacy_counterexample(epsilons=(0., EPSILON, 1e-8)):
    """Replay the exact predecessor probe, retaining its guard failure separately."""
    rows = []
    for eps in epsilons:
        W, V, B, _ = l3_fixture(eps)
        M = V.conj().T @ W  # identity output-frame phase for this fixture
        base = dict(epsilon=eps, projector_distance_from_bare=norm(V @ V.conj().T - B @ B.T),
                    input_0000_computational_survival=float(np.vdot(M[:, 0], M[:, 0]).real))
        try:
            port, checks = port_states(W, V, M, LEVELS)
        except AssertionError:
            rows.append(dict(base, status='CODEC_GUARD_STOP'))
            continue
        choi, cp = channels(port, LEVELS)
        rho = np.zeros((16, 16))
        rho[0, 0] = 1
        blocks = physical_blocks(port, LEVELS, rho)[0]
        observed = flag_masses(blocks)
        from_choi = [np.einsum('oioj->ji', J)[0, 0].real for J in choi]
        require(np.max(np.abs(np.array(from_choi) - list(observed.values()))) < EXACT,
                'Direct and Choi witness flags differ')
        rows.append(dict(base, status='PASS', codec=checks, channel=cp,
                         flag_probabilities={k: v for k, v in observed.items() if v != 0.}))
    return rows


def same_endpoint(epsilon=EPSILON):
    """Compare ports at fixed W,V,M; return (legacy, rotation) ports, physical W and checks."""
    require(epsilon == EPSILON, 'This measured comparison is registered at epsilon=1e-6')
    W, V, B, _ = l3_fixture(epsilon)
    M = V.conj().T @ W
    legacy, codec = port_states(W, V, M, LEVELS)
    H, R = l3_completion(epsilon, reflected=True), l3_completion(epsilon)
    G = H @ R.T  # change from rotation coordinates to legacy coordinates
    alternative = R @ W
    checks = dict(
        legacy_codec=codec, legacy_analytic_error=norm(legacy - H @ W),
        legacy_inverse_endpoint_error=norm(H.T @ legacy - W),
        rotation_inverse_endpoint_error=norm(R.T @ alternative - W),
        rotation_embedding_error=norm(R @ V - B),
        rotation_isometry_error=norm(R.T @ R - np.eye(len(R))),
        common_raw_map_error=max(norm(B.T @ p - M) for p in (legacy, alternative)),
        common_leakage_effect_error=max(norm(p.conj().T @ (p - B @ (B.T @ p)) - (np.eye(16) - M.conj().T @ M))
                                        for p in (legacy, alternative)),
        complement_gauge_embedding_error=norm(G @ B - B),
        gauge_covariance_port_error=norm(G.T @ legacy - alternative),
    )
    require(max(max(codec.values()), *(v for k, v in checks.items() if k != 'legacy_codec')) < EXACT,
            'Endpoint, frame, total leakage effect or gauge equivalence changed')
    return dict(legacy=legacy, rotation=alternative), W, G, checks


class FrozenJoint:
    """Unconditional 18-bit (D0..D15,L0,L1) joint from sealed BB8 sector kernels."""

    def __init__(self, kernel_file):
        with np.load(kernel_file, allow_pickle=False) as data:
            self.kernels = load_kernels(data)
        self.chi = {}

    def distribution(self, blocks):
        require(len(blocks) == len(FLAGS), 'Missing flagged blocks')
        joint = np.zeros(1 << 18)
        for i, (block, kernel) in enumerate(zip(blocks, self.kernels)):
            mass = np.trace(block).real
            require(mass >= 0., 'Negative flagged mass')
            if mass == 0.:
                require(not np.any(block), 'Zero mass with nonzero block')
                continue
            if i not in self.chi:
                self.chi[i] = noise_characteristic(kernel, kernel['converter_masks'])
            joint += mass * exact_distribution(kernel, block / mass, self.chi[i])
        return joint


def detector_summary(joint):
    detector = joint.reshape((4, 1 << 16)).sum(axis=0)
    return detector, dict(any_detector=float(detector[1:].sum()),
                          detector_marginals=[float(detector[(SYNDROMES & (1 << i)) != 0].sum()) for i in range(16)])


def continuation_comparison(prepared, exact_joint, tables, reachable, effects, covariant_blocks):
    """Score correlated/matched bundles; cross-check both effects against their exact joint."""
    rows, distributions = {}, {}
    crosscheck = 0.
    for label, bundles in prepared.items():
        rows[label] = {}
        for arm, blocks in zip(ARM_NAMES, bundles):
            joint = exact_joint.distribution(blocks)
            detector, events = detector_summary(joint)
            rates = {d: rate(blocks, effects[d]) for d in DECODERS}
            crosscheck = max(crosscheck, *(abs(value - joint_rate(joint, tables[d], reachable))
                                           for d, value in rates.items()))
            rows[label][arm] = dict(**events, rates=rates)
            distributions[label, arm] = (joint, detector)
        rows[label]['correlation_contrast'] = {d: rows[label]['correlated']['rates'][d] - rows[label]['matched']['rates'][d]
                                               for d in DECODERS}
    require(crosscheck < EXACT, 'Exact joint and frozen failure effects differ')
    changes = {}
    for arm in ARM_NAMES:
        a, b = (rows[label][arm] for label in ('legacy', 'rotation'))
        J1, D1 = distributions['legacy', arm]
        J2, D2 = distributions['rotation', arm]
        diff = np.asarray(a['detector_marginals']) - b['detector_marginals']
        i = int(abs(diff).argmax())
        changes[arm] = dict(detector_TV=float(.5 * abs(D1 - D2).sum()),
                            detector_logical_joint_TV=float(.5 * abs(J1 - J2).sum()),
                            any_detector=a['any_detector'] - b['any_detector'],
                            largest_marginal_detector=i, largest_marginal_delta=float(diff[i]),
                            rates={d: a['rates'][d] - b['rates'][d] for d in DECODERS})
    changes['correlation_contrast'] = {d: rows['legacy']['correlation_contrast'][d] - rows['rotation']['correlation_contrast'][d]
                                       for d in DECODERS}
    replay_joint = exact_joint.distribution(covariant_blocks)
    rotation_joint, rotation_detector = distributions['rotation', 'correlated']
    replay_detector, _ = detector_summary(replay_joint)
    common_continuation = dict(
        detector_TV=float(.5 * abs(replay_detector - rotation_detector).sum()),
        detector_logical_joint_TV=float(.5 * abs(replay_joint - rotation_joint).sum()),
        maximum_rate_error=max(abs(joint_rate(replay_joint, tables[d], reachable) - rows['rotation']['correlated']['rates'][d])
                               for d in DECODERS),
    )
    require(max(common_continuation.values()) < EXACT, 'Transported BB8 continuation disagrees on the same physical state')
    return dict(arms=rows, legacy_minus_rotation=changes, effect_joint_error=crosscheck,
                common_continuation=common_continuation)


def run_diagnosis(root=ROOT, contexts=CONTEXTS):
    """Build the complete JSON-ready diagnosis with no new evolution or shots."""
    root = Path(root).resolve()
    contexts = tuple(contexts)
    require(0 < len(contexts) == len(set(contexts)) and set(contexts) <= set(CONTEXTS), 'Invalid context set')
    historical = legacy_counterexample()
    ports, W, G, invariant_checks = same_endpoint()
    choi = {label: channels(port, LEVELS)[0] for label, port in ports.items()}
    history = History(root)
    decoder_sources = history.decoder_sources()
    context_sources = history.context_sources()
    circuit_cache, prepared_cache, report = {}, {}, []
    for context in contexts:
        basis, bridge, leaked_one = context
        if basis not in circuit_cache:
            member = circuit(root, basis)
            tables, reachable, _ = decoder_tables(member, decoder_sources[basis])
            circuit_cache[basis] = member, tables, reachable
        member, tables, reachable = circuit_cache[basis]
        kernel, effect = context_sources[context]
        sigma, _, effects = exact_context(member, bridge, leaked_one, tables, reachable, kernel, effect)
        exact_joint = FrozenJoint(kernel)
        for prep, pairs in [('frozen_prefix', sigma), ('witness_0000', (np.diag([1., 0., 0., 0.]),) * 2)]:
            key = basis, prep
            if key not in prepared_cache:
                prepared, controls = {}, {}
                for label, port in ports.items():
                    prepared[label], control = process_states(port, choi[label], LEVELS, pairs)
                    controls[label] = dict(pair_marginal_error=control['marginal_error'],
                                           physical_choi_error=control['physical_choi_error'],
                                           flags={arm: flag_masses(b) for arm, b in zip(ARM_NAMES, prepared[label])})
                rho = np.kron(*pairs)
                # Re-express legacy coordinates before reduction, i.e. carry the
                # rotation continuation along rather than keeping labels fixed.
                in_rotation_coordinates = physical_blocks(G.T @ ports['legacy'], LEVELS, rho)[0]
                error = max(norm(a - b) for a, b in zip(in_rotation_coordinates, prepared['rotation'][0]))
                require(error < EXACT, 'Common physical continuation did not replay its input blocks')
                controls['common_continuation_block_error'] = error
                prepared_cache[key] = prepared, controls, in_rotation_coordinates
            prepared, controls, in_rotation_coordinates = prepared_cache[key]
            result = continuation_comparison(prepared, exact_joint, tables, reachable, effects, in_rotation_coordinates)
            # The normalized physical state is shared, even though the two
            # matched controls are different products in their own conventions.
            rho = np.kron(*pairs)
            result['physical_trace'] = float(np.trace(W @ rho @ W.conj().T).real)
            report.append(dict(context=list(context), preparation=prep, controls=controls, **result))
    pred = 'docs/experiments/BB8_2026-11-24_pre-em-campaign'
    audit = f'{pred}/audit/followup_pipeline.md'
    manifest = f'{pred}/EXPORT_MANIFEST.json'
    history.file(root / audit, load(root / manifest)['files'][audit])
    sources = dict(history.inputs)
    code = ('scripts/diagnose_bb8_leakage_labels.py', 'src/qldpc_study/e7_sampler.py',
            'src/qldpc_study/geometry_risk_archive.py', 'src/qldpc_study/geometry_risk_exact.py',
            'src/qldpc_study/geometry_risk_physics.py', 'src/qldpc_study/window_codec_stable.py',
            'src/qldpc_study/window_interface.py')
    sources.update({p: sha(root / p) for p in (manifest, *code)})
    return dict(kind='BB8_L3_SAME_ENDPOINT_LABEL_DIAGNOSTIC', epsilon=EPSILON, new_shots=0,
                new_propagations=0, new_EM_jobs=0,
                tool_versions=dict(python=sys.version.split()[0], numpy=np.__version__, stim=stim.__version__),
                legacy_counterexample=historical, same_endpoint_checks=invariant_checks, contexts=report,
                source_sha256=sources)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--context', nargs=3, action='append', metavar=('BASIS', 'BRIDGE', 'P1'),
                        help='Restrict the default frozen 12-context grid (repeatable)')
    args = parser.parse_args()
    try:
        contexts = CONTEXTS if args.context is None else tuple((b, h, float(p)) for b, h, p in args.context)
    except ValueError:
        parser.error('P1 must be 0, .5 or 1')
    if not set(contexts) <= set(CONTEXTS) or len(set(contexts)) != len(contexts):
        parser.error('Expected distinct frozen contexts (x/z, dark/randomize, 0/.5/1)')
    print(json.dumps(run_diagnosis(contexts=contexts), indent=2, sort_keys=True, allow_nan=False))


if __name__ == '__main__':
    main()
