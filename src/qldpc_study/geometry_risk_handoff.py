"""Project primary BP+OSD rows from a verified, both-decoder evaluation."""

from pathlib import Path

from .geometry_risk_em import require_same_distance_variant
from .geometry_risk_pipeline import (ARMS, CONTEXTS, DECODERS, ROLES, checked, checkpoint, exclusive,
                                     load, number, point_decision, read_checkpoint, require,
                                     required_em_comparisons, sha, signature, within)

CAMPAIGN = Path('results/bb8_geometry_risk')
CONFIGS = ('configs/e9_spacing_study.json', 'configs/bb8_spacing_handoff.schema.json')
RISK_ARMS = ('full', 'independent_full', 'no_parasitic', 'independent_no_parasitic')
GATE_FIELDS = ('average_target_overlap', 'average_final_leakage', 'worst_final_leakage')
KIND = 'BB8_PRIMARY_EXACT_EVALUATION_V1'


def artifact(root, path):
    path = within(root, path)
    return dict(path=path.relative_to(root).as_posix(), sha256=sha(path))


def resolve_artifact(root, ref):
    rel = Path(ref['path'])
    require(not rel.is_absolute() and '..' not in rel.parts, f'Noncanonical artifact path: {rel}')
    return checked(within(root, rel), ref['sha256'])


def record_signature(record):
    return signature(dict(record, risk=None))


def combine(primary, comparisons, spacing):
    """Use committed exact role reports; missing EM evidence never supplies a zero margin."""
    reports = (primary, *comparisons.values())
    require(all(p['estimator'] == 'EXACT_FINITE_MODEL' and p['new_sampling_shots'] == 0 for p in reports),
            'Expected exact, unsampled checkpoint reports')
    gate = all(p['gate_numerical_checks']['passed'] is True and all(g['passed'] is True for g in p['gates'].values()) for p in reports)
    interface = all(p['decision']['interface_pass'] is True for p in reports)
    numerical = all(r['absolute_rate_variation'] <= 2e-4
                    and r['time_contrast_variation'] + r['basis_contrast_variation'] <= 4e-5
                    for p in comparisons.values() for r in p['decision']['comparisons'])
    decision = point_decision(*(primary['rates'][r] for r in ROLES),
                              {label: p['rates']['reference'] for label, p in comparisons.items()},
                              required_em=required_em_comparisons(spacing), em_provenance_pass=True,
                              gate_pass=gate, interface_pass=interface and numerical)
    return dict(primary, decision=decision)


def commit_evaluation(root, ledger, primary_ref, comparison_refs, report):
    spec = dict(kind=KIND, primary=primary_ref, em_comparisons=comparison_refs)
    stage = ledger / 'evaluations' / signature(spec)
    with exclusive(stage):
        prior = read_checkpoint(stage, spec)
        if prior is None:
            checkpoint(stage, spec, report)
        else:
            require(prior == report, 'Immutable evaluation changed')
    return artifact(root, stage / 'checkpoint.json')


def _verify_exact(root, ledger, ref, variant, spacing, seen):
    path = resolve_artifact(root, ref)
    spec = load(path)['definition']
    case = spec['case']; meta = case['matrix']
    require(case['mode'] == 'geometry_case' and meta['spacing_um'] == spacing and meta['em_variant'] == variant
            and meta['em_status'] == 'EXTRACTED' and meta['is_accepted_nominal'] is False,
            'Exact checkpoint is not the expected extracted geometry/variant')
    case_dir = ledger / 'cases' / signature(case)
    require(path == case_dir / 'exact/checkpoint.json', 'Exact checkpoint is not in its canonical campaign path')
    require(set(case['config_sha256']) == set(CONFIGS), 'Exact checkpoint is missing fixed configuration bindings')
    required_code = {'scripts/run_bb8_geometry_risk.py', 'scripts/render_bb8_spacing_results.py',
                     'src/qldpc_study/geometry_risk_pipeline.py', 'src/qldpc_study/geometry_risk_handoff.py'}
    require(required_code <= case['code'].keys(), 'Exact checkpoint is missing pipeline code bindings')
    for files in (case['config_sha256'], case['code'], case['sources']):
        for name, digest in files.items():
            key = (name, digest)
            if key not in seen:
                resolve_artifact(root, dict(path=name, sha256=digest))
                seen.add(key)
    source = Path(meta['path'])
    require(source.is_absolute(), 'Exact checkpoint did not bind the original matrix file')
    source = checked(within(root, source), meta['sha256'])
    record = load(source)
    require(record['risk'] is None and record['spacing_um'] == spacing and record_signature(record) == meta['record_sha256'],
            'Exact checkpoint does not bind to the qualified C record')
    raw = record['provenance']['raw_result']; solver = record['solver']['configuration']
    require(raw['sha256'] == meta['raw_result_sha256'] and solver['sha256'] == meta['solver_configuration_sha256']
            and all(case['sources'].get(a['path']) == a['sha256'] for a in (raw, solver)),
            'Actual EM raw-result or solver configuration binding disagrees')
    require(set(spec['endpoints']) == {f'{a}/{r}' for a in ARMS for r in ROLES}, 'Exact checkpoint lacks complete endpoint bindings')
    for arm in ARMS:
        for role in ROLES:
            directory = case_dir / arm / role
            sealed = load(directory / 'checkpoint.json')
            require(sealed['definition'] == dict(case=case, arm=arm, role=role)
                    and signature(sealed['payload']) == sealed['payload_sha256'], 'Invalid committed physical endpoint')
            endpoint = sealed['payload']['endpoint']
            require(sealed['payload']['status'] == 'PASS_PHYSICAL_EXECUTION_ONLY'
                    and sealed['artifacts'][endpoint] == spec['endpoints'][f'{arm}/{role}'],
                    'Exact and physical endpoint checkpoint bindings disagree')
            # Workers' committed endpoint bytes are checked by --evaluate. The
            # renderer reads their seals, not the potentially bulky states.
    return read_checkpoint(path.parent, spec), case, record


def _project(report, evidence):
    decision = report['decision']
    margins = {(x['basis'], x['bridge'], x['leaked_one'], x['decoder']): x for x in decision['comparisons']}
    rates = {(x['basis'], x['bridge'], x['leaked_one'], x['decoder']): x for x in report['rates']['reference']}
    require(set(margins) == set(rates) == {(*c, d) for c in CONTEXTS for d in DECODERS}, 'Incomplete handoff grid')
    contexts = {}
    for basis, bridge, p in CONTEXTS:
        key = (basis, bridge, p, 'BP_OSD')
        check = margins[key]; totals = check['observed_rate_margins']
        contexts[f'{basis}/{bridge}/{p:g}'] = dict(
            rates={arm: rates[key][arm] for arm in RISK_ARMS},
            rate_margins=None if totals is None else {arm: totals[arm] for arm in RISK_ARMS},
            delta_margins={'EM': check['observed_em_margin'],
                           'dynamics': check['time_contrast_variation'] + check['basis_contrast_variation']})
    duration = report['duration_ns']
    require(number(duration) and duration > 0, 'Missing exact fixed-control duration')
    gates = {a: {k: report['gates'][f'{a}/reference']['metrics'][k] for k in GATE_FIELDS} | {'duration_ns': duration} for a in ARMS}
    return dict(control_policy='FIXED_NOMINAL_PHYSICAL_WAVEFORMS', estimator='EXACT_FINITE_MODEL',
                checks=dict(waveforms_and_baseline=True, geometry_coupling=True,
                            interface_and_marginals=decision['interface_pass'],
                            absolute_rate_numerics=all(x['absolute_rate_budget_pass'] for x in margins.values()),
                            both_decoders_admitted=decision['admitted']),
                evidence=[evidence], gates=gates, contexts=contexts)


def risk_from_evaluation(root, record, evidence):
    """Verify the sealed evaluation and reconstruct its projection, without scientific execution."""
    spacing = record['spacing_um']
    require(spacing in (80, 120, 160) and record['status'] == 'EXTRACTED', 'Risk export needs an extracted primary nonnominal record')
    path = resolve_artifact(root, evidence)
    parts = path.relative_to(root).parts
    require(len(parts) == 6 and parts[:2] == CAMPAIGN.parts and parts[3] == 'evaluations',
            'Expected a committed campaign evaluation reference')
    ledger = path.parents[2]
    spec = load(path)['definition']
    require(spec['kind'] == KIND and path == ledger / 'evaluations' / signature(spec) / 'checkpoint.json',
            'Not an immutable pipeline evaluation checkpoint')
    committed = read_checkpoint(path.parent, spec)
    seen = set()
    primary, case, qualified = _verify_exact(root, ledger, spec['primary'], 'primary', spacing, seen)
    require(record_signature(qualified) == record_signature(record), 'Exported record differs from the qualified primary record')
    labels = spec['em_comparisons']
    require(set(labels) <= set(required_em_comparisons(spacing)), 'Evaluation contains an unregistered EM variant')
    comparisons = {}
    raw = {case['matrix']['raw_result_sha256']}
    for label, ref in labels.items():
        other, other_case, other_record = _verify_exact(root, ledger, ref, label, spacing, seen)
        raw_digest = other_case['matrix']['raw_result_sha256']
        require(raw_digest not in raw and other_record['geometry'] == qualified['geometry'], 'Non-distinct EM extraction or different geometry')
        require_same_distance_variant(root, qualified, other_record, label)
        raw.add(raw_digest)
        require(other['duration_ns'] == primary['duration_ns'], 'EM comparison uses different control duration')
        comparisons[label] = other
    require(combine(primary, comparisons, spacing) == committed, 'Committed evaluation disagrees with its referenced exact checkpoints')
    return _project(committed, evidence)
