"""Guards for the pre-EM handoff, with no calls to a mesh or solver runner."""

from copy import deepcopy
import hashlib
import importlib.util
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace

import numpy as np
import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/render_bb8_spacing_results.py"
spec = importlib.util.spec_from_file_location("render_bb8_spacing_results", SCRIPT)
handoff = importlib.util.module_from_spec(spec)
spec.loader.exec_module(handoff)


@pytest.fixture(scope="module")
def archived():
    return handoff.archive()


def test_archived_example_and_generated_templates(archived):
    records, _, validator, _, _ = archived
    authoritative = handoff.load(handoff.ROOT / handoff.EM)
    assert records[100]["C_F"] == authoritative["C_F"]
    assert records[100]["C_inverse_per_F"] == authoritative["C_inverse_per_F"]
    assert records[100]["mesh"]["H1_degrees_of_freedom"] == 44450560
    assert handoff.validate_record(records[100], records, validator)["mesh_bytes"].endswith("BYTES_NOT_CHECKED")
    for d, offsets, y_margin in [(80, [10, -10], 1010), (120, [-10, 10], 990), (160, [-30, 30], 970)]:
        r = records[d]
        assert r["geometry"]["row_y_offsets_um"] == offsets
        assert r["geometry"]["clearance_to_chip_edge_um"] == [1000, 1000, y_margin, y_margin]
        assert r["geometry"]["interrow_ground_strip_um"] == d - 60
        assert r["C_F"] is r["C_inverse_per_F"] is r["risk"] is None
        assert handoff.validate_record(r, records, validator) is None
    folder = handoff.ROOT / handoff.FOLDER / "examples"
    for d, r in records.items():
        path = folder / ("nominal_100.json" if d == 100 else f"dan_{d}.template.json")
        assert handoff.load(path) == r


def test_reject_changed_geometry_units_or_nominal(archived):
    records, _, validator, _, _ = archived
    for field, value in [("terminal_order", ["D4", "X0", "X1", "D5"]), ("C_F", records[100]["C_F"]),
                         ("units", {**records[80]["units"], "C_F": "fF"})]:
        with pytest.raises(ValueError, match="Schema"):
            handoff.validate_record({**records[80], field: value}, records, validator)
    with pytest.raises(ValueError, match="E9S template"):
        r = {**records[80], "geometry": {**records[80]["geometry"], "row_y_offsets_um": [0, 0]}}
        handoff.validate_record(r, records, validator)
    with pytest.raises(ValueError, match="archive-only"):
        r = deepcopy(records[100])
        r["C_F"][0][0] *= 1.01
        handoff.validate_record(r, records, validator)


def test_extracted_sidecar_must_bind_mesh_solver_and_matrix(archived, tmp_path):
    records, _, validator, _, _ = archived
    r = deepcopy(records[100])
    r.update(status="EXTRACTED", spacing_um=80, geometry=records[80]["geometry"])
    c = np.asarray(r["C_F"])*1.01  # Synthetic test fixture, not evidence.
    r.update(C_F=c.tolist(), C_inverse_per_F=np.linalg.inv(c).tolist())
    r["provenance"].update(run_id="test-run", acceptance_record=None)
    r["mesh"]["artifact"]["sha256"] = "a"*64

    def sidecar(name, value):
        p = tmp_path / name
        handoff.write_json(p, value)
        return handoff.artifact(name, hashlib.sha256(p.read_bytes()).hexdigest())

    for parent, key in [("mesh", "geometry_plan"), ("solver", "configuration"), ("provenance", "registration")]:
        r[parent][key] = sidecar(key + ".json", {"fixture": True})
    raw = handoff.load(handoff.ROOT / records[100]["provenance"]["raw_result"]["path"])
    raw.update(spacing_um=80, run_id="test-run", terminal_order=handoff.TERMINALS, mesh_sha256="a"*64,
               solver_configuration_sha256=r["solver"]["configuration"]["sha256"])
    raw["matrix"].update(C_F=deepcopy(r["C_F"]), C_inverse_per_F=r["C_inverse_per_F"],
                         energies_J=[1.01*e for e in raw["matrix"]["energies_J"]])
    r["provenance"]["raw_result"] = sidecar("raw.json", raw)
    audit = handoff.load(handoff.ROOT / records[100]["mesh"]["geometry_audit"]["path"])
    audit.update(mesh_sha256="a"*64, spacing_um=80, geometry=r["geometry"], expected_terminal_order=handoff.TERMINALS,
                 solver_configuration_sha256=r["solver"]["configuration"]["sha256"])
    for check in ("fixed-chip-e9s-polygons-and-gaps", "primary-solver-and-units"):
        audit["checks"].append(dict(check_id=check, status="PASS", observed="synthetic fixture"))
    r["mesh"]["geometry_audit"] = sidecar("audit.json", audit)
    assert handoff.validate_record(r, records, validator, tmp_path)["minimum_eigenvalue_F"] > 0
    audit["spacing_um"] = 120
    r["mesh"]["geometry_audit"] = sidecar("audit.json", audit)
    with pytest.raises(ValueError, match="does not bind"):
        handoff.validate_record(r, records, validator, tmp_path)
    raw["matrix"]["C_F"][0][0] = 1e-12
    r["provenance"]["raw_result"] = sidecar("raw.json", raw)
    with pytest.raises(ValueError, match="matching the reported matrix"):
        handoff.validate_record(r, records, validator, tmp_path)
    (tmp_path / "raw.json").write_text("{}")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        handoff.validate_record(r, records, validator, tmp_path)


def test_nominal_reuse_is_diagnostic_and_denominators_differ(archived):
    records, config, validator, nominal, ideal = archived
    validated = {d: handoff.validate_record(rec, records, validator) for d, rec in records.items()}
    result = handoff.summarize(records, validated, config, nominal, ideal)
    point = result["points"][100]
    assert point["risk_status"] == "UNRESOLVED" and point["gate_pass"] == {"full": False, "no_parasitic": False}
    assert point["mutual_aF"]["D4-D5"] == pytest.approx(241.4516462156)
    row = point["contexts"]["x/dark/0"]
    assert row["delta_full_minus_matched"] == pytest.approx(0.0007444642942949)
    assert row["ratios"]["full_vs_same_d_no_parasitic"]["ratio"] == pytest.approx(0.993407641386934)
    assert row["ratios"]["full_vs_own_100um"]["ratio"] == 1.0
    assert row["ratios"]["full_vs_own_100um"]["factor_two"] == "UNRESOLVED_MARGIN"
    assert result["admitted_tested_spacings_um"] == result["registered_factor_two_points"] == []
    assert result["safe_spacing_um"] is result["distance_factor_two_threshold_um"] is None
    assert all("mutual_aF" not in result["points"][d] for d in (80, 120, 160))


def test_margin_bound_and_disconnected_admitted_set(archived):
    templates, config, _, nominal, ideal = archived
    records = deepcopy(templates)
    for d, delta in [(80, -0.0007), (120, 0.00038), (160, 0.00010)]:
        risk = deepcopy(nominal)  # Unit-test fixture for the prospective decision only.
        risk["checks"] = {"test_fixture": True}
        for gate in risk["gates"].values():
            gate.update(average_target_overlap=0.999, average_final_leakage=0.0001, worst_final_leakage=0.0003)
        for row in risk["contexts"].values():
            row.update(rates=dict(full=0.2+delta, independent_full=0.2, no_parasitic=0.09, independent_no_parasitic=0.09),
                       rate_margins={k: 2e-5 for k in handoff.ARMS}, delta_margins={"EM": 2e-5, "dynamics": 2e-5})
        records[d].update(risk=risk, status="EXTRACTED", C_F=templates[100]["C_F"])
    result = handoff.summarize(records, {d: {"fixture": True} for d in records}, config, nominal, ideal)
    assert result["admitted_tested_spacings_um"] == [80, 160]
    assert result["smallest_admissible_tested_spacing_um"] == 80
    assert result["safe_spacing_um"] is result["distance_factor_two_threshold_um"] is None
    assert result["points"][80]["contexts"]["x/dark/0"]["delta_resolved"]
    assert not result["points"][160]["contexts"]["x/dark/0"]["delta_resolved"]
    assert {p["spacing_um"] for p in result["registered_factor_two_points"]} == {80, 160}
    assert all(not p["comparison"].endswith("own_100um") for p in result["registered_factor_two_points"])


@pytest.mark.parametrize("p,ref,mp,mr,outcome", [
    (0.20, 0.0, 0.0, 0.0, "UNDEFINED_REFERENCE"),
    (0.22, 0.10, 0.001, None, "UNRESOLVED_MARGIN"),
    (0.20, 0.10, 0.001, 0.001, "UNRESOLVED_MARGIN"),
    (0.22, 0.10, 0.001, 0.001, "AT_LEAST_FACTOR_TWO"),
    (0.18, 0.10, 0.001, 0.001, "BELOW_FACTOR_TWO"),
])
def test_factor_two_with_positive_reference_and_margin(p, ref, mp, mr, outcome):
    assert handoff.factor_two(p, ref, mp, mr)["factor_two"] == outcome


@pytest.mark.parametrize('scenario', ['complete', 'partial-EM', 'LSD-veto', 'gauge-blocked'])
def test_immutable_evaluate_export_renders_real_wire_format(archived, tmp_path, monkeypatch, scenario):
    """Synthetic sidecars and rates never leave pytest's private scratch repo."""
    from qldpc_study.geometry_risk_handoff import CAMPAIGN, CONFIGS, record_signature
    from qldpc_study.geometry_risk_pipeline import (ARMS, CONTEXTS, DECODERS, ROLES, checkpoint, gate_screen,
                                                   immutable_json, point_decision, sha, signature)

    monkeypatch.syspath_prepend(str(SCRIPT.parent))
    monkeypatch.setitem(sys.modules, 'render_bb8_spacing_results', handoff)
    import run_bb8_geometry_risk as pipeline

    records, config, validator, nominal, ideal = archived
    source_root = pipeline.ROOT
    files = (*pipeline.code_inputs(), *CONFIGS)
    for name in files:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_root / name, target)
    monkeypatch.setattr(pipeline, 'ROOT', tmp_path)
    monkeypatch.setattr(pipeline, 'CAMPAIGN_ROOT', tmp_path / CAMPAIGN)
    monkeypatch.setattr(handoff, 'archive', lambda _root=tmp_path: archived)
    ledger = tmp_path / CAMPAIGN / 'synthetic-test'
    ledger.mkdir(parents=True)
    grant = ledger / 'grant.json'
    immutable_json(grant, {'campaign_id': ledger.name})
    duration = nominal['gates']['full']['duration_ns']
    frozen = {'physical_duration_ns': duration}
    prepared = {}

    def fixture_record(label, shift):
        record = deepcopy(records[100])
        record.update(status='EXTRACTED', spacing_um=120, geometry=records[120]['geometry'])
        C = np.asarray(record['C_F']) * shift
        record.update(C_F=C.tolist(), C_inverse_per_F=np.linalg.inv(C).tolist())
        record['provenance'].update(run_id='synthetic-test-' + label, acceptance_record=None)
        mesh_digest = hashlib.sha256(('primary' if label == 'h2_p2' else label).encode()).hexdigest()
        record['mesh']['artifact']['sha256'] = mesh_digest
        directory = ledger / ('source-' + label)
        directory.mkdir()
        source_hashes = {}

        def sidecar(name, value):
            path = directory / name
            immutable_json(path, value)
            relative = path.relative_to(tmp_path).as_posix()
            source_hashes[relative] = sha(path)
            return handoff.artifact(relative, sha(path))

        from qldpc_study.geometry_risk_em import variant_settings, verify_variant_extraction
        h, p, tol = variant_settings(label)
        plan = handoff.load(source_root / records[100]['mesh']['geometry_plan']['path'])
        native = handoff.load(source_root / records[100]['solver']['configuration']['path'])
        plan['mesh']['in_plane_near_um'] = h
        native['Solver']['Order'] = p
        native['Solver']['Linear']['Tol'] = tol
        record['mesh'].update(near_edge_mesh_length_um=h, geometry_plan=sidecar('geometry_plan.json', plan))
        record['solver'].update(field_order=p, linear_relative_tolerance=tol, configuration=sidecar('configuration.json', native))
        record['provenance']['registration'] = sidecar('registration.json', {'synthetic_fixture': label})
        solver_hash = record['solver']['configuration']['sha256']
        raw = handoff.load(source_root / records[100]['provenance']['raw_result']['path'])
        raw.update(spacing_um=120, run_id=record['provenance']['run_id'], terminal_order=handoff.TERMINALS,
                   mesh_sha256=mesh_digest, solver_configuration_sha256=solver_hash)
        raw['matrix'].update(C_F=C.tolist(), C_inverse_per_F=record['C_inverse_per_F'],
                             energies_J=[shift * x for x in raw['matrix']['energies_J']])
        record['provenance']['raw_result'] = sidecar('raw.json', raw)
        audit = handoff.load(source_root / records[100]['mesh']['geometry_audit']['path'])
        audit.update(mesh_sha256=mesh_digest, spacing_um=120, geometry=record['geometry'],
                     expected_terminal_order=handoff.TERMINALS, solver_configuration_sha256=solver_hash)
        for check in ('fixed-chip-e9s-polygons-and-gaps', 'primary-solver-and-units' if label == 'primary' else 'variant-solver-and-units'):
            audit['checks'].append(dict(check_id=check, status='PASS', observed='synthetic fixture'))
        if label != 'primary':
            audit.update(numerical_variant=label)
            audit[f'H1_p{p}'] = record['mesh']['H1_degrees_of_freedom']
            verify_variant_extraction(record, label, raw, audit, native, plan, handoff.AUDIT_CHECKS)
            with pytest.raises(ValueError, match='mandatory material'):
                verify_variant_extraction(record, label, raw, {**audit, 'checks': audit['checks'][-1:]}, native, plan, handoff.AUDIT_CHECKS)
        record['mesh']['geometry_audit'] = sidecar('audit.json', audit)
        path = directory / 'matrix.json'
        immutable_json(path, record)
        summary = dict(spacing_um=120, path=str(path), sha256=sha(path), em_status='EXTRACTED', em_variant=label,
                       raw_result_sha256=record['provenance']['raw_result']['sha256'], solver_configuration_sha256=solver_hash,
                       record_sha256=record_signature(record), is_accepted_nominal=False)
        return path, record, summary, SimpleNamespace(inputs=source_hashes, label=label, C=C)

    def grid(role, label):
        full_changes = {'primary': {'reference': 0, 'time': 10, 'basis': -20}, 'h4_p3': {'reference': 20}, 'h2_p2': {'reference': -25}}
        changes = full_changes[label]
        difference = changes.get(role, changes['reference']) * 1e-6
        rows = []
        for b, bridge, p in CONTEXTS:
            for decoder in DECODERS:
                delta = .000392 if scenario == 'LSD-veto' and decoder == 'BP_LSD' else .0001
                rows.append(dict(basis=b, bridge=bridge, leaked_one=p, decoder=decoder, ideal=.08,
                                 full=.08+delta+difference, independent_full=.08+.8*difference,
                                 no_parasitic=.09, independent_no_parasitic=.09+.5*difference))
        return rows

    def mock_exact(history, endpoints, decoder_sources, context_sources):
        rates = {role: grid(role, history.label) for role in ROLES}
        good_gate = gate_screen(dict(average_target_overlap=.999, average_final_leakage=.0001, worst_final_leakage=.0002))
        return dict(estimator='EXACT_FINITE_MODEL', new_sampling_shots=0, rates=rates,
                    gates={f'{a}/{r}': good_gate for a in ARMS for r in ROLES},
                    decision=point_decision(*(rates[k] for k in ROLES), gate_pass=True, interface_pass=scenario != 'gauge-blocked'),
                    gate_numerical_checks={'passed': True})

    monkeypatch.setattr(pipeline, 'evaluate', mock_exact)
    monkeypatch.setattr(pipeline, 'restore_endpoints', lambda paths, *_: paths)
    for label, shift in [('primary', 1.01), ('h4_p3', 1.011), ('h2_p2', 1.012)]:
        path, record, summary, history = fixture_record(label, shift)
        prepared[label] = path, record, summary, history
        case = pipeline.case_definition(summary, history)
        for a in ARMS:
            for role in ROLES:
                directory = ledger / 'cases' / signature(case) / a / role
                directory.mkdir(parents=True)
                endpoint = directory / 'endpoint.npz'
                np.savez_compressed(endpoint, embedding=np.ones((1, 1)))
                checkpoint(directory, dict(case=case, arm=a, role=role),
                           dict(status='PASS_PHYSICAL_EXECUTION_ONLY', endpoint=endpoint.name), [endpoint])

    def mock_prepared(args):
        path, record, summary, history = prepared[args.em_variant]
        assert path == args.matrix
        return None, summary, history, frozen, None, {}, {}, None

    monkeypatch.setattr(pipeline, 'prepare', mock_prepared)
    path, original, summary, history = prepared['primary']
    assert handoff.validate_record(original, records, validator, tmp_path)
    export_path = ledger / 'published.json'
    labels = ['h4_p3'] if scenario == 'partial-EM' else ['h2_p2', 'h4_p3']
    args = SimpleNamespace(grant=grant, propagate=False, export_handoff=export_path,
                           em_comparison=[f'{x}={prepared[x][0]}' for x in labels])
    report = pipeline.physical(args, None, summary, history, frozen, {}, {})
    exported = handoff.load(export_path)
    verified = handoff.validate_record(exported, records, validator, tmp_path)
    candidate = handoff.summarize(records | {120: exported},
                                  {d: verified if d == 120 else None for d in records}, config, nominal, ideal)
    expected_admission = scenario == 'complete'
    assert report['decision']['admitted'] == candidate['points'][120]['admitted'] == expected_admission
    assert exported['risk']['evidence'] == [report['evaluation_checkpoint']]
    assert exported['risk']['checks']['both_decoders_admitted'] == expected_admission
    row = exported['risk']['contexts']['x/dark/0']
    assert row['rates']['full'] == pytest.approx(.0801)
    assert row['delta_margins']['dynamics'] == pytest.approx(8e-6)
    if scenario == 'partial-EM':
        assert row['rate_margins'] is row['delta_margins']['EM'] is None
        assert candidate['points'][120]['contexts']['x/dark/0']['delta_upper'] is None
    else:
        assert row['rate_margins'] == pytest.approx(dict(full=85e-6, independent_full=68e-6, no_parasitic=0, independent_no_parasitic=42.5e-6))
        assert row['delta_margins']['EM'] == pytest.approx(9e-6)
    if scenario == 'LSD-veto':
        assert all(c['passed'] for c in report['decision']['comparisons'] if c['decoder'] == 'BP_OSD')
        assert not any(c['passed'] for c in report['decision']['comparisons'] if c['decoder'] == 'BP_LSD')
    if scenario == 'gauge-blocked':
        assert report['decision']['em_precision_evidence_complete']
        assert all(c['passed'] for c in report['decision']['comparisons'])
        assert not exported['risk']['checks']['interface_and_marginals']
    tampered = deepcopy(exported)
    tampered['risk']['contexts']['x/dark/0']['rates']['full'] += .001
    with pytest.raises(ValueError, match='Risk block differs'):
        handoff.validate_record(tampered, records, validator, tmp_path)
    if scenario == 'complete':
        # Even refreshing the outer evidence digest does not let a rewritten
        # decision or rate disagree with the committed exact source reports.
        tampered = deepcopy(exported)
        ref = tampered['risk']['evidence'][0]
        evaluation_path = tmp_path / ref['path']
        committed_bytes = evaluation_path.read_bytes()
        modified = handoff.load(evaluation_path)
        modified['payload']['rates']['reference'][0]['full'] += .001
        modified['payload_sha256'] = signature(modified['payload'])
        handoff.write_json(evaluation_path, modified)
        ref['sha256'] = sha(evaluation_path)
        with pytest.raises(ValueError, match='disagrees with its referenced exact checkpoints'):
            handoff.validate_record(tampered, records, validator, tmp_path)
        evaluation_path.write_bytes(committed_bytes)
        from qldpc_study.geometry_risk_em import require_same_distance_variant
        other = deepcopy(prepared['h2_p2'][1])
        solver_ref = other['solver']['configuration']
        mixed = handoff.load(tmp_path / solver_ref['path'])
        mixed['Domains']['Materials'][1]['Permittivity'] = 15
        mixed_path = ledger / 'mixed_config.json'
        immutable_json(mixed_path, mixed)
        other['solver']['configuration'] = handoff.artifact(mixed_path.relative_to(tmp_path).as_posix(), sha(mixed_path))
        with pytest.raises(ValueError, match='changes native solver settings'):
            require_same_distance_variant(tmp_path, original, other, 'h2_p2')
    conf = tmp_path / CONFIGS[0]
    original_config = conf.read_bytes()
    conf.write_bytes(original_config + b' ')
    with pytest.raises(ValueError, match='SHA256 mismatch'):
        handoff.validate_record(exported, records, validator, tmp_path)
    conf.write_bytes(original_config)
    path.write_bytes(path.read_bytes() + b' ')
    with pytest.raises(ValueError, match='SHA256 mismatch'):
        handoff.validate_record(exported, records, validator, tmp_path)
