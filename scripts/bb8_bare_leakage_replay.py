#!/usr/bin/env python3
"""Replay all six saved BB8 endpoints with the bare occupation instrument."""

from importlib.metadata import version
import json
import os
from pathlib import Path
import resource
import sys
import time


ROOT = Path(__file__).resolve().parents[1]
REGISTRATION = ROOT / 'docs/experiments/BB8_2026-11-24_leakage-transport/observables/registration.json'
KINDS = ('dressed', 'bare_archived_live_phase', 'bare_identity_live_phase')
THREAD_VARS = ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS',
               'BLIS_NUM_THREADS', 'NUMBA_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS')


def replay():
    import numpy as np

    from qldpc_study.geometry_risk_archive import History
    from qldpc_study.geometry_risk_exact import circuit, decoder_tables, exact_context, rate_row
    from qldpc_study.geometry_risk_physics import frame_from_waveform, make_model, process
    from qldpc_study.geometry_risk_pipeline import ARMS, CONTEXTS, DECODERS, EXACT, GUARD, NOMINAL, RATE_ARMS, ROLES, require, sha
    from qldpc_study.leakage_observables import (archived_live_phases, bare_instrument, flag_effects, matched_pair_reduction,
                                                survival_comparison, track_local_modes)
    from qldpc_study.window_interface import FLAGS, physical_blocks

    h = History(ROOT)
    require(h.inputs[NOMINAL] == json.loads(REGISTRATION.read_text())['inputs']['matrix_sha256'], 'Wrong nominal matrix')
    waveform, _ = h.waveform()
    paths, decoder_sources, context_sources = h.nominal_sources(), h.decoder_sources(), h.context_sources()
    modes, frames = {}, {}
    for L in sorted({L for L, _ in ROLES.values()}):
        model = make_model(h.C, L)
        modes[L] = [m.charge_vectors for m in model.modes]
        frames[L] = frame_from_waveform(waveform, model)
    local_tracking = {L: track_local_modes(modes[min(modes)], M) for L, M in modes.items()}
    endpoints, endpoint_checks = {}, {}
    for (arm, role), (path, saved_process, row) in paths.items():
        L = ROLES[role][0]
        frame = frames[L]
        for key in ('microwave', 'flux', 'frames', 'events', 'physical_duration_ns', 'output_calibration_angles_rad'):
            require(row['best'][key] == waveform[key], f'{arm}/{role}: differing waveform field {key}')
        require(np.array_equal(row['best']['cycles'][0]['frame_offsets_rad'], frame.offsets_rad), 'Differing saved frame offsets')
        phases = archived_live_phases(duration_ns=frame.duration_ns, offsets_rad=frame.offsets_rad,
                                      nominal_f01_GHz=frame.nominal_f01_GHz)
        with np.load(path, allow_pickle=False) as data:
            port, dressed, check, _ = process(data, L, frame)
            W = data['states']
            survival = survival_comparison(W, data['embedding'], L)
        with np.load(saved_process, allow_pickle=False) as saved:
            choi_error = max(float(np.max(abs(J - saved['J_' + ''.join(map(str, f))]))) for J, f in zip(dressed, FLAGS))
        require(choi_error < EXACT, 'Archived dressed Choi did not replay')
        bare_port, bare, bare_check = bare_instrument(W, L, output_phases_rad=phases)
        _, identity, identity_check = bare_instrument(W, L)
        bare_E, dressed_E, identity_E = [flag_effects(J) for J in (bare, dressed, identity)]
        phase_error = max(float(np.linalg.norm(a - b, 2)) for a, b in zip(bare_E, identity_E))
        require(phase_error < EXACT, 'Output phase changed an occupation flag effect')
        sector_rows = []
        for f, A, B in zip(FLAGS, bare_E, dressed_E):
            sector_rows.append(dict(flags=''.join(map(str, f)), bare_mean=float(np.trace(A).real / 16),
                                    dressed_mean=float(np.trace(B).real / 16), input_effect_gap=float(np.linalg.norm(A - B, 2))))
        require(abs(sector_rows[0]['input_effect_gap'] - survival['survival_effect_gap']) < EXACT,
                'Survival comparison disagrees with unflagged Choi effects')
        endpoint_checks[f'{arm}/{role}'] = dict(survival=survival, sectors=sector_rows, nominal_choi_error=choi_error,
            raw_map_error=check['endpoint_readback']['raw_map_error'], fixed_frame_map_error=check['endpoint_readback']['fixed_frame_map_error'],
            dressed=check['channel'], bare_archived_live_phase=bare_check, bare_identity_live_phase=identity_check,
            phase_flag_effect_error=phase_error)
        endpoints[arm, role] = dict(zip(KINDS, ((port, dressed), (bare_port, bare), (W, identity))))

    circuits = {b: circuit(ROOT, b) for b in ('x', 'z')}
    tables = {b: decoder_tables(c, decoder_sources[b])[:2] for b, c in circuits.items()}
    rates = []
    archive_rate_error = 0.
    for basis, bridge, p in CONTEXTS:
        table, reachable = tables[basis]
        sigma, ideal, effects = exact_context(circuits[basis], bridge, p, table, reachable, *context_sources[basis, bridge, p])
        reference = next(r for r in h.e8_review['contexts'] if tuple(r['job'][k] for k in ('basis', 'bridge', 'leaked_one')) == (basis, bridge, p))
        expected = {(s['scale'], s['role'], s['arm']): s for s in reference['grid_rates']}
        for role, (L, _) in ROLES.items():
            states = {kind: {'ideal': ideal} for kind in KINDS}
            for arm in ARMS:
                for kind, (columns, choi) in endpoints[arm, role].items():
                    (corr, matched), check = matched_pair_reduction(choi, sigma)
                    states[kind].update({arm: corr, 'independent_' + arm: matched})
                    # Check on both actual preparations, once per basis; bridge/p are downstream only.
                    if bridge == 'dark' and p == 0:
                        direct, _ = physical_blocks(columns, L, np.kron(*sigma))
                        error = max(float(np.linalg.norm(x - y, 2)) for x, y in zip(corr, direct))
                        mass_error = max(float(abs(sum(np.trace(a) for a in blocks) - 1)) for blocks in (corr, matched))
                        require(max(error, mass_error) < GUARD, 'Physical output or total mass check failed')
                        endpoint_checks[f'{arm}/{role}'][kind][basis] = dict(**check, physical_choi_error=error, total_mass_error=mass_error)
            for d in DECODERS:
                values = {k: rate_row((basis, bridge, p), d, s, effects) for k, s in states.items()}
                old = values['dressed']
                archive_rate_error = max(archive_rate_error, abs(old['ideal'] - reference['exact_baselines'][d]))
                for arm in ARMS:
                    scale = int(arm == 'full')
                    for label, control in ((arm, 'correlated'), ('independent_' + arm, 'matched_independent')):
                        archive_rate_error = max(archive_rate_error, abs(old[label] - expected[scale, role, control][d]))
                cols = (*RATE_ARMS, *(arm + '_minus_matched' for arm in ARMS))
                def delta(a, b):
                    return {key: values[a][key] - values[b][key] for key in cols}
                rates.append(dict(role=role, basis=basis, bridge=bridge, leaked_one=p, decoder=d,
                    **{kind: {col: values[kind][col] for col in cols} for kind in KINDS},
                    bare_minus_dressed=delta('bare_archived_live_phase', 'dressed'),
                    identity_minus_archived_live_phase=delta('bare_identity_live_phase', 'bare_archived_live_phase')))
    require(archive_rate_error < EXACT, 'Archived dressed nominal rates did not replay')
    modules = ('geometry_risk_archive', 'geometry_risk_exact', 'geometry_risk_physics', 'geometry_risk_pipeline', 'hamiltonian',
               'leakage_observables', 'memory_dynamics', 'window_codec_stable', 'window_context', 'window_interface',
               'decoder_domain', 'e7_sampler')
    code = [*(ROOT / 'src/qldpc_study' / (m + '.py') for m in modules), Path(__file__).resolve(), REGISTRATION]
    return dict(status='DIAGNOSTIC_MEASUREMENT_HYPOTHESIS', estimator='EXACT_FINITE_MODEL',
                new_EM_jobs=0, new_dynamics_jobs=0, new_sampling_shots=0, roles=ROLES,
                waveform_sha256=next(iter(frames.values())).waveform_sha256,
                local_tracking=local_tracking, archive_rate_error=archive_rate_error, endpoints=endpoint_checks, rates=rates,
                input_sha256=h.inputs, analysis_sha256={str(p.relative_to(ROOT)): sha(p) for p in code},
                versions={k: version(k) for k in ('numpy', 'scipy', 'stim', 'qldpc')})


def main():
    for var in THREAD_VARS:
        os.environ[var] = '1'
    sys.path.insert(0, str(ROOT / 'src'))
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    cap = 3 * 2**30 if soft == resource.RLIM_INFINITY else min(soft, 3 * 2**30)
    resource.setrlimit(resource.RLIMIT_AS, (cap, hard))
    start = time.monotonic()
    result = replay()
    result['resources'] = dict(numerical_threads=1, address_space_cap_bytes=cap,
        peak_rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, wall_seconds=time.monotonic()-start)
    print(json.dumps(result, allow_nan=False, sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
