#!/usr/bin/env python3
"""Run BB8 leakage-transport diagnostics alongside the sealed geometry pipeline."""

import argparse
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.dont_write_bytecode = True
for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS', 'BLIS_NUM_THREADS'):
    os.environ[name] = '1'

import numpy as np

from qldpc_study.geometry_risk_handoff import KIND as LEGACY_EVALUATION_KIND, artifact, resolve_artifact
from qldpc_study.geometry_risk_pipeline import (ARMS, EXACT, GUARD, ROLES, checked, checkpoint, exclusive, load,
                                                read_checkpoint, require, sha, signature, within)
from qldpc_study.leakage_risk_integration import (EvidenceKind, coverage, diagnostic_report, endpoint_instruments,
                                                 evaluate_instruments, exact_event_shifts, frozen_contexts, synthetic_fixture)

PREDECESSOR = Path('docs/experiments/BB8_2026-11-24_pre-em-campaign/EXPORT_MANIFEST.json')
PREDECESSOR_SHA = '4e7061607bd9004041e6fdf99951058bfb95eebc2ca121c00f360c591fceca32'
REGISTRATION = Path('docs/experiments/BB8_2026-11-24_leakage-transport/registration.json')
STRICT = 'run_bb8_geometry_risk.py'
LEDGER = ROOT / 'results/bb8_leakage_transport'
TAIL = REGISTRATION.parent / 'em_sensitivity'


def run_sealed(script, *args):
    process = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts' / script), *map(str, args)],
                             cwd=ROOT, capture_output=True, text=True, timeout=120, check=False)
    require(process.returncode == 0, process.stderr.strip() or f'{script} exited {process.returncode}')
    return json.loads(process.stdout)


def predecessor():
    checked(ROOT / PREDECESSOR, PREDECESSOR_SHA)
    # Verify the verifier against the pinned manifest before executing it.
    name = 'verify_bb8_pre_em_campaign.py'
    checked(ROOT / 'scripts' / name, load(ROOT / PREDECESSOR)['files'][f'scripts/{name}'])
    result = run_sealed(name)
    require(result['status'] == 'PASS_COMPACT_PRE_EM_CONSISTENCY' and result['hashed_files'] == 69,
            'Predecessor seal did not verify')
    return result['hashed_files']


def dry_run(args):
    baseline = run_sealed(STRICT, '--dry-run', *strict_matrix_args(args))
    require(baseline['status'] == 'DRY_RUN_ONLY' and baseline['physical_execution_admitted'] is False,
            'Unexpected strict preflight stage')
    return diagnostic_report(EvidenceKind.DAN_PREFLIGHT, dict(
        matrix=baseline['matrix'], case_id=baseline['case_id'], sources=baseline['sources'],
        waveform_sha256=signature(baseline['waveform']), strict_blockers=baseline['blockers'],
        coverage=coverage(baseline['matrix']['spacing_um']), physical_execution_admitted=False))


def strict_matrix_args(args):
    flags = ['--matrix', args.matrix.resolve()] if args.matrix else []
    if args.em_variant != 'primary':
        flags += ['--em-variant', args.em_variant]
    return flags


def nominal_replay(args):
    if args.matrix:
        preflight = dry_run(args)['findings']
        require(preflight['matrix']['is_accepted_nominal'] is True, 'Nominal replay requires the accepted nominal matrix')
    # The compact predecessor certifies this local replay checkpoint by exact
    # bytes. Read it directly; never create or lock a predecessor output stage.
    certificate = load(ROOT / PREDECESSOR.parent / 'pipeline/nominal_frame_certificate.json')
    ref = certificate['checkpoint']
    path = resolve_artifact(ROOT, ref)
    spec = load(path)['definition']
    baseline = read_checkpoint(path.parent, spec)
    expected = {'rate_error', 'joint_error', 'choi_error', 'embedding_error', 'map_error', 'gate_metric_error'}
    errors = baseline['archive_comparison']
    require(baseline['mode'] == 'NOMINAL_STATE_REUSE_AND_EXACT_REPLAY' and baseline['spacing_um'] == 100
            and baseline['flag_codec_transport']['status'] == 'ARCHIVED_NOMINAL_CONVENTION'
            and spec['matrix']['is_accepted_nominal'] is True and certificate['archive_comparison'] == errors
            and set(errors) == expected and all(0 <= error <= EXACT for error in errors.values()),
            'Archived nominal identity regression failed')
    report = dict(archive_comparison=errors, tolerance=EXACT, role_row_counts={k: len(v) for k, v in baseline['rates'].items()},
        nominal_checkpoint=ref, nominal_provenance=spec, nominal_gate_screens=baseline['gates'], coverage=coverage(100),
        scope='Certified nominal readback and all six archived anchored-codec identity checks')
    history, sources = nominal_history()
    endpoints = {key: item[0] for key, item in sources.items()}
    report['representations'] = representation_readback(history, endpoints, sources,
        exact=args.representations, old_rates=baseline['rates'], identity_only=not args.representations)
    if args.representations:
        report['coverage'] = coverage(100, tested_representations=report['representations']['evaluated_representations'])
    return diagnostic_report(EvidenceKind.LEGACY_NOMINAL, report)


def nominal_history():
    from qldpc_study.geometry_risk_archive import History

    history = History(ROOT)
    return history, history.nominal_sources()


def representation_readback(history, endpoints, nominal, *, exact, old_rates=None, identity_only=False, contexts=None):
    from qldpc_study.geometry_risk_physics import frame_from_waveform, make_model, process
    from qldpc_study.leakage_transport import AnchoredTransport
    from qldpc_study.window_interface import FLAGS, channels

    frozen, _ = history.waveform()
    diagnosis, instruments = {}, {}
    levels_used = {ROLES[role][0] for _, role in endpoints}
    frames = {levels: frame_from_waveform(frozen, make_model(history.C, levels)) for levels in levels_used}
    anchor = {}
    for levels in levels_used:
        role = next(k for k, v in ROLES.items() if v[0] == levels)
        with np.load(nominal['full', role][0], allow_pickle=False) as data:
            anchor[levels] = data['embedding']
    for (arm, role), path in endpoints.items():
        levels = ROLES[role][0]
        frame = frames[levels]
        key = f'{arm}/{role}'
        archived = path == nominal[arm, role][0]
        with np.load(path, allow_pickle=False) as data:
            W, V = data['states'], data['embedding']
            old_port, old_choi, report, M = process(data, levels, frame, require_worker_metadata=not archived)
        if archived:
            require(np.array_equal(V, anchor[levels]), f'Nominal common embedding differs: {key}')
            anchored_port, _ = AnchoredTransport(V, levels).port_states(W, M)
            anchored_choi, _ = channels(anchored_port, levels)
            with np.load(nominal[arm, role][1], allow_pickle=False) as saved:
                errors = dict(port=float(np.linalg.norm(anchored_port-old_port, 2)), choi=max(
                    float(np.max(abs(block - saved['J_' + ''.join(map(str, flags))])))
                    for block, flags in zip(anchored_choi, FLAGS)))
            require(max(errors.values()) <= EXACT, f'Nominal identity check failed: {key}')
            diagnosis[key] = dict(archive_identity_errors=errors, endpoint_readback=report['endpoint_readback'])
        if not identity_only:
            fields = {k: getattr(frame, k) for k in ('duration_ns', 'offsets_rad', 'nominal_f01_GHz')}
            instruments[arm, role], checks = endpoint_instruments(W, V, M, anchor[levels], levels, fields)
            diagnosis.setdefault(key, dict(endpoint_readback=report['endpoint_readback'])).update(checks)
    result = dict(endpoint_checks=diagnosis, source_hashes=history.inputs, evaluated_representations=[])
    if exact:
        result.update(score_instruments(history, instruments, old_rates, contexts))
    return result


def score_instruments(history, instruments, old_rates=None, contexts=None):
    rows = evaluate_instruments(frozen_contexts(history) if contexts is None else contexts, instruments)
    names = set.intersection(*(set(group) for group in instruments.values()))
    error = None
    if old_rates is not None:
        indices = {role: {(r['basis'], r['bridge'], r['leaked_one'], r['decoder']): r for r in entries}
                   for role, entries in old_rates.items()}
        error = max(abs(value - indices[role][(*item['context'], decoder)][arm])
            for item in rows for role, reps in item['by_role'].items()
            for decoder in ('BP_OSD', 'BP_LSD') for arm, value in reps['legacy_anchor_codec']['events'][decoder].items()
            if arm in ('ideal', 'full', 'independent_full', 'no_parasitic', 'independent_no_parasitic'))
        require(error <= EXACT, 'Legacy exact rates changed in representation scoring')
    identity_error = None
    if all(np.array_equal(a, b) for group in instruments.values()
           for a, b in zip(group['anchored_completion'], group['legacy_anchor_codec'])):
        identity_error = max(abs(value - reps['legacy_anchor_codec']['events'][name][arm])
            for item in rows for reps in item['by_role'].values()
            for name, values in reps['anchored_completion']['events'].items()
            for arm, value in values.items())
        require(identity_error <= EXACT, 'Identical representations did not replay exact rates')
    return dict(exact_contexts=rows, evaluated_representations=sorted(names), legacy_exact_rate_error=error,
                anchor_identity_exact_event_error=identity_error, source_hashes=history.inputs)


def exact_checkpoint_baseline(args):
    grant = args.grant.resolve()
    grant_digest = sha(grant)
    flags = ['--grant', grant, *strict_matrix_args(args)]
    for item in args.em_comparison:
        label, eq, matrix = item.partition('=')
        require(bool(label and eq and matrix), 'Expected --em-comparison LABEL=PATH')
        flags += ['--em-comparison', f'{label}={Path(matrix).resolve()}']
    baseline = run_sealed(STRICT, '--evaluate', *flags)
    checked(grant, grant_digest)
    require(baseline['new_EM_jobs'] == baseline['new_dynamics_jobs'] == baseline['new_sampling_shots'] == 0
            and baseline['exported_handoff'] is None, 'Unexpected scientific execution or strict export')
    ref = baseline['evaluation_checkpoint']
    path = resolve_artifact(ROOT, ref)
    spec = load(path)['definition']
    payload = read_checkpoint(path.parent, spec)
    checked(path, ref['sha256'])
    require(payload['estimator'] == 'EXACT_FINITE_MODEL' and payload['new_sampling_shots'] == 0,
            'Unexpected checkpoint estimator')
    require(payload['rates'] == baseline['rates'], 'Strict checkpoint and readback rates disagree')
    variants = {}
    if spec.get('kind') == LEGACY_EVALUATION_KIND:
        require(payload['decision'] == baseline['decision'], 'Strict combined checkpoint and decision disagree')
        references = spec['em_comparisons']
        variants = {label: strict_exact_sources(item) for label, item in references.items()}
        primary = strict_exact_sources(spec['primary'])
    else:
        require('case' in spec, 'Missing strict case binding')
        primary = strict_exact_sources(ref)
    require(primary['case_id'] == baseline['case_id'], 'Strict case ID differs on checkpoint readback')
    findings = dict(
        matrix=baseline['matrix'], grant_sha256=grant_digest, strict_evaluation_checkpoint=ref,
        primary=primary, em_variant_sources=variants, strict_baseline_rates=payload['rates'],
        legacy_flag_status=payload['flag_codec_transport']['status'],
        coverage=coverage(baseline['matrix']['spacing_um'], checkpoint_variants=variants),
        scope='Legacy exact rates and endpoint bindings; transported analyses have their own diagnostic namespace')
    if args.representations:
        history, nominal = nominal_history()
        # The combined strict stage already binds each variant to the same
        # spacing, grant, solver changes and frozen control policy.
        findings['representations_by_variant'] = fitted_cases(history, nominal, primary, variants)
        tested = set.intersection(*(set(p['evaluated_representations']) for p in findings['representations_by_variant'].values()))
        findings['coverage'] = coverage(baseline['matrix']['spacing_um'], checkpoint_variants=variants,
                                        tested_representations=tested)
        findings['observed_em_reference_shifts'] = same_geometry_em_shifts(findings['representations_by_variant'])
    return diagnostic_report(EvidenceKind.TRANSPORTED_CHECKPOINT if args.representations else EvidenceKind.LEGACY_CHECKPOINT,
                             findings)


def same_geometry_em_shifts(cases):
    primary = cases['primary']['exact_contexts']
    result = {}
    for label, case in cases.items():
        if label == 'primary':
            continue
        other = case['exact_contexts']
        require([r['context'] for r in other] == [r['context'] for r in primary], 'EM context grid changed')
        result[label] = [dict(context=a['context'], shifts=exact_event_shifts(a['by_role']['reference'], b['by_role']['reference']))
                         for a, b in zip(primary, other)]
    return result


def fitted_cases(history, nominal, primary, variants):
    results = {}
    contexts = tuple(frozen_contexts(history))
    for label, case in {'primary': primary, **variants}.items():
        if case['matrix']['is_accepted_nominal']:
            paths = {key: row[0] for key, row in nominal.items()}
        else:
            paths = {tuple(key.split('/')): resolve_artifact(ROOT, ref) for key, ref in case['role_endpoints'].items()}
        path = resolve_artifact(ROOT, case['exact_checkpoint'])
        strict = read_checkpoint(path.parent, load(path)['definition'])
        results[label] = representation_readback(history, paths, nominal, exact=True, old_rates=strict['rates'], contexts=contexts)
        for ref in case['role_endpoints'].values():
            resolve_artifact(ROOT, ref)
    return results


def strict_exact_sources(ref):
    """Bind the endpoint artifacts checked by the sealed evaluate invocation."""
    path = resolve_artifact(ROOT, ref)
    spec = load(path)['definition']
    case = spec['case']
    require(case['mode'] == 'geometry_case', 'Unexpected strict checkpoint case type')
    case_id = signature(case)
    matrix = case['matrix']
    checked(Path(matrix['path']), matrix['sha256'])
    out = dict(case_id=case_id, exact_checkpoint=ref, matrix=matrix, role_endpoints={})
    if path.parent.name == 'nominal_exact':
        require(matrix['is_accepted_nominal'] is True and 'inputs' in spec, 'Invalid nominal exact binding')
        out['nominal_sources'] = spec['inputs']
    else:
        require(path.parent.name == 'exact' and path.parent.parent.name == case_id
                and set(spec['endpoints']) == {f'{arm}/{role}' for arm in ARMS for role in ROLES},
                'Invalid exact endpoint stage identity')
        for arm in ARMS:
            for role in ROLES:
                directory = path.parent.parent / arm / role
                worker = read_checkpoint(directory, dict(case=case, arm=arm, role=role))
                require(worker is not None and worker['status'] == 'PASS_PHYSICAL_EXECUTION_ONLY',
                        f'No successful strict physical endpoint: {arm}/{role}')
                endpoint = within(directory, worker['endpoint'])
                key = f'{arm}/{role}'
                digest = spec['endpoints'][key]
                checked(endpoint, digest)
                out['role_endpoints'][key] = dict(path=endpoint.relative_to(ROOT).as_posix(), sha256=digest)
    return out


def archive_prefix():
    """Verify the actual archived prefix arrays without making a full-motif input."""
    from qldpc_study.dynamics import logical_cnot, map_metrics
    from qldpc_study.geometry_risk_physics import _demodulate
    from qldpc_study.window_interface import FLAGS

    directory = PREDECESSOR.parent / 'em_sensitivity/h12_full_h_followup'
    manifest = load(ROOT / PREDECESSOR)['files']
    reg_ref, review_ref = (dict(path=(directory / name).as_posix(), sha256=manifest[(directory / name).as_posix()])
                           for name in ('registration.json', 'review.json'))
    reg, review = (load(resolve_artifact(ROOT, ref)) for ref in (reg_ref, review_ref))
    require(review['status'] == 'PREFIX_ONLY' and review['registration_sha256'] == reg_ref['sha256']
            and review['full_motif_comparison'] is None, 'Expected sealed h12 prefix-only archive')
    prefix, controls = review['first_CNOT_prefix'], reg['controls']
    end = prefix['stop_ns']
    require(prefix['start_ns'] == controls['start_ns'] and end < controls['end_ns']
            and end - controls['start_ns'] == prefix['duration_ns'], 'Prefix clock is not an insertion endpoint')
    require(review['matched_boundaries'][-1]['h12_state'] == prefix['endpoint'], 'Prefix endpoint mismatch')
    path = resolve_artifact(ROOT, prefix['endpoint'])
    mode_count = reg['numerics']['levels']
    with np.load(path, allow_pickle=False) as data:
        V, W = data['embedding'], data['states']
        require(V.shape == W.shape == (mode_count**4, 16) and all(np.isfinite(a).all() for a in (V, W)),
                'Malformed archived prefix isometries')
        iso = max(float(np.linalg.norm(a.conj().T @ a - np.eye(16), 2)) for a in (V, W))
        require(iso < GUARD and np.array_equal(data['bits'], FLAGS) and np.array_equal(data['endpoint_ns'], end),
                'Invalid archived prefix isometry, ordering, or time')
        target = logical_cnot(4, 0, 1)
        offsets = sum((np.asarray(a) for t, a in controls['frames'] if t <= end), start=np.zeros(4))
        raw = V.conj().T @ W
        framed = _demodulate(raw, offsets, prefix['duration_ns'], review['physical_input']['h2_isolated_f01_GHz'])
        errors = dict(raw_map=float(np.linalg.norm(data['raw_map'] - raw, 2)),
                      framed_map=float(np.linalg.norm(data['computational_map'] - framed, 2)))
        require(max(errors.values()) < EXACT and np.array_equal(data['frame_offsets_rad'], offsets)
                and np.array_equal(data['target'], target), 'Archived prefix frame or target failed readback')
    metrics = map_metrics(framed, target)
    scores = {k: float(metrics[k]) for k in ('average_target_overlap', 'average_final_leakage', 'worst_final_leakage')}
    require(max(abs(prefix['h12'][k] - v) for k, v in scores.items()) < EXACT, 'Prefix metrics changed')
    checked(path, prefix['endpoint']['sha256'])
    return diagnostic_report(EvidenceKind.H12_PREFIX, dict(
        registration=reg_ref, review=review_ref, endpoint=prefix['endpoint'], stop_ns=end,
        full_motif_end_ns=controls['end_ns'], levels=mode_count, dt_ns=reg['numerics']['dt_ns'],
        isometry_defect=iso, map_errors=errors, computational_survival=1-scores['average_final_leakage'],
        prefix_metrics=scores, archived_h2_prefix_metrics=prefix['archived_h2'],
        tail_endpoint=None, exact_BB8_risk=None, coverage=coverage(),
        scope='Fixed-control full-arm prefix in its archived prefix frame; tail and same-geometry controls required separately'))


def archive_tail(args):
    from qldpc_study.geometry_risk_physics import FixedFrame, process
    from qldpc_study.window_interface import FLAGS

    prefix = archive_prefix()['findings']
    raw = ROOT / 'results/bb8_h12_tail/attempt-01'
    reg_path, admission_path, result_path = (ROOT / TAIL / f'h12_tail_{name}.json'
                                              for name in ('registration', 'admission', 'result'))
    findings = dict(prefix_checkpoint=prefix['endpoint'], tail_endpoint=None, exact_BB8_risk=None, coverage=coverage(),
                    missing_arms=['no_parasitic'], missing_roles=['reference', 'basis'], registered_em_comparison=False)
    if not result_path.exists():
        findings.update(status='NO_PUBLISHED_TAIL_RESULT', required_result=str(result_path.relative_to(ROOT)))
        return diagnostic_report(EvidenceKind.H12_TAIL, findings)
    refs = [artifact(ROOT, p) for p in (reg_path, admission_path, result_path, raw / 'execution.json')]
    reg, admission, result, execution = [load(resolve_artifact(ROOT, ref)) for ref in refs]
    require(reg['status'] == 'REGISTERED_BEFORE_COMPATIBILITY_AND_DYNAMICS' and reg['prefix'] == prefix['endpoint']
            and reg['start_ns'] == prefix['stop_ns'] and reg['end_ns'] == prefix['full_motif_end_ns']
            and (reg['numerics']['levels'], reg['numerics']['dt_ns']) == ROLES['time'] and reg['numerics']['cutoff'] == 22
            and result['raw_directory'] == reg['raw_directory'] == raw.relative_to(ROOT).as_posix(),
            'Tail result is not the registered fixed-control continuation')
    require(admission['registration_sha256'] == execution['registration_sha256'] == refs[0]['sha256']
            and execution['admission_sha256'] == refs[1]['sha256'] and result['execution'] == execution
            and execution['total_wall_seconds'] <= reg['caps']['total_wall_seconds'], 'Tail receipt identity mismatch')
    findings.update(registration_and_receipts=refs, status=result['status'])
    outcome = result['outcome']
    if outcome is None:
        return diagnostic_report(EvidenceKind.H12_TAIL, findings)
    require(execution['status'] == 'COMPLETED' and admission['admitted'] is True
            and outcome == load(raw / 'outcome.json')
            and result['status'] == outcome['status'] == 'FULL_MOTIF_DIAGNOSTIC_COMPLETE'
            and outcome['progress'] == result['checkpoints'] and outcome['endpoint_ns'] == reg['end_ns']
            and outcome['no_parasitic'] == 'NOT RUN' and outcome['scientific_logical_admission'] == 'NOT ADMITTED',
            'Invalid complete tail outcome')
    for name, digest in reg['hashes'].items():
        resolve_artifact(ROOT, dict(path=name, sha256=digest))
    previous = reg['start_ns']
    for interval, row in enumerate(result['checkpoints'], reg['start_boundary'] + 1):
        require(row['interval'] == interval and row['start_ns'] == previous and row['end_ns'] > previous
                and row['guard_passed'] is True and row == load(raw / f'boundary-{interval:02d}.json'),
                'Tail boundary does not extend the verified prefix')
        boundary = resolve_artifact(ROOT, row['state_checkpoint'])
        require(boundary == raw / f'boundary-{interval:02d}.npz', 'Noncanonical tail boundary')
        previous = row['end_ns']
    endpoint = outcome['endpoint']
    path = resolve_artifact(ROOT, endpoint)
    require(previous == reg['end_ns'] and path == raw / 'endpoint.npz'
            and endpoint['sha256'] == result['checkpoints'][-1]['state_checkpoint']['sha256'],
            'Tail endpoint does not match the final boundary')
    controls = load(resolve_artifact(ROOT, prefix['registration']))['controls']
    prior = load(resolve_artifact(ROOT, prefix['review']))
    frames = [(t, np.asarray(a)) for t, a in controls['frames']]
    frames.append((reg['end_ns'], np.asarray(controls['output_calibration_angles_rad'])))
    # The tail worker adds the sum of events at the final boundary to the
    # accumulated interior offsets. Preserve that grouping for exact readback.
    offsets = sum((a for t, a in frames if t < reg['end_ns']), start=np.zeros(4)) + sum(
        (a for t, a in frames if t == reg['end_ns']), start=np.zeros(4))
    frame = FixedFrame(controls['physical_duration_ns'], tuple(offsets),
                       tuple(prior['physical_input']['h2_isolated_f01_GHz']), signature(controls))
    levels = reg['numerics']['levels']
    with np.load(path, allow_pickle=False) as data, np.load(resolve_artifact(ROOT, prefix['endpoint']), allow_pickle=False) as start:
        require(set(data.files) == set(endpoint['fields']) and np.array_equal(data['bits'], FLAGS)
                and np.array_equal(data['endpoint_ns'], reg['end_ns']) and np.array_equal(data['frame_offsets_rad'], offsets)
                and np.array_equal(data['embedding'], start['embedding']), 'Tail embedding, frame, or endpoint time changed')
        W, V = data['states'], data['embedding']
        _, _, checks, M = process(data, levels, frame)
    require(all(abs(v-outcome['metrics'][k]) < EXACT for k, v in checks['metrics'].items() if isinstance(v, float)),
            'Tail metrics did not reproduce the archived outcome')
    findings.update(tail_endpoint=endpoint, endpoint_checks=checks, worker_gate_checks=outcome['gate_checks'])
    if args.representations:
        history, nominal = nominal_history()
        with np.load(nominal['full', 'time'][0], allow_pickle=False) as data:
            anchor = data['embedding']
        fields = {k: getattr(frame, k) for k in ('duration_ns', 'offsets_rad', 'nominal_f01_GHz')}
        instruments, findings['representation_checks'] = endpoint_instruments(W, V, M, anchor, levels, fields)
        findings['exact_BB8_risk'] = score_instruments(history, {('full', 'time'): instruments})
        findings['coverage'] = coverage(tested_representations=instruments)
    resolve_artifact(ROOT, endpoint)
    return diagnostic_report(EvidenceKind.H12_TAIL, findings)


def recalibration_status():
    directory = ROOT / REGISTRATION.parent / 'calibration'
    registration, result = directory / 'registration.json', directory / 'result.json'
    findings = dict(status='NO_VERIFIED_RECALIBRATION_INPUT', registration=None, published_result=None,
                    role_endpoints=None, exact_BB8_risk=None, coverage=coverage())
    if registration.is_file():
        ref = artifact(ROOT, registration)
        reg = load(resolve_artifact(ROOT, ref))
        findings.update(status='REGISTERED_NO_PUBLISHED_RESULT', registration=ref, registered_family=reg['family'])
        if result.is_file():
            ref_result = artifact(ROOT, result)
            published = load(resolve_artifact(ROOT, ref_result))
            require(published['family'] == reg['family'] and published['attempt']['registration_sha256'] == ref['sha256'],
                    'Recalibration family or registration mismatch')
            findings.update(status='PUBLISHED_RECALIBRATION_STATUS_ONLY', published_result=ref_result,
                            worker_status=published['execution']['status'])
    return diagnostic_report(EvidenceKind.RECALIBRATION, findings)


def publish(output, report):
    spec = dict(kind=report['schema'], evidence_kind=report['evidence_kind'], control_family=report['control_family'],
                adapter_provenance=report['adapter_provenance'], report_sha256=signature(report))
    with exclusive(output):
        existing = read_checkpoint(output, spec)
        if existing is None:
            checkpoint(output, spec, report)
        else:
            require(signature(existing) == spec['report_sha256'], 'Immutable diagnostic payload changed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--dry-run', action='store_true', help='Run the sealed, read-only Dan handoff preflight')
    group.add_argument('--evaluate', action='store_true', help='Reuse sealed evaluation for completed physical endpoints')
    group.add_argument('--nominal-replay', action='store_true', help='Verify archived accepted-nominal codec identity')
    group.add_argument('--fixture', action='store_true', help='Score analytically labeled synthetic representations')
    group.add_argument('--h12-prefix', action='store_true', help='Verify the sealed h12 first-CNOT prefix (no BB8 risk)')
    group.add_argument('--h12-tail', action='store_true', help='Read a published, fixed-control h12 continuation')
    group.add_argument('--recalibration-status', action='store_true', help='Report the separate recalibration workstream status')
    parser.add_argument('--matrix', type=Path, help='Original Dan EM-only handoff, or default accepted nominal')
    parser.add_argument('--em-variant', default='primary')
    parser.add_argument('--grant', type=Path, help='Existing strict coordinator grant (--evaluate)')
    parser.add_argument('--em-comparison', action='append', default=[], metavar='LABEL=PATH')
    parser.add_argument('--output', type=Path, help='Optional immutable adapter checkpoint directory')
    parser.add_argument('--representations', action='store_true', help='Score verified endpoints under both transported representations')
    args = parser.parse_args()
    if args.evaluate != (args.grant is not None) or args.evaluate and args.matrix is None:
        parser.error('--evaluate requires --matrix and --grant; --grant applies only to --evaluate')
    if args.em_comparison and not args.evaluate:
        parser.error('--em-comparison applies only to --evaluate')
    if args.matrix and not (args.dry_run or args.evaluate or args.nominal_replay):
        parser.error('--matrix applies only to the strict preflight, evaluation and nominal replay modes')
    if args.em_variant != 'primary' and not args.dry_run:
        parser.error('--em-variant applies only to --dry-run; provide evaluated comparison cases with --em-comparison')
    if args.representations and not (args.evaluate or args.nominal_replay or args.h12_tail):
        parser.error('--representations requires an exact insertion endpoint source')
    if args.output and args.dry_run:
        parser.error('--dry-run writes nothing')
    try:
        cap = 4 * 1024**3
        _, hard = resource.getrlimit(resource.RLIMIT_AS)
        cap = min(cap, hard) if hard >= 0 else cap
        resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
        def deadline(_sig, _frame):
            raise TimeoutError('Adapter readback exceeded 180 seconds')
        signal.signal(signal.SIGALRM, deadline)
        signal.alarm(180)
        output = args.output.resolve() if args.output else None
        if output:
            allowed = (LEDGER.resolve(), Path('/tmp/opencode').resolve())
            require(any(output.is_relative_to(parent) and output != parent for parent in allowed)
                    and (args.output / 'checkpoint.json').resolve() == output / 'checkpoint.json',
                    'Expected an adapter checkpoint directory under results/bb8_leakage_transport or /tmp/opencode')
        count = predecessor()
        adapter_provenance = dict(predecessor=dict(path=PREDECESSOR.as_posix(), sha256=PREDECESSOR_SHA, files_verified=count),
            campaign_registration_sha256=sha(ROOT / REGISTRATION),
            adapter_script_sha256=sha(__file__),
            integration_module_sha256=sha(ROOT / 'src/qldpc_study/leakage_risk_integration.py'), threads=1,
            python=sys.version, numpy=np.__version__, address_space_cap_bytes=cap, wall_deadline_seconds=180)
        modules = ('leakage_transport', 'leakage_observables') if args.representations else (
            ('leakage_transport',) if args.nominal_replay else ())
        adapter_provenance['representation_api_hashes'] = {f'src/qldpc_study/{m}.py': sha(ROOT / f'src/qldpc_study/{m}.py')
                                                           for m in modules}
        if args.dry_run:
            report = dry_run(args)
        elif args.nominal_replay:
            report = nominal_replay(args)
        elif args.evaluate:
            report = exact_checkpoint_baseline(args)
        elif args.h12_prefix:
            report = archive_prefix()
        elif args.h12_tail:
            report = archive_tail(args)
        elif args.recalibration_status:
            report = recalibration_status()
        else:
            report = synthetic_fixture()
        for name, digest in adapter_provenance['representation_api_hashes'].items():
            checked(ROOT / name, digest)
        report['adapter_provenance'] = adapter_provenance
        if output:
            publish(output, report)
        print(json.dumps(report, indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError, TypeError, AssertionError, subprocess.TimeoutExpired) as exc:
        parser.exit(2, f'BB8 transport risk refused: {type(exc).__name__}: {exc}\n')


if __name__ == '__main__':
    main()
