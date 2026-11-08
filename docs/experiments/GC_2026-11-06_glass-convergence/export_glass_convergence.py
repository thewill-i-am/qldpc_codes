"""Compact immutable convergence evidence, with full matrix changes and gate scope."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

from analyze_glass_convergence import evaluate
from run_e2_smoke import write_once
from run_e4_adaptive import active_palace
from run_glass_convergence import charged_seconds, verify_inputs

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_csv(path, rows):
    with path.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    if Path(args.run_id).name != args.run_id:
        parser.error("Use a simple run identifier")
    run = ROOT / "results/glass_convergence" / args.run_id
    if active_palace():
        raise RuntimeError("Do not seal a record while Palace is active")
    registration = verify_inputs(run)
    report = evaluate(run)
    existing = load(run / "evaluation-01.json")
    if report != {key: value for key, value in existing.items() if key != "analysis_source_sha256"}:
        raise ValueError("Recorded evaluation differs from current saved-data analysis")
    names = [name for name in registration["plan"]["case_order"] if (run / "cases" / name / "result.json").exists()]
    rows = {"baseline": load(run / "baseline.json"), **{name: load(run / "cases" / name / "result.json") for name in names}}
    for name in names:
        for relative, digest in rows[name]["files"].items():
            if sha(run / "cases" / name / relative) != digest:
                raise ValueError(f"Raw case changed: {name}/{relative}")
    prerequisites = all(report["gates"][key]["status"] == "PASS" for key in ("linear_solver", "mesh_and_order", "static_basis"))
    skipped = [name for name in registration["plan"]["case_order"] if name not in names]
    write_once(run / "domain_admission_decision.json", dict(admitted=prerequisites,
        prerequisite_statuses={key: report["gates"][key]["status"] for key in ("linear_solver", "mesh_and_order", "static_basis")},
        not_executed=skipped, reason="Registered prerequisite gate not passed" if not prerequisites else "See case/resource outcomes",
        no_new_domain_PDE=True if not any(name.startswith("domain_") for name in names) else False))
    phase_gate = report["gates"]["mesh_and_order"]
    closure = dict(status="PROGRESS_BUT_BLOCKED" if not report["all_registered_numerical_checks_pass"] else "REGISTERED_NUMERICAL_CHECKS_PASS",
        new_Palace_configurations=len(names), successful_new_configurations=sum(rows[name]["status"] == "PASS" for name in names),
        reused_reference_extractions=1, active_campaign_seconds=charged_seconds(run),
        campaign_ceiling_seconds=registration["plan"]["limits"]["maximum_campaign_active_seconds"],
        original_phase_allocation_satisfied=phase_gate.get("phase_envelope_rad", float("inf")) <= registration["plan"]["phase_allocations_rad"]["mesh_and_order"],
        nonincreasing_h_changes=phase_gate.get("nonincreasing_conditional_changes"),
        gates={name: gate["status"] for name, gate in report["gates"].items()}, G4="NOT ESTABLISHED",
        domain_cases_not_run=[name for name in skipped if name.startswith("domain_")],
        interpretation="Small observed conditional-frequency changes meet absolute phase allocations, but the registered h-trend criterion and missing domain/precision/contrast evidence prevent a full convergence claim")
    write_once(run / "closure.json", closure)

    summary, matrix_rows = [], []
    labels = ["X0", "D4", "X1", "D5"]
    for name, row in rows.items():
        if row["status"] != "PASS":
            continue
        C = np.array(row["matrix"]["C_F"])
        record = dict(case=name, h_um=12 if name.startswith("h12") else 16 if name in ("h16_p2", "vertical_h16") else 20,
            glass_cells=4 if name == "vertical_h16" else 2, field_order=1 if name == "h12_p1" else 2,
            C_X0_fF=C[0, 0]*1e15, C_D4_fF=C[1, 1]*1e15, C_X1_fF=C[2, 2]*1e15, C_D5_fF=C[3, 3]*1e15,
            lambda_X0_X1_Hz=row["static_models"]["5"]["lambda_over_2pi_Hz"]["0-2"],
            lambda_D4_D5_Hz=row["static_models"]["5"]["lambda_over_2pi_Hz"]["1-3"],
            max_flux_self_discrepancy_percent=100*float(abs(np.diag(row["matrix"]["charge_energy_relative_difference"])).max()),
            H1_dof=row["matrix"]["H1_unknowns"][-1], solver_seconds=row["execution"]["wall_seconds"],
            peak_group_RSS_GiB=row["execution"]["peak_process_group_RSS_bytes"]/1024**3,
            origin="Reused, not counted as a new solve" if name == "baseline" else "New registered solve")
        summary.append(record)
        for i, label in enumerate(labels):
            for j, second in enumerate(labels):
                matrix_rows.append(dict(case=name, row=label, column=second, C_F=C[i, j], C_fF=C[i, j]*1e15,
                    direct_flux_C_fF=row["matrix"]["C_charge_F"][i][j]*1e15))
    comparisons = []
    linear_reference = "estimator_bridge" if load(run / "method_selection.json")["EstimatorMG"] else "baseline"
    specs = [("linear_tolerance", linear_reference, "linear_tight", report["gates"]["linear_solver"].get("comparison")),
             ("h20_to_h16", "linear_tight", "h16_p2", phase_gate.get("first_h_step")),
             ("h16_to_h12", "h16_p2", "h12_p2", phase_gate.get("last_h_step")),
             ("vertical_refinement", "h16_p2", "vertical_h16", phase_gate.get("vertical")),
             ("finest_p1_to_p2", "h12_p1", "h12_p2", phase_gate.get("finest_order"))]
    for label, first, second, diff in specs:
        if diff is None:
            continue
        a = rows[first]["static_models"]["5"]["isolated"]
        b = rows[second]["static_models"]["5"]["isolated"]
        comparisons.append(dict(comparison=label, reference=first, compared=second,
            max_abs_C_change_fF=diff["max_abs_C_change_fF"], max_self_relative_change_percent=100*diff["max_self_relative_change"],
            max_mutual_relative_change_percent=None if diff["max_mutual_relative_change"] is None else 100*diff["max_mutual_relative_change"],
            max_conditional_frequency_change_Hz=diff["conditional"]["max_Hz"], phase_change_rad=diff["conditional"]["max_phase_rad"],
            max_isolated_f01_change_MHz=max(abs(x["f01_Hz"]-y["f01_Hz"]) for x, y in zip(a, b))/1e6))
    record = ROOT / "docs/experiments" / args.run_id
    record.mkdir(exist_ok=False)
    for source in sorted(run.rglob("*")):
        relative = source.relative_to(run)
        if not source.is_file() or source.suffix == ".msh" or "gridfunction" in relative.parts:
            continue
        target = record / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())
    write_csv(record / "cases.csv", summary)
    write_csv(record / "comparisons.csv", comparisons)
    write_csv(record / "matrix_entries.csv", matrix_rows)
    for source in (Path(__file__), ROOT / "scripts/analyze_glass_convergence.py", ROOT / "scripts/run_glass_convergence.py"):
        (record / source.name).write_bytes(source.read_bytes())
    write_once(record / "raw_inventory.json", {str(path.relative_to(run)): sha(path) for path in sorted(run.rglob("*")) if path.is_file()})
    write_once(record / "EXPORT_MANIFEST.json", dict(files={str(path.relative_to(record)): sha(path) for path in sorted(record.rglob("*")) if path.is_file()},
        note="Compact records and source snapshots preserved; raw meshes/fields under results. Later note.md/addenda are outside this manifest."))
    print(json.dumps(closure, indent=2))
    print(json.dumps(comparisons, indent=2))


if __name__ == "__main__":
    main()
