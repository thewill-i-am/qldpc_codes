"""Registered E3 geometry reproduction; reuses E2 export and bounded execution."""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from run_e2_smoke import PALACE, execute, write_once
from validate_e3_geometry import canonical_hash, load

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sources():
    files = ["configs/e3_geometry.json", "configs/hardware.yaml", "configs/bb8_baseline.json",
             "docs/STUDY_CONTRACT.md", "docs/PART_3_GEOMETRY.md", "data/reference_revisions.json",
             "scripts/run_e3_geometry.py", "scripts/validate_e3_geometry.py", "scripts/e2_geometry.py",
             "scripts/run_e2_smoke.py", "tests/test_e3_geometry.py"]
    snapshot = ROOT/"reference/bb8-baseline"
    files += [str(path.relative_to(ROOT)) for path in snapshot.rglob("*") if path.is_file() and "__pycache__" not in path.parts]
    return {name: sha(ROOT/name) for name in sorted(files)}


def external_integrity():
    revisions = load(ROOT/"data/reference_revisions.json")
    selected = next(repo for repo in revisions["repositories"] if repo["name"] == "SQDMetal")
    directory = ROOT/"external/SQDMetal"
    observed = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=directory, text=True).strip()
    dirty = subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=directory, text=True).strip()
    matches = {name: sha(directory/name) == digest for name, digest in selected["files_consulted"].items()}
    if observed != selected["commit"] or dirty or not all(matches.values()):
        raise ValueError("Pinned SQDMetal reference differs; no build admitted")
    baseline = load(ROOT/"reference/bb8-baseline/PROVENANCE.json")
    if not all(sha(ROOT/"reference/bb8-baseline"/name) == expected for name, expected in baseline["files"].items()):
        raise ValueError("Frozen BB8 reference was modified")
    return dict(SQDMetal_commit=observed, consulted_file_hashes_match=matches, BB8_reference_hashes_match=True,
                Palace_binary_sha256=sha(PALACE.with_name("palace-x86_64.bin")))


def disk_bytes(directory):
    return sum(path.stat().st_size for path in directory.rglob("*") if path.is_file())


def resource_admission(plan):
    values = dict(line.split(":", 1) for line in Path("/proc/meminfo").read_text().splitlines())
    available = int(values["MemAvailable"].split()[0])*1024
    free = shutil.disk_usage(ROOT).free
    limits = plan["resource_limits"]
    if available < limits["minimum_available_ram_gib"]*1024**3 or free < limits["minimum_free_disk_gib"]*1024**3:
        raise MemoryError("Registered host RAM/disk admission not met")
    return dict(available_ram_bytes=available, free_disk_bytes=free)


def compare_repeats(first, second):
    checks = dict(
        canonical_geometry=first["planar"]["canonical_geometry_sha256"] == second["planar"]["canonical_geometry_sha256"],
        placement=first["planar"]["placement"] == second["planar"]["placement"],
        terminal_mapping=first["terminal_map_sha256"] == second["terminal_map_sha256"],
        normalized_solver_config=first["canonical_config_sha256"] == second["canonical_config_sha256"],
        persistent_id_map=first["id_map"] == second["id_map"],
        both_independent_audits_pass=first["status"] == second["status"] == "PASS")
    return dict(status="PASS" if all(checks.values()) else "FAIL", checks=checks,
                raw_mesh_bytes_equal=first["mesh"]["mesh_sha256"] == second["mesh"]["mesh_sha256"])


def run_campaign(run_id):
    if Path(run_id).name != run_id:
        raise ValueError("Run ID must be one directory name")
    run = ROOT/"results/e3"/run_id
    run.mkdir(parents=True, exist_ok=False)
    plan = load(ROOT/"configs/e3_geometry.json")
    import yaml
    hardware = yaml.safe_load((ROOT/plan["hardware_contract"]).read_text())
    version_names = ["quantum-metal", "gmsh", "numpy", "scipy", "shapely", "pandas", "PyYAML"]
    environment = dict(python=sys.version, executable=sys.executable,
                       packages={name: importlib.metadata.version(name) for name in version_names},
                       thread_count=1, PYTHONHASHSEED="0")
    os.environ["PYTHONHASHSEED"] = "0"
    frozen = sources()
    registration = dict(run_id=run_id, registered_at=datetime.now(timezone.utc).isoformat(),
        source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        worktree=subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True),
        registered_before_builds=True, input_source_hashes=frozen, environment=environment,
        plan=plan, external=external_integrity(), host=resource_admission(plan))
    write_once(run/"registration.json", registration)
    checks, builds, comparisons = [], [], {}
    start = time.monotonic()

    def gate(name, condition, observed):
        checks.append(dict(check_id=name, status="PASS" if condition else "FAIL", observed=observed))
        if not condition:
            raise ValueError(f"{name}: {observed}")

    try:
        gate("G3-01-frozen-contract-and-scope", plan["spacing_um"] == [100,80,120,160] and plan["repeats_per_spacing"] == 2,
             "Four contracted spacing cases; two fresh processes each; no PDE")
        for spacing in plan["spacing_um"]:
            per_spacing = []
            for repeat in range(plan["repeats_per_spacing"]):
                admission = resource_admission(plan)
                case = run/f"s{spacing}"/f"repeat-{repeat+1}"
                case.mkdir(parents=True, exist_ok=False)
                write_once(case/"admission.json", admission)
                export = case/"export"
                commands = [
                    ("geometry", [sys.executable, str(ROOT/"scripts/e2_geometry.py"), "--case", "motif", "--mesh",
                                  "--spacing-um", str(spacing), "--output", str(export)]),
                    ("audit", [sys.executable, str(ROOT/"scripts/validate_e3_geometry.py"), str(export), "--spacing-um",
                               str(spacing), "--output", str(case/"audit.json")]),
                    ("dryrun", [str(PALACE), "--serial", "--dry-run", str(export/"motif/motif.json")])]
                for label, command in commands:
                    execution = execute(case, label, command, ROOT, plan["resource_limits"]["wall_seconds_per_subprocess"])
                    gate(f"G3-{spacing}-{repeat+1}-{label}", execution["status"] == "PASS", execution)
                audit = load(case/"audit.json")
                gate(f"G3-{spacing}-{repeat+1}-disk", disk_bytes(case) <= plan["resource_limits"]["disk_mib_per_build"]*1024**2,
                     dict(bytes=disk_bytes(case)))
                record = dict(spacing_um=spacing, repeat=repeat+1, directory=str(case.relative_to(ROOT)), audit=audit,
                              commands={label: load(case/f"{label}.execution.json") for label, _ in commands},
                              resources={path.name: path.read_text() for path in case.glob("*.resources.txt")})
                builds.append(record); per_spacing.append(audit)
                print(f"s={spacing} um repeat={repeat+1}: PASS, {audit['mesh']['nodes']} nodes / {audit['mesh']['tetrahedra']} tetrahedra", flush=True)
            comparison = compare_repeats(*per_spacing)
            comparisons[str(spacing)] = comparison
            gate(f"G3-repeat-{spacing}", comparison["status"] == "PASS", comparison)
        first_repeats = [record["audit"] for record in builds if record["repeat"] == 1]
        # The independent planar checks establish exact contracted shapes and gap for
        # each case; now require persistent identities and actual distinct spacing states.
        gate("G3-02-controlled-variants", len({a["planar"]["canonical_geometry_sha256"] for a in first_repeats}) == 4 and
             all(a["id_map"] == first_repeats[0]["id_map"] for a in first_repeats),
             "Only contracted rigid row translations; fixed IDs, shapes, intended gaps, materials and enclosure independently verified")
        gate("G3-03-source-integrity", sources() == frozen and external_integrity() == registration["external"],
             "Local inputs/sources, pinned external source and BB8 snapshot unchanged")
        gate("G3-04-campaign-budget", disk_bytes(run) <= plan["resource_limits"]["disk_mib_campaign"]*1024**2,
             dict(bytes=disk_bytes(run)))
        status, error = "COMPLETE", None
    except Exception as exception:
        status, error = "FAILED", str(exception)
        checks.append(dict(check_id="G3-execution", status="FAIL", observed=error))
    inventory = {str(path.relative_to(run)): sha(path) for path in sorted(run.rglob("*")) if path.is_file()}
    summary = dict(run_id=run_id, status=status, g3="PASS" if status == "COMPLETE" else "NOT PASSED", error=error,
                   elapsed_seconds=time.monotonic()-start, checks=checks, builds=builds, comparisons=comparisons,
                   source_registration=registration, artifact_sha256=inventory,
                   em_convergence="NOT RUN", native_gate_validation="NOT RUN", physical_QEC="NOT RUN")
    write_once(run/"summary.json", summary)
    with (run/"metrics.csv").open("x", newline="", encoding="utf-8") as stream:
        writer=csv.writer(stream)
        writer.writerow(["spacing_um","repeat","nodes","tetrahedra","geometry_sha256","mesh_sha256","audit_status"])
        for record in builds:
            audit=record["audit"]
            writer.writerow([record["spacing_um"],record["repeat"],audit["mesh"]["nodes"],audit["mesh"]["tetrahedra"],
                             audit["planar"]["canonical_geometry_sha256"],audit["mesh"]["mesh_sha256"],audit["status"]])
    print(json.dumps(dict(run_id=run_id,status=status,g3=summary["g3"],completed_builds=len(builds),error=error),indent=2))
    if status != "COMPLETE":
        raise SystemExit(1)
    return run


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id",required=True)
    run_campaign(parser.parse_args().run_id)
