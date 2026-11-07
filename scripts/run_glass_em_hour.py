"""Explicitly authorized one-hour restart; reuse the frozen pilot solver and checks."""

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
import subprocess

from run_e2_smoke import PALACE, write_once
from run_e4_adaptive import active_palace
from run_e4_convergence import admission
from run_glass_em import solve

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "configs/glass_em_one_hour.json"


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def retry_budget(extension, previous_result, previous_registration):
    solver = extension["seconds_per_configuration"]
    preflight = extension["preflight_allowance_seconds"]
    finalization = extension["finalization_reserve_seconds"]
    if solver <= 0 or preflight < 60 or finalization < 0:
        raise ValueError("Invalid explicit retry allowance")
    return dict(policy="EXPLICIT_OWNER_TIME_EXTENSION", authorization=extension["authorization"],
        previous_registration_budget=previous_registration["budget"],
        previous_attempt_wall_seconds=previous_result["whole_case_wall_seconds"],
        previous_remaining_conservative_allowance_seconds=previous_result["remaining_conservative_allowance_seconds"],
        authorized_solver_wall_seconds=solver, preflight_allowance_seconds=preflight,
        current_finalization_reserve_seconds=finalization,
        remaining_before_this_pilot_seconds=solver + preflight + finalization)


def register(run):
    if active_palace():
        raise RuntimeError("Another Palace process is active")
    extension = load(PLAN)
    parent = ROOT / extension["parent_run"]
    record = ROOT / extension["parent_record"]
    manifest = load(record / "EXPORT_MANIFEST.json")["files"]
    if sha(parent / "result.json") != manifest["result.json"]:
        raise ValueError("Preserved parent result differs from its export")
    previous, previous_registration = load(parent / "result.json"), load(parent / "registration.json")
    if previous["status"] != "RESOURCE_LIMIT" or previous["Palace_executions_attempted"] != 1:
        raise ValueError("Expected the recorded single time-limited parent attempt")
    for name, digest in previous["files"].items():
        if sha(parent / name) != digest:
            raise ValueError(f"Parent artifact changed: {name}")
    for name, digest in previous_registration["input_source_hashes"].items():
        if sha(ROOT / name) != digest:
            raise ValueError(f"Frozen parent input changed: {name}")
    source_config = load(parent / "config.json")
    mesh = Path(source_config["Model"]["Mesh"])
    if sha(mesh) != previous_registration["mesh_sha256"]:
        raise ValueError("Accepted mesh changed")
    if sha(PALACE.with_name("palace-x86_64.bin")) != previous_registration["Palace_binary_sha256"]:
        raise ValueError("Palace executable changed")
    baseline = ROOT / "reference/bb8-baseline"
    for name, digest in load(baseline / "PROVENANCE.json")["files"].items():
        if sha(baseline / name) != digest:
            raise ValueError(f"Frozen baseline changed: {name}")
    host = admission(load(ROOT / "configs/e4_convergence.json"))
    budget = retry_budget(extension, previous, previous_registration)
    plan = deepcopy(previous_registration["plan"])
    plan["scope"] = extension["scope"]
    plan["limits"]["seconds_per_configuration"] = extension["seconds_per_configuration"]
    plan["allowed_configuration_changes"] = ["Problem.Output"]
    plan["budget"] = dict(policy=extension["budget_policy"],
        pilot_finalization_reserve_seconds=extension["finalization_reserve_seconds"])
    plan["stopping_rule"] = extension["stopping_rule"]
    plan["explicit_time_extension"] = extension
    config = deepcopy(source_config)
    config["Problem"]["Output"] = str((run / "postpro").resolve())
    run.mkdir(parents=True, exist_ok=False)
    write_once(run / "config.json", config)
    hashes = dict(previous_registration["input_source_hashes"])
    for source in (PLAN, Path(__file__).resolve(), ROOT / "scripts/export_glass_em_record.py"):
        hashes[str(source.relative_to(ROOT))] = sha(source)
    for name in hashes:
        destination = run / "sources" / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write((ROOT / name).read_bytes())
    write_once(run / "registration.json", dict(registered_at=datetime.now(timezone.utc).isoformat(),
        registered_before_PDE=True, plan=plan, budget=budget, input_source_hashes=hashes,
        parent_run=extension["parent_run"], parent_result_sha256=sha(parent / "result.json"),
        parent_config_sha256=sha(parent / "config.json"),
        source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        worktree=subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True),
        mesh_sha256=sha(mesh), config_sha256=sha(run / "config.json"),
        Palace_binary_sha256=previous_registration["Palace_binary_sha256"],
        expected_H1_p2_dof=previous_registration["expected_H1_p2_dof"],
        node_order=previous_registration["node_order"], host=host,
        environment={name: importlib.metadata.version(name) for name in ("numpy", "scipy", "gmsh", "PyYAML")},
        restart_reason="Parent was terminated without a four-terminal continuation checkpoint; same computation restarted with the owner-authorized wall cap"))
    print(json.dumps(dict(run=str(run), registered=True,
        solver_wall_limit_seconds=plan["limits"]["seconds_per_configuration"],
        prior_allowance_is_historical_not_a_hidden_cap=True,
        current_allowance_including_preflight_and_finalization=budget["remaining_before_this_pilot_seconds"],
        mesh_sha256=sha(mesh)), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["register", "solve"])
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", args.run_id):
        parser.error("Use a simple unique run identifier")
    run = ROOT / "results/glass_em" / args.run_id
    (register if args.action == "register" else solve)(run)
