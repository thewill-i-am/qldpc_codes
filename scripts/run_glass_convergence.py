"""Finite, registered convergence cases for the unchanged glass-stack device."""

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
import time

import numpy as np
import yaml

from analyze_glass_convergence import spectra, evaluate
from e4_diagnostics import read_palace
from run_e2_smoke import PALACE, execute, write_once
from run_e4_adaptive import active_palace, guarded_solve
from run_e4_convergence import admission
from validate_e3_geometry import read_mesh

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "configs/glass_convergence.json"


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def charged_seconds(run):
    cost = load(run / "registration.json")["preparation_review_seconds"]
    for case in (run / "cases").iterdir():
        if not case.is_dir():
            continue
        if (case / "preparation.json").exists():
            cost += load(case / "preparation.json")["wall_seconds"]
        if (case / "result.json").exists():
            cost += load(case / "result.json")["whole_case_wall_seconds"]
    return cost


def remaining(run):
    return load(run / "registration.json")["plan"]["limits"]["maximum_campaign_active_seconds"] - charged_seconds(run)


def verify_inputs(run):
    registration = load(run / "registration.json")
    for name, digest in registration["frozen_input_hashes"].items():
        if sha(ROOT / name) != digest:
            raise ValueError(f"Frozen input changed: {name}")
    return registration


def register(run):
    if active_palace():
        raise RuntimeError("A Palace execution is active")
    started = time.monotonic()
    plan = load(PLAN)
    reference = ROOT / plan["reference_run"]
    result = load(reference / "result.json")
    if result["status"] != "PASS":
        raise ValueError("Reference extraction did not pass")
    for name, digest in result["files"].items():
        if sha(reference / name) != digest:
            raise ValueError(f"Reference artifact changed: {name}")
    for name, digest in load(reference / "registration.json")["input_source_hashes"].items():
        if sha(ROOT / name) != digest:
            raise ValueError(f"Reference input changed: {name}")
    host = admission(load(ROOT / "configs/e4_convergence.json"))
    run.mkdir(parents=True, exist_ok=False)
    (run / "cases").mkdir()
    frozen = [PLAN, ROOT / plan["geometry_plan"], ROOT / plan["stack_specification"], ROOT / "configs/hardware.yaml",
        ROOT / "configs/e4_convergence.json", ROOT / "scripts/glass_geometry.py", ROOT / "scripts/validate_glass_geometry.py",
        ROOT / "scripts/validate_e3_geometry.py", ROOT / "scripts/e4_diagnostics.py", ROOT / "scripts/run_e2_smoke.py",
        ROOT / "scripts/run_e4_adaptive.py", ROOT / "scripts/run_e4_convergence.py", reference / "result.json", reference / "config.json"]
    config = load(reference / "config.json")
    frozen.append(Path(config["Model"]["Mesh"]))
    baseline = dict(case="baseline", status="PASS", origin=plan["reference_run"], matrix=result["matrix"],
        execution=result["execution"], **spectra(result["matrix"]["C_F"]))
    write_once(run / "baseline.json", baseline)
    snapshot = run / "registration_sources"
    snapshot.mkdir()
    for path in [PLAN, Path(__file__).resolve(), ROOT / "scripts/analyze_glass_convergence.py"]:
        (snapshot / path.name).write_bytes(path.read_bytes())
    prior = {}
    for name, path in {"baseline_static_review.json": Path('/tmp/opencode/glass_baseline_static.json'),
                       "mesh_forecasts.json": Path('/tmp/opencode/glass_convergence_preflight/forecasts.json')}.items():
        if path.exists():
            (snapshot / name).write_bytes(path.read_bytes())
            prior[name] = load(path)
    write_once(run / "registration.json", dict(registered_at=datetime.now(timezone.utc).isoformat(), plan=plan,
        frozen_input_hashes={str(path.relative_to(ROOT)): sha(path) for path in frozen},
        initial_workflow_source_sha256=sha(Path(__file__)),
        workflow_policy="Each case records its workflow snapshot; implementation fixes retain failed attempts and do not change the registered physical/numerical plan",
        Palace_binary_sha256=sha(PALACE.with_name("palace-x86_64.bin")), host=host,
        prior_glass_EM_wall_seconds=sum(load(path)["whole_case_wall_seconds"] for path in (ROOT / "results/glass_em").glob("*/result.json")),
        prior_geometry_seconds=sum(load(path)["active_wall_seconds"] for path in (ROOT / "results/glass_geometry").glob("*/summary.json")),
        preparation_review_seconds=time.monotonic()-started+sum(row.get("elapsed_seconds", 0) for row in prior.values()),
        baseline_scope="Existing extraction reused; saved-matrix static diagnostics newly evaluated without an EM solve"))
    print(json.dumps(dict(registered=str(run), baseline_lambda_Hz=baseline["static_models"]["5"]["lambda_over_2pi_Hz"],
        maximum_new_cases=plan["limits"]["maximum_new_configurations"], seconds_per_case=3600), indent=2))


def selected_estimator(run):
    path = run / "method_selection.json"
    if path.exists():
        return load(path)["EstimatorMG"]
    result_path = run / "cases/estimator_bridge/result.json"
    if not result_path.exists():
        raise ValueError("Complete the same-mesh estimator control first")
    plan = load(run / "registration.json")["plan"]
    bridge, base = load(result_path), load(run / "baseline.json")
    valid = bridge["status"] == "PASS"
    relative = None
    if valid:
        a, b = np.array(base["matrix"]["C_F"]), np.array(bridge["matrix"]["C_F"])
        relative = float(abs(a-b).max()/abs(a).max())
        valid &= relative <= plan["estimator_control"]["matrix_relative_tolerance"]
        valid &= bridge["execution"]["wall_seconds"] < base["execution"]["wall_seconds"]
    write_once(path, dict(EstimatorMG=bool(valid), bridge_status=bridge["status"], matrix_relative_difference=relative,
        decision="Adopt source-supported faster estimator after same-matrix control" if valid else "Retain proven Jacobi estimator; no further method search"))
    return bool(valid)


def geometry_plan_for_case(plan, name):
    geometry = load(ROOT / plan["geometry_plan"])
    geometry["mesh"]["in_plane_near_um"] = 12 if name == "h12_p2" else 16
    if name == "vertical_h16":
        for key in ("glass_z_um", "silicon_z_um", "upper_vacuum_offsets_um"):
            geometry["mesh"][key] = plan["vertical_test"][key]
    if name.startswith("domain_"):
        _, axis, factor_text = name.split("_")
        factor = float(factor_text.replace("p", "."))
        extra = 1000 * (factor-1)
        if axis == "xy":
            geometry["exterior"]["lateral_padding_um"] = 1000*factor
        elif axis == "top":
            geometry["exterior"]["above_top_ground_um"] = 1000*factor
            geometry["mesh"]["upper_vacuum_offsets_um"] += list(np.arange(1250, 1000+extra+1, 250))
        elif axis == "bottom":
            geometry["exterior"]["below_substrate_um"] = 1000*factor
            geometry["mesh"]["lower_vacuum_z_um"] = list(np.arange(-1280-extra, -1280, 250)) + geometry["mesh"]["lower_vacuum_z_um"]
        else:
            raise ValueError("Unknown padding group")
    return geometry


def core_signature(mesh, chip_size_um, bounds_z_mm):
    tags, coords, _, tets, _, volumes = read_mesh(mesh)
    p = coords[np.searchsorted(tags, tets)]
    chip = np.asarray(chip_size_um)/1000
    chosen = np.all((abs(p[:, :, 0]) <= chip[0]/2+1e-10) & (abs(p[:, :, 1]) <= chip[1]/2+1e-10) &
                    (p[:, :, 2] >= bounds_z_mm[0]-1e-10) & (p[:, :, 2] <= bounds_z_mm[1]+1e-10), axis=1)
    # Coordinate keys are independent of node/element numbering and vertex orientation.
    quantized = np.ascontiguousarray(np.rint(p[chosen]/1e-9), dtype=np.int64)
    keys = quantized.view(np.dtype([("x", np.int64), ("y", np.int64), ("z", np.int64)])).reshape(-1, 4)
    ordered = np.sort(keys, axis=1).view(np.int64).reshape(-1, 12)
    order = np.lexsort(ordered[:, ::-1].T)
    return dict(tetrahedra=len(ordered), coordinate_sha256=hashlib.sha256(ordered[order].tobytes()).hexdigest(),
        coordinate_grid_mm=1e-9, region="Inside physical chip footprint, original z extent; material ownership independently audited")


def prepare(run, name):
    registration = verify_inputs(run)
    plan = registration["plan"]
    if name not in plan["case_order"]:
        raise ValueError("Case is not registered")
    if active_palace():
        raise RuntimeError("A Palace execution is active")
    if len(list((run / "cases").glob("*/decision.json"))) >= plan["limits"]["maximum_new_configurations"]:
        raise RuntimeError("Registered case ceiling reached")
    if remaining(run) < plan["limits"]["finalization_reserve_seconds"]+60:
        raise RuntimeError("Campaign allowance exhausted")
    used_disk = sum(path.stat().st_size for path in run.rglob("*") if path.is_file())
    if used_disk + plan["limits"]["disk_mib_per_case"]*1024**2 > plan["limits"]["disk_mib_campaign"]*1024**2:
        raise RuntimeError("Insufficient campaign disk allowance for a full admitted case")
    if name.startswith("domain_"):
        gates = evaluate(run)["gates"]
        if not all(gates[key]["status"] == "PASS" for key in ("linear_solver", "mesh_and_order", "static_basis")):
            raise RuntimeError("Domain tests blocked by registered prerequisite gates")
    mg = True if name == "estimator_bridge" else selected_estimator(run)
    case = run / "cases" / name
    case.mkdir(exist_ok=False)
    started = time.monotonic()
    (case / "workflow.py").write_bytes(Path(__file__).read_bytes())
    (case / "analysis_source.py").write_bytes((ROOT / "scripts/analyze_glass_convergence.py").read_bytes())
    write_once(case / "decision.json", dict(case=name, registered_at=datetime.now(timezone.utc).isoformat(), EstimatorMG=mg,
        field_order=1 if name == "h12_p1" else 2, primary_tolerance=1e-8 if name == "estimator_bridge" else plan["primary_linear_tolerance"],
        workflow_source_sha256=sha(Path(__file__)), remaining_campaign_seconds=remaining(run)))
    def command_timeout(cap):
        available = remaining(run)-plan["limits"]["finalization_reserve_seconds"]-(time.monotonic()-started)
        if available <= 1:
            raise RuntimeError("Campaign allowance exhausted during preparation")
        return min(cap, available)
    try:
        if name in ("estimator_bridge", "linear_tight"):
            export = ROOT / "results/glass_geometry/GG_2026-11-06_layered-02/export"
            audit = load(export.parent / "audit.json")
        elif name == "h12_p1":
            if load(run / "cases/h12_p2/result.json")["status"] != "PASS":
                raise ValueError("Finest p2 comparison is unavailable")
            export = run / "cases/h12_p2/export"
            audit = load(run / "cases/h12_p2/audit.json")
        else:
            geometry = geometry_plan_for_case(plan, name)
            write_once(case / "geometry_plan.json", geometry)
            export = case / "export"
            command = [sys.executable, str(ROOT / "scripts/glass_geometry.py"), "--plan", str(case / "geometry_plan.json"), "--output", str(export)]
            if execute(case, "build", command, ROOT, command_timeout(600))["status"] != "PASS":
                raise RuntimeError("Geometry generation/admission failed")
            command = [sys.executable, str(ROOT / "scripts/validate_glass_geometry.py"), str(export), "--plan", str(case / "geometry_plan.json"), "--output", str(case / "audit.json")]
            if execute(case, "audit", command, ROOT, command_timeout(600))["status"] != "PASS":
                raise RuntimeError("Independent mesh audit failed")
            audit = load(case / "audit.json")
        if audit["status"] != "PASS":
            raise ValueError("Geometry audit is not PASS")
        mesh = export / "layered.msh"
        config = deepcopy(load(ROOT / plan["reference_run"] / "config.json"))
        config["Model"]["Mesh"] = str(mesh.resolve())
        config["Problem"]["Output"] = str((case / "postpro").resolve())
        config["Solver"]["Order"] = 1 if name == "h12_p1" else 2
        config["Solver"]["Linear"]["EstimatorMG"] = mg
        config["Solver"]["Linear"]["Tol"] = 1e-8 if name == "estimator_bridge" else plan["primary_linear_tolerance"]
        if name.startswith("domain_"):
            reference_mesh = run / "cases/h16_p2/export/layered.msh"
            spec = yaml.safe_load((ROOT / plan["stack_specification"]).read_text())
            first = core_signature(reference_mesh, spec["geometry"]["chip_size"]["value"], [-1.28, 1.0022])
            second = core_signature(mesh, spec["geometry"]["chip_size"]["value"], [-1.28, 1.0022])
            write_once(case / "core_comparison.json", dict(reference=first, changed=second, identical=first == second))
            if first != second:
                raise ValueError("Numerical-domain comparison changed the predeclared near-device core mesh")
        write_once(case / "config.json", config)
        expected = audit["nodes"] if config["Solver"]["Order"] == 1 else audit["geometric_H1_p2_dof"]
        write_once(case / "registration.json", dict(case=name, mesh_sha256=sha(mesh), config_sha256=sha(case / "config.json"),
            expected_H1_dof=expected, field_order=config["Solver"]["Order"], audit=audit,
            fixed_input_hashes=registration["frozen_input_hashes"], workflow_source_sha256=sha(Path(__file__))))
        if execute(case, "dryrun", [str(PALACE), "--serial", "--dry-run", str(case / "config.json")], ROOT, command_timeout(60))["status"] != "PASS":
            raise RuntimeError("Palace rejected comparison configuration")
        report = dict(status="PASS", expected_H1_dof=expected, mesh_sha256=sha(mesh))
    except Exception as error:
        report = dict(status="FAIL", error=str(error))
    report["wall_seconds"] = time.monotonic()-started
    write_once(case / "preparation.json", report)
    print(json.dumps(dict(case=name, **report), indent=2))
    if report["status"] != "PASS":
        raise SystemExit(1)


def solve(run, name):
    registration = verify_inputs(run)
    plan = registration["plan"]
    if name not in plan["case_order"]:
        raise ValueError("Case is not registered")
    case = run / "cases" / name
    if active_palace():
        raise RuntimeError("A Palace execution is active")
    prepared = load(case / "preparation.json")
    if prepared["status"] != "PASS":
        raise ValueError("Comparison preparation did not pass")
    case_registration = load(case / "registration.json")
    if case_registration["workflow_source_sha256"] != sha(Path(__file__)):
        raise ValueError("Case workflow changed after preparation")
    config = load(case / "config.json")
    if sha(case / "config.json") != case_registration["config_sha256"] or sha(Path(config["Model"]["Mesh"])) != case_registration["mesh_sha256"]:
        raise ValueError("Prepared configuration or mesh changed")
    admission(load(ROOT / "configs/e4_convergence.json"))
    available = remaining(run)-plan["limits"]["finalization_reserve_seconds"]
    if available <= 60:
        raise RuntimeError("Insufficient campaign allowance")
    write_once(case / "execution_started.json", dict(at=datetime.now(timezone.utc).isoformat(), remaining_seconds=available))
    started = time.monotonic()
    result = dict(case=name, status="STARTED", Palace_executions=1)
    try:
        execution = guarded_solve(case, case / "config.json", min(3600, available), plan["limits"])
        result["execution"] = execution
        if execution["status"] != "PASS":
            raise RuntimeError(f"Execution {execution['status']}: {execution['stop_reason']}")
        matrix = read_palace(case / "postpro", config, (case / "solve.stdout.log").read_text())
        result["matrix"] = matrix
        C = np.array(matrix["C_F"])
        checks = dict(finite=bool(np.isfinite(C).all()), four_terminal_solves=matrix["all_terminal_solves_converged"],
            H1_dimension=matrix["H1_unknowns"] == [case_registration["expected_H1_dof"]],
            positive_energy=matrix["minimum_eigenvalue_F"] > 0, signs=matrix["max_positive_offdiagonal_F"] <= 1e-22,
            energy=matrix["energy_closure_relative"] <= 1e-10, inverse=matrix["inverse_consistency_relative"] <= 1e-9,
            symmetry=matrix["symmetry_relative"] <= 1e-10)
        result["algebraic_checks"] = checks
        if not all(checks.values()):
            raise ValueError("Algebraic consistency check failed; full outputs retained")
        result.update(spectra(C))
        verify_inputs(run)
        result["status"] = "PASS"
    except Exception as error:
        result.update(status="RESOURCE_LIMIT" if result.get("execution", {}).get("status") == "RESOURCE_LIMIT" else "FAIL", error=str(error))
    result["whole_case_wall_seconds"] = time.monotonic()-started
    result["files"] = {str(path.relative_to(case)): sha(path) for path in sorted(case.rglob("*")) if path.is_file()}
    write_once(case / "result.json", result)
    print(json.dumps(dict(case=name, status=result["status"], error=result.get("error"),
        seconds=result["whole_case_wall_seconds"], remaining_campaign_seconds=remaining(run),
        lambda_Hz=result.get("static_models", {}).get("5", {}).get("lambda_over_2pi_Hz")), indent=2))
    if result["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["register", "prepare", "solve", "select-method"])
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--case")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", args.run_id):
        parser.error("Use a simple run identifier")
    run = ROOT / "results/glass_convergence" / args.run_id
    if args.action == "register":
        register(run)
    elif args.action == "select-method":
        print(json.dumps(dict(EstimatorMG=selected_estimator(run)), indent=2))
    else:
        if not args.case:
            parser.error("--case is required")
        (prepare if args.action == "prepare" else solve)(run, args.case)
