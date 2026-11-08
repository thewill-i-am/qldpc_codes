"""Bounded geometry/audit/configuration runner; deliberately has no solve command."""

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
import sys
import time

from run_e2_smoke import PALACE, execute, write_once

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "configs/glass_top_ground_geometry.json"


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", args.run_id):
        parser.error("Use a simple, unique run identifier")
    plan = load(PLAN)
    if (plan["limits"]["address_space_gib"], plan["limits"]["disk_mib_per_attempt"], plan["limits"]["threads"]) != (8, 500, 1):
        raise ValueError("The reused bounded command runner supports the registered 8 GiB/500 MiB/one-thread limits")
    base = ROOT / "results/glass_geometry"
    base.mkdir(exist_ok=True)
    prior = 0.0
    for previous in base.iterdir():
        if previous.is_dir():
            if (previous / "summary.json").exists():
                prior += load(previous / "summary.json")["active_wall_seconds"]
            else:
                prior += sum(load(path)["wall_seconds"] for path in previous.glob("*.execution.json"))
    started = time.monotonic()
    run = base / args.run_id
    run.mkdir(exist_ok=False)
    sources = [PLAN, ROOT / plan["stack_specification"], ROOT / "configs/hardware.yaml",
        ROOT / "scripts/glass_geometry.py", ROOT / "scripts/validate_glass_geometry.py", Path(__file__).resolve(),
        ROOT / "scripts/run_e2_smoke.py", ROOT / "scripts/validate_e3_geometry.py",
        ROOT / "docs/experiments/E3_2026-11-06_deterministic-motif/s100/geometry.json",
        ROOT / "external/palace/docs/src/config/boundaries.md", ROOT / "external/palace/docs/src/config/model.md",
        ROOT / "external/palace/palace/main.cpp", ROOT / "external/palace/palace/models/laplaceoperator.cpp",
        ROOT / "external/palace/palace/utils/configfile.cpp", ROOT / "external/palace/scripts/schema/config-schema.json"]
    hashes = {str(path.relative_to(ROOT)): sha(path) for path in sources}
    for path in sources[:9]:
        destination = run / "sources" / path.relative_to(ROOT)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(path.read_bytes())
    old_closure = ROOT / "docs/experiments/E4A_2026-11-06_adaptive-investigation/closure.json"
    write_once(run / "registration.json", dict(registered_at=datetime.now(timezone.utc).isoformat(), plan=plan,
        input_source_hashes=hashes, palace_binary_sha256=sha(PALACE.with_name("palace-x86_64.bin")),
        environment={package: importlib.metadata.version(package) for package in ("gmsh", "numpy", "shapely", "PyYAML")},
        prior_geometry_seconds=prior, prior_E4_closure_sha256=sha(old_closure),
        prior_E4_remaining_before_finalization_seconds=load(old_closure)["remaining_cumulative_seconds"],
        scope="Geometry implementation; no EM solves; earlier E4 ledger preserved", cache=False))
    commands = []
    try:
        configuration = run / "export/palace.json"
        jobs = [("build", [sys.executable, str(ROOT / "scripts/glass_geometry.py"), "--output", str(run / "export")]),
                ("audit", [sys.executable, str(ROOT / "scripts/validate_glass_geometry.py"), str(run / "export"), "--output", str(run / "audit.json")]),
                ("dryrun", [str(PALACE), "--serial", "--dry-run", str(configuration)])]
        for name, command in jobs:
            remaining = plan["limits"]["maximum_geometry_active_seconds"] - prior - (time.monotonic()-started)
            if remaining < 1:
                raise RuntimeError("Cumulative geometry-work allowance exhausted")
            commands.append(execute(run, name, command, ROOT, min(remaining, plan["limits"]["seconds_per_command"])))
            if commands[-1]["status"] != "PASS":
                raise RuntimeError(f"{name} failed; retained logs and source snapshot")
            if sum(path.stat().st_size for path in run.rglob("*") if path.is_file()) > 500*1024**2:
                raise RuntimeError("Geometry attempt exceeded disk admission")
        for name, digest in hashes.items():
            if sha(ROOT / name) != digest:
                raise ValueError(f"Input changed during execution: {name}")
        result = dict(status="PASS", readiness="GEOMETRY_AUDITED_CONFIG_ACCEPTED", audit=load(run / "audit.json"),
            dryrun_scope="Palace parses configuration and checks mesh-path existence; it does not import the mesh or assemble/solve fields")
    except Exception as error:
        result = dict(status="FAIL", error=str(error), readiness="BLOCKED")
    result.update(commands=commands, active_wall_seconds=time.monotonic()-started,
        EM_solve="NOT RUN", G4="NOT EVALUATED FOR NEW STACK", earlier_G4="NOT PASSED")
    write_once(run / "summary.json", result)
    write_once(run / "raw_inventory.json", {str(path.relative_to(run)): sha(path) for path in sorted(run.rglob("*")) if path.is_file()})
    print(json.dumps({key: value for key, value in result.items() if key not in ("audit", "commands")}, indent=2))
    if result["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
