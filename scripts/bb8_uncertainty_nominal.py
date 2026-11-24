#!/usr/bin/env python3
"""Build the Agent 7 nominal uncertainty ledger using saved BB8 arrays only."""

import argparse
from importlib.metadata import version
import os
from pathlib import Path
import resource
import signal
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS', 'BLIS_NUM_THREADS'):
    os.environ[name] = '1'

import numpy as np

from qldpc_study.geometry_risk_archive import History, restore_endpoints
from qldpc_study.geometry_risk_exact import circuit, decoder_tables, exact_context, joint_rate, rate_row
from qldpc_study.geometry_risk_physics import process_states
from qldpc_study.geometry_risk_pipeline import ARMS, CONTEXTS, DECODERS, EXACT, ROLES, immutable_json, require, sha
from qldpc_study.leakage_uncertainty import ANCHOR_METRICS, build_ledger, cq_trace_distance, operational_bound
from qldpc_study.window_interface import FLAGS, apply_channels, density, split_density

EXPERIMENTS = ROOT / 'docs/experiments'
PREDECESSOR = EXPERIMENTS / 'BB8_2026-11-24_pre-em-campaign'
CAMPAIGN = EXPERIMENTS / 'BB8_2026-11-24_leakage-transport'
SECONDS = 115
ADDRESS_SPACE = 4 * 2**30


def archived_pair(choi, sigma):
    full = apply_channels(choi, np.kron(*sigma))
    a = density(full).reshape(9, 9, 9, 9)
    product = split_density(np.kron(np.trace(a, axis1=1, axis2=3), np.trace(a, axis1=0, axis2=2)))
    return full, product


def analyze():
    h = History(ROOT)
    previous = h.document(PREDECESSOR / 'EXPORT_MANIFEST.json')
    cert_path = PREDECESSOR / 'pipeline/nominal_frame_certificate.json'
    cert = h.document(cert_path, previous['files'][cert_path.relative_to(ROOT).as_posix()])
    h.document(CAMPAIGN / 'registration.json')
    h.document(CAMPAIGN / 'uncertainty/registration.json')
    frozen, _ = h.waveform()
    sources = h.nominal_sources()
    restored = restore_endpoints({key: item[0] for key, item in sources.items()}, frozen, h.C,
                                 archive_rows={key: item[2] for key, item in sources.items()})
    registered = {}
    for key, (_, path, _) in sources.items():
        with np.load(path, allow_pickle=False) as saved:
            registered[key] = [saved['J_' + ''.join(map(str, f))] for f in FLAGS]
    paths, contexts = h.decoder_sources(), h.context_sources(joint=True)
    circuits = {b: circuit(ROOT, b) for b in paths}
    built = {b: decoder_tables(circuits[b], path)[:2] for b, path in paths.items()}
    rates = {k: [] for k in ROLES}
    archive_errors = dict.fromkeys(ANCHOR_METRICS, 0.)
    operational = []
    by_basis = {}
    for context in CONTEXTS:
        basis, bridge, leaked_one = context
        table, reachable = built[basis]
        kernel, effect_file, joint_file = contexts[context]
        sigma, ideal, effects = exact_context(circuits[basis], bridge, leaked_one, table, reachable, kernel, effect_file)
        ref_row = next(row for row in h.e8_review['contexts'] if tuple(row['job'][k] for k in ('basis', 'bridge', 'leaked_one')) == context)
        expected = {(x['scale'], x['role'], x['arm']): x for x in ref_row['grid_rates']}
        # Preparation is a property of the prefix, not the six continuations.
        # Reuse only after checking the rebuilt insertion preparation exactly.
        if basis not in by_basis:
            bundles = {}
            for key, (port, choi, _, _) in restored.items():
                levels = ROLES[key[1]][0]
                actual = process_states(port, choi, levels, sigma)[0]
                comparison = archived_pair(registered[key], sigma)
                for metric, a, b in zip(('full_cq', 'matched_cq'), actual, comparison, strict=True):
                    archive_errors[metric] = max(archive_errors[metric], cq_trace_distance(a, b))
                bundles[key] = actual
            by_basis[basis] = sigma, bundles
        old_sigma, bundles = by_basis[basis]
        require(all(np.array_equal(x, y) for x, y in zip(sigma, old_sigma, strict=True)), 'Preparation differs within basis')
        local_rates = {}
        with np.load(joint_file, allow_pickle=False) as joints:
            archive_joints = {label: joints['joint_' + label] for arm in ARMS for label in (arm, 'independent_' + arm)}
            for role in ROLES:
                states = {'ideal': ideal}
                for arm in ARMS:
                    states[arm], states['independent_' + arm] = bundles[arm, role]
                for decoder in DECODERS:
                    row = rate_row(context, decoder, states, effects)
                    rates[role].append(row)
                    local_rates[role, decoder] = row
                    archive_errors['failure_rate'] = max(archive_errors['failure_rate'], abs(row['ideal'] - ref_row['exact_baselines'][decoder]))
                    for arm in ARMS:
                        scale = float(arm == 'full')
                        labels = arm, 'independent_' + arm
                        reference_rates = [expected[scale, role, name][decoder] for name in ('correlated', 'matched_independent')]
                        for label, p in zip(labels, reference_rates, strict=True):
                            archive_errors['failure_rate'] = max(archive_errors['failure_rate'], abs(row[label] - p))
                        if role == 'reference':
                            archived_rates = [joint_rate(archive_joints[label], table[decoder], reachable) for label in labels]
                            archive_errors['failure_rate'] = max(archive_errors['failure_rate'], *(abs(row[k] - p) for k, p in zip(labels, archived_rates, strict=True)))
                        else:
                            archived_rates = reference_rates
                        contrast_error = abs((row[labels[0]] - row[labels[1]]) - (archived_rates[0] - archived_rates[1]))
                        archive_errors['signed_contrast'] = max(archive_errors['signed_contrast'], contrast_error)
        for arm in ARMS:
            contrast = 'full_minus_matched' if arm == 'full' else 'no_parasitic_minus_matched'
            for label, left, right in (('time', 'time', 'reference'), ('basis', 'time', 'basis')):
                ref, pref = bundles[arm, left]
                alt, palt = bundles[arm, right]
                bounds = operational_bound(ref, alt, aligned=True, reference_matched=pref, candidate_matched=palt)
                checks = {d: local_rates[right, d][contrast] - local_rates[left, d][contrast] for d in DECODERS}
                require(max(map(abs, checks.values())) <= bounds['fixed_effect_state_upper'] + EXACT,
                        'Archived decoder rates violate fixed-effect CQ bound')
                operational.append(dict(context=context, arm=arm, source=left, target=right, kind=label,
                                        bound=bounds, observed_signed_shift_by_decoder=checks))
            # Freeze states and change only the decoder; not a transport margin.
            ref, pref = bundles[arm, 'reference']
            swap = operational_bound(ref, ref, aligned=True, reference_matched=pref, candidate_matched=pref,
                                     reference_effect=effects['BP_OSD'], candidate_effect=effects['BP_LSD'])
            operational.append(dict(context=context, arm=arm, kind='decoder_swap',
                                    bound=swap['decoder_effect'], observed_signed_shift=swap['total_signed_shift']))

    require(max(archive_errors.values()) < EXACT, 'Nominal archive replay failed')
    ledger = build_ledger(rates, spacing_um=100, anchor_errors=archive_errors)
    groups = {}
    for basis in ('x', 'z'):
        for decoder in DECODERS:
            rows = [r for r in ledger['rows'] if (r['basis'], r['decoder']) == (basis, decoder)]
            groups[f'{basis}/{decoder}'] = {
                'reference_contrast_ranges': {k: [min(values), max(values)]
                    for k in rows[0]['reference_contrasts']
                    for values in [[r['reference_contrasts'][k] for r in rows]]},
                'historical_e8_numerically_resolved_counts': {k: sum(
                    r['historical_e8_resolution'][k] == 'WORKING_NUMERICALLY_RESOLVED' for r in rows)
                    for k in rows[0]['reference_contrasts']},
            }
    mission = dict(exact_rates=5 * sum(map(len, rates.values())), saved_endpoints=len(sources),
                   new_dynamics_jobs=0, new_EM_jobs=0, new_sampling_shots=0, numerical_threads=1,
                   wall_cap_seconds=SECONDS, address_space_cap_bytes=ADDRESS_SPACE)
    src = [Path(__file__), ROOT / 'src/qldpc_study/leakage_uncertainty.py']
    return dict(ledger=ledger, operational_comparisons=operational, summary=groups, execution=mission,
                predecessor_decision=cert['decision'], archive_inputs_sha256=h.inputs,
                analysis_source_sha256={p.relative_to(ROOT).as_posix(): sha(p) for p in src},
                versions=dict(python=sys.version.split()[0], **{p: version(p) for p in ('numpy', 'scipy', 'stim', 'qldpc')}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True, help='New immutable JSON file, or verify an identical existing file')
    args = parser.parse_args()
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    cap = min(n for n in (ADDRESS_SPACE, soft, hard) if n != resource.RLIM_INFINITY)
    resource.setrlimit(resource.RLIMIT_AS, (cap, hard))
    signal.alarm(SECONDS)
    report = analyze()
    immutable_json(args.output, report)
    signal.alarm(0)
    print(f"{report['ledger']['scope']}: {report['ledger']['anchor']['status']}; {args.output}")


if __name__ == '__main__':
    main()
