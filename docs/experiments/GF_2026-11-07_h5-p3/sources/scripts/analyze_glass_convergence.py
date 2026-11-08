"""Saved-matrix numerical comparisons; observed differences, not certified errors."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import yaml

from e4_diagnostics import model_series, static_model, phase_movement
from run_e2_smoke import write_once

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads(path.read_text())


def spectra(matrix):
    contract = yaml.safe_load((ROOT / "configs/hardware.yaml").read_text())
    plan = load(ROOT / "configs/e4_convergence.json")
    models = model_series(np.asarray(matrix), contract, plan)
    cutoff = static_model(np.asarray(matrix), contract, 5, 22)
    basis = phase_movement({"5": models["4"]}, models, plan)
    charge = phase_movement(models, {"5": cutoff}, plan)
    return dict(static_models=models, charge_cutoff_22=cutoff,
        basis_phase_rad=basis["max_phase_rad"], charge_phase_rad=charge["max_phase_rad"],
        minimum_assignment_weight=min([row["minimum_assignment_weight"] for row in models.values()] + [cutoff["minimum_assignment_weight"]]))


def comparison(first, second):
    """Signed second-minus-first C; absolute conditional phase movement."""
    a, b = np.array(first["matrix"]["C_F"]), np.array(second["matrix"]["C_F"])
    delta = b-a
    relative = np.divide(delta, a, out=np.full_like(a, np.nan), where=a != 0)
    off = ~np.eye(4, dtype=bool)
    finite_mutual = abs(relative[off][np.isfinite(relative[off])])
    plan = load(ROOT / "configs/e4_convergence.json")
    return dict(delta_C_fF=(delta*1e15).tolist(), relative_C_change=[[None if not np.isfinite(x) else float(x) for x in row] for row in relative],
        max_abs_C_change_fF=float(abs(delta).max()*1e15),
        max_self_relative_change=float(abs(np.diag(relative)).max()),
        max_mutual_relative_change=float(finite_mutual.max()) if finite_mutual.size else None,
        max_mutual_abs_change_fF=float(abs(delta[off]).max()*1e15),
        conditional=phase_movement(first["static_models"], second["static_models"], plan),
        interpretation="Observed finite-configuration difference; neither member is a certified truth reference")


def evaluate(run):
    registration = load(run / "registration.json")
    plan = registration["plan"]
    cases = {path.parent.name: load(path) for path in run.glob("cases/*/result.json")}
    base = load(run / "baseline.json")
    passed = lambda name: name in cases and cases[name]["status"] == "PASS"
    gates = {}
    selected = None
    if (run / "method_selection.json").exists():
        selected = load(run / "method_selection.json")
    control = cases.get("estimator_bridge") if selected and selected["EstimatorMG"] else base
    if control and passed("linear_tight"):
        diff = comparison(control, cases["linear_tight"])
        gates["linear_solver"] = dict(status="PASS" if diff["conditional"]["max_phase_rad"] <= plan["phase_allocations_rad"]["linear_solver"] else "FAIL", comparison=diff)
    else:
        gates["linear_solver"] = dict(status="NOT RUN")
    needed = ["linear_tight", "h16_p2", "h12_p2", "vertical_h16", "h12_p1"]
    if all(passed(name) for name in needed):
        first = comparison(cases["linear_tight"], cases["h16_p2"])
        last = comparison(cases["h16_p2"], cases["h12_p2"])
        vertical = comparison(cases["h16_p2"], cases["vertical_h16"])
        order = comparison(cases["h12_p1"], cases["h12_p2"])
        monotone = last["conditional"]["max_Hz"] <= first["conditional"]["max_Hz"]
        envelope = max(last["conditional"]["max_phase_rad"], order["conditional"]["max_phase_rad"]) + vertical["conditional"]["max_phase_rad"]
        gates["mesh_and_order"] = dict(status="PASS" if monotone and envelope <= plan["phase_allocations_rad"]["mesh_and_order"] else "FAIL",
            first_h_step=first, last_h_step=last, vertical=vertical, finest_order=order,
            nonincreasing_conditional_changes=monotone, phase_envelope_rad=envelope,
            budget_rad=plan["phase_allocations_rad"]["mesh_and_order"])
    else:
        gates["mesh_and_order"] = dict(status="NOT RUN", missing=[name for name in needed if not passed(name)])
    completed = {"baseline": base, **{name: row for name, row in cases.items() if row["status"] == "PASS"}}
    basis = {name: dict(phase_rad=row["basis_phase_rad"]+row["charge_phase_rad"],
                       minimum_assignment_weight=row["minimum_assignment_weight"]) for name, row in completed.items()}
    gates["static_basis"] = dict(status="PASS" if all(row["phase_rad"] <= plan["phase_allocations_rad"]["static_basis"] and
        row["minimum_assignment_weight"] >= .5 for row in basis.values()) else "FAIL", cases=basis)
    domain_names = [name for name in plan["case_order"] if name.startswith("domain_")]
    if passed("h16_p2") and all(passed(name) for name in domain_names):
        changes = {name: comparison(cases["h16_p2"], cases[name]) for name in domain_names}
        envelope = sum(max(row["conditional"]["max_phase_rad"] for name, row in changes.items() if name.startswith("domain_"+axis+"_"))
                       for axis in plan["domain_tests"]["axes"])
        gates["domain"] = dict(status="PASS" if envelope <= plan["phase_allocations_rad"]["domain"] else "FAIL",
                               phase_envelope_rad=envelope, comparisons=changes)
    else:
        gates["domain"] = dict(status="NOT RUN", missing=[name for name in domain_names if not passed(name)])
    return dict(gates=gates, cases={name: row["status"] for name, row in cases.items()},
        all_registered_numerical_checks_pass=all(row["status"] == "PASS" for row in gates.values()),
        G4="NOT ESTABLISHED", precision_and_spacing_contrast="OPEN / NOT RUN",
        scope=plan["acceptance"]["scientific_scope"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = evaluate(args.run)
    report["analysis_source_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    write_once(args.output, report)
    print(json.dumps({key: value for key, value in report.items() if key != "gates"}, indent=2))
    print(json.dumps({name: row["status"] for name, row in report["gates"].items()}, indent=2))
