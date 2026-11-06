"""Read-only BB8 reference audit; does not import artifacts or rerun sampling.

Uses the corrected record's own SHA-256 manifest, then independently checks
matrix identity, logical algebra, schedule coverage and saved circuit DEMs.
"""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import stim

from qldpc_study.codes import bb8, css_distance


RUN_ID = "00_2026-09-30-bb8-toric-baseline-correction"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit(source_root):
    root = Path(source_root).resolve()
    run = root / "results" / RUN_ID
    qualification = run / "qualification"
    metadata = json.loads((run / "metadata.json").read_text())
    manifest_path = qualification / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    checks = {}
    checks["manifest_matches_registered_hash"] = (
        digest(manifest_path) == metadata["qualification_manifest_sha256"])
    artifact_checks = {name: digest(qualification / name) == expected
                       for name, expected in manifest["artifacts"].items()}
    checks["all_manifest_artifacts_match"] = bool(artifact_checks) and all(artifact_checks.values())
    rebuild = run / "independent-rebuild" / "qualification"
    checks["retained_rebuild_matches"] = all(
        digest(rebuild / name) == expected for name, expected in manifest["artifacts"].items())
    checks["retained_rebuild_manifest_matches"] = digest(rebuild / "manifest.json") == digest(manifest_path)
    code = json.loads((qualification / "code.json").read_text())
    hx, hz = bb8()
    checks["parameters_match"] = code["parameters"] == [8, 2, 2] and css_distance(hx, hz) == 2
    checks["exact_matrix_identity"] = (
        np.array_equal(hx, code["matrix_x"]) and np.array_equal(hz, code["matrix_z"]))
    logicals = np.asarray(code["logical_operators"], dtype=np.uint8)
    checks["logical_shape"] = logicals.shape == (4, 16)
    if checks["logical_shape"]:
        lx, lz = logicals[:, :8], logicals[:, 8:]
        symplectic = (lx @ lz.T + lz @ lx.T) % 2
        expected = np.block([[np.zeros((2, 2), dtype=np.uint8), np.eye(2, dtype=np.uint8)],
                             [np.eye(2, dtype=np.uint8), np.zeros((2, 2), dtype=np.uint8)]])
        checks["logical_commutation_and_pairing"] = (
            not np.any((hx @ lz.T) % 2) and not np.any((hz @ lx.T) % 2)
            and np.array_equal(symplectic, expected))
    schedule = json.loads((qualification / "schedule.json").read_text())
    expected_edges = {(basis, int(row), int(col)) for basis, matrix in (("X", hx), ("Z", hz))
                      for row, col in zip(*np.nonzero(matrix))}
    observed_edges = []
    disjoint = True
    for layer in schedule["layers"]:
        endpoints = []
        for item in layer:
            basis, row, data = item["basis"], item["check_row"], item["data_q"]
            observed_edges.append((basis, row, data))
            endpoints.extend([("data", data), (basis, row)])
        disjoint &= len(layer) == 8 and len(set(endpoints)) == len(endpoints)
    checks["schedule_coverage_and_concurrency"] = (
        len(schedule["layers"]) == 4 and disjoint and len(observed_edges) == 32
        and set(observed_edges) == expected_edges and schedule["rounds"] == 3)
    circuits = {}
    for circuit_name, dem_name in (("primary_circuit.stim", "primary_dem.stim"),
                                   ("z_basis_circuit.stim", "z_basis_dem.stim"),
                                   ("control_circuit.stim", "control_dem.stim")):
        circuit = stim.Circuit.from_file(str(qualification / circuit_name))
        saved_dem = stim.DetectorErrorModel.from_file(str(qualification / dem_name))
        matches = circuit.detector_error_model(decompose_errors=False) == saved_dem
        circuits[circuit_name] = dict(num_qubits=circuit.num_qubits,
                                    num_detectors=circuit.num_detectors,
                                    num_observables=circuit.num_observables,
                                    regenerated_dem_matches=matches)
        checks[f"{circuit_name}_dem_matches"] = matches
    with (run / "checks.csv").open(newline="") as stream:
        historical_checks = list(csv.DictReader(stream))
    checks["historical_record_has_12_passes"] = (
        len(historical_checks) == 12 and all(row["status"] == "PASS" for row in historical_checks))
    source_checks = {}
    for relative, expected_hash in metadata["source_hashes"].items():
        path = run / relative if relative == "analysis_plan.json" else root / relative
        source_checks[relative] = digest(path) == expected_hash if path.is_file() else False
    with (run / "metrics.csv").open(newline="") as stream:
        historical_metrics = list(csv.DictReader(stream))
    return dict(
        audit_scope="read-only artifact/algebra/schedule/DEM audit; no fresh builder or sampling run",
        status="PASS" if all(checks.values()) else "FAIL", source_root=str(root),
        run_id=RUN_ID, historical_source_commit=metadata["source_commit"],
        qualification_manifest_sha256=digest(manifest_path), checks=checks,
        artifact_hash_checks=artifact_checks, current_source_hash_checks=source_checks,
        source_hash_note="Current source matches are reported separately from retained artifact validity.",
        circuits=circuits, historical_metrics=historical_metrics,
        locally_imported=False, locally_reproduced=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("--output", type=Path, default=Path("results/reference-audit/audit.json"))
    args = parser.parse_args()
    report = audit(args.source_root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    if report["status"] != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
