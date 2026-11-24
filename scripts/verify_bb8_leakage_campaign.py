"""Publish or verify the compact BB8 Campaign II package, without propagation."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / 'docs/experiments/BB8_2026-11-24_leakage-transport'
PRIOR = ROOT / 'docs/experiments/BB8_2026-11-24_pre-em-campaign/EXPORT_MANIFEST.json'
MANIFEST = PACK / 'EXPORT_MANIFEST.json'
REPLAY = PACK / 'replay_certificate.json'
CHECKPOINTS = {
    'nominal': ('agent8-nominal', 'a5d15b3a3584bce9597a2bbadc490ad14f830d35aff1b2a057ed5e31680b4595'),
    'h12': ('agent8-h12-tail', '68d610bc26acba0dc6ccd0c83c7010e54a320b61c24d6682575a7a102d40a269'),
}
DECODERS = ('BP_OSD', 'BP_LSD')
FRAMED = ('legacy_anchor_codec', 'anchored_completion', 'independent_local_observables')
PROBE = 'local_phase_identity_probe'
TOOLS = ('audit_bb8_transport_campaign', 'audit_bb8_transport_stress', 'bb8_bare_leakage_replay',
         'bb8_h12_tail', 'bb8_h12_tail_readback', 'bb8_recalibrate_audit', 'bb8_recalibrate_h12',
         'bb8_uncertainty_nominal', 'bb8_uncertainty_variants', 'benchmark_bb8_transport_performance',
         'diagnose_bb8_leakage_labels', 'run_bb8_transport_risk', 'verify_bb8_leakage_campaign')
MODULES = ('bb8_recalibration', 'bb8_transport_performance_exact', 'leakage_observables',
           'leakage_risk_integration', 'leakage_transport', 'leakage_uncertainty')
TESTS = ('h12_tail_continuation', 'leakage_diagnosis', 'leakage_observables', 'leakage_transport',
         'leakage_uncertainty', 'recalibration_h12', 'transport_adversarial',
         'transport_performance_exact', 'transport_risk_adapter')


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify_prior():
    paths = load(PRIOR)['files']
    for path, expected in paths.items():
        require(digest(ROOT / path) == expected, f'Predecessor hash mismatch: {path}')
    registration = load(PACK / 'registration.json')
    require(digest(ROOT / 'data/em/bb8_glass_h2_p3_final.json') == registration['nominal_C_sha256'],
            'Nominal Maxwell matrix changed')
    return len(paths)


def compact_replay():
    payloads, sources = {}, {}
    for key, (name, expected) in CHECKPOINTS.items():
        path = ROOT / 'results/bb8_leakage_transport' / name / 'checkpoint.json'
        require(digest(path) == expected, f'Unexpected adapter checkpoint: {path}')
        receipt = load(path)
        data = receipt['payload']
        canonical = json.dumps(data, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
        require(sha256(canonical).hexdigest() == receipt['payload_sha256'], 'Malformed checkpoint payload')
        require(data['decision']['status'] == 'DIAGNOSTIC_ONLY' and data['decision']['admitted'] is False,
                'Unexpected geometry admission in archive-only replay')
        sources[key] = {'path': path.relative_to(ROOT).as_posix(), 'sha256': expected,
                        'payload_sha256': receipt['payload_sha256']}
        payloads[key] = data['findings']

    nominal, h12 = (payloads[k] for k in ('nominal', 'h12'))
    reports = nominal['representations']
    identity = reports['endpoint_checks']
    require(len(identity) == 6 and all(max(v['anchor_identity'].values()) == 0 for v in identity.values()),
            'Nominal anchored port or Choi replay changed')
    require(reports['anchor_identity_exact_event_error'] == 0 and reports['legacy_exact_rate_error'] <= 1e-10,
            'Nominal logical replay exceeded guard')
    rows = []
    for ctx in h12['exact_BB8_risk']['exact_contexts']:
        require(set(ctx['by_role']) == {'time'}, 'h12 numerical-role scope changed')
        table = ctx['by_role']['time']
        require(set(table) == set((*FRAMED, PROBE)), 'Wrong representation family')
        for d in DECODERS:
            values = {name: block['events'][d] for name, block in table.items()}
            require(all(set(arm) == {'full', 'independent_full', 'ideal', 'full_minus_matched'} for arm in values.values()),
                    'h12 diagnostic must not imply a no-parasitic arm')
            observed = {name: arm['full'] - arm['independent_full'] for name, arm in values.items()}
            require(all(observed[k] == v['full_minus_matched'] for k, v in values.items()), 'Stored contrast changed')
            framed = [observed[name] for name in FRAMED]
            rows.append(dict(context=ctx['context'], decoder=d, rates=values, framed_range=[min(framed), max(framed)],
                             phase_probe_straddles=(min(observed.values()) < 0 < max(observed.values()))))
    require(len(rows) == 24 and sum(x['phase_probe_straddles'] for x in rows) == 12
            and all(x['framed_range'][0] > 0 for x in rows), 'Independent phase-qualification counts changed')
    return dict(status='REPRODUCED_NOMINAL_AND_RECORDED_FIXED_H12_DIAGNOSTIC', checkpoints=sources,
                nominal=dict(archive_comparison=nominal['archive_comparison'], archive_rate_entries=288,
                             direct_joint_arm_checks=96, anchored_endpoint_checks=identity,
                             anchored_exact_event_error=reports['anchor_identity_exact_event_error'],
                             adapted_vs_archive_max_rate_error=reports['legacy_exact_rate_error']),
                h12=dict(numerical_role='time', levels=9, step_ns=0.0125, gates=h12['worker_gate_checks'],
                         scope='Same geometry archive, full arm and preparation-matched control only',
                         phase_probe_sign_straddles=12, framed_sign_straddles=0, rows=rows),
                decision=dict(admitted_tested_spacings_um=[], safe_spacing_um=None, distance_factor_two_threshold_um=None))


def save_once(path, contents):
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(contents, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')


def files():
    paths = list(PACK.rglob('*')) + [PRIOR]
    paths += [ROOT / f'scripts/{f}.py' for f in TOOLS]
    paths += [ROOT / f'src/qldpc_study/{f}.py' for f in MODULES]
    paths += [ROOT / f'tests/test_bb8_{f}.py' for f in TESTS]
    return {p.relative_to(ROOT).as_posix(): digest(p) for p in sorted(set(paths))
            if p != MANIFEST and '__pycache__' not in p.parts and not p.is_dir()}


def check_links(*, publishing=False):
    count = 0
    for page in PACK.rglob('*.md'):
        prose = re.sub(r'```.*?```|`[^`\n]*`', '', page.read_text(encoding='utf-8'), flags=re.S)
        for link in re.findall(r'\]\(([^)]+)\)', prose):
            value = urlsplit(link)
            if not value.scheme and value.path:
                path = (page.parent / unquote(value.path)).resolve()
                require(path.exists() or (publishing and path == MANIFEST), f'Broken link in {page}: {link}')
                count += 1
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--publish', action='store_true', help='Extract compact certificate from pinned local checkpoint files and seal it')
    args = parser.parse_args()
    prior_count = verify_prior()
    if args.publish:
        if not REPLAY.exists():
            save_once(REPLAY, compact_replay())
        else:
            require(load(REPLAY) == compact_replay(), 'Existing compact certificate changed')
    link_count = check_links(publishing=args.publish)
    ledger = load(PACK / 'execution_ledger.json')
    require([r['agent'] for r in ledger['workstreams']] == list(range(11)), 'Incomplete ten-agent and coordinator ledger')
    require(ledger['new_Palace_extractions'] == ledger['new_Monte_Carlo_shots'] == 0, 'Out-of-scope computation')
    manifest = dict(scope='CAMPAIGN_II_COMPACT_ONLY', raw_replay_required=False, files=files())
    if args.publish:
        save_once(MANIFEST, manifest)
    require(load(MANIFEST) == manifest, 'Campaign II manifest mismatch')
    print(json.dumps(dict(status='PASS_COMPACT_CAMPAIGN_II', campaign_files=len(manifest['files']),
                          predecessor_files=prior_count, local_links=link_count, admitted_spacings_um=[]), indent=2))


if __name__ == '__main__':
    main()
