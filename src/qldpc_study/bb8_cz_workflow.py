"""Campaign III read-only intake, producer handoff and restartable planning."""

from hashlib import sha256
from importlib.metadata import version
import json
import math
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import time

from .geometry_risk_pipeline import (
    ARMS, NOMINAL, ROLES, TERMINALS, exclusive, immutable_json, load, number,
    object_entries, require, sha, signature, validate_matrix,
)

EXPERIMENTS = Path('docs/experiments')
CAMPAIGN = EXPERIMENTS / 'BB8_2026-11-24_cz-optimal-control'
PRE = EXPERIMENTS / 'BB8_2026-11-24_pre-em-campaign'
PRIOR = EXPERIMENTS / 'BB8_2026-11-24_leakage-transport'
H2 = EXPERIMENTS / 'GF_2026-11-07_h2-p3-rs02'
H12 = EXPERIMENTS / 'GC_2026-11-07_workstation-02'
H12_RESULT = H12 / 'cases/h12_p3/result.json'
H2_HANDOFF = PRE / 'spacing/examples/nominal_100.json'
SCHEMA = 'configs/bb8_spacing_handoff.schema.json'
STRICT_CLI = 'scripts/run_bb8_geometry_risk.py'
COMPOSE_CLI = 'scripts/bb8_cz_compose_motif.py'
DIAGNOSTIC_CLI = 'scripts/bb8_cz_compose_phase2.py'
VALIDATE_CLI = 'scripts/validate_bb8_cz_candidate.py'
PRODUCTION_SEAL = CAMPAIGN / 'workflow/phase2-production-seal.json'
PRODUCTION_SHA = '4f78456cd088fee1bb7b798f1975756f4400b2b5c421f21a65c7f6ce527a933f'
FIRST_SEARCH = {
    'handoff': dict(path=str(CAMPAIGN / 'search/handoff.json'),
                    sha256='5ae0071173885f9727b361e4876ff927443b80de77c09e7ebf9895c01da87d78'),
    'registration': dict(path=str(CAMPAIGN / 'search/registration.json'),
                         sha256='afe47a578f6c53eed5c5feb0b1073df0bdb053169b78f20b8e5e287038a33598'),
    'result': dict(path=str(CAMPAIGN / 'search/result.json'),
                   sha256='74a94b01061f93bae4e95abefc1c34a3a261c7d6b9b8aeec11cd7d5b31043f4b'),
}
FIRST_FAMILY = 'h12_p3_cz_flux_search_v1'
PHASE2 = CAMPAIGN / 'search/phase2'
PHASE2_ATTEMPT = 'results/bb8_cz_search/phase2-attempt-01'
PHASE3_REGISTRATION = CAMPAIGN / 'search/phase3/registration.json'
PAIRS = {'CZ1': [0, 1], 'CZ2': [2, 3]}
SEALS = {
    PRE: '4e7061607bd9004041e6fdf99951058bfb95eebc2ca121c00f360c591fceca32',
    PRIOR: 'fad8924e7f3ae60beb19952dc39a9daa1243597148bfca3aa55bcfd35e3129b9',
    H2: '456fe1a3be1e8a884b92b0959841fb0e43871a08f1f8c5cd6112a57fa017d065',
    H12: '86c2b301d451bce468a2dc6c0695fb73918e15e1c2150692f60da458b386c0f6',
}
FIXED = 'BB8_CZ_FAMILY_A_ARCHIVED_FIXED'
FAMILY = 'BB8_CZ_FAMILY_B_FULL_SELECTED_V1'
CACHE = Path('results/bb8_geometry_calibration')
CAP_BYTES = 4 * 1024**3
WALL_SECONDS = 115
THREADS = ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS', 'BLIS_NUM_THREADS')
JOB_LIMITS = dict(threads_per_worker=1, concurrent_driven_workers=2, bytes_per_worker=CAP_BYTES,
                  aggregate_address_space_bytes=2 * CAP_BYTES, search_active_s=3600,
                  refinement_active_s=2400, composition_active_s=2400, Palace_runs=0, shots=0)


def check_digest(digest):
    require(isinstance(digest, str) and re.fullmatch(r'[0-9a-f]{64}', digest), 'Expected a lowercase SHA-256 digest')


def _read_only_cli(src, script, *args):
    result = subprocess.run([sys.executable, '-B', str(src.root / script), *args], cwd=src.root,
                            capture_output=True, text=True, timeout=WALL_SECONDS - 10, check=False)
    require(result.returncode == 0, result.stderr.strip() or f'Read-only helper failed: {script}')
    return json.loads(result.stdout)


def endpoint_grid(arms=None, role=None, levels=None, dt_ns=None):
    """Inherited endpoint roles, not Agent 7's candidate-search grid."""
    if arms is None:
        arms = ARMS
    require(type(arms) in (list, tuple) and arms and all(a in ARMS for a in arms)
            and len(set(arms)) == len(arms), 'Expected distinct physical arms full and/or no_parasitic')
    require(role is None or isinstance(role, str) and role in ROLES, 'Unknown endpoint role')
    require(role is not None or (levels is None and dt_ns is None), 'L/dt assertions require a single --role')
    roles = ROLES if role is None else {role: ROLES[role]}
    if role is not None:
        expected_L, expected_dt = ROLES[role]
        require(levels is None or type(levels) is int and levels == expected_L, 'L disagrees with endpoint role')
        require(dt_ns is None or number(dt_ns) and dt_ns == expected_dt, 'dt disagrees with endpoint role')
    return [dict(arm=a, role=r, L=L, dt_ns=dt, cutoff=22) for a in ARMS if a in arms
            for r, (L, dt) in roles.items()]


class Sources:
    """Pin raw bytes; record every compact file used in the plan."""

    def __init__(self, root):
        self.root = Path(root).resolve()
        self.hashes = {}

    def file(self, name, expected=None):
        path = (self.root / name).resolve(strict=True)
        require(path.is_relative_to(self.root) and path.is_file(), f'Expected repository file: {name}')
        key = path.relative_to(self.root).as_posix()
        digest = sha(path)
        if expected is not None:
            check_digest(expected)
            require(digest == expected, f'SHA-256 mismatch: {key}')
        require(self.hashes.setdefault(key, digest) == digest, f'Source changed: {key}')
        return dict(path=key, sha256=digest)

    def document(self, name, expected=None):
        ref = self.file(name, expected)
        data = (self.root / ref['path']).read_bytes()
        require(sha256(data).hexdigest() == ref['sha256'], f'Source changed during read: {name}')

        def invalid_constant(value):
            raise ValueError(f'Nonfinite JSON constant: {value}')

        def finite_float(value):
            result = float(value)
            require(number(result), f'Nonfinite JSON number: {value}')
            return result

        doc = json.loads(data, object_pairs_hook=object_entries, parse_constant=invalid_constant, parse_float=finite_float)
        require(isinstance(doc, dict), f'Expected JSON object: {name}')
        return doc, ref

    def seal(self, packet):
        return self.document(packet / 'EXPORT_MANIFEST.json', SEALS[packet])[0]['files']

    def artifact(self, ref):
        require(isinstance(ref, dict) and set(ref) == {'path', 'sha256'}, 'Expected path/SHA-256 artifact reference')
        path = Path(ref['path'])
        require(not path.is_absolute() and '..' not in path.parts, 'Expected a repository-relative artifact path')
        check_digest(ref['sha256'])
        return self.file(path, ref['sha256'])


def _archive_intake(src, pre, anchor, follow, label):
    is_h2 = label == 'h2_p3'
    folder = H2 if is_h2 else H12
    files = src.seal(folder)

    def archived(name):
        return src.document(folder / name, files[name])

    reg, reg_ref = archived('registration.json')
    result, result_ref = archived('raw_result.json' if is_h2 else 'cases/h12_p3/result.json')
    config, config_ref = archived('config.json' if is_h2 else 'cases/h12_p3/config.json')
    plan, plan_ref = archived('geometry_plan.json' if is_h2 else 'meshes/h12/geometry_plan.json')
    for stem in ('physics_contract', 'static_circuit_contract'):
        name = anchor[stem]
        require(anchor[stem + '_sha256'] == follow['hashes'][name], f'Archive contract mismatch: {stem}')
        src.file(name, follow['hashes'][name])
    matrix = result['matrix']
    fields = ('C_F', 'C_inverse_per_F')
    require(result['status'] == 'PASS' and result['execution']['returncode'] == 0
            and matrix['all_terminal_solves_converged'] is True and result['algebraic_checks']
            and all(value is True for value in result['algebraic_checks'].values()), 'Archived extraction failed')
    require(config['Solver']['Order'] == 3 and plan['mesh']['in_plane_near_um'] == (2 if is_h2 else 12),
            'Wrong archived mesh/order')
    require(result_ref['sha256'] == follow['hashes'][result_ref['path']], 'Archived extraction is not the registered input')
    canonical_ref = acceptance_ref = None
    if is_h2:
        from jsonschema import Draft202012Validator

        schema, _ = src.document(SCHEMA, pre[SCHEMA])
        norm, _ = src.document(H2_HANDOFF, pre[H2_HANDOFF.as_posix()])
        Draft202012Validator(schema).validate(norm)
        accepted, acceptance_ref = archived('owner_acceptance.json')
        closure, _ = archived('closure.json')
        require(anchor['status'] == norm['status'] == 'OWNER_ACCEPTED_FINAL' and norm['risk'] is None
                and anchor['run_id'] == reg['plan']['run_id'] == accepted['run_id']
                and accepted['decision'] == 'ACCEPTED_FINAL_NOMINAL_EM_SOLUTION'
                and anchor['acceptance_record_sha256'] == acceptance_ref['sha256']
                and anchor['source_result_sha256'] == accepted['raw_result_sha256'] == closure['result_sha256']
                == result_ref['sha256'] and all(anchor[k] == matrix[k] == norm[k] for k in fields),
                'Accepted h2/p3 provenance mismatch')
        canonical_ref = dict(path=NOMINAL, sha256=pre[NOMINAL])
        mesh = anchor['mesh_sha256']
        binary = reg['binary_sha256']
        require(mesh == reg['mesh_inventory']['mesh_sha256'] and binary == anchor['palace_binary_sha256'],
                'Accepted h2 mesh/binary provenance mismatch')
        comparison = 'ACCEPTED_NOMINAL_ANCHOR'
    else:
        case, _ = archived('cases/h12_p3/registration.json')
        mesh_inv, _ = archived('meshes/h12/inventory.json')
        mesh = case['mesh_sha256']
        binary = reg['palace_binary_sha256']
        static_path = PRE / 'em_sensitivity/static_sensitivity.json'
        static, _ = src.document(static_path, pre[static_path.as_posix()])
        static_case = static['cases'][label]
        prov = static_case['provenance']
        require(static['terminal_order'] == list(TERMINALS) and result['case'] == label
                and static_case['admission'] == 'PASS_STATIC_COMPARABILITY'
                and result_ref['path'] == follow['h12_result'] == prov['result_path']
                and result_ref['sha256'] == prov['result_sha256']
                and case['config_sha256'] == config_ref['sha256'] == prov['config_sha256']
                and mesh == mesh_inv['mesh_sha256'] == prov['mesh_sha256'] != anchor['mesh_sha256']
                and binary == prov['palace_binary_sha256'] != anchor['palace_binary_sha256']
                and matrix['H1_unknowns'] == [case['expected_H1_dof']]
                and matrix['C_F'] == static_case['C_F'] and matrix['C_inverse_per_F'] == static_case['C_inverse_archived_per_F'],
                'Archived h12 extraction identity mismatch')
        comparison = 'SAME_GEOMETRY_MESH_AND_BUILD_CHANGED'
    # Format for the common algebra check only; h12 is not an E9S handoff or acceptance.
    values = {k: matrix[k] for k in fields}
    units = dict(C_F='F', C_inverse_per_F='1/F')
    algebra = validate_matrix(dict(values, terminal_order=follow['terminal_order'], units=units), historical_nominal=True)
    return dict(values, archive=label, status='OWNER_ACCEPTED_FINAL' if is_h2 else 'ARCHIVED_EXTRACTION',
                spacing_um=algebra['spacing_um'], terminal_order=follow['terminal_order'], units=units,
                comparison=comparison, inverse_residual=algebra['inverse_residual'],
                matrix_payload_sha256=signature(values), raw_result=result_ref, canonical=canonical_ref,
                acceptance=acceptance_ref, configuration=config_ref, geometry_plan=plan_ref, registration=reg_ref,
                run_id=reg['plan']['run_id'], source_commit=reg['source_commit'],
                source_modifications=reg['source_modifications'],
                source_repository=reg['source_repository'] if is_h2 else str(Path(reg['environment']['executable']).parents[2]),
                remote_commit=reg.get('remote_commit'), remote_modifications=reg.get('remote_modifications'),
                mesh_sha256=mesh, palace_binary_sha256=binary, near_edge_mesh_length_um=2 if is_h2 else 12,
                field_order=3, palace_changeset=anchor['palace_changeset'] if is_h2 else prov['palace_changeset'],
                archival_bulk_bytes_checked=False)


def _external_intake(src, pre, path, digest):
    """Use the sealed predecessor's EM-only CLI; no new handoff schema or risk export."""
    from jsonschema import Draft202012Validator

    check_digest(digest)
    record, ref = src.document(path, digest)
    schema, _ = src.document(SCHEMA, pre[SCHEMA])
    Draft202012Validator(schema).validate(record)
    require(record['risk'] is None and record['status'] == 'EXTRACTED' and record['spacing_um'] != 100,
            'Expected an original prospective EM-only extraction; use archive intake at 100 um')
    validate_matrix(record)
    for name in (STRICT_CLI, 'scripts/render_bb8_spacing_results.py',
                 *(f'src/qldpc_study/geometry_risk_{s}.py' for s in ('archive', 'em', 'exact', 'handoff', 'physics', 'pipeline'))):
        src.file(name, pre[name])
    out = _read_only_cli(src, STRICT_CLI, '--dry-run', '--matrix', ref['path'])
    require(out['status'] == 'DRY_RUN_ONLY' and out['physical_execution_admitted'] is False
            and out['matrix']['sha256'] == digest and out['matrix']['em_variant'] == 'primary'
            and out['matrix']['spacing_um'] == record['spacing_um'] and not out['matrix']['is_accepted_nominal'],
            'Predecessor result does not bind this EM-only record')
    src.file(path, digest)
    prov = record['provenance']
    for artifact in (prov['registration'], prov['raw_result'], record['mesh']['geometry_plan'],
                     record['mesh']['geometry_audit'], record['solver']['configuration'],
                     *(dict(path=r['path'], sha256=r['sha256']) for r in record['geometry'].values()
                       if isinstance(r, dict) and 'sha256' in r)):
        src.artifact(artifact)
    return dict(record, archive=None, canonical=ref, comparison='PROSPECTIVE_E9S_PREFLIGHT_ONLY',
                matrix_payload_sha256=signature({k: record[k] for k in ('C_F', 'C_inverse_per_F')}),
                predecessor_case_id=out['case_id'], predecessor_sources_sha256=signature(out['sources']))


def _warm_start(src, em, follow):
    prior = src.seal(PRIOR)
    registration = PRIOR / 'calibration/registration.json'
    result = PRIOR / 'calibration/result.json'
    reg, reg_ref = src.document(registration, prior[registration.as_posix()])
    published, result_ref = src.document(result, prior[result.as_posix()])
    outcome = published['outcome']
    selected = outcome['selected_microwave']
    classes = {'D4_Ry90', 'D4_Rx180', 'D5_Ry90', 'D5_Rx180'}
    require(reg['source_hashes'][follow['h12_result']] == em['raw_result']['sha256']
            and published['attempt']['registration_sha256'] == reg_ref['sha256']
            and published['family'] == reg['family'] == outcome['family'] != FAMILY
            and published['execution']['status'] == 'COMPLETED' and outcome['motif'] is None
            and set(selected) == classes and all(row['passed'] is True and len(row['holdouts']) == 3
                and all(h['passed'] is True for h in row['holdouts']) for row in selected.values()),
            'Prior local microwave warm start is not qualified')
    return dict(scope='ARCHIVED_LOCAL_MICROWAVES_ONLY', registration=reg_ref, result=result_ref, family=reg['family'],
                microwave={k: row['controls']['microwave_charge_coefficient_GHz'][0] for k, row in selected.items()},
                historical_stop=outcome['stop'], native_frame_GHz=outcome['native_h12_full_idle_dressed_frame_GHz'],
                common_frame_GHz=outcome['archived_frame_GHz'], h2_n01=published['worker']['h2_n01'])


def _fixed_comparator(src, follow, follow_ref):
    name = follow['h2_endpoint_paths']['fine_dt']
    row, ref = src.document(name, follow['hashes'][name])
    controls = follow['controls']
    recorded_fields = ('physical_duration_ns', 'microwave', 'flux', 'frames', 'events', 'output_calibration_angles_rad')
    require(row['status'] == 'PASS' and row['job']['arm'] == 'full'
            and all(row['best'][key] == controls[key] for key in recorded_fields), 'Fixed comparator archive mismatch')
    return dict(family=FIXED, source=follow_ref, waveform_sha256=signature(controls),
                h2_reference=ref, fixed_control_policy='ARCHIVE_ONLY', common_frame=follow['common_frame'],
                first_cycle_metrics=row['best']['cycles'][0]['metrics'],
                h12_no_parasitic_result=None)


def plan(root, *, archive=None, matrix=None, matrix_sha256=None, arms=None, role=None, levels=None,
         dt_ns=None, optimizer=None, waveform=None, producer_seal=None, diagnostic=False, calibration_intent=None,
         phase3_registration=None):
    """Resolve the administrative plan using only verified inputs. Never dispatch workers."""
    grid = endpoint_grid(arms, role, levels, dt_ns)
    require(archive is None or archive in ('h2_p3', 'h12_p3'), 'Unknown archive')
    require(matrix is None or archive is None, 'Use --archive or --matrix, not both')
    require(matrix is not None or matrix_sha256 is None, 'A matrix hash requires --matrix')
    src = Sources(root)
    pre = src.seal(PRE)
    registration, reg_ref = src.document(CAMPAIGN / 'registration.json')
    anchor, anchor_ref = src.document(NOMINAL, pre[NOMINAL])
    follow_path = PRE / 'em_sensitivity/h12_full_h_followup/registration.json'
    follow, follow_ref = src.document(follow_path, pre[follow_path.as_posix()])
    require(registration['campaign'] == CAMPAIGN.name and registration['nominal_C_sha256'] == anchor_ref['sha256']
            == follow['hashes'][NOMINAL] and follow['h2_canonical'] == NOMINAL
            and registration['terminal_order'] == follow['terminal_order'] == anchor['terminal_order'] == list(TERMINALS),
            'Campaign/archive anchor mismatch')
    if matrix is not None:
        matrix = src.root / matrix
        relative = matrix.resolve().relative_to(src.root).as_posix()
        known = {str(H2_HANDOFF): 'h2_p3', NOMINAL: 'h2_p3', str(H12_RESULT): 'h12_p3'}
        if relative in known:
            src.file(relative, matrix_sha256)
            archive = known[relative]
    if archive is not None or matrix is None:
        em = _archive_intake(src, pre, anchor, follow, archive or 'h2_p3')
    else:
        em = _external_intake(src, pre, matrix, matrix_sha256)
    warm = _warm_start(src, em, follow) if em['archive'] == 'h12_p3' else None
    fixed = _fixed_comparator(src, follow, follow_ref)
    family = FAMILY if warm is not None else FIXED if em['archive'] == 'h2_p3' else None
    handoff = dict(schema_version=1, family=family, matrix_sha256=em['matrix_payload_sha256'],
                   raw_result=em.get('raw_result', em.get('provenance', {}).get('raw_result')),
                   campaign=reg_ref, target=follow['target'], terminal_order=follow['terminal_order'],
                   EJ_GHz=follow['EJ_GHz'], origin_ns=follow['controls']['start_ns'],
                   warm_start_sha256=signature(warm) if warm else None,
                   fixed_waveform_sha256=fixed['waveform_sha256'])
    calibration = _calibration_intent(src, em, handoff, calibration_intent)
    search, frozen = _producer_inputs(src, handoff, warm, optimizer, waveform, producer_seal, diagnostic)
    stages = _stages(em, warm, search, frozen, calibration)
    phase3 = None
    phase3_result = search.get('phase3_result') if search else None
    if phase3_registration:
        require(search is not None and phase3_result is None,
                'Standalone Phase III preregistration requires Phase II readback without a final result packet')
        phase3 = _phase3_registration(src, handoff, warm, search, phase3_registration)
        stages.append(dict(name='phase3_preregistration', status=phase3['status'], detail='CZ2 only; no verified Phase III outcome'))
    if phase3_result:
        stages.append(dict(name='phase3_search', status=phase3_result['status'],
                           detail='Completed search verified; Phase II CZ1 holdout remains the only local pass'))
    for name in ('scripts/run_bb8_geometry_calibration.py', 'src/qldpc_study/__init__.py',
                 'src/qldpc_study/bb8_cz_workflow.py', 'src/qldpc_study/geometry_risk_pipeline.py'):
        src.file(name, pre.get(name))
    manifest = dict(schema_version=1, campaign=reg_ref, family=family, em=em, fixed_comparator=fixed,
                    warm_start=warm, producer_input=handoff, optimizer=search, frozen_waveform=frozen,
                    calibration_registration=calibration, phase3_registration=phase3,
                    endpoint_plan=grid, stages=stages, files=src.hashes, gates=registration['gates'],
                    resources=dict(readback_wall_seconds=WALL_SECONDS, **JOB_LIMITS),
                    runtime=dict(python=sys.version, interpreter=sys.executable,
                                 packages={x: version(x) for x in ('numpy', 'jsonschema')}))
    return manifest


def _producer_packet(src, producer_seal):
    if producer_seal is None:
        return FIRST_SEARCH, {}, None
    path, digest = producer_seal
    check_digest(digest)
    doc, ref = src.document(path, digest)
    if doc['kind'] == 'bb8-cz-producer-seal-v2':
        parent = dict(path=str(PRODUCTION_SEAL), sha256=PRODUCTION_SHA)
        require(set(doc) == {'kind', 'parent', 'phase3'} and doc['parent'] == parent,
                'Final Phase III seal must inherit the pinned Phase II production packet')
        search, packet, _ = _producer_packet(src, (parent['path'], parent['sha256']))
        return search, dict(packet, phase3=doc['phase3']), ref
    required = {'kind', 'search', 'holdouts', 'helpers'}
    require(required <= doc.keys() <= required | {'composition'} and doc['kind'] == 'bb8-cz-producer-seal-v1'
            and isinstance(doc['holdouts'], dict) and doc['holdouts'].keys() <= PAIRS.keys()
            and isinstance(doc['helpers'], dict) and doc['helpers'].keys() <= {'agent8', 'agent9', 'agent8_diagnostic'},
            'Malformed coordinator producer seal')
    search = doc['search']
    require(set(search) == set(FIRST_SEARCH) or set(search) == set(FIRST_SEARCH) | {'parent_handoff_sha256'},
            'Invalid sealed search references')
    if 'parent_handoff_sha256' in search:
        require(search['parent_handoff_sha256'] == FIRST_SEARCH['handoff']['sha256'], 'Successor must pin first-search ancestry')
        for key in FIRST_SEARCH:
            require(search[key]['path'] == str(PHASE2 / f'{key}.json'), 'Expected separate Phase II publication paths')
        src.artifact(FIRST_SEARCH['handoff'])
    else:
        require(search == FIRST_SEARCH, 'Unsealed replacement for first-search evidence')
    return search, doc, ref


def _pinned_document(src, ref):
    ref = src.artifact(ref)
    return src.document(ref['path'], ref['sha256'])


def _calibration_intent(src, em, handoff, intent):
    if intent is None:
        return None
    require(em['archive'] is None and em['comparison'] == 'PROSPECTIVE_E9S_PREFLIGHT_ONLY',
            'Generic calibration registration requires a vetted prospective EM-only matrix')
    path, digest = intent
    check_digest(digest)
    doc, ref = src.document(path, digest)
    caps = doc['caps']
    require(set(doc) == {'kind', 'matrix', 'matrix_payload_sha256', 'arm', 'warm_start', 'caps'}
            and doc['kind'] == 'bb8-cz-vetted-matrix-intent-v1' and doc['matrix'] == em['canonical']
            and doc['matrix_payload_sha256'] == handoff['matrix_sha256'] and doc['arm'] == 'full'
            and doc['warm_start'] == 'REVALIDATE_ON_THIS_MATRIX'
            and set(caps) == {'workers', 'threads', 'attempts', 'address_space_bytes', 'search_seconds', 'max_jobs'}
            and all(type(value) is int and value > 0 for value in caps.values())
            and caps['workers'] == caps['threads'] == caps['attempts'] == 1
            and caps['address_space_bytes'] <= CAP_BYTES and caps['search_seconds'] <= JOB_LIMITS['search_active_s']
            and caps['max_jobs'] <= 53, 'Invalid prospective calibration intent or resource envelope')
    return dict(intent=ref, status='PREREGISTRATION_VERIFIED_EXECUTION_UNIMPLEMENTED', spec=doc,
                blockers=['New-matrix optimizer adapter and matrix-specific microwave/native frame validation',
                          'Coordinator allocation, bounded geometry-specific search grid and target-host benchmark'])


def _agent7_search(src, handoff, warm, optimizer, search_refs):
    """Read Agent 7's published handoff and bind it to the registered full-H search."""
    name, digest = optimizer
    check_digest(digest)
    require(digest == search_refs['handoff']['sha256']
            and (src.root / name).resolve() == src.root / search_refs['handoff']['path'], 'Unsealed Agent 7 handoff')
    selection, ref = src.document(name, digest)
    reg, reg_ref = _pinned_document(src, search_refs['registration'])
    result, result_ref = _pinned_document(src, search_refs['result'])
    family = reg['family']
    successor = 'parent_handoff_sha256' in search_refs
    model, caps = reg['model'], reg['caps']
    expected_status = 'REGISTERED BEFORE PHASE II DRIVEN WORK' if successor else 'REGISTERED BEFORE DRIVEN WORK'
    require(selection['registration_sha256'] == reg_ref['sha256'] and selection['family'] == family == FIRST_FAMILY
            and reg['status'] == expected_status and model['arm'] == 'full'
            and dict(path=model['C_path'], sha256=model['C_file_sha256']) == handoff['raw_result']
            and all(model[k] == handoff[k] for k in ('terminal_order', 'EJ_GHz')) and model['charge_cutoff'] == 22
            and selection['origin_ns'] == reg['origin_ns'] == handoff['origin_ns']
            and all(selection[k] == reg[k] == warm[k] for k in ('native_frame_GHz', 'common_frame_GHz'))
            and reg['source_hashes'][handoff['campaign']['path']] == handoff['campaign']['sha256']
            and reg['source_hashes'][warm['result']['path']] == warm['result']['sha256'], 'Agent 7 registration identity mismatch')
    policy = reg['policy']
    require(all(type(caps[k]) is int and caps[k] == 1 for k in ('workers', 'threads', 'maximum_attempts'))
            and type(caps['RLIMIT_AS_bytes']) is int and 0 < caps['RLIMIT_AS_bytes'] <= CAP_BYTES
            and number(caps['active_seconds']) and 0 < caps['active_seconds'] <= (1800 if successor else JOB_LIMITS['search_active_s']),
            'Agent 7 registered resource limits exceeded')
    for module, checksum in reg['source_hashes'].items():
        src.artifact(dict(path=module, sha256=checksum))
    suffix = '_phase2' if successor else ''
    require(all(p in reg['source_hashes'] for p in (f'scripts/run_bb8_cz_search{suffix}.py',
                                                   f'src/qldpc_study/bb8_cz_search{suffix}.py')), 'Search code bindings missing')
    attempt = Path(reg['attempt'])
    require(str(attempt) == (PHASE2_ATTEMPT if successor else 'results/bb8_cz_search/attempt-01'),
            'Invalid or reused Agent 7 attempt path')
    for name in ('attempt', 'execution', 'worker', 'outcome'):
        raw, _ = src.document(attempt / f'{name}.json')
        require(raw == result[name], f'Agent 7 published {name} differs from raw receipt')
    execution, worker = result['execution'], result['worker']
    outcome = result['outcome']
    require(result['attempt']['registration_sha256'] == reg_ref['sha256'] and execution['status'] == 'COMPLETED'
            and execution['returncode'] == 0 and number(execution['active_wall_seconds'])
            and 0 <= execution['active_wall_seconds'] <= caps['active_seconds']
            and worker['address_space_cap'] == [caps['RLIMIT_AS_bytes']] * 2
            and all(worker['threads'].get(key) == '1' for key in THREADS),
            'Agent 7 execution receipt is incomplete or outside its allocation')
    if successor:
        prior, _ = _pinned_document(src, FIRST_SEARCH['result'])
        require(all(reg['source_hashes'][ref['path']] == ref['sha256'] for ref in FIRST_SEARCH.values()),
                'Phase II registration does not bind immutable Phase I ancestry')
        _phase2_budget(reg, result, prior['execution']['active_wall_seconds'])
    else:
        jobs, counts = policy['max_jobs'], outcome['count']
        limits = {'benchmark': 3, 'screen': 32, 'promotion': 12, 'finalist': 6}
        require(jobs.keys() == counts.keys() == limits.keys() and all(type(jobs[k]) is type(counts[k]) is int
                and 0 <= counts[k] <= jobs[k] <= limits[k] for k in limits), 'Agent 7 job counts exceed registration')
    rows = selection['pairs']
    chosen = outcome['chosen']
    diagnostic_rows = selection['diagnostic_pairs'] if successor else {}
    diagnostic_keys = outcome['diagnostic'] if successor else {}
    require(isinstance(rows, dict) and rows.keys() == chosen.keys() and rows.keys() <= PAIRS.keys()
            and isinstance(diagnostic_rows, dict) and diagnostic_rows.keys() == diagnostic_keys.keys()
            and diagnostic_rows.keys() <= PAIRS.keys() and not rows.keys() & diagnostic_rows.keys()
            and len(set((*chosen.values(), *diagnostic_keys.values()))) == len(chosen) + len(diagnostic_keys),
            'Invalid Agent 7 pair coverage')
    selected = {}
    for name, row in (rows | diagnostic_rows).items():
        controls = row['controls']
        key = row['candidate_digest']
        check_digest(key)
        require(signature(controls) == row['controls_sha256'] and controls['family'] == reg['family']
                and controls['terminal_pair'] == PAIRS[name] and controls['model'] == model
                and controls['origin_ns'] == handoff['origin_ns'] and controls['no_microwave'] is True
                and all(controls[k] == warm[k] for k in ('native_frame_GHz', 'common_frame_GHz'))
                and type(row['levels']) is int and [row['levels'], row['dt_ns']] == [9, .025]
                == reg['policy']['levels_and_dt_ns']['finalist']
                and type(row['primary_engineering_gate_passed']) is bool, f'Invalid Agent 7 finalist identity: {name}')
        check_digest(row['receipt_sha256'])
        finalist, finalist_ref = src.document(attempt / f'finalist-{key}.json', row['receipt_sha256'])
        freeze, _ = src.document(attempt / f'frozen-{key}.json')
        claim, _ = src.document(attempt / f'claim-{key}.json')
        dynamics = dict(flux=controls['flux'], levels=row['levels'], dt_ns=row['dt_ns'], scan=False)
        check_digest(controls['selection_point_digest'])
        if successor:
            parent = freeze['l9_projected_panel_digest']
            check_digest(parent)
            panel, panel_ref = src.document(attempt / f'panel-{parent}.json', result['panel'][parent]['receipt_sha256'])
            require(controls['selection_point_digest'] == key and panel['finalist_key'] == key
                    and result['panel'][parent] == dict(panel, receipt_sha256=panel_ref['sha256']), 'Phase II projected parent mismatch')
        else:
            parent = controls['selection_point_digest']
        claim_ref = src.file(attempt / f'claim-{key}.json')
        published_claim = dict(claim, receipt_sha256=claim_ref['sha256']) if successor else claim
        require(key == (chosen | diagnostic_keys)[name]
                and row == result['finalist' if successor else 'finalists'][key] == dict(finalist, receipt_sha256=finalist_ref['sha256'])
                and freeze['candidate_digest'] == key and freeze['controls'] == controls
                and freeze['controls_sha256'] == row['controls_sha256'] and freeze['frozen_before_explicit'] is True
                and published_claim == result['registered_claims'][key]
                and claim == dict(candidate_digest=key, role='explicit_finalist' if successor else 'finalist', parent=parent, dynamics=dynamics)
                and signature(dict(model=model, dynamics=dynamics)) == key,
                f'Agent 7 finalist differs from sealed or pre-explicit receipts: {name}')
        arrays = {k: row['arrays'][k] for k in ('path', 'sha256')}
        require(arrays['path'] == str(attempt / f'finalist-{key}.npz'), 'Noncanonical finalist state path')
        src.artifact(arrays)
        metrics = row['diagnostics']['native']
        gate = _selection_gate(metrics, row['trace'])
        require(gate == row['primary_engineering_gate_passed'], f'Agent 7 gate disagrees with saved metrics: {name}')
        eligible = gate
        if successor:
            phases = row['diagnostics']['native_phases']
            pair = '-'.join(map(str, PAIRS[name]))
            errors = phases['conditional_pair_error_rad'][pair]
            require(isinstance(errors, list) and len(errors) == 4 and all(number(x) for x in errors), 'Malformed phase errors')
            phase = (phases['phase_free_basis_return'] >= .995 and phases['min_ideal_relative_diagonal'] >= .5
                     and max(map(abs, errors)) <= .1 and phases['spectator_conditional_spread_rad'] <= .1)
            eligible = gate and phase
            require(row['strict_phase_and_basis_gates_passed'] is phase and row['selection_eligible_for_holdout'] is eligible
                    and eligible == (name in chosen), 'Phase II eligibility disagrees with frozen receipt')
        holdout_spec = _holdout_spec(name, row, finalist_ref, arrays)
        selected[name] = {k: row[k] for k in ('candidate_digest', 'controls_sha256', 'primary_engineering_gate_passed',
                                               'receipt_sha256')}
        selected[name].update(eligible_for_holdout=eligible, native_metrics={k: metrics[k] for k in ('average_target_overlap', 'average_final_leakage',
                                                                     'worst_final_leakage')}, holdout_spec=holdout_spec)
    status = ('NO_CANDIDATE' if not selected else 'PARTIAL_SELECTION' if selected.keys() != PAIRS.keys()
              else 'SELECTION_GATE_FAILED' if not all(r['eligible_for_holdout'] for r in selected.values())
              else 'SELECTED_FOR_HOLDOUT')
    return dict(receipt=ref, registration=reg_ref, result=result_ref, status=status, selected=selected)


def _phase2_budget(reg, result, prior_seconds):
    policy, caps = reg['policy'], reg['caps']
    out, execution = result['outcome'], result['execution']
    require(reg['prior_active_seconds'] == prior_seconds
            and reg['combined_active_seconds_ceiling'] == prior_seconds + caps['active_seconds'] <= JOB_LIMITS['search_active_s']
            and execution['combined_active_wall_seconds'] == prior_seconds + execution['active_wall_seconds']
            and type(policy['benchmark_max']) is int and 0 <= len(result['benchmark']) <= policy['benchmark_max'] <= 2
            and type(policy['max_screen_families']) is int and len(reg['grid']) == 2
            and sum(map(len, reg['grid'])) <= policy['max_screen_families'] <= 56
            and len(out['screen_count']) == len(out['finalized_count']) == len(policy['raw_limits']) == 2
            and all(type(out['screen_count'][i]) is int and 0 <= out['screen_count'][i] <= len(reg['grid'][i]) for i in range(2))
            and all(type(out['finalized_count'][i]) is type(policy['raw_limits'][i]) is int
                    and 0 <= out['finalized_count'][i] <= policy['raw_limits'][i] <= (3, 4)[i] for i in range(2))
            and sum(out['screen_count']) == len(result['screen']) and sum(out['finalized_count']) == len(result['finalist'])
            and type(policy['diagnostic_job_max']) is int and 0 <= len(result['diagnostic']) <= policy['diagnostic_job_max'] <= 4,
            'Phase II job counts or combined wall budget exceed registration')


def _phase3_registration(src, handoff, warm, search, registration):
    """Check the new coordinator registration without accepting any result or executing its runner."""
    path, digest = registration
    check_digest(digest)
    require((src.root / path).resolve() == src.root / PHASE3_REGISTRATION
            and search['receipt']['path'] == str(PHASE2 / 'handoff.json'), 'Wrong Phase III registration or ancestry')
    reg, ref = src.document(path, digest)
    phase2, _ = _pinned_document(src, search['result'])
    expected_parents = [*FIRST_SEARCH.values(), *(search[k] for k in ('receipt', 'registration', 'result'))]
    model, caps, policy = (reg[k] for k in ('model', 'caps', 'policy'))
    spent = phase2['execution']['combined_active_wall_seconds']
    require(reg['status'] == 'REGISTERED BEFORE PHASE III DRIVEN WORK' and reg['family'] == 'h12_p3_cz_flux_search_phase3'
            and reg['attempt'] == 'results/bb8_cz_search/phase3-attempt-01' and model['arm'] == 'full'
            and dict(path=model['C_path'], sha256=model['C_file_sha256']) == handoff['raw_result']
            and all(model[k] == handoff[k] for k in ('terminal_order', 'EJ_GHz')) and model['charge_cutoff'] == 22
            and reg['origin_ns'] == handoff['origin_ns'] and reg['flux_limit_Phi0'] == [0, .3]
            and all(reg[k] == warm[k] for k in ('native_frame_GHz', 'common_frame_GHz'))
            and all(reg['source_hashes'][parent['path']] == parent['sha256'] for parent in expected_parents),
            'Phase III model or immutable parent mismatch')
    require(all(type(caps[k]) is int and caps[k] == 1 for k in ('workers', 'threads', 'maximum_attempts'))
            and caps['RLIMIT_AS_bytes'] == CAP_BYTES and number(caps['active_seconds'])
            and 0 < caps['active_seconds'] <= policy['maximum_active_seconds'] <= 1900
            and reg['prior_active_seconds'] == spent
            and reg['combined_active_seconds_ceiling'] == spent + caps['active_seconds'] <= JOB_LIMITS['search_active_s']
            and 0 < len(reg['grid']) <= policy['screen_limit'] <= 93 and 0 < policy['finalist_limit'] <= 10
            and policy['levels_and_dt_ns'] == {'screen': [7, .05], 'finalist': [9, .025]},
            'Phase III allocation exceeds registered limits')
    require(all(p in reg['source_hashes'] for p in ('scripts/run_bb8_cz_search_phase3.py',
                                                   'src/qldpc_study/bb8_cz_search_phase3.py')),
            'Phase III code bindings missing')
    for item in reg['grid']:
        edge = item['edge']
        require(type(edge['node']) is int and edge['node'] == PAIRS['CZ2'][0]
                and number(edge['start_ns']) and edge['start_ns'] >= handoff['origin_ns'], 'Non-CZ2 Phase III edge')
        for branch in ('rise', 'fall_reverse'):
            require(edge[branch] and all(number(t) and t > 0 and number(a) and 0 <= a <= .3
                    and shape in ('raised_cosine', 'quintic_smoothstep') for t, a, shape in edge[branch]),
                    'Malformed Phase III piecewise edge')
    for name, checksum in reg['source_hashes'].items():
        src.artifact(dict(path=name, sha256=checksum))
    return dict(status='REGISTERED_CZ2_ONLY_AWAIT_COMPLETED_EVIDENCE', registration=ref, screen_recipes=len(reg['grid']),
                combined_active_seconds_ceiling=reg['combined_active_seconds_ceiling'])


PHASE3_OBJECTIVES = ('overlap', 'mean_leakage', 'worst_leakage', 'basis_return', 'min_diagonal',
                     'active_phase_rad', 'spectator_spread_rad')


def _phase3_utilization(metrics):
    """Seven frozen engineering objectives in the Phase III registration."""
    o, mean, worst, ret, diag, active, spread = metrics
    return max((1-o)/(1-.99), mean/.001, worst/.001, (1-ret)/(1-.995), (1-diag)/.5, active/.1, spread/.1)


def _phase3_finalist_objectives(arrays, row):
    import numpy as np
    from .bb8_recalibration import framed_map

    controls = row['controls']
    V = arrays['idle_embedding']
    require(V.shape == (9**4, 16) and np.isfinite(V).all()
            and np.linalg.norm(V.conj().T @ V - np.eye(16), 2) <= 1e-9, 'Invalid Phase III embedding')
    traces = ('after_rise', 'after_hold', 'after_fall')
    require(tuple(item['boundary'] for item in row['trace']) == traces, 'Incomplete Phase III explicit trajectory')
    for name, boundary in zip(traces, row['trace'], strict=True):
        W = arrays[name]
        require(W.shape == V.shape and np.isfinite(W).all(), 'Invalid Phase III physical columns')
        defect = float(np.linalg.norm(W.conj().T @ W - np.eye(16), 2))
        require(defect <= 1e-9 and abs(defect-boundary['isometry_defect']) <= 1e-12, 'Phase III isometry mismatch')
    raw = V.conj().T @ W
    require(np.linalg.norm(raw-arrays['raw_map'], 2) <= 1e-10, 'Phase III raw map differs from saved physical columns')
    start, end = controls['flux']['times_ns'][0], controls['flux']['times_ns'][-1]
    (stamp, angles), = controls['frame_events_rad']
    require(end == stamp and abs(end-start-row['duration_ns']) <= 1e-10 and len(angles) == 4
            and all(number(angle) and (angle == 0 if i < 2 else abs(angle) <= math.pi) for i, angle in enumerate(angles)),
            'Invalid Phase III frame clock or active fit')
    views = {}
    for frame in ('native', 'common'):
        views[frame] = framed_map(raw, controls[f'{frame}_frame_GHz'], end-start, angles,
                                  start_since_origin_ns=start-controls['origin_ns'])
        require(np.linalg.norm(views[frame]-arrays[f'{frame}_map'], 2) <= 1e-10, 'Phase III frame readback mismatch')
    M = views['native']
    survival = np.linalg.svd(M, compute_uv=False)**2
    diagonal = np.diag(M) * np.tile([1, 1, 1, -1], 4)
    phase = np.angle(diagonal).reshape(2, 2, 2, 2)
    active = np.angle(np.exp(1j*np.diff(np.diff(phase, axis=2), axis=3)))
    increments = [np.diff(phase, axis=i).ravel() for i in (0, 1)]
    spread = max(np.max(np.abs(np.angle(np.exp(1j*(x[:, None]-x[None, :]))))) for x in increments)
    return tuple(map(float, ((survival.sum()+abs(diagonal.sum())**2)/(16*17),
                             np.clip(1-survival.mean(), 0, 1), np.clip(1-survival[-1], 0, 1),
                             np.mean(abs(diagonal)**2), np.min(abs(diagonal)), np.max(abs(active)), spread)))


def _phase3_completed(src, handoff, warm, search, refs):
    """Verify the completed CZ2 failure packet; keep Phase II choices and holdouts separate."""
    import numpy as np

    published = {'registration', 'handoff', 'result'}
    receipts = {'attempt', 'execution', 'worker', 'outcome'}
    raw = Path('results/bb8_cz_search/phase3-attempt-01')
    require(set(refs) == published | receipts and all(refs[k]['path'] == str(PHASE3_REGISTRATION.parent / f'{k}.json')
            for k in published) and all(refs[k]['path'] == str(raw / f'{k}.json') for k in receipts),
            'Incomplete or noncanonical Phase III result seal')
    reg_ref = refs['registration']
    registration = _phase3_registration(src, handoff, warm, search, (reg_ref['path'], reg_ref['sha256']))
    doc = {k: _pinned_document(src, ref)[0] for k, ref in refs.items()}
    reg, result, pick, execution, out = (doc[k] for k in ('registration', 'result', 'handoff', 'execution', 'outcome'))
    require(all(result[k] == doc[k] for k in receipts) and doc['attempt']['registration_sha256'] == pick['registration_sha256']
            == reg_ref['sha256'] and reg['family'] == pick['family'] and execution['status'] == 'COMPLETED'
            and execution['returncode'] == 0 and 0 < out['elapsed_seconds'] <= execution['active_wall_seconds'] <= reg['caps']['active_seconds']
            and execution['combined_active_wall_seconds'] == reg['prior_active_seconds'] + execution['active_wall_seconds']
            <= registration['combined_active_seconds_ceiling'] and doc['worker']['address_space_cap'] == [CAP_BYTES]*2
            and all(doc['worker']['threads'][k] == '1' for k in THREADS), 'Phase III attempt identity or allocation mismatch')
    require(out['screen_count'] == len(result['screen']) == registration['screen_recipes']
            and out['finalist_count'] == len(result['finalist']) == len(result['panel']) == len(result['frozen'])
            == reg['policy']['finalist_limit'] and len(result['benchmark']) == 2
            and len(result['diagnostic']) <= reg['policy']['perturb_recipe_max'] and out['stops'] == [],
            'Incomplete Phase III screen/finalist ledger')
    require(pick['pairs'] == out['chosen'] == pick['validation_specs'] == {} and set(pick['diagnostic_pairs']) == set(out['diagnostic']) == {'CZ2'},
            'Phase III failure packet cannot contain eligible or validation candidates')
    require(reg['policy']['caps'] == dict(overlap=.99, leakage=.001, basis_return=.995, min_diagonal=.5, phase=.1, isometry=1e-9),
            'Unexpected Phase III engineering objectives')
    # Rebind every published row to its raw JSON and, where present, its exact array bytes.
    for tag in ('registered_claims', 'benchmark', 'screen', 'panel', 'frozen', 'finalist', 'diagnostic'):
        for key, row in result[tag].items():
            check_digest(key)
            stem = ('claim' if tag == 'registered_claims' else tag) + '-' + key
            if tag == 'benchmark':
                stem = f'benchmark-L{result["registered_claims"][key]["levels"]}'
            saved, _ = src.document(raw / f'{stem}.json', row['receipt_sha256'])
            require(row == dict(saved, receipt_sha256=row['receipt_sha256']) and row['candidate_digest'] == key,
                    f'Phase III raw {tag} mismatches published row')
            if 'arrays' in row:
                arrays = {field: row['arrays'][field] for field in ('path', 'sha256')}
                require(arrays['path'] == str(raw / f'{stem}.npz'), 'Unexpected Phase III array path')
                src.artifact(arrays)
    ranks, objectives = {}, {}
    for key, row in result['finalist'].items():
        controls = row['controls']
        panel_key = controls['panel_digest']
        claim, panel, frozen = (result[tag][ident] for tag, ident in (
            ('registered_claims', key), ('panel', panel_key), ('frozen', key)))
        edge = controls['edge']
        edge_sha = signature(dict(node=edge['node'], start_ns=float(edge['start_ns']), **{
            branch: [[float(t), float(amp), shape] for t, amp, shape in edge[branch]] for branch in ('rise', 'fall_reverse')}))
        require(controls['model'] == reg['model'] and controls['family'] == reg['family'] and controls['terminal_pair'] == PAIRS['CZ2']
                and all(controls[k] == reg[k] for k in ('native_frame_GHz', 'common_frame_GHz', 'origin_ns'))
                and controls == frozen['controls'] and frozen['frozen_before_explicit'] is True
                and signature(controls) == row['controls_sha256'] == frozen['controls_sha256']
                and claim['role'] == 'explicit_finalist' and claim['parent'] == panel_key and claim['edge'] == edge
                and edge_sha == claim['edge_sha256'] and panel['finalist_key'] == key and result['screen'][panel['parent']]['edge'] == edge
                and row['hold_ns'] == controls['hold_ns'] == claim['hold_ns'] and row['independent_holdout_status'] == 'NOT RUN'
                and [row['levels'], row['dt_ns']] == [claim['levels'], claim['dt_ns']] == [9, .025]
                and signature(dict(model=reg['model'], edge_sha256=edge_sha, levels=9, dt_ns=.025, hold_ns=row['hold_ns'])) == key,
                'Phase III frozen model, registry, or projected parent mismatch')
        with np.load(src.root / row['arrays']['path'], allow_pickle=False) as arrays:
            rebuilt = _phase3_finalist_objectives(arrays, row)
        metrics = tuple(row['metrics'][k] for k in PHASE3_OBJECTIVES)
        with np.load(src.root / panel['arrays']['path'], allow_pickle=False) as arrays:
            i = panel['center_index']
            require(arrays['hold_ns'][i] == row['hold_ns'] and np.array_equal(arrays['fit_output_Z_rad'][i], controls['frame_events_rad'][0][1])
                    and np.max(abs(arrays['metrics'][i]-metrics)) <= 5e-10, 'Phase III projected center differs from frozen finalist')
        _agree(list(metrics), list(rebuilt), 'Phase III explicit finalist objectives')
        util = _phase3_utilization(metrics)
        neighbor = row['frozen_hold_neighborhood']
        worst = max(_phase3_utilization(tuple(m[k] for k in PHASE3_OBJECTIVES)) for m in neighbor['metrics'])
        _agree(row['utilization'], util, 'Phase III center utilization')
        _agree(neighbor['max_utilization'], worst, 'Phase III neighborhood utilization')
        require(row['selection_eligible_for_holdout'] is False and min(util, _phase3_utilization(rebuilt)) > 1,
                'Phase III eligibility contradicts state readback')
        ranks[key] = (worst, util, row['duration_ns'])
        o, mean, loss, ret, _, active, spread = metrics
        objectives[key] = (-o, mean, loss, -ret, active, spread, row['duration_ns'])
    front = [key for key, value in objectives.items() if not any(
        all(a <= b for a, b in zip(other, value, strict=True)) and other != value for other in objectives.values())]
    best = min(ranks, key=ranks.get)
    best_row = result['finalist'][best]
    require(front == result['explicit_nondominated'] == pick['explicit_nondominated']
            and out['diagnostic']['CZ2'] == best and pick['diagnostic_pairs']['CZ2'] == best_row
            and out['hold_points'] == sum(r['hold_points'] for r in result['screen'].values()) + sum(r['holds'] for r in result['panel'].values()),
            'Phase III ranking, objectives, or hold count mismatch')
    return dict(status='COMPLETED_NO_ELIGIBLE_CZ2', receipts=refs, eligible_CZ2=False,
                explicit_finalists=len(ranks), nondominated_finalists=len(front), hold_points=out['hold_points'],
                active_wall_seconds=execution['active_wall_seconds'], combined_active_wall_seconds=execution['combined_active_wall_seconds'],
                diagnostic=dict(candidate_digest=best, controls_sha256=best_row['controls_sha256'], metrics=best_row['metrics'],
                                duration_ns=best_row['duration_ns'], utilization=best_row['utilization']))


def _selection_gate(metrics, trace):
    overlap, mean, worst = (metrics[k] for k in ('average_target_overlap', 'average_final_leakage', 'worst_final_leakage'))
    require(all(number(v) and -1e-10 <= v <= 1 + 1e-10 for v in (overlap, mean, worst)) and mean <= worst + 1e-10
            and {'after_rise', 'after_hold', 'after_fall'} <= {r['boundary'] for r in trace}
            and all(number(r['isometry_defect']) and r['isometry_defect'] >= 0 for r in trace), 'Malformed finalist metrics or trace')
    return overlap >= .99 and max(mean, worst) <= .001 and max(r['isometry_defect'] for r in trace) <= 1e-9


def _holdout_spec(gate, row, finalist, arrays):
    c = row['controls']
    pulse = c['flux']
    require(set(pulse) == {'node', 'start_ns', 'amplitude', 'ramp_ns', 'hold_ns', 'shape'}
            and pulse['shape'] in ('sin2', 'quintic') and type(pulse['node']) is int and pulse['node'] == PAIRS[gate][0]
            and c['outside_window_flux_Phi0'] == 0, 'Unsupported finalist flux format')
    start, amplitude, ramp, hold = (pulse[k] for k in ('start_ns', 'amplitude', 'ramp_ns', 'hold_ns'))
    origin = c['origin_ns']
    require(all(number(x) for x in (start, amplitude, ramp, hold)) and start >= origin
            and 0 < amplitude <= .3 and ramp > 0 and hold >= 0, 'Invalid finalist flux coordinates')
    end = start + (2*ramp + hold)
    (stamp, angles), = c['frame_events_rad']
    require(number(end) and stamp == end and c['start_since_origin_ns'] == start-origin and len(angles) == 4
            and all(number(x) and (abs(x) <= math.pi if i in PAIRS[gate] else x == 0) for i, x in enumerate(angles)),
            'Invalid finalist clock or active-frame angles')
    shape = {'sin2': 'raised_cosine', 'quintic': 'quintic_smoothstep'}[pulse['shape']]
    times, values, shapes = [start, start+ramp, end], [0, amplitude, 0], [shape, shape]
    if hold:
        times.insert(2, start + (ramp + hold))
        values.insert(2, amplitude)
        shapes.insert(1, 'linear')
    require(all(a < b for a, b in zip(times, times[1:])), 'Non-increasing finalist flux knots')
    return dict(family='B', gate=gate, target=gate, terminal_order=list(TERMINALS), matrix_sha256=c['model']['C_file_sha256'],
                anchor=dict(levels=row['levels'], dt_ns=row['dt_ns'], charge_cutoff=22),
                flux=dict(node=pulse['node'], times_ns=times, values_Phi0=values, shapes=shapes),
                frame=dict(origin_ns=origin, native_GHz=c['native_frame_GHz'], common_GHz=c['common_frame_GHz'],
                           output_angles_rad=angles), selection_receipt=finalist, selection_states=arrays)


HOLDOUT_GRID = {'anchor': [9, .025], 'dt': [9, .0125], 'L': [11, .025], 'joint': [11, .0125]}


def _helper(src, packet, key, name):
    ref = packet.get('helpers', {}).get(key)
    require(isinstance(ref, dict) and ref.get('path') == name, f'Coordinator seal must pin {key} read-only helper')
    src.artifact(ref)


def _holdout_readback(src, packet, search):
    results = {}
    for gate, refs in packet.get('holdouts', {}).items():
        required = {'registration', 'execution', 'decision'}
        require(gate in search['selected'] and required <= refs.keys() <= required | {'publication'},
                'Holdout has no corresponding sealed finalist or is missing references')
        selected = search['selected'][gate]
        reg, reg_ref = _pinned_document(src, refs['registration'])
        runtime, execution_ref = _pinned_document(src, refs['execution'])
        decision, decision_ref = _pinned_document(src, refs['decision'])
        spec = selected['holdout_spec']
        attempt = Path(reg['attempt'])
        helper = packet.get('helpers', {}).get('agent9', {})
        expected_spec_hash = signature({k: v for k, v in spec.items() if k not in ('selection_receipt', 'selection_states')})
        require(reg['status'] == 'REGISTERED_BEFORE_BENCHMARK_OR_DYNAMICS' and reg['spec'] == spec
                and reg.get('candidate_digest', selected['candidate_digest']) == selected['candidate_digest']
                and reg['spec_sha256'] == expected_spec_hash and reg['grid'] == HOLDOUT_GRID
                and reg['max_driven_jobs'] == 4 and reg['threads'] == 1 and reg['address_space_bytes'] == CAP_BYTES
                and reg['budget_seconds'] == JOB_LIMITS['refinement_active_s']
                and reg['source_hashes'][VALIDATE_CLI] == helper.get('sha256')
                and not attempt.is_absolute() and '..' not in attempt.parts and len(attempt.parts) >= 3 and attempt.parts[0] == 'results'
                and execution_ref['path'] == str(attempt / 'execution.json') and decision_ref['path'] == str(attempt / 'decision.json')
                and runtime['registration_sha256'] == reg_ref['sha256'] and runtime['decision_sha256'] == decision_ref['sha256']
                and runtime['status'] == 'COMPLETED' and number(runtime['wall_seconds_including_registration'])
                and 0 <= runtime['wall_seconds_including_registration'] <= reg['budget_seconds'], 'Agent 9 holdout identity or budget mismatch')
        for name, digest in reg['source_hashes'].items():
            src.artifact(dict(path=name, sha256=digest))
        _helper(src, packet, 'agent9', VALIDATE_CLI)
        reviewed = _read_only_cli(src, VALIDATE_CLI, 'review', reg_ref['path'])
        status = reviewed['status']
        require(status == decision['status'] and status in ('LOCAL_CZ_PASS', 'LOCAL_CZ_FAIL', 'SELECTION_VETO', 'BUDGET_VETO'),
                'Agent 9 did not verify the sealed decision')
        if status in ('LOCAL_CZ_PASS', 'LOCAL_CZ_FAIL'):
            for field in ('engineering_passed', 'numerical_passed'):
                require(type(reviewed[field]) is bool and reviewed[field] == decision[field], 'Agent 9 decisions disagree')
            require(set(reviewed['rows']) == {'selection', *HOLDOUT_GRID} and
                    set(reviewed['comparisons']) == {'selection:anchor', 'anchor:dt', 'anchor:L', 'L:joint', 'dt:joint', 'anchor:joint'}
                    and (status == 'LOCAL_CZ_PASS') == (reviewed['numerical_passed'] and reviewed['engineering_passed']),
                    'Incomplete Agent 9 factorial holdout')
        admitted = status == 'LOCAL_CZ_PASS' and selected['eligible_for_holdout']
        publication_ref = None
        if 'publication' in refs:
            publication, publication_ref = _pinned_document(src, refs['publication'])
            require(publication['candidate_digest'] == selected['candidate_digest'] and publication['registration'] == reg_ref
                    and publication['execution'] == runtime and publication['receipts']['execution'] == execution_ref
                    and publication['receipts']['decision'] == decision_ref, 'Agent 9 publication ancestry mismatch')
            for name, receipt in publication['receipts'].items():
                require(receipt['path'] == str(attempt / f'{name}.json'), 'Unexpected Agent 9 publication receipt path')
                src.artifact(receipt)
            admit, _ = _pinned_document(src, publication['receipts']['admission'])
            require(admit == publication['measured_admission'] and admit['registration_sha256'] == reg_ref['sha256'],
                    'Agent 9 publication benchmark or admission mismatch')
            _agree(publication['independent_readback'], reviewed, 'Agent 9 published readback')
        results[gate] = dict(status=status, local_admission=admitted, registration=reg_ref,
                             execution=execution_ref, decision=decision_ref, publication=publication_ref)
    return results


def _agree(saved, reviewed, label):
    """Compare documentary and rebuilt records, allowing only numerical roundoff."""
    if isinstance(saved, dict) and isinstance(reviewed, dict) and saved.keys() == reviewed.keys():
        for key in saved:
            _agree(saved[key], reviewed[key], f'{label}.{key}')
    elif isinstance(saved, list) and isinstance(reviewed, list) and len(saved) == len(reviewed):
        for left, right in zip(saved, reviewed, strict=True):
            _agree(left, right, label)
    elif number(saved) and number(reviewed):
        require(math.isclose(saved, reviewed, rel_tol=1e-10, abs_tol=1e-10), f'{label} differs')
    else:
        require(type(saved) is type(reviewed) and saved == reviewed, f'{label} differs')


def _diagnostic_composition(src, packet, handoff, search):
    refs = packet['composition']
    raw = Path('results/bb8_cz_composition/attempt-01')
    require(set(refs) == {'registration', 'attempt', 'physical_input', 'admission', 'execution', 'outcome'}
            and all(refs[k]['path'] == str(raw / f'{k}.json') for k in refs.keys() - {'registration'})
            and refs['registration']['path'] == str(CAMPAIGN / 'composition/phase2_diagnostic_registration.json'),
            'Unexpected chronological diagnostic paths')
    docs = {name: _pinned_document(src, ref)[0] for name, ref in refs.items()}
    reg, attempt, physical, admission, execution, outcome = (docs[k] for k in (
        'registration', 'attempt', 'physical_input', 'admission', 'execution', 'outcome'))
    digest = refs['registration']['sha256']
    pairs = reg['pair_candidates']
    require(reg['kind'] == 'bb8-cz-chronological-phase2-diagnostic-v1' and reg['arm'] == 'full'
            and reg['gate_admission'] is execution['gate_admission'] is outcome['gate_admission'] is False
            and reg['physical_model'] == handoff['raw_result'] and reg['handoff'] == search['receipt']
            and reg['search_registration_sha256'] == search['registration']['sha256']
            and reg['search_result_sha256'] == search['result']['sha256']
            and [row['gate'] for row in pairs] == list(PAIRS)
            and [reg['levels'], reg['cutoff'], reg['dt_ns']] == outcome['registered_settings'] == [7, 22, .025]
            and attempt['registration_sha256'] == execution['registration_sha256'] == outcome['registration_sha256']
            == physical['source_registration_sha256'] == digest and execution['status'] == 'COMPLETED'
            and execution['outcome'] == refs['outcome'] and outcome['status'] == 'COMPLETE_DIAGNOSTIC',
            'Chronological diagnostic identity/admission mismatch')
    caps = reg['caps']
    require(caps['attempts'] == caps['complete_motifs'] == caps['numerical_threads'] == physical['threads'] == 1
            and caps['address_space_bytes'] == physical['address_space_bytes'] == CAP_BYTES
            and caps['retry_or_setting_substitution'] is False and admission['admitted'] is True
            and 0 < admission['benchmark_seconds'] <= caps['maximum_benchmark_seconds'] <= 90
            and 0 < admission['forecast_seconds'] < admission['remaining_seconds']
            and 0 < execution['elapsed_seconds'] <= caps['real_wall_seconds_including_benchmark'] <= JOB_LIMITS['composition_active_s'],
            'Chronological diagnostic resource mismatch')
    for row in pairs:
        gate = row['gate']
        selected = search['selected'][gate]
        src.file(Path(PHASE2_ATTEMPT) / f'frozen-{selected["candidate_digest"]}.json', row['pre_explicit_sha256'])
        require(row['id'] == selected['candidate_digest'] == physical['standalone_local'][gate]['candidate_digest']
                and row['finalist_sha256'] == selected['receipt_sha256']
                and row['local_engineering_passed'] is selected['primary_engineering_gate_passed'],
                f'Chronological diagnostic used a different finalist: {gate}')
    _helper(src, packet, 'agent8_diagnostic', DIAGNOSTIC_CLI)
    code = {ref['path']: src.artifact(ref)['sha256'] for ref in attempt['sources']}
    require(code[DIAGNOSTIC_CLI] == packet['helpers']['agent8_diagnostic']['sha256'] and COMPOSE_CLI in code,
            'Chronological reviewer source identity mismatch')
    src.artifact(execution['last_boundary'])
    reviewed = _read_only_cli(src, DIAGNOSTIC_CLI, 'review', digest)
    require(reviewed['execution'] == execution and len(reviewed['readback_boundaries']) == execution['completed_boundaries']
            == len(outcome['boundaries']) == len(physical['boundaries_ns'])-1 == 17, 'Incomplete chronological readback')
    for saved, scored, endpoint in zip(outcome['boundaries'], reviewed['readback_boundaries'], physical['boundaries_ns'][1:], strict=True):
        require(saved['checkpoint'] == scored['checkpoint'] and saved['end_ns'] == scored['endpoint_ns'] == endpoint,
                'Chronological readback endpoint or artifact mismatch')
        src.artifact(saved['checkpoint'])
    _agree(outcome['metrics']['native'], reviewed['native'], 'Chronological native-frame scores')
    _agree(outcome['metrics']['common'], reviewed['archived'], 'Chronological archived-frame scores')
    native = reviewed['native']
    return dict(status='COMPLETE_DIAGNOSTIC_READBACK', arm='full', gate_admission=False, numerics=[7, 22, .025],
                verified_boundaries=len(reviewed['readback_boundaries']), duration_ns=reviewed['duration_ns'],
                native=native, common=reviewed['archived'], receipts=refs, comparator_available=False,
                motif_precision_established=False)


def _producer_inputs(src, handoff, warm, optimizer, waveform, producer_seal=None, diagnostic=False):
    require(not (optimizer or waveform or producer_seal or diagnostic) or handoff['family'] == FAMILY,
            'Producer inputs require h12 Family B')
    require(optimizer is not None or not (waveform or producer_seal or diagnostic), 'Producer options require an Agent 7 handoff')
    if optimizer is None:
        return None, None
    search_refs, packet, seal_ref = _producer_packet(src, producer_seal)
    search = _agent7_search(src, handoff, warm, optimizer, search_refs)
    search.update(seal=seal_ref, holdouts=_holdout_readback(src, packet, search),
                  failed_best_usage='DIAGNOSTIC_ONLY' if diagnostic else 'WITHHELD')
    if 'phase3' in packet:
        search['phase3_result'] = _phase3_completed(src, handoff, warm, search, packet['phase3'])
    if 'composition' in packet and diagnostic:
        search['diagnostic_composition'] = _diagnostic_composition(src, packet, handoff, search)
    if waveform is None:
        return search, None
    name, digest = waveform
    check_digest(digest)
    freeze, freeze_ref = src.document(name, digest)
    require(freeze['kind'] == 'bb8-cz-composition-v1' and freeze['purpose'] in ('admitted', 'diagnostic')
            and freeze['model_sha256'] == handoff['raw_result']['sha256']
            and freeze['agent7_handoff'] == search['receipt'], 'Invalid Agent 8 plan, handoff or model')
    if freeze['purpose'] == 'diagnostic':
        require(diagnostic and search['selected'].keys() == PAIRS.keys(), 'Diagnostic composition requires explicit --diagnostic and both finalists')
    else:
        require(not diagnostic and search['status'] == 'SELECTED_FOR_HOLDOUT'
                and search['holdouts'].keys() == PAIRS.keys() and all(x['local_admission'] for x in search['holdouts'].values()),
                'Admitted composition requires two passing independent holdouts and two passing finalists')
    jobs = freeze['jobs']
    fields = {'arm', 'levels', 'dt_ns', 'wall_seconds', 'measured_split_seconds_per_step',
              'stationary_seconds_per_build', 'setup_seconds', 'benchmark'}
    require(isinstance(jobs, list) and 1 <= len(jobs) <= 8 and jobs[0]['arm'] == 'full'
            and all(set(job) == fields and job['arm'] in ARMS and type(job['levels']) is int
                    and job['levels'] in (5, 7, 9, 11) and number(job['dt_ns']) and job['dt_ns'] in (.05, .025, .0125, .00625)
                    and number(job['wall_seconds']) and job['wall_seconds'] > 0 for job in jobs)
            and len({(j['arm'], j['levels'], j['dt_ns']) for j in jobs}) == len(jobs)
            and sum(j['wall_seconds'] for j in jobs) <= JOB_LIMITS['composition_active_s'],
            'Invalid Agent 8 job numerics, comparator arms or resource caps')
    for job in jobs:
        src.artifact(job['benchmark'])
    for pair, key in zip(freeze['pairs'], ('CZ1', 'CZ2'), strict=True):
        finalist = src.artifact(pair['agent7_finalist'])
        require(finalist['sha256'] == search['selected'][key]['receipt_sha256'], f'Agent 8 changed {key} finalist')
        holdout = search['holdouts'].get(key, {})
        require(pair['agent9_registration'] == holdout.get('registration') and pair['agent9_execution'] == holdout.get('execution'),
                f'Agent 8 references an unverified Agent 9 holdout: {key}')
    code = {item['path']: src.artifact(item)['sha256'] for item in freeze['sources']}
    _helper(src, packet, 'agent8', COMPOSE_CLI)
    require(code.get(COMPOSE_CLI) == packet['helpers']['agent8']['sha256'] and 'src/qldpc_study/bb8_cz_composition.py' in code,
            'Agent 8 compiler sources missing or changed')
    contents = _read_only_cli(src, COMPOSE_CLI, 'inspect', freeze_ref['path'], freeze_ref['sha256'])
    require(contents['start_ns'] == handoff['origin_ns'] and len(contents['flux']) == 2 and len(contents['microwave']) == 8
            and contents['frequencies_GHz'] == {'native': warm['native_frame_GHz'], 'common': warm['common_frame_GHz']},
            'Agent 8 compiled waveform clock or frame mismatch')
    src.file(freeze_ref['path'], digest)
    return search, dict(receipt=freeze_ref, purpose=freeze['purpose'], waveform=contents,
                        by_arm=dict.fromkeys(ARMS, signature(contents)),
                        policy='SAME_FULL_SELECTED_PHYSICAL_WAVEFORM_NO_COMPARATOR_REFIT')


def _stages(em, warm, search, frozen, calibration=None):
    def stage(name, status, detail):
        return dict(name=name, status=status, detail=detail)

    stages = [stage('em_intake', 'VERIFIED', em['comparison'])]
    if em['archive'] == 'h2_p3':
        return stages + [stage('archive_regression', 'PROVENANCE_ONLY', 'Accepted h2 anchor and fixed controls verified')]
    if not warm:
        return stages + [stage('campaign_registration', calibration['status'] if calibration else 'BLOCKED',
                               'Matrix-bound intent only; no matching optimizer executable' if calibration else
                               'Prospective E9S input outside registered search scope')]
    holdouts = search['holdouts'] if search else {}
    composition = search.get('diagnostic_composition') if search else None
    validation = ('LOCAL_CZ_HOLDOUTS_VERIFIED' if holdouts.keys() == PAIRS.keys() and all(x['local_admission'] for x in holdouts.values())
                  else 'LOCAL_CZ_VETO_RETAINED' if any(not x['local_admission'] for x in holdouts.values())
                  else 'PARTIAL_HOLDOUTS' if holdouts else 'BLOCKED')
    stages.append(stage('warm_start', 'ARCHIVE_VERIFIED', 'Four local microwave choices; earlier CZ veto retained'))
    stages += [stage('cz_search', search['status'] if search else 'BLOCKED',
                     ('Agent 7 readback; failed best ' + search['failed_best_usage']) if search else 'Await Agent 7 registered selection'),
               stage('freeze_waveform', ('DIAGNOSTIC_ONLY' if frozen['purpose'] == 'diagnostic' else 'ARTIFACTS_VERIFIED') if frozen else 'BLOCKED',
                     'One artifact for both arms' if frozen else 'Await successful selection and Agent 8 waveform receipt'),
               stage('independent_validation', validation, 'Separate dt/L factorial readback of frozen local CZs; motif not admitted'),
                stage('motif_composition', 'BLOCKED', 'Full-only chronological diagnostic verified; CZ2 remains unadmitted'
                      if composition else 'Requires independent validation and allocation'),
                stage('logical_risk', 'BLOCKED', 'Requires admitted motif, transport and matched controls')]
    if composition:
        stages.append(stage('chronological_diagnostic', composition['status'], 'Full-H saved-state review; diagnostic only'))
    return stages


def cache_plan(cache, manifest, *, resume=False):
    """Write-once per-case manifest and stage receipts; rebuild only a missing suffix."""
    case_id = signature(manifest)
    directory = Path(cache).resolve() / case_id
    require(not directory.is_symlink(), 'Symlinked case directory')

    def member(name):
        path = directory / name
        require(not path.is_symlink(), f'Symlinked cache member: {name}')
        return path

    member('.lock')
    if resume:
        require(member('manifest.json').is_file(), 'No prepared case with this manifest identity to resume')
    reused = []
    written = []
    with exclusive(directory):
        immutable_json(member('manifest.json'), manifest)
        previous = case_id
        missing = False
        pending = []
        for index, stage in enumerate(manifest['stages']):
            path = member(f'{index:02d}-{stage["name"]}.json')
            definition = dict(case_id=case_id, index=index, parent_sha256=previous, stage=stage)
            previous = signature(definition)
            row = dict(definition=definition, sha256=previous)
            if path.exists():
                require(not missing and signature(load(path)) == signature(row), f'Invalid stage checkpoint: {path}')
                reused.append(stage['name'])
            else:
                missing = True
                pending.append((path, row))
                written.append(stage['name'])
        for path, row in pending:
            immutable_json(path, row)
    return dict(case=str(directory), reused=reused, written=written)


PROBE_SETTINGS = dict(L=5, cutoff=22, dt_ns=.05)
PROBE_MAX_SECONDS = 90
PROBE_SOURCES = ('hamiltonian', 'fused_charge_propagation', 'pulse_calibration', 'stationary_propagation',
                 'dynamics', 'validated_propagation')


def targeted_knobs(root, manifest, pair):
    """Static local resonance coordinates read from the selected signed matrix."""
    require(manifest['calibration_registration'] is not None and manifest['em']['archive'] is None
            and isinstance(pair, str) and pair in PAIRS, 'Targeted probes require a vetted matrix, intent and --probe-pair')
    from scipy.optimize import brentq
    from .hamiltonian import TransmonSystem

    em = manifest['em']
    src = Sources(root)
    for name, digest in manifest['files'].items():
        # Core provenance already checked by plan(); rebind the input and entry points here.
        if name in (em['canonical']['path'], 'scripts/run_bb8_geometry_calibration.py', 'src/qldpc_study/bb8_cz_workflow.py'):
            src.file(name, digest)
    for name in PROBE_SOURCES:
        src.file(f'src/qldpc_study/{name}.py')
    model = TransmonSystem(em['C_F'], manifest['producer_input']['EJ_GHz'], PROBE_SETTINGS['L'], PROBE_SETTINGS['cutoff'])
    node, data = PAIRS[pair]

    def gap(flux):
        energies = model.modes[node].spectrum(flux)[0]
        return float(energies[2] - energies[1] - model.modes[data].energies[1])

    grid = [i * .3 / 32 for i in range(33)]
    sampled = [gap(x) for x in grid]
    landings = []
    candidates = {}
    for detuning in (-5, 0, 5):
        target = detuning / 1000
        roots = [x for x, value in zip(grid, sampled, strict=True) if value == target]
        for lo, hi, a, b in zip(grid[:-1], grid[1:], sampled[:-1], sampled[1:], strict=True):
            if (a-target) * (b-target) < 0:
                roots.append(float(brentq(lambda flux: gap(flux)-target, lo, hi)))
        roots = sorted(set(roots))
        if len(roots) != 1 or not 0 < roots[0] <= .3:
            landings.append(dict(detuning_MHz=detuning, status='UNRESOLVED_OR_NONUNIQUE', observed_roots=roots))
            continue
        amplitude = roots[0]
        landings.append(dict(detuning_MHz=detuning, status='STATIC_SEED', peak_Phi0=amplitude))
        for ramp in (10, 20):
            for hold in (0, 20, 60):
                pulse = dict(node=node, start_ns=0., amplitude=amplitude, ramp_ns=ramp, hold_ns=hold)
                key = signature(dict(matrix=em['matrix_payload_sha256'], pair=pair, pulse=pulse, settings=PROBE_SETTINGS))
                candidates[key] = pulse
    # Registry identity includes the actual generated candidate list and all code/version bindings.
    definition = dict(kind='bb8-cz-targeted-probe-v1', parent_case_id=signature(manifest), matrix=em['canonical'],
                      C_F=em['C_F'], EJ_GHz=manifest['producer_input']['EJ_GHz'], pair=pair,
                      intent_caps=manifest['calibration_registration']['spec']['caps'],
                      settings=PROBE_SETTINGS, files=src.hashes, scipy=version('scipy'), landings=landings,
                      candidates=candidates)
    return dict(status='STATIC_KNOBS_ONLY', registry_id=signature(definition), definition=definition)


def _probe_grant(src, registry, stage, reference):
    require(reference is not None, 'A coordinator-pinned --probe-grant is required')
    path, expected = reference
    check_digest(expected)
    grant, ref = src.document(path, expected)
    caps = registry['definition']['intent_caps']
    fields = {'kind', 'stage', 'registry_id', 'hostname', 'interpreter_sha256', 'wall_seconds', 'address_space_bytes',
              'threads', 'attempts', 'candidate', 'benchmark'}
    require(set(grant) == fields and grant['kind'] == 'bb8-cz-targeted-probe-grant-v1' and grant['stage'] == stage
            and grant['registry_id'] == registry['registry_id'] and grant['hostname'] == socket.gethostname()
            and grant['interpreter_sha256'] == sha(sys.executable) and type(grant['wall_seconds']) is int
            and 0 < grant['wall_seconds'] <= min(PROBE_MAX_SECONDS, caps['search_seconds'])
            and grant['address_space_bytes'] == CAP_BYTES == caps['address_space_bytes']
            and type(grant['threads']) is type(grant['attempts']) is int and grant['threads'] == grant['attempts'] == 1,
            'Probe grant identity, host or caps mismatch')
    require(registry['definition']['candidates'], 'The targeted registry has no usable probe candidates')
    if stage == 'benchmark':
        require(grant['benchmark'] is None and grant['candidate'] is None, 'Benchmark cannot name a candidate')
    else:
        require(grant['candidate'] in registry['definition']['candidates'] and isinstance(grant['benchmark'], dict),
                'Grant does not select a registered candidate and measured benchmark')
    return grant, ref


def _probe_forecast(benchmark, registry, grant):
    definition = registry['definition']
    pulse = definition['candidates'][grant['candidate']]
    dt = definition['settings']['dt_ns']
    steps = sum(math.ceil(d/dt) for d in (pulse['ramp_ns'], pulse['hold_ns'], pulse['ramp_ns']))
    require(benchmark['kind'] == 'bb8-cz-probe-measured-v1' and benchmark['registry_id'] == registry['registry_id']
            and benchmark['hostname'] == grant['hostname'] and benchmark['interpreter_sha256'] == grant['interpreter_sha256']
            and benchmark['settings'] == definition['settings'] and benchmark['steps'] == 8
            and number(benchmark['wall_seconds']) and 0 < benchmark['wall_seconds'] <= PROBE_MAX_SECONDS
            and type(benchmark['peak_RSS_KiB']) is int and 0 < benchmark['peak_RSS_KiB'] * 1024 * 1.5 < CAP_BYTES
            and all(number(benchmark[k]) and 0 < benchmark[k] <= benchmark['wall_seconds'] for k in
                    ('setup_seconds', 'seconds_per_step')), 'Missing or inapplicable measured benchmark')
    estimate = 1.5 * (benchmark['setup_seconds'] + steps * benchmark['seconds_per_step']) + 10
    require(estimate < grant['wall_seconds'], 'Propagator forecast exceeds granted wall time')
    return estimate


def _probe_worker(parent_pid, registry, grant, directory):
    import ctypes
    import resource
    import signal

    require(ctypes.CDLL(None, use_errno=True).prctl(1, signal.SIGKILL, 0, 0, 0) == 0
            and os.getppid() == parent_pid, 'Probe parent-death guard failed')
    for resource_id, cap in ((resource.RLIMIT_AS, CAP_BYTES), (resource.RLIMIT_CPU, grant['wall_seconds']),
                             (resource.RLIMIT_FSIZE, 4 * 1024**2)):
        soft, hard = resource.getrlimit(resource_id)
        cap = min(n for n in (soft, hard, cap) if n != resource.RLIM_INFINITY)
        resource.setrlimit(resource_id, (cap, cap))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    require(all(os.environ.get(name) == '1' for name in THREADS), 'Single-thread probe guard missing')

    from .fused_charge_propagation import FusedChargeSplit
    from .hamiltonian import TransmonSystem
    from .pulse_calibration import PlateauFlux
    from .stationary_propagation import SegmentContext
    import numpy as np

    began = time.monotonic()
    definition = registry['definition']
    settings = definition['settings']
    dt = settings['dt_ns']
    system = TransmonSystem(definition['C_F'], definition['EJ_GHz'], settings['L'], settings['cutoff'])
    initial = system.computational_embedding()
    V = initial['embedding']
    split = FusedChargeSplit(system)
    require(V.shape == (settings['L']**4, 16) and initial['minimum_assignment_weight'] >= .5
            and np.count_nonzero(system.couplings_GHz) == 12, 'Failed full-H dressed-input guard')
    setup = time.monotonic() - began
    if grant['stage'] == 'benchmark':
        # The candidate is not touched. Time a driven full-column synthetic edge only.
        pulse = PlateauFlux(node=PAIRS[definition['pair']][0], start_ns=0., amplitude=.22, ramp_ns=8*dt, hold_ns=0.)
        start = time.monotonic()
        row = split.evolve(SegmentContext(0., 8*dt, flux=[pulse]), dt, embedding=V)
        elapsed = time.monotonic()-start
        require(row['steps'] == 8 and row['propagated_isometry_defect'] <= 1e-9, 'Invalid synthetic probe benchmark')
        immutable_json(directory / 'benchmark.json', dict(kind='bb8-cz-probe-measured-v1', registry_id=registry['registry_id'],
                       hostname=grant['hostname'], interpreter_sha256=grant['interpreter_sha256'], settings=settings, steps=8,
                       wall_seconds=time.monotonic()-began, setup_seconds=setup, seconds_per_step=elapsed/8,
                       peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
        return

    pulse = PlateauFlux(**definition['candidates'][grant['candidate']])
    cuts = sorted({0., pulse.ramp_ns, pulse.ramp_ns + pulse.hold_ns, pulse.duration_ns})
    W = V
    checks = []
    for lo, hi in zip(cuts, cuts[1:]):
        result = split.evolve(SegmentContext(lo, hi, flux=[pulse]), dt, embedding=W)
        W = result['final_states']
        iso = float(np.linalg.norm(W.conj().T @ W - np.eye(16), 2))
        require(np.isfinite(W).all() and iso <= 1e-9, 'Raw probe isometry guard failed')
        checks.append(dict(start_ns=lo, end_ns=hi, isometry_defect=iso, steps=result['steps']))
    projected = V.conj().T @ W
    survival = np.linalg.svd(projected, compute_uv=False)**2
    endpoint = directory / 'endpoint.npz'
    with endpoint.open('xb') as stream:
        np.savez(stream, embedding=V, states=W, raw_map=projected)
    immutable_json(directory / 'probe.json', dict(status='RAW_STANDALONE_DIAGNOSTIC_ONLY', candidate=grant['candidate'],
                   checks=checks, average_leakage=float(1-survival.mean()), worst_leakage=float(1-survival.min()),
                   endpoint_sha256=sha(endpoint), wall_seconds=time.monotonic()-began, gate_admission=False))


def execute_probe(root, registry, stage, grant_ref, *, deadline):
    """Run one hard-capped worker. Recorded reservations are never retried."""
    import multiprocessing as mp
    import resource

    require(stage in ('benchmark', 'propagate'), 'Unknown probe operation')
    src = Sources(root)
    grant, ref = _probe_grant(src, registry, stage, grant_ref)
    target = Path(root).resolve() / CACHE / 'targeted'
    require(target.resolve() == target and not (target / '.lock').is_symlink(), 'Targeted registry may not be symlinked')
    base = target / registry['registry_id']
    require(not base.is_symlink(), 'Targeted case may not be symlinked')
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    require(all(limit == resource.RLIM_INFINITY or limit >= CAP_BYTES for limit in (soft, hard)), 'Inherited AS cap is below the registered cap')
    with exclusive(target):
        base.mkdir(exist_ok=True)
        immutable_json(base / 'registry.json', registry)
        forecast = None
        if stage == 'propagate':
            bench, bench_ref = _pinned_document(src, grant['benchmark'])
            expected = (base / 'benchmark/benchmark.json').relative_to(src.root).as_posix()
            completion = load(base / 'benchmark/execution.json')
            require(bench_ref['path'] == expected and completion == dict(status='COMPLETED', artifact=bench_ref),
                    'Benchmark was not completed by this registry')
            forecast = _probe_forecast(bench, registry, grant)
            previous = load(base / 'benchmark/reservation.json')['grant']
            prior_grant, _ = _pinned_document(src, previous)
            cap = registry['definition']['intent_caps']['search_seconds']
            require(prior_grant['wall_seconds'] + grant['wall_seconds'] <= cap, 'Probe pair exceeds cumulative intent wall cap')
        available = deadline - time.monotonic()
        require(grant['wall_seconds'] < available, 'Grant does not fit remaining command watchdog')
        # This registry allows one benchmark and one candidate launch; no per-job retries.
        directory = base / stage
        directory.mkdir(exist_ok=False)
        immutable_json(directory / 'reservation.json', dict(grant=ref, forecast_seconds=forecast))
        child = mp.get_context('fork').Process(target=_probe_worker, args=(os.getpid(), registry, grant, directory))
        try:
            child.start()
            child.join(grant['wall_seconds'])
        finally:
            if child.pid and child.is_alive():
                child.kill()
                child.join()
        report_path = directory / ('benchmark.json' if stage == 'benchmark' else 'probe.json')
        if child.exitcode != 0 or not report_path.is_file():
            immutable_json(directory / 'execution.json', dict(status='FAILED_OR_DEADLINE', exit_code=child.exitcode))
            raise ValueError('Targeted attempt stopped; reservation retained')
        result, artifact = src.document(report_path)
        immutable_json(directory / 'execution.json', dict(status='COMPLETED', artifact=artifact))
    return dict(receipt=artifact, result=result)
