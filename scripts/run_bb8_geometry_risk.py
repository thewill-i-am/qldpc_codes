#!/usr/bin/env python3
"""Read-only preflight / replay and coordinator-budgeted BB8 geometry risk."""

import argparse
from copy import deepcopy
from datetime import datetime, timezone
from importlib.metadata import version
import json
import os
from pathlib import Path
import resource
import signal
import socket
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

THREADS = ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS', 'BLIS_NUM_THREADS')
for name in THREADS:
    os.environ[name] = '1'

import numpy as np
from jsonschema import ValidationError

from qldpc_study.geometry_risk_archive import History, evaluate, nominal_replay, restore_endpoints
from qldpc_study.geometry_risk_em import require_same_distance_variant, variant_settings, verify_variant_extraction
from qldpc_study.geometry_risk_handoff import (CAMPAIGN, CONFIGS, artifact, combine, commit_evaluation,
                                              record_signature, risk_from_evaluation)
from qldpc_study.geometry_risk_pipeline import (ARMS, NOMINAL, ROLES, checkpoint, exclusive, gate_screen, load, read_checkpoint,
                                               immutable_json, require, required_em_comparisons, sha, signature,
                                               validate_matrix, within)

CAMPAIGN_ROOT = ROOT / CAMPAIGN
CERTIFICATE_ROOT = ROOT / 'docs/experiments/BB8_2026-11-24_pre-em-campaign/pipeline'


def code_inputs():
    names = ('run_bb8_geometry_risk.py', 'bb8_geometry_risk_worker.py', 'render_bb8_spacing_results.py',
             'pulse_calibration_worker.py', 'cz_local_loop_worker.py', 'second_cz_worker.py')
    files = [ROOT / 'scripts' / name for name in names]
    modules = ('__init__', 'geometry_risk_pipeline', 'geometry_risk_archive', 'geometry_risk_physics', 'geometry_risk_exact', 'geometry_risk_handoff', 'geometry_risk_em',
               'spacing_study', 'hamiltonian', 'dynamics', 'pulse_calibration', 'memory_dynamics', 'stationary_propagation',
               'validated_propagation', 'fused_charge_propagation', 'window_codec_stable', 'window_interface', 'window_context',
               'decoder_domain', 'e7_sampler', 'clifford_context', 'channel_screen')
    files.extend(ROOT / 'src/qldpc_study' / (name + '.py') for name in modules)
    return {path.relative_to(ROOT).as_posix(): sha(path) for path in files}


def qualify_handoff(data, history, variant):
    from render_bb8_spacing_results import AUDIT_CHECKS, archive, validate_record

    expected, _, validator, _, _ = archive(ROOT)
    d = data['spacing_um']
    if variant == 'primary':
        require(data['risk'] is None, 'Use the original EM-only handoff (risk: null) for the pipeline')
        result = validate_record(data, expected, validator, ROOT)
        require(result is not None, 'Handoff has no extracted matrix')
    else:
        require(variant in required_em_comparisons(d), 'Unregistered EM perturbation for this distance')
        # A separately audited EM comparison, not a primary Dan handoff. Allow
        # only the requested one-coordinate numerical change from the E9S spec.
        schema = deepcopy(validator.schema)
        schema['allOf'] = [condition for condition in schema['allOf'] if 'spacing_um' not in condition.get('if', {}).get('properties', {})]
        schema['properties']['status'] = {'const': 'EXTRACTED'}
        schema['properties']['risk'] = {'type': 'null'}
        modified = deepcopy(expected[d]['boundaries'])
        names = {'lateral_padding': 'lateral', 'below_substrate_padding': 'below_substrate', 'above_top_ground_padding': 'above_top_ground'}
        if variant in names:
            modified['exterior_padding_um'][names[variant]] = 1500
        schema['properties']['boundaries'] = {'const': modified}
        h, p, tol = variant_settings(variant)
        schema['$defs']['mesh']['properties']['near_edge_mesh_length_um'] = {'const': h}
        schema['$defs']['solver']['properties']['field_order'] = {'const': p}
        schema['$defs']['solver']['properties']['linear_relative_tolerance'] = {'const': tol}
        validator.evolve(schema=schema).validate(data)
        require(data['geometry'] == expected[d]['geometry'] and data['provenance']['acceptance_record'] is None,
                'EM comparison changed physical geometry or claims historical acceptance')
        m, s, prov = (data[k] for k in ('mesh', 'solver', 'provenance'))
        raw = history.document(within(ROOT, prov['raw_result']['path']), prov['raw_result']['sha256'])
        audit = history.document(within(ROOT, m['geometry_audit']['path']), m['geometry_audit']['sha256'])
        solver = history.document(within(ROOT, s['configuration']['path']), s['configuration']['sha256'])
        plan = history.document(within(ROOT, m['geometry_plan']['path']), m['geometry_plan']['sha256'])
        verify_variant_extraction(data, variant, raw, audit, solver, plan, AUDIT_CHECKS)
    for ref in (*[data['geometry'][k] for k in ('polygons', 'physics_contract', 'static_circuit_contract')],
                *[data['mesh'][k] for k in ('geometry_plan', 'geometry_audit')], data['solver']['configuration'],
                *[data['provenance'][k] for k in ('registration', 'raw_result', 'acceptance_record')]):
        if ref:
            history.file(within(ROOT, ref['path']), ref['sha256'])
    return data['provenance']['raw_result']['sha256']


def prepare(args):
    matrix = args.matrix.resolve() if args.matrix else ROOT / NOMINAL
    matrix_sha = sha(matrix)
    data = load(matrix)
    require(matrix_sha == sha(matrix), 'Matrix file changed during loading')
    validated = validate_matrix(data, historical_nominal=matrix == ROOT / NOMINAL)
    history = History(ROOT)
    if matrix == ROOT / NOMINAL:
        require(args.em_variant == 'primary', 'An EM comparison requires an independent handoff')
        em_raw = history.nominal['source_result_sha256']
    else:
        em_raw = qualify_handoff(data, history, args.em_variant)
    frozen, anchors = history.waveform()
    decoders = history.decoder_sources()
    contexts = history.context_sources(joint=args.nominal_replay)
    summary = dict(spacing_um=validated['spacing_um'], inverse_condition=validated['condition_number'],
                   inverse_residual=validated['inverse_residual'], path=str(matrix), sha256=matrix_sha,
                   em_status=data.get('status'), em_variant=args.em_variant, raw_result_sha256=em_raw,
                   solver_configuration_sha256=data.get('solver', {}).get('configuration', {}).get('sha256'),
                   record_sha256=record_signature(data),
                   is_accepted_nominal=(validated['spacing_um'] == 100 and em_raw == history.nominal['source_result_sha256']
                                        and np.array_equal(history.C, validated['C'])))
    sources = None
    if args.nominal_replay:
        require(summary['is_accepted_nominal'], 'Nominal replay requires the accepted nominal matrix and provenance')
        sources = history.nominal_sources()
    return validated, summary, history, frozen, anchors, decoders, contexts, sources


def definition(mode, summary, history, code):
    return dict(format=1, mode=mode, matrix=summary, sources=history.inputs, code=code, python=sys.version,
                config_sha256={name: sha(ROOT / name) for name in CONFIGS},
                executable=sys.executable, packages={name: version(name) for name in ('numpy', 'scipy', 'stim', 'qldpc', 'ldpc', 'shapely', 'jsonschema')})


def replay(args, summary, history, frozen, decoders, contexts, sources):
    geometry = history.nominal_geometry()
    job = definition('nominal_replay', summary, history, code_inputs())
    if args.output is None:
        report = nominal_replay(history, frozen, sources, decoders, contexts)
        return dict(**report, geometry=geometry, provenance=job)
    directory = args.output.resolve()
    check_output(directory)
    with exclusive(directory):
        report = read_checkpoint(directory, job)
        reused = report is not None
        if report is None:
            report = nominal_replay(history, frozen, sources, decoders, contexts)
            checkpoint(directory, job, report)
    return dict(**report, geometry=geometry, checkpoint=str(directory / 'checkpoint.json'), checkpoint_reused=reused)


def check_output(path):
    safe = CAMPAIGN_ROOT
    temporary = Path('/tmp/opencode').resolve()
    require((path.is_relative_to(safe) or path.is_relative_to(temporary)) and path not in (safe, temporary),
            'Output must be a new subdirectory of results/bb8_geometry_risk or /tmp/opencode')


def case_definition(summary, history):
    return definition('geometry_case', summary, history, code_inputs())


def results_case(ledger, case, history, frozen, decoders, contexts):
    root = ledger / 'cases' / signature(case)
    paths = {}
    for arm in ARMS:
        for role in ROLES:
            path = root / arm / role
            result = read_checkpoint(path, dict(case=case, arm=arm, role=role))
            require(result is not None, f'Missing completed physical checkpoint: {arm}/{role}')
            paths[arm, role] = within(path, result['endpoint'])
    stage = root / 'exact'
    spec = dict(case=case, endpoints={f'{a}/{r}': sha(path) for (a, r), path in paths.items()})
    with exclusive(stage):
        out = read_checkpoint(stage, spec)
        if out is None:
            # Both arms use the same dressed embedding, including column gauge.
            for role in ROLES:
                with np.load(paths['full', role], allow_pickle=False) as a, np.load(paths['no_parasitic', role], allow_pickle=False) as b:
                    require(np.array_equal(a['embedding'], b['embedding']), f'Physical arms disagree on dressed preparation: {role}')
            out = evaluate(history, restore_endpoints(paths, frozen, history.C), decoders, contexts)
            out['duration_ns'] = frozen['physical_duration_ns']
            checkpoint(stage, spec, out)
    return out, artifact(ROOT, stage / 'checkpoint.json')


def physical(args, data, summary, history, frozen, decoders, contexts):
    import re
    from types import SimpleNamespace
    from bb8_geometry_risk_worker import launch

    grant = load(args.grant)
    name = grant.get('campaign_id')
    require(isinstance(name, str) and re.fullmatch('[a-zA-Z0-9_-]{1,64}', name), 'Invalid campaign ID')
    ledger = within(CAMPAIGN_ROOT, name)
    case = case_definition(summary, history)
    identifier = signature(case)
    require(not summary['is_accepted_nominal'] or not args.propagate, 'Reuse nominal state with --nominal-replay; do not spend a propagation attempt')
    if args.propagate:
        out = launch(ROOT, ledger, ledger / 'cases' / identifier / args.arm / args.role, case, data, history, frozen,
                     args.arm, args.role, args.grant, args.retry)
        return dict(case_id=identifier, matrix=summary, physical_attempt=out)
    require(load(ledger / 'grant.json') == grant, 'Grant does not match immutable campaign ledger')
    if args.export_handoff:
        require(summary['em_variant'] == 'primary' and not summary['is_accepted_nominal'],
                'Risk export needs the primary nonnominal evaluation')
        within(ROOT, summary['path'])
    if summary['is_accepted_nominal']:
        sources = history.nominal_sources()
        stage = ledger / 'nominal_exact'
        spec = dict(case=case, inputs=history.inputs)
        with exclusive(stage):
            report = read_checkpoint(stage, spec)
            if report is None:
                endpoints = restore_endpoints({key: item[0] for key, item in sources.items()}, frozen, history.C,
                                              archive_rows={key: item[2] for key, item in sources.items()})
                report = evaluate(history, endpoints, decoders, contexts, accepted_nominal=True)
                report['duration_ns'] = frozen['physical_duration_ns']
                checkpoint(stage, spec, report)
        primary_ref = artifact(ROOT, stage / 'checkpoint.json')
    else:
        report, primary_ref = results_case(ledger, case, history, frozen, decoders, contexts)
    comparisons = {}
    comparison_refs = {}
    if args.em_comparison:
        require(summary['em_variant'] == 'primary', 'EM comparisons only qualify a primary matrix')
        primary_record = load(summary['path'])
        if summary['is_accepted_nominal'] and 'solver' not in primary_record:
            from render_bb8_spacing_results import archive
            primary_record = archive(ROOT)[0][100]
        raw_digests = {summary['raw_result_sha256']}
        for spec in args.em_comparison:
            label, path = spec.split('=', 1)
            require(label in required_em_comparisons(summary['spacing_um']) and label not in comparisons, 'Invalid or repeated EM comparison label')
            sub_args = SimpleNamespace(matrix=Path(path), nominal_replay=False, em_variant=label)
            _, meta, h, f, _, d, c, _ = prepare(sub_args)
            require(meta['spacing_um'] == summary['spacing_um'] and meta['raw_result_sha256'] not in raw_digests,
                    'EM comparison changed distance or reused an extraction')
            other_record = load(meta['path'])
            require(record_signature(other_record) == meta['record_sha256'], 'EM comparison source changed on readback')
            require_same_distance_variant(ROOT, primary_record, other_record, label)
            raw_digests.add(meta['raw_result_sha256'])
            other_case = case_definition(meta, h)
            comparisons[label], comparison_refs[label] = results_case(ledger, other_case, h, f, d, c)
    evidence = primary_ref
    if summary['em_variant'] == 'primary':
        report = combine(report, comparisons, summary['spacing_um'])
        if not summary['is_accepted_nominal'] or comparisons:
            evidence = commit_evaluation(ROOT, ledger, primary_ref, comparison_refs, report)
    exported = None
    if args.export_handoff:
        output = args.export_handoff.resolve()
        check_output(output)
        record = load(summary['path'])
        risk = risk_from_evaluation(ROOT, record, evidence)
        from render_bb8_spacing_results import archive
        _, _, validator, _, _ = archive(ROOT)
        exported = dict(record, risk=risk)
        validator.validate(exported)
        immutable_json(output, exported)
    return dict(**report, case_id=identifier, matrix=summary, evaluation_checkpoint=evidence,
                exported_handoff=str(args.export_handoff) if exported is not None else None, new_EM_jobs=0, new_dynamics_jobs=0)


def benchmark(history, frozen):
    from qldpc_study.fused_charge_propagation import FusedChargeSplit
    from qldpc_study.geometry_risk_physics import make_model, wave_context
    from qldpc_study.stationary_propagation import SegmentContext

    prior = history.nominal_sources()
    observations = {}
    for levels in (9, 11):
        system = make_model(history.C, levels)
        waveform = wave_context(frozen, system, system)
        p = waveform.microwave[0]
        V = np.zeros((levels**4, 16), complex)
        loc = np.ravel_multi_index((np.arange(16)[:, None] >> np.arange(3, -1, -1) & 1).T, (levels,)*4)
        V[loc, np.arange(16)] = 1.
        low = p.start_ns + p.duration_ns / 2
        context = SegmentContext(low, low + .25, flux=[], microwave=[p], frames=[])
        kernel = FusedChargeSplit(system)
        start = time.monotonic()
        result = kernel.evolve(context, .00625 if levels == 9 else .0125, embedding=V)
        observations[str(levels)] = dict(seconds=time.monotonic()-start, steps=result['steps'], duration_ns=.25,
                                        isometry_defect=result['propagated_isometry_defect'])
    require(all(x['isometry_defect'] < 1e-9 for x in observations.values()), 'Short driven kernel benchmark failed isometry')
    historical = {f'{a}/{r}': dict(wall_seconds=row['worker_wall_seconds'], peak_RSS_KiB=row['worker_peak_RSS_KiB'],
                  cycles=row['job']['cycles'], cycle_1_bytes=path.stat().st_size) for (a, r), (path, _, row) in prior.items()}
    return dict(status='PREFLIGHT_KERNEL_AND_HISTORICAL_COST_ONLY', hostname=socket.gethostname(),
                python_sha256=sha(sys.executable), threads=1, observations=observations,
                historical=historical, sources=history.inputs, new_EM_jobs=0, new_full_motif_dynamics_jobs=0,
                blockers=['Short driven segment omits stationary eigensolver/fallback, coupled CZ ramps and full endpoint I/O',
                          'No coordinator target-host full-job forecast or allocation registered'])


def compact_certificate(args, output, history, summary, code):
    """Publish run metadata and audit maxima without copying bulk arrays."""
    details = dict(schema_version=1, recorded_at_utc=datetime.now(timezone.utc).isoformat(), hostname=socket.gethostname(),
                   python_version=sys.version, interpreter=sys.executable, python_sha256=sha(sys.executable),
                   resources=output['this_command_resources'], address_space_cap_bytes=resource.getrlimit(resource.RLIMIT_AS)[0],
                   wall_deadline_seconds=115, command=sys.argv, matrix=dict(spacing_um=100, sha256=summary['sha256']),
                   source_count=len(history.inputs), sources_manifest_sha256=signature(history.inputs),
                   code_count=len(code), code_manifest_sha256=signature(code),
                   config_sha256={name: sha(ROOT / name) for name in CONFIGS},
                   new_EM_jobs=0, new_full_motif_dynamics_jobs=0, new_sampling_shots=0)
    if args.benchmark:
        return dict(details, status=output['status'], observations=output['observations'], historical=output['historical'],
                    blockers=output['blockers'])
    checks = output['decision']['comparisons']
    physical_checks = output['gate_numerical_checks']
    raw_checks = [x['endpoint_readback'] for x in output['interface_checks'].values()]
    gates = {a: {k: output['gates'][f'{a}/reference']['metrics'][k]
                 for k in ('average_target_overlap', 'average_final_leakage', 'worst_final_leakage')} for a in ARMS}
    return dict(details, status='COMPLETED_NOMINAL_STATE_REUSE_AND_EXACT_REPLAY', decision=output['decision']['status'],
                checkpoint=artifact(ROOT, Path(output['checkpoint'])), checkpoint_reused=output['checkpoint_reused'],
                em_precision_evidence_complete=output['decision']['em_precision_evidence_complete'],
                required_EM_comparisons=list(required_em_comparisons(100)),
                nominal_Palace_rerun_required=False, safe_spacing_um=None,
                geometry=output['geometry'], archive_comparison=output['archive_comparison'],
                role_rows={role: len(rows) for role, rows in output['rates'].items()},
                replayed_physical_rates=4*sum(map(len, output['rates'].values())),
                replayed_exact_joint_rates=4*len(output['rates']['reference']),
                reachable_native_probes_per_decoder=output['reachable_native_probes_per_decoder'], gates=gates,
                endpoints_independently_recomputed=len(raw_checks),
                maximum_raw_map_error=max(x['raw_map_error'] for x in raw_checks),
                maximum_fixed_frame_map_error=max(x['fixed_frame_map_error'] for x in raw_checks),
                gate_numerical_checks=physical_checks, flag_codec_transport=output['flag_codec_transport'],
                duration_ns=output['waveform']['physical_duration_ns'],
                maximum_relative_inverse_derivative_error=max(x['maximum_relative_inverse_derivative_error'] for x in output['analytical'].values()),
                maximum_pair_marginal_defect=max(x[b]['marginal_error'] for x in output['interface_checks'].values() for b in ('x', 'z')),
                maximum_observed_absolute_dynamics_rate_variation=max(x['absolute_rate_variation'] for x in checks),
                maximum_observed_dynamics_contrast_margin=max(x['time_contrast_variation']+x['basis_contrast_variation'] for x in checks))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--dry-run', action='store_true', help='Validate inputs and report dependencies; write nothing')
    modes.add_argument('--nominal-replay', action='store_true', help='Reproduce the 100 µm data from saved arrays')
    modes.add_argument('--propagate', action='store_true', help='Run a single coordinator-granted arm and role')
    modes.add_argument('--evaluate', action='store_true', help='Read six existing validated checkpoints; no propagation')
    modes.add_argument('--benchmark', action='store_true', help='Two quarter-nanosecond driven kernel microbenchmarks and archived workload costs')
    parser.add_argument('--matrix', type=Path, help='Canonical signed Maxwell artifact (default: accepted nominal)')
    parser.add_argument('--output', type=Path, help='Optional immutable replay checkpoint directory')
    parser.add_argument('--grant', type=Path, help='Coordinator compute registration')
    parser.add_argument('--arm', choices=ARMS)
    parser.add_argument('--role', choices=ROLES)
    parser.add_argument('--retry', action='store_true')
    parser.add_argument('--em-variant', default='primary', help='Registered EM numerical variant (default: primary)')
    parser.add_argument('--em-comparison', action='append', metavar='LABEL=PATH', help='Qualify an evaluated primary against completed comparison checkpoints')
    parser.add_argument('--export-handoff', type=Path, help='Write a new verified primary nonnominal handoff with BP+OSD rows (evaluate only)')
    parser.add_argument('--certificate', type=Path, help='Write a new compact run certificate (benchmark or nominal replay with repository checkpoint)')
    args = parser.parse_args()
    if args.output and not args.nominal_replay:
        parser.error('--output applies only to --nominal-replay')
    if (args.propagate or args.evaluate) and (not args.matrix or not args.grant):
        parser.error('--propagate/--evaluate require --matrix and --grant')
    if args.propagate and (not args.arm or not args.role):
        parser.error('--propagate requires --arm and --role')
    if not args.propagate and (args.arm or args.role or args.retry):
        parser.error('--arm, --role and --retry apply only to --propagate')
    if args.em_comparison and not args.evaluate:
        parser.error('--em-comparison applies only to --evaluate')
    if args.export_handoff and not args.evaluate:
        parser.error('--export-handoff applies only to --evaluate')
    if args.certificate and not (args.benchmark or (args.nominal_replay and args.output and args.output.resolve().is_relative_to(CAMPAIGN_ROOT))):
        parser.error('--certificate needs --benchmark or --nominal-replay with a repository checkpoint')
    if args.benchmark and args.matrix:
        parser.error('--benchmark uses only the accepted nominal matrix')
    # Administrative readback always remains under the requested preflight cap.
    cap = 4 * 1024**3
    _, hard = resource.getrlimit(resource.RLIMIT_AS)
    cap = min(cap, hard) if hard >= 0 else cap
    if not args.propagate:
        resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
        def deadline(_sig, _frame):
            raise TimeoutError('Readback exceeded the 115 s cap; completed stages remain immutable')
        signal.signal(signal.SIGALRM, deadline)
        signal.alarm(115)
    started = time.monotonic()
    try:
        data, summary, history, frozen, anchors, decoders, contexts, sources = prepare(args)
        if args.dry_run:
            output = dict(status='DRY_RUN_ONLY', matrix=summary, waveform=frozen, case_id=signature(case_definition(summary, history)),
                          nominal_gate_screens={a: gate_screen(r['best']['cycles'][0]['metrics']) for a, r in anchors.items()},
                          expected_contexts=len(contexts), supported_numerics=ROLES, physical_execution_admitted=False,
                          blockers=['No coordinator compute grant supplied', 'Observed downstream EM contrast precision is unavailable'],
                          sources=history.inputs, new_EM_jobs=0, new_dynamics_jobs=0, new_sampling_shots=0)
        elif args.nominal_replay:
            output = replay(args, summary, history, frozen, decoders, contexts, sources)
        elif args.benchmark:
            output = benchmark(history, frozen)
        else:
            output = physical(args, data, summary, history, frozen, decoders, contexts)
        output['this_command_resources'] = dict(wall_seconds=time.monotonic()-started,
                                                peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, threads=1)
        if args.certificate:
            cert = args.certificate.resolve()
            require(cert.parent == CERTIFICATE_ROOT and cert.suffix == '.json', 'Certificate must be a JSON file in the pipeline evidence directory')
            immutable_json(cert, compact_certificate(args, output, history, summary, code_inputs()))
        print(json.dumps(output, indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError, TypeError, AssertionError, StopIteration, ValidationError) as exc:
        parser.exit(2, f'BB8 geometry risk refused: {type(exc).__name__}: {exc}\n')


if __name__ == '__main__':
    main()
