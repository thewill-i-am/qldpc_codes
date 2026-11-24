"""Verify the compact pre-EM campaign export without replaying raw archives."""

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
CAMPAIGN = ROOT / 'docs/experiments/BB8_2026-11-24_pre-em-campaign'
MANIFEST = CAMPAIGN / 'EXPORT_MANIFEST.json'
SCRIPT_NAMES = (
    'audit_bb8_pre_em_evidence', 'bb8_archived_em_sensitivity', 'bb8_archived_h12_followup',
    'bb8_archived_h12_followup_review', 'bb8_decoder_robustness', 'bb8_extended_coupling_preflight',
    'bb8_geometry_risk_worker', 'render_bb8_spacing_results', 'run_bb8_geometry_risk',
    'verify_bb8_pre_em_campaign',
)
TEST_NAMES = (
    'bb8_archived_em_sensitivity', 'bb8_decoder_robustness', 'bb8_extended_coupling_preflight',
    'bb8_pre_em_audit', 'bb8_spacing_handoff', 'geometry_risk_pipeline',
)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def seal(ledger):
    paths = list(CAMPAIGN.rglob('*')) + [ROOT / 'configs/bb8_spacing_handoff.schema.json']
    paths.extend(ROOT / f'scripts/{name}.py' for name in SCRIPT_NAMES)
    paths.extend(ROOT / f'tests/test_{name}.py' for name in TEST_NAMES)
    paths.extend((ROOT / 'src/qldpc_study').glob('geometry_risk_*.py'))
    paths.extend(ROOT / name for name in ledger['authority'].values() if not urlsplit(name).scheme)
    return {p.relative_to(ROOT).as_posix(): digest(p) for p in sorted(set(paths)) if p != MANIFEST and not p.is_dir()}


def links(*, publishing=False):
    count = 0
    for page in CAMPAIGN.rglob('*.md'):
        text = page.read_text(encoding='utf-8')
        prose = re.sub(r'```.*?```|`[^`\n]*`', '', text, flags=re.S)
        for link in re.findall(r'\]\(([^)]+)\)', prose):
            parsed = urlsplit(link)
            if not parsed.scheme and parsed.path:
                target = (page.parent / unquote(parsed.path)).resolve()
                require(target.exists() or (publishing and target == MANIFEST), f'Broken link: {page.name}: {link}')
                count += 1
    return count


def checks(ledger):
    require([row['agent'] for row in ledger['workstreams']] == list(range(8)), 'Incomplete workstream ledger')
    for row in ledger['workstreams']:
        require((CAMPAIGN / row['artifact']).is_file(), f'Missing {row["name"]} artifact')
    grid = read(CAMPAIGN / 'decoder/decoder_robustness.json')
    require(grid['status'] == 'PASS_E8V_RECONTRACTION_AND_REPLAY' and grid['factor_two_classification_disagreements'] == 0,
            'Decoder audit failed')
    with (CAMPAIGN / 'decoder/paired_counts.csv').open(newline='', encoding='utf-8') as stream:
        paired = list(csv.DictReader(stream))
    require(len(paired) == 52, 'Expected 52 original paired arms')
    cert = read(CAMPAIGN / 'pipeline/nominal_frame_certificate.json')
    require(cert['decision'] == 'DIAGNOSTIC_ONLY' and cert['endpoints_independently_recomputed'] == 6
            and cert['archive_comparison']['rate_error'] < 1e-10 and cert['archive_comparison']['joint_error'] < 1e-10
            and not cert['em_precision_evidence_complete'], 'Nominal readback or scope mismatch')
    for name, expected in cert['config_sha256'].items():
        require(digest(ROOT / name) == expected, f'Nominal certificate configuration changed: {name}')
    prefix = CAMPAIGN / 'em_sensitivity/h12_full_h_followup'
    h12 = read(prefix / 'review.json')
    require(h12['registration_sha256'] == digest(prefix / 'registration.json') and h12['status'] == 'PREFIX_ONLY'
            and h12['execution']['returncode'] == 0, 'h12 registration or admitted prefix mismatch')
    spacing = read(CAMPAIGN / 'spacing/spacing_results.json')
    for key, expected in [('admitted_tested_spacings_um', []), ('safe_spacing_um', None), ('distance_factor_two_threshold_um', None)]:
        require(ledger[key] == spacing[key] == expected, f'Spacing scope mismatch: {key}')
    require(ledger['compute']['new_palace_jobs'] == ledger['compute']['new_monte_carlo_shots'] == 0,
            'Unexpected extraction or sampling in compact execution ledger')
    require(ledger['authority']['literature_primary'] in (CAMPAIGN / 'literature/README.md').read_text(encoding='utf-8'),
            'Literature has no link to supplied version')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--publish', action='store_true', help='Create the write-once compact manifest')
    args = parser.parse_args()
    ledger = read(CAMPAIGN / 'execution_ledger.json')
    checks(ledger)
    count = links(publishing=args.publish)
    files = seal(ledger)
    meta = dict(campaign_id=ledger['campaign_id'], base_commit=ledger['base_commit'],
                scope='COMPACT_PRE_EM_PACKET_ONLY', files=files)
    if args.publish:
        with MANIFEST.open('x', encoding='utf-8') as stream:
            json.dump(meta, stream, indent=2, sort_keys=True)
            stream.write('\n')
    verified = read(MANIFEST)
    difference = sorted(k for k in files.keys() | verified['files'].keys() if files.get(k) != verified['files'].get(k))
    require(verified == meta, f'Campaign manifest mismatch: {difference}')
    print(json.dumps(dict(status='PASS_COMPACT_PRE_EM_CONSISTENCY', hashed_files=len(files),
                          local_links=count, spacing_admitted=False, raw_replay=False), indent=2))


if __name__ == '__main__':
    main()
