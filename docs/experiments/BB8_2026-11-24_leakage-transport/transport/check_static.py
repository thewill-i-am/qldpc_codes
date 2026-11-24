"""Registered static transport audit. Emits JSON on stdout, never edits sources."""

import json
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np
import scipy

from qldpc_study.geometry_risk_archive import History
from qldpc_study.geometry_risk_physics import make_model
from qldpc_study.geometry_risk_pipeline import EXACT, GUARD, ROLES, checked, load, sha
from qldpc_study.leakage_transport import AnchoredTransport, physical_frame, physical_transport
from qldpc_study.window_codec_stable import port_states
from qldpc_study.window_interface import FLAGS, channels


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
THREADS = ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'BLIS_NUM_THREADS', 'NUMEXPR_NUM_THREADS')


def norm(x):
    return float(np.linalg.norm(x, 2))


def archive_replay(h):
    reports = {}
    for (arm, role), (endpoint, process, _) in h.nominal_sources().items():
        levels = ROLES[role][0]
        with np.load(endpoint, allow_pickle=False) as raw:
            W, V, M = [raw[k] for k in ('states', 'embedding', 'computational_map')]
        t = AnchoredTransport(V, levels)
        port, checks = t.port_states(W, M)
        old, _ = port_states(W, V, M, levels)
        framed = V @ M + (W - V @ (V.conj().T @ W))
        blocks, _ = channels(port, levels)
        with np.load(process, allow_pickle=False) as saved:
            port_error = float(np.linalg.norm(port - saved['port_states'])) if 'port_states' in saved else None
            choi_error = max(float(np.max(abs(block - saved['J_' + ''.join(map(str, f))])))
                             for f, block in zip(FLAGS, blocks))
        linear = norm(t.to_bare(framed) - port)
        exact = np.array_equal(old, port)
        if not exact or max(port_error or 0., choi_error, linear) > EXACT:
            raise ValueError(f'Archive replay failed: {arm}/{role}')
        reports[f'{arm}/{role}'] = dict(levels=levels, legacy_array_equal=exact,
            linear_codec_error_2=linear, archived_port_error_F=port_error, archived_max_abs_choi_error=choi_error,
            **checks, endpoint_sha256=h.inputs[str(endpoint.relative_to(ROOT))],
            process_sha256=h.inputs[str(process.relative_to(ROOT))])
    return reports


def compare_path(C, h12, levels):
    anchor = make_model(C, levels)
    archive = anchor.computational_embedding()['embedding']
    nodes = {k: make_model((1-k/4)*C + (k/4)*h12, levels) for k in (1, 2, 3, 4)}
    reports = {}
    for mode in ('bare', 'charge_polar'):
        paths = {}
        for cuts in ((4,), (2, 4), (1, 2, 3, 4)):
            t, tracking = physical_transport(anchor, (nodes[k] for k in cuts), archive, local_alignment=mode)
            paths[len(cuts)] = t, tracking
        # The union of the anchor and all common-coordinate path subspaces
        # contains the support of every path operation minus identity. The
        # shared endpoint alignment cancels out of complement-difference norms.
        full = paths[4][0]
        frames = [physical_frame(nodes[k], anchor, local_alignment=mode)[0].basis for k in (1, 2, 3, 4)]
        thin = np.concatenate([archive, *frames], axis=1)
        Q = np.linalg.qr(thin, mode='reduced')[0]
        complement = Q - archive @ (archive.conj().T @ Q)
        transported = {n: t.from_anchor(complement) for n, (t, _) in paths.items()}
        comparisons = {f'{a}_vs_{b}_steps': norm(transported[a] - transported[b])
                       for a, b in ((1, 2), (2, 4), (1, 4))}
        per_path = {}
        for n, (t, tracking) in paths.items():
            inverse = norm(t.to_anchor(t.from_anchor(Q)) - Q)
            label_residual = norm(t.from_bare(t.legacy.bare) - t.embedding)
            if max(inverse, label_residual) >= GUARD:
                raise ValueError(f'Physical path guard failed: L{levels}/{mode}/{n}')
            per_path[str(n)] = dict(minimum_neighbor_overlap=min(s.diagnostics['minimum_overlap'] for s in t.steps),
                minimum_dressed_label_gap_GHz=min(x['minimum_dressed_label_gap_GHz'] for x in tracking),
                inverse_error_2=inverse, label_residual_2=label_residual,
                holonomy_from_identity_2=norm(t.holonomy - np.eye(16)),
                maximum_step_unitarity_defect=max(s.diagnostics['unitarity_defect'] for s in t.steps))
        reports[mode] = dict(complement_step_operator_differences=comparisons, steps=per_path,
            endpoint_local_singular_values=paths[4][1][-1]['minimum_local_singular_values'],
            endpoint_nominal_dressed_weight=paths[4][1][-1]['minimum_nominal_dressed_weight'],
            endpoint_legacy_label_residual_2=norm(full.embedding - nodes[4].computational_embedding()['embedding']))
    return reports


def main():
    start = time.monotonic()
    if any(os.environ.get(name) != '1' for name in THREADS):
        raise ValueError('All five numerical thread settings must be one')
    reg = load(HERE / 'static_registration.json')
    for key in ('nominal_C', 'h12_C'):
        checked(ROOT / reg[key], reg[key + '_sha256'])
    h = History(ROOT)
    h12 = np.asarray(load(ROOT / reg['h12_C'])['matrix']['C_F'])
    archive = archive_replay(h)
    static = {str(l): compare_path(h.C, h12, l) for l in reg['retained_levels']}
    print(json.dumps(dict(status='PASS_STATIC_DIAGNOSTIC', registration_sha256=sha(HERE / 'static_registration.json'),
        python=sys.version.split()[0], numpy=np.__version__, scipy=scipy.__version__, numerical_threads=1,
        wall_seconds=time.monotonic()-start, peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        sha256={name: sha(ROOT / name) for name in ('src/qldpc_study/leakage_transport.py',
                                                    str(Path(__file__).resolve().relative_to(ROOT)))},
        archived_h2_anchor=archive, h2_to_h12_static_transport=static), indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
