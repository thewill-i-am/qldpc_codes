#!/usr/bin/env python3
"""Score the fixed-control Q2 split screens with the frozen E7R/E8V decoder effects.

One numerical role and the archived flag convention only; cannot admit a point.
"""

import json
from pathlib import Path
import resource
import signal
import time
from types import SimpleNamespace

from run_bb8_geometry_risk import ROOT, History, case_definition, code_inputs, prepare
import numpy as np
from qldpc_study.e7_sampler import exact_distribution, load_kernels, noise_characteristic
from qldpc_study.geometry_risk_archive import restore_endpoints
from qldpc_study.geometry_risk_exact import (circuit, decoder_tables, exact_context, joint_rate,
                                             probe_native_decoders, rate_row)
from qldpc_study.geometry_risk_physics import process_states
from qldpc_study.geometry_risk_pipeline import (ARMS, CONTEXTS, DECODERS, EXACT, RATE_ARMS, ROLES, checked,
                                               gate_screen, immutable_json, load, read_checkpoint, require, sha)


OUT = ROOT / 'results/bb8_q2_fixed_395d887'
ROLE = 'time'
ENDPOINT_PINS = {
    (80, 'full'): 'ade715bb5a7d48b0edc23275368291085a81ba71d4ccfcb6d191a0b68070ac85',
    (80, 'no_parasitic'): '4b2394de4b74c4eae06ee22e193035e6d1978b926e37f7efb48ce071cfd78892',
    (120, 'full'): '12c61ca75cb2b9c6794f639c1cac2f139bacaa70fa32fd25e68c8a9a5fdd58d8',
    (120, 'no_parasitic'): 'c92b8e04419a288499cc13da8fe8c3857770723ff610907b8487a3e51f2307bd',
}


def reference(path):
    return dict(path=path.relative_to(ROOT).as_posix(), sha256=sha(path))


def inputs():
    h = History(ROOT)
    w, _ = h.waveform()
    decoders, contexts = h.decoder_sources(), h.context_sources(joint=True)
    nominal = {key: value for key, value in h.nominal_sources().items() if key[1] == ROLE}
    cases = {100: restore_endpoints({k: v[0] for k, v in nominal.items()}, w, h.C,
                                    archive_rows={k: v[2] for k, v in nominal.items()})}
    refs = {100: {a: reference(nominal[a, ROLE][0]) for a in ARMS}}
    for d in (80, 120):
        matrix = ROOT / f'docs/experiments/E9S_2026-11-27_spacing-em/d{d}/dan_{d}.json'
        _, meta, new_history, new_wave, *_ = prepare(SimpleNamespace(matrix=matrix, nominal_replay=False, em_variant='primary'))
        require(new_wave == w, 'Fixed waveform differs by spacing')
        case = case_definition(meta, new_history)
        paths, refs[d] = {}, {}
        vectors = []
        for arm in ARMS:
            run = OUT / f'd{d}-{arm}-{ROLE}-split-screen'
            pin = ENDPOINT_PINS[d, arm]
            cp = checked(run / 'checkpoint.json', pin)
            plan = load(run / 'attempt-01/plan.json')
            require(plan['case'] == case and (plan['arm'], plan['role']) == (arm, ROLE)
                    and plan['kind'] == 'q2-local-fixed-control-split-only-diagnostic-v1', 'Wrong diagnostic endpoint binding')
            result = read_checkpoint(run, plan)
            require(result.get('status') == 'COMPLETE_ONE_ROLE_GATE_DIAGNOSTIC'
                    and result['interface']['status'] == 'LOCAL_CODEC_CHECKS_PASS_ONLY', 'Unverified physical endpoint')
            paths[arm, ROLE] = run / result['endpoint']
            refs[d][arm] = dict(checkpoint=reference(cp), endpoint=reference(paths[arm, ROLE]))
            with np.load(paths[arm, ROLE], allow_pickle=False) as ep:
                vectors.append(ep['embedding'])
        require(np.array_equal(*vectors), 'Arms do not share the same prepared embedding')
        cases[d] = restore_endpoints(paths, w, h.C)
    return h, cases, refs, decoders, contexts


def direct_joint(state, kernels, characteristics):
    joint = np.zeros(1 << 18)
    total = 0.
    for rho, kernel, chi in zip(state, kernels, characteristics, strict=True):
        mass = float(np.trace(rho).real)
        require(mass >= -EXACT, 'Negative sector mass')
        if mass > 0:
            joint += mass * exact_distribution(kernel, rho / mass, chi)
            total += mass
    require(abs(total - 1) < 1e-9, 'Missing sector weight')
    return joint / total


def score():
    h, cases, endpoint_refs, decoder_paths, sources = inputs()
    circuits = {b: circuit(ROOT, b) for b in ('x', 'z')}
    tables = {b: decoder_tables(c, decoder_paths[b])[:2] for b, c in circuits.items()}
    contract = load(ROOT / 'reference/bb8-baseline/qualification/decoders.json')
    probes = {b: probe_native_decoders(c, contract, *tables[b]) for b, c in circuits.items()}
    records = {d: [] for d in cases}
    gates = {d: {a: gate_screen(c[a, ROLE][2]['metrics']) for a in ARMS} for d, c in cases.items()}
    errors = dict(anchor=0., ideal=0., prepared_marginals=0., state_to_choi=0., direct_joint=0.)
    checked_joints = 0
    for ctx in CONTEXTS:
        basis, response, leaked_one = ctx
        table, reached = tables[basis]
        kernel_file, effect_file = sources[ctx][:2]
        prep, ideal, effects = exact_context(circuits[basis], response, leaked_one, table, reached, kernel_file, effect_file)
        old = next(x for x in h.e8_review['contexts'] if tuple(x['job'][k] for k in ('basis', 'bridge', 'leaked_one')) == ctx)
        anchor = {(r['scale'], r['arm']): r for r in old['grid_rates'] if r['role'] == ROLE}
        direct = response == 'dark' and leaked_one == 0.
        if direct:
            with np.load(kernel_file, allow_pickle=False) as arrays:
                kernels = load_kernels(arrays)
            chi = [noise_characteristic(k, k['converter_masks']) for k in kernels]
        rows = {}
        for d, ep in cases.items():
            states = {'ideal': ideal}
            for arm in ARMS:
                port, blocks, _, _ = ep[arm, ROLE]
                (full, matched), review = process_states(port, blocks, ROLES[ROLE][0], prep)
                errors['prepared_marginals'] = max(errors['prepared_marginals'], review['marginal_error'])
                errors['state_to_choi'] = max(errors['state_to_choi'], review['physical_choi_error'])
                states.update({arm: full, 'independent_'+arm: matched})
            joints = {a: direct_joint(v, kernels, chi) for a, v in states.items()} if direct else {}
            rows[d] = {dec: rate_row(ctx, dec, states, effects) for dec in DECODERS}
            for dec, row in rows[d].items():
                errors['ideal'] = max(errors['ideal'], abs(row['ideal'] - old['exact_baselines'][dec]))
                if d == 100:
                    for a in ARMS:
                        i = float(a == 'full')
                        for label, archived in ((a, 'correlated'), ('independent_'+a, 'matched_independent')):
                            errors['anchor'] = max(errors['anchor'], abs(row[label] - anchor[i, archived][dec]))
                for a, joint in joints.items():
                    errors['direct_joint'] = max(errors['direct_joint'], abs(joint_rate(joint, table[dec], reached) - row[a]))
                    checked_joints += 1
        for d in cases:
            for dec, row in rows[d].items():
                row['ratios_to_100_um'] = {a: row[a]/rows[100][dec][a] for a in RATE_ARMS if rows[100][dec][a] > 0}
                records[d].append(row)
    require(max(errors.values()) < EXACT and checked_joints == 60, f'Independent risk readback failed: {errors}')
    return dict(kind='bb8-q2-single-role-split-only-exact-rate-diagnostic-v1', disposition='DIAGNOSTIC_ONLY', role=ROLE,
                scope='Conditional on the archived dressed flag convention, the fixed waveform and one numerical role.',
                missing=['qualified gates', 'independent time and basis endpoints', 'EM comparison margins',
                         'off-anchor leakage/readout robustness', '160 um primary'],
                endpoints=endpoint_refs, code={**code_inputs(), str(Path(__file__).relative_to(ROOT)): sha(__file__)},
                archived_inputs=h.inputs, gates=gates, rates=records, checks=errors, direct_joint_score_checks=checked_joints,
                probes=probes, admitted_tested_spacings_um=[], safe_spacing_um=None,
                distance_factor_two_threshold_um=None, new_dynamics_jobs=0, new_sampling_shots=0)


def main():
    cap = 4*1024**3
    _, hard = resource.getrlimit(resource.RLIMIT_AS)
    cap = min(cap, hard) if hard >= 0 else cap
    resource.setrlimit(resource.RLIMIT_AS, (cap, cap))

    def deadline(*_):
        raise TimeoutError('Exact diagnostic exceeded 240 s')

    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(240)
    started = time.monotonic()
    result = score()
    out = OUT / 'single-role-exact-risk-80-100-120.json'
    immutable_json(out, {**result, 'inference': 'EXACT_FINITE_MODEL_NO_MONTE_CARLO'})
    print(json.dumps(dict(result=reference(out), wall_seconds=time.monotonic()-started,
                          checks=result['checks'], contexts_per_spacing={d: len(rows) for d, rows in result['rates'].items()}),
                     indent=2))


if __name__ == '__main__':
    main()
