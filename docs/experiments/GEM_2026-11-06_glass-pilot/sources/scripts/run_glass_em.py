"""Register and execute one bounded EM pilot on the accepted layered mesh."""

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
import resource
import subprocess
import sys
import time

import numpy as np

from e4_diagnostics import read_palace
from run_e2_smoke import PALACE, execute, write_once
from run_e4_adaptive import active_palace, guarded_solve
from run_e4_convergence import admission

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "configs/glass_em_pilot.json"


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pilot_config(source, output, settings):
    config = deepcopy(source)
    config["Problem"]["Output"] = str(output.resolve())
    config["Problem"]["OutputFormats"] = {key: settings[key] for key in ("GridFunction", "Paraview")}
    config["Solver"]["Electrostatic"]["Save"] = settings["Save"]
    return config


def register(run):
    if active_palace():
        raise RuntimeError("Another Palace process is active")
    plan = load(PLAN)
    accepted = ROOT / plan["accepted_geometry_run"]
    for name, digest in load(accepted / "raw_inventory.json").items():
        if sha(accepted / name) != digest:
            raise ValueError(f"Accepted geometry artifact changed: {name}")
    previous_registration = load(accepted / "registration.json")
    for name, digest in previous_registration["input_source_hashes"].items():
        if sha(ROOT / name) != digest:
            raise ValueError(f"Geometry input changed: {name}")
    summary = load(accepted / "summary.json")
    if summary["status"] != "PASS" or not all(row["status"] == "PASS" for row in summary["audit"]["checks"]):
        raise ValueError("Accepted geometry has not passed its audit")
    if sha(PALACE.with_name("palace-x86_64.bin")) != previous_registration["palace_binary_sha256"]:
        raise ValueError("Palace binary changed since geometry validation")
    baseline = ROOT / "reference/bb8-baseline"
    for name, digest in load(baseline / "PROVENANCE.json")["files"].items():
        if sha(baseline / name) != digest:
            raise ValueError(f"Frozen baseline changed: {name}")
    host = admission(load(ROOT / "configs/e4_convergence.json"))
    old_closure = ROOT / plan["budget"]["prior_E4_closure"]
    previous_remaining = load(old_closure)["remaining_cumulative_seconds"]
    geometry_cost = sum(load(path)["active_wall_seconds"] for path in (ROOT / "results/glass_geometry").glob("*/summary.json"))
    prior_pilots = sum(load(path)["whole_case_wall_seconds"] for path in run.parent.glob("*/result.json"))
    reservation = plan["budget"]["earlier_finalization_and_light_review_reservation_seconds"]
    remaining = previous_remaining - geometry_cost - prior_pilots - reservation
    if remaining <= plan["budget"]["pilot_finalization_reserve_seconds"] + 60:
        raise RuntimeError("Insufficient conservative remaining allowance for the pilot")
    source_config = accepted / "export/palace.json"
    mesh = Path(load(source_config)["Model"]["Mesh"])
    if sha(mesh) != summary["audit"]["mesh_sha256"]:
        raise ValueError("Accepted mesh hash mismatch")
    run.mkdir(parents=True, exist_ok=False)
    config = pilot_config(load(source_config), run / "postpro", plan["output"])
    write_once(run / "config.json", config)
    sources = [PLAN, Path(__file__).resolve(), ROOT / "scripts/e4_diagnostics.py", ROOT / "scripts/run_e2_smoke.py",
        ROOT / "scripts/run_e4_adaptive.py", ROOT / "scripts/run_e4_convergence.py", ROOT / "scripts/validate_e3_geometry.py",
        ROOT / "configs/hardware_glass_top_ground_v1.yaml", ROOT / "configs/glass_top_ground_geometry.json", old_closure]
    hashes = {str(path.relative_to(ROOT)): sha(path) for path in sources}
    for source in sources:
        destination = run / "sources" / source.relative_to(ROOT)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(source.read_bytes())
    write_once(run / "registration.json", dict(registered_at=datetime.now(timezone.utc).isoformat(),
        registered_before_PDE=True, plan=plan, input_source_hashes=hashes,
        source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        worktree=subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True),
        accepted_config_sha256=sha(source_config), accepted_audit_sha256=sha(accepted / "audit.json"),
        mesh_sha256=sha(mesh), config_sha256=sha(run / "config.json"),
        Palace_binary_sha256=sha(PALACE.with_name("palace-x86_64.bin")),
        expected_H1_p2_dof=summary["audit"]["geometric_H1_p2_dof"],
        node_order=["X0", "D4", "X1", "D5"], host=host,
        environment={name: importlib.metadata.version(name) for name in ("numpy", "scipy", "gmsh", "PyYAML")},
        budget=dict(prior_E4_remaining_before_finalization_seconds=previous_remaining,
            measured_geometry_seconds=geometry_cost, previous_glass_pilot_seconds=prior_pilots,
            conservative_prior_finalization_reservation_seconds=reservation,
            remaining_before_this_pilot_seconds=remaining,
            current_finalization_reserve_seconds=plan["budget"]["pilot_finalization_reserve_seconds"])))
    print(json.dumps(dict(run=str(run), registered=True, mesh_sha256=sha(mesh),
        expected_H1_p2_dof=summary["audit"]["geometric_H1_p2_dof"], remaining_allowance_seconds=remaining), indent=2))


def solve(run):
    registration = load(run / "registration.json")
    plan = registration["plan"]
    if active_palace():
        raise RuntimeError("Another Palace process is active")
    for name, digest in registration["input_source_hashes"].items():
        if sha(ROOT / name) != digest:
            raise ValueError(f"Registered source changed: {name}")
    config = load(run / "config.json")
    if sha(run / "config.json") != registration["config_sha256"] or sha(Path(config["Model"]["Mesh"])) != registration["mesh_sha256"]:
        raise ValueError("Registered configuration or mesh changed")
    # Exclusive marker prevents accidental replay of this registered execution.
    write_once(run / "execution_started.json", dict(at=datetime.now(timezone.utc).isoformat(), maximum_Palace_executions=1))
    started = time.monotonic()
    before_self, before_children = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    report = dict(status="STARTED", Palace_executions_attempted=0, variant=plan["variant"], node_order=registration["node_order"],
        G4="NOT ESTABLISHED FOR NEW STACK", prior_G4="NOT PASSED", convergence_comparisons="NOT RUN", spectrum="NOT RUN")
    stage = "configuration_check"
    try:
        dryrun = execute(run, "dryrun", [str(PALACE), "--serial", "--dry-run", str(run / "config.json")], run, 60)
        if dryrun["status"] != "PASS":
            raise RuntimeError("Palace rejected the registered configuration")
        available = registration["budget"]["remaining_before_this_pilot_seconds"] - plan["budget"]["pilot_finalization_reserve_seconds"] - (time.monotonic()-started)
        stage = "solve"
        report["Palace_executions_attempted"] = 1
        execution = guarded_solve(run, run / "config.json", min(plan["limits"]["seconds_per_configuration"], available), plan["limits"])
        report["execution"] = execution
        if execution["status"] != "PASS":
            raise RuntimeError(f"Palace execution {execution['status']}: {execution['stop_reason']}")
        stage = "matrix_checks"
        matrix = read_palace(run / "postpro", config, (run / "solve.stdout.log").read_text())
        report["matrix"] = matrix
        C = np.array(matrix["C_F"])
        limits = plan["algebraic_checks"]
        checks = dict(four_terminal_matrix=C.shape == (4, 4), finite=bool(np.isfinite(C).all()),
            four_terminal_solves=matrix["all_terminal_solves_converged"],
            expected_H1_dimension=matrix["H1_unknowns"] == [registration["expected_H1_p2_dof"]],
            positive_energy=matrix["minimum_eigenvalue_F"] > 0,
            positive_row_sums=bool(np.all(C.sum(axis=1) > 0)),
            signs=matrix["max_positive_offdiagonal_F"] <= limits["positive_offdiagonal_absolute_tolerance_F"],
            reciprocity=matrix["symmetry_relative"] <= limits["symmetry_relative_tolerance"],
            inverse_consistency=matrix["inverse_consistency_relative"] <= limits["matrix_inverse_relative_tolerance"],
            actual_voltage_energy_closure=matrix["energy_closure_relative"] <= limits["energy_voltage_closure_relative_tolerance"])
        report["algebraic_checks"] = checks
        report["direct_flux_self_relative_difference"] = np.diag(matrix["charge_energy_relative_difference"]).tolist()
        if not all(checks.values()):
            raise ValueError("One or more matrix-consistency checks failed; matrix retained without correction")
        stage = "final_integrity"
        for name, digest in registration["input_source_hashes"].items():
            if sha(ROOT / name) != digest:
                raise ValueError(f"Frozen source changed during execution: {name}")
        if sha(Path(config["Model"]["Mesh"])) != registration["mesh_sha256"]:
            raise ValueError("Accepted mesh changed during execution")
        report["status"] = "PASS"
    except Exception as error:
        report.update(status="RESOURCE_LIMIT" if report.get("execution", {}).get("status") == "RESOURCE_LIMIT" else "FAIL",
                      failed_stage=stage, error=str(error))
    after_self, after_children = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    report.update(whole_case_wall_seconds=time.monotonic()-started,
        driver_CPU_seconds=after_self.ru_utime+after_self.ru_stime-before_self.ru_utime-before_self.ru_stime,
        children_CPU_seconds=after_children.ru_utime+after_children.ru_stime-before_children.ru_utime-before_children.ru_stime,
        interpretation="One extraction and algebraic consistency only; no mesh/order/domain accuracy or gate/channel validation")
    report["remaining_conservative_allowance_seconds"] = registration["budget"]["remaining_before_this_pilot_seconds"] - report["whole_case_wall_seconds"]
    report["files"] = {str(path.relative_to(run)): sha(path) for path in sorted(run.rglob("*")) if path.is_file()}
    write_once(run / "result.json", report)
    print(json.dumps({key: report.get(key) for key in ("status", "Palace_executions_attempted", "failed_stage", "error", "whole_case_wall_seconds", "remaining_conservative_allowance_seconds", "G4")}, indent=2))
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["register", "solve"])
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", args.run_id):
        parser.error("Use a simple unique run identifier")
    run = ROOT / "results/glass_em" / args.run_id
    (register if args.action == "register" else solve)(run)
