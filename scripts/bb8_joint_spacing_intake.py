#!/usr/bin/env python3
"""Read-only Campaign IV spacing intake and separate Family A/B handoff plans."""

import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import signal
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
if __name__ == '__main__':
    sys.dont_write_bytecode = True
    for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS', 'BLIS_NUM_THREADS'):
        os.environ[name] = '1'

from jsonschema import ValidationError
import yaml

import bb8_archived_em_sensitivity as static
import render_bb8_spacing_results as dan
from qldpc_study.geometry_risk_em import PADDING, require_same_distance_variant, variant_settings, verify_variant_extraction
from qldpc_study.geometry_risk_pipeline import (ARMS, ROLES, checked, immutable_json, load, number, require,
                                               required_em_comparisons, sha, signature, validate_matrix)

EXAMPLES = dan.FOLDER / 'examples'
SCHEMA = Path('configs/bb8_spacing_handoff.schema.json')
SCHEMA_SHA = 'd2002762fe81e0872845fbcd7a82cc06e2fd91099f1741e85834a0eae2cfc69b'
H2_SHA = '40a152806b611634137862c09c4e21d9e0204ccfd174432eb530edb8ed5c7235'
FIXED = dan.FOLDER.parent / 'em_sensitivity/h12_full_h_followup/registration.json'
FIXED_SHA = '026a72447183d036f415501a8ace6820d69be66e52929284dc166c76ee342ca6'
EXAMPLE_FILES = {
    80: ('dan_80.template.json', 'f7e5b007ec1b703ea6ab4e1fea95350d97b5311f4b0f7fa39c6e131c5e18804f'),
    100: ('nominal_100.json', '2ea698465df370e3909328c1cc75000e2f943fa04021e4ad1073d232ef509936'),
    120: ('dan_120.template.json', '431a1b7ee41c187053627967578259552f286f7b26889abf9dd442674f98f17d'),
    160: ('dan_160.template.json', 'ccfd498dbfb74fa921809daa54bd6f68bf5ea2b972388238dad0b01ad646f7e5'),
}
OUT_ROOT = Path('results/bb8_joint_spacing_intake')
A_CLI = 'scripts/run_bb8_geometry_risk.py'
B_CLI = 'scripts/run_bb8_general_calibration.py'


def input_ref(root, path, digest):
    supplied = Path(path)
    path = (root / supplied).resolve(strict=True)
    require('..' not in supplied.parts and path.is_relative_to(root) and path.is_file(),
            f'Expected a repository-contained file: {supplied}')
    checked(path, digest)
    return dict(path=path.relative_to(root).as_posix(), sha256=digest)


def document(root, ref):
    require(not Path(ref['path']).is_absolute(), 'Expected repository-relative artifact path')
    return load(root / input_ref(root, ref['path'], ref['sha256'])['path'])


def extraction_refs(record):
    p, m, s = (record[k] for k in ('provenance', 'mesh', 'solver'))
    return dict(registration=p['registration'], raw_result=p['raw_result'], acceptance=p['acceptance_record'],
                geometry_plan=m['geometry_plan'], geometry_audit=m['geometry_audit'], solver_configuration=s['configuration'])


def slots(rows):
    """Return distinct positive integer native tags, with no implicit remapping."""
    tags = [tag for entry in rows for tag in entry['Attributes']]
    require(tags and all(type(tag) is int and tag > 0 for tag in tags) and len(set(tags)) == len(tags),
            'Invalid or repeated native mesh tags')
    return set(tags)


def native_physics(record, plan, native, raw, registration, reference):
    """Cross-check the effective plan/config, in addition to Dan's audit labels."""
    p, m, s = (record[k] for k in ('provenance', 'mesh', 'solver'))
    reg_plan = registration.get('plan', {})
    require(registration.get('run_id', reg_plan.get('run_id')) == p['run_id']
            and reg_plan.get('run_id', p['run_id']) == p['run_id'] and registration.get('hostname') == p['hostname'],
            'Registration does not bind run ID and hostname')
    execution = raw['execution']
    require(type(execution['returncode']) is int and execution['returncode'] == 0
            and execution.get('stop_reason') is None and execution.get('interrupted', False) is False
            and execution.get('timed_out', False) is False, 'Extraction did not complete cleanly with integer exit code 0')
    for key in ('voltage_V', 'energies_J', 'solver_iterations'):
        require(all(number(x) and (type(x) is int if key == 'solver_iterations' else True) for x in raw['matrix'][key]),
                f'Invalid raw {key}')
    stack = record['geometry']['physics_contract']
    pad = record['boundaries']['exterior_padding_um']
    exterior, mesh = plan['exterior'], plan['mesh']
    require((plan['stack_specification'], plan['stack_specification_sha256']) == (stack['path'], stack['sha256'])
            and exterior['material'] == 'vacuum' and exterior['relative_permittivity'] == 1
            and all(exterior[PADDING[k + '_padding']] == v for k, v in pad.items())
            and (mesh['in_plane_near_um'], mesh['in_plane_far_um'], mesh['geometry_order']) ==
            (m['near_edge_mesh_length_um'], m['far_mesh_length_um'], m['geometry_order']),
            'Native geometry plan does not match the stack, exterior or mesh settings')
    model, solver = native['Model'], native['Solver']
    linear = solver['Linear']
    require(native['Problem']['Type'] == 'Electrostatic' and model['L0'] == s['mesh_length_scale_m']
            and model['Refinement'] == reference['Model']['Refinement']
            and all(model.get(k) is False for k in ('CrackInternalBoundaryElements', 'RefineCrackElements',
                                                    'AddInterfaceBoundaryElements'))
            and (solver['Order'], linear['Tol'], linear['MaxIts'], f"{linear['KSPType']} + {linear['Type']}") ==
            (s['field_order'], s['linear_relative_tolerance'], s['linear_max_iterations'], s['linear_method']),
            'Native solver settings disagree with the extraction handoff')
    domains, bounds = native['Domains'], native['Boundaries']
    materials = domains['Materials']
    slots(materials)
    materials = [{k: v for k, v in entry.items() if k != 'Attributes'} for entry in materials]
    reference_materials = [{k: v for k, v in entry.items() if k != 'Attributes'} for entry in reference['Domains']['Materials']]
    require(set(domains) == {'Materials'} and len(materials) == len(reference_materials)
            and all(item in materials for item in reference_materials), 'Native solver materials differ from the fixed stack')
    terminals, flux = bounds['Terminal'], bounds['Postprocessing']['SurfaceFlux']
    terminal_tags, ground_tags = slots(terminals), slots([bounds['Ground']])
    require(bounds.keys() == reference['Boundaries'].keys() and len(ground_tags) == 8
            and not terminal_tags & ground_tags and [row['Index'] for row in terminals] == list(range(1, 5))
            and len(flux) == 4 and all(f['Index'] == t['Index'] and f['Attributes'] == t['Attributes']
                                       and f['Type'] == 'Electric' and f['TwoSided'] is True
                                       for f, t in zip(flux, terminals)),
            'Native terminal, physical/exterior grounds or flux settings disagree with Dan contract')


def qualify(root, ref, expected, validator, primary=None, label=None):
    record = document(root, ref)
    require(isinstance(record, dict), 'Dan handoff must be one JSON object per spacing')
    d = record.get('spacing_um')
    require(type(d) is int and d in dan.GRID, 'Expected a spacing on the integer E9S grid')
    require(record.get('risk') is None, 'Use the original EM-only Dan handoff (risk: null)')
    if label is None:
        validation = dan.validate_record(record, expected, validator, root)
        if validation is None:
            return record, None
    else:
        require(d == primary['spacing_um'] and record.get('geometry') == primary['geometry'],
                'EM comparison must retain the same physical geometry and spacing')
        require(label in required_em_comparisons(d), 'Unregistered numerical EM comparison label')
        # As in the predecessor pipeline, specialize v1 for one registered numerical change.
        schema = deepcopy(validator.schema)
        schema['allOf'] = schema['allOf'][1:]
        schema['properties']['status'] = {'const': 'EXTRACTED'}
        bounds = deepcopy(primary['boundaries'])
        if label in PADDING:
            bounds['exterior_padding_um'][label.removesuffix('_padding')] = 1500
        schema['properties']['boundaries'] = {'const': bounds}
        h, p, tol = variant_settings(label)
        schema['$defs']['mesh']['properties']['near_edge_mesh_length_um'] = {'const': h}
        schema['$defs']['solver']['properties']['field_order'] = {'const': p}
        schema['$defs']['solver']['properties']['linear_relative_tolerance'] = {'const': tol}
        type(validator)(schema).validate(record)
        require(record['provenance']['acceptance_record'] is None, 'A numerical variant cannot claim owner acceptance')
        validation = dict(mesh_bytes=dan.verify_bulk(record['mesh']['artifact'], root),
                          solver_binary_bytes=dan.verify_bulk(record['solver']['binary'], root))
    matrix = validate_matrix(record)
    refs = extraction_refs(record)
    docs = {k: document(root, ref) for k, ref in refs.items() if ref is not None}
    if record['status'] != 'OWNER_ACCEPTED_FINAL':
        native_physics(record, docs['geometry_plan'], docs['solver_configuration'], docs['raw_result'], docs['registration'],
                       document(root, expected[100]['solver']['configuration']))
    if label is not None:
        verify_variant_extraction(record, label, docs['raw_result'], docs['geometry_audit'], docs['solver_configuration'],
                                  docs['geometry_plan'], dan.AUDIT_CHECKS)
        require_same_distance_variant(root, primary, record, label)
    checked(root / ref['path'], ref['sha256'])
    return record, dict(validation, inverse_condition=matrix['condition_number'], refs=refs,
                        run_id=record['provenance']['run_id'], mesh=record['mesh']['artifact'], binary=record['solver']['binary'])


def static_case(root, record):
    """Supply the existing archived EM comparator with one qualified extraction."""
    contract = record['geometry']['static_circuit_contract']
    ej = yaml.safe_load(root_file(root, contract))['electrical']['EJmax_over_h']['value']
    system = static.TransmonSystem(record['C_F'], [ej[node] for node in dan.TERMINALS], 5, 18)
    p, m, s = (record[k] for k in ('provenance', 'mesh', 'solver'))
    return dict(C_F=record['C_F'], C_inverse_per_F=record['C_inverse_per_F'], static=static.static_metrics(system),
                provenance=dict(configuration=static.normalized_config(document(root, s['configuration'])),
                                mesh_parameters=document(root, m['geometry_plan'])['mesh'], mesh_sha256=m['artifact']['sha256'],
                                palace_binary_sha256=s['binary']['sha256'], mpi_ranks=s['mpi_ranks'], threads=s['threads_per_rank'],
                                run_id=p['run_id']))


def root_file(root, ref):
    return (root / input_ref(root, ref['path'], ref['sha256'])['path']).read_text(encoding='utf-8')


def point(root, ref, expected, validator, nominal, config, fixed, comparisons=(), optimizer=None, binding=None):
    primary, provenance = qualify(root, ref, expected, validator)
    d = primary['spacing_um']
    extracted = provenance is not None
    require(extracted or not (comparisons or optimizer), 'An extracted primary is required before comparisons or optimizer receipts')
    nominal_reuse = d == 100
    required = required_em_comparisons(d)
    geometry = dict(spacing_um=d, geometry=primary['geometry'], terminal_order=primary['terminal_order'],
                    units=primary['units'], physical_boundaries={k: v for k, v in primary['boundaries'].items()
                                                                if k != 'exterior_padding_um'})
    geometry_sha = signature(geometry)
    # Use the published nominal canonical artifact for downstream commands, never a local clone.
    canonical = input_ref(root, dan.EM, H2_SHA) if nominal_reuse else ref if extracted else None
    payload_sha = signature({k: primary[k] for k in ('C_F', 'C_inverse_per_F')}) if extracted else None
    roles = {k: dict(L=L, dt_ns=dt, charge_cutoff=22) for k, (L, dt) in ROLES.items()}
    selection_inputs = dict(matrix=canonical, matrix_payload_sha256=payload_sha, physical_geometry_sha256=geometry_sha,
                            roles=roles, physical_arms=list(ARMS))
    a_cmd = [A_CLI, '--dry-run', '--matrix', canonical['path']] if extracted else None
    b_cmd = grant_input = None
    if extracted:
        if nominal_reuse:
            b_cmd = [B_CLI, 'plan', '--archive', 'h2_p3', '--profile', 'bounded']
            grant_input = dict(archive='h2_p3', matrix_payload_sha256=payload_sha)
        else:
            b_cmd = [B_CLI, 'plan', '--matrix', canonical['path'], '--matrix-sha256', canonical['sha256'], '--profile', 'bounded']
            grant_input = dict(matrix=canonical['path'], matrix_sha256=canonical['sha256'], matrix_payload_sha256=payload_sha)
    b_plan = dict(kind='bb8-spacing-family-b-optimizer-input-v1', **selection_inputs, selection_arm='full', template_source=fixed,
                  optimizer_profile='bounded', grant_input=grant_input,
                  comparator_policy='SAME_C_SAME_FULL_DERIVED_INPUT_PULSE_CLOCK_FRAME_NO_REFIT')
    b_sha = signature(b_plan)
    if optimizer:
        candidate = document(root, optimizer)
        require(isinstance(candidate, dict) and candidate, 'Expected a nonempty optimizer receipt object')
        require(document(root, binding) == dict(kind='bb8-spacing-optimizer-binding-v1', input_sha256=b_sha,
                                               optimizer_receipt=optimizer),
                'Optimizer binding does not match the exact Family B matrix, geometry, roles and receipt')
    a_plan = dict(kind='bb8-spacing-family-a-fixed-input-v1', **selection_inputs, fixed_controls=fixed,
                  waveform_sha256=signature(document(root, fixed)['controls']),
                  policy='FIXED_NOMINAL_PHYSICAL_WAVEFORMS')

    variant_cases, variant_rows = {}, {}
    seen_raw = {provenance['refs']['raw_result']['sha256']} if extracted else set()
    seen_run = {provenance['run_id']} if extracted else set()
    # First validate every comparison; no static computation on an invalid batch.
    for label, other_ref in comparisons:
        require(label not in variant_cases, f'Repeated EM comparison label: {label}')
        other, evidence = qualify(root, other_ref, expected, validator, primary, label)
        digest, run = evidence['refs']['raw_result']['sha256'], evidence['run_id']
        require(digest not in seen_raw and run not in seen_run, 'EM comparison reuses an extraction or run ID')
        seen_raw.add(digest)
        seen_run.add(run)
        variant_cases[label] = other
        variant_rows[label] = dict(record=other_ref, extraction=evidence)
    static_result = None
    if extracted:
        primary_case = static_case(root, primary)
        base = primary_case['static']
        cases = {'primary': primary_case}
        for label, other in variant_cases.items():
            cases[label] = static_case(root, other)
            variant_rows[label]['static_difference'] = static.finite_difference('primary', label, cases)
        static_result = dict(status='STATIC_DIAGNOSTIC_ONLY', retained_levels=5, charge_cutoff=18,
                             minimum_assignment_weight=base['minimum_assignment_weight'],
                             f01_Hz={row['node']: row['f01_Hz'] for row in base['isolated']},
                             charge_charge_over_h_Hz=base['charge_charge_over_h_Hz'])
    return dict(spacing_um=d, record=ref, em_status=primary['status'], extraction=provenance,
                physical_geometry_sha256=geometry_sha, static=static_result,
                em_comparisons=variant_rows, missing_em_comparisons=[label for label in required if label not in variant_rows],
                family_A=dict(status=('ARCHIVED_NOMINAL_GATE_VETO' if nominal_reuse else 'READY_FOR_FIXED_CONTROL_DRY_RUN'
                                      if extracted else 'BLOCKED_MISSING_EXTRACTION'),
                              input=a_plan, input_sha256=signature(a_plan), dry_run_argv=a_cmd,
                              archived_gate_pass={arm: dan.gate_pass(g, config['functionality'],
                                                                      nominal['gates']['full']['duration_ns'])
                                                  for arm, g in nominal['gates'].items()} if nominal_reuse else None,
                              margins=dict(EM=None, dynamics=None, rate=None)),
                family_B=dict(status=('OPTIMIZER_RECEIPT_BYTE_PINNED_ONLY' if optimizer else
                                      'MATRIX_READY_FOR_OPTIMIZER_INTAKE' if extracted else 'BLOCKED_MISSING_EXTRACTION'),
                              input=b_plan, input_sha256=b_sha, dry_run_argv=b_cmd,
                              optimizer_receipt=optimizer, candidate_binding=binding,
                              handoff_sha256=signature(dict(input_sha256=b_sha, optimizer_receipt=optimizer, binding=binding)),
                              selected_candidate=None, margins=dict(EM=None, dynamics=None, rate=None)))


def report(root=ROOT, *, matrix=None, comparisons=(), optimizer=None, binding=None):
    root = root.resolve()
    schema = input_ref(root, SCHEMA, SCHEMA_SHA)
    fixed = input_ref(root, FIXED, FIXED_SHA)
    expected, config, validator, nominal, _ = dan.archive(root)
    require(matrix is not None or not (comparisons or optimizer), 'Comparisons and optimizer receipts require --matrix')
    require((optimizer is None) == (binding is None), '--optimizer and --candidate-binding are required together')
    if matrix is None:
        refs = [input_ref(root, EXAMPLES / name, digest) for name, digest in EXAMPLE_FILES.values()]
    elif matrix['path'] == str(dan.EM):
        require(matrix == input_ref(root, dan.EM, H2_SHA), 'Canonical h2/p3 digest disagrees with archival anchor')
        name, digest = EXAMPLE_FILES[100]
        refs = [input_ref(root, EXAMPLES / name, digest)]
    else:
        refs = [matrix]
    points = [point(root, ref, expected, validator, nominal, config, fixed, comparisons, optimizer, binding) for ref in refs]
    return dict(kind='bb8-joint-spacing-readiness-v1', schema=schema, points=points,
                physical_execution_authorized=False, logical_risk_admitted=False,
                admitted_tested_spacings_um=[], smallest_admissible_tested_spacing_um=None, safe_spacing_um=None,
                distance_factor_two_threshold_um=None, capacitance_entry_tolerance_F=None, interpolation='NONE',
                new_EM_jobs=0, new_dynamics_jobs=0, new_sampling_shots=0)


def compact(result):
    """Stable status-only view, suitable for checked-in snapshots."""
    points = [dict(spacing_um=p['spacing_um'], record=p['record'], em_status=p['em_status'],
                   static_status=p['static']['status'] if p['static'] else None,
                   missing_em_comparisons=p['missing_em_comparisons'],
                   family_A={key: p['family_A'][key] for key in ('status', 'archived_gate_pass', 'margins')},
                   family_B={key: p['family_B'][key] for key in ('status', 'selected_candidate', 'margins')})
              for p in result['points']]
    return dict(result, points=points)


def publish(root, path, result):
    path = (root / path).resolve()
    safe = (root / OUT_ROOT, Path('/tmp/opencode').resolve())
    require(path.suffix == '.json' and any(path != base and path.is_relative_to(base) for base in safe),
            'Output must be a JSON file under results/bb8_joint_spacing_intake or /tmp/opencode')
    path.parent.mkdir(parents=True, exist_ok=True)
    immutable_json(path, result)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--matrix', type=Path, help='Original Dan handoff or the canonical h2/p3 artifact; default: archived grid')
    parser.add_argument('--matrix-sha256', help='Independently supplied raw digest for --matrix')
    parser.add_argument('--em-comparison', action='append', default=[], metavar='LABEL=SHA256=PATH')
    parser.add_argument('--optimizer', metavar='SHA256=PATH', help='Pin a producer receipt for downstream verification only')
    parser.add_argument('--candidate-binding', metavar='SHA256=PATH', help='Coordinator pin linking a receipt to the exact B input')
    parser.add_argument('--compact', action='store_true', help='Print the status-only readiness snapshot')
    parser.add_argument('--output', type=Path, help='Optional immutable readiness JSON')
    args = parser.parse_args(argv)
    if (args.matrix is None) != (args.matrix_sha256 is None):
        parser.error('--matrix and --matrix-sha256 are required together')

    def receipt(value):
        digest, path = value.split('=', 1)
        require(bool(path), 'Expected SHA256=PATH')
        return input_ref(ROOT, path, digest)

    try:
        matrix = input_ref(ROOT, args.matrix, args.matrix_sha256) if args.matrix else None
        comparisons = [(label, receipt(ref)) for label, ref in (s.split('=', 1) for s in args.em_comparison)]
        result = report(ROOT, matrix=matrix, comparisons=comparisons, optimizer=receipt(args.optimizer) if args.optimizer else None,
                        binding=receipt(args.candidate_binding) if args.candidate_binding else None)
        if args.output:
            publish(ROOT, args.output, result)
        print(json.dumps(compact(result) if args.compact else result, indent=2, allow_nan=False))
    except KeyboardInterrupt:
        parser.exit(130, 'BB8 joint spacing intake interrupted\n')
    except (OSError, ValueError, TypeError, LookupError, AttributeError, OverflowError, ValidationError) as exc:
        parser.exit(2, f'BB8 joint spacing intake refused: {exc}\n')


if __name__ == '__main__':
    def interrupted(_signum, _frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupted)
    main()
