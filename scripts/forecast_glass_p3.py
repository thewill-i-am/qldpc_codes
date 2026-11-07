"""Read-only exact-mesh p3 admission, preserving the proposed controlled comparison."""

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
import shutil
import subprocess
import time

import numpy as np

from run_e2_smoke import PALACE, execute, write_once
from validate_e3_geometry import read_mesh

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "configs/glass_p3_comparison.json"


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def topology_counts(nodes, tets):
    edges = np.unique(np.sort(np.concatenate([tets[:, [i, j]] for i in range(4) for j in range(i)]), axis=1), axis=0)
    faces, incidence = np.unique(np.sort(np.concatenate([tets[:, list(face)] for face in
        ((0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3))]), axis=1), axis=0, return_counts=True)
    if np.any(incidence > 2):
        raise ValueError("Nonmanifold mesh")
    return dict(vertices=len(nodes), edges=len(edges), faces=len(faces), tetrahedra=len(tets),
        exterior_faces=int(np.sum(incidence == 1)))


def h1_dof(counts, order):
    if order < 1:
        raise ValueError("Positive polynomial order required")
    # One vertex DoF; p-1 per edge; C(p-1,2) per triangular face;
    # C(p-1,3) per tetrahedron. Geometric dimension before Dirichlet elimination.
    from math import comb
    return (counts["vertices"] + counts["edges"]*(order-1) +
            counts["faces"]*(comb(order-1, 2) if order >= 3 else 0) +
            counts["tetrahedra"]*(comb(order-1, 3) if order >= 4 else 0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", args.run_id):
        parser.error("Use a simple unique identifier")
    if subprocess.check_output(["git", "branch", "--show-current"], cwd=ROOT, text=True).strip() != "research/part-4-em-convergence":
        raise RuntimeError("Expected research/part-4-em-convergence")
    started = time.monotonic()
    plan = load(PLAN)
    reference, record = ROOT / plan["reference_case"], ROOT / plan["reference_record"]
    verified = {}
    def verify(path, digest):
        if sha(path) != digest:
            raise ValueError(f"Hash mismatch: {path}")
        verified[str(path.relative_to(ROOT))] = digest
    manifest = load(record / "EXPORT_MANIFEST.json")
    for name, digest in manifest["files"].items():
        verify(record / name, digest)
    raw = load(record / "raw_inventory.json")
    source_run = reference.parent.parent
    for name, digest in raw.items():
        verify(source_run / name, digest)
    result = load(reference / "result.json")
    if result["status"] != "PASS" or not all(result["algebraic_checks"].values()):
        raise ValueError("Reference is not a completed algebraically valid extraction")
    for name, digest in result["files"].items():
        verify(reference / name, digest)
    for name, digest in load(source_run / "registration.json")["frozen_input_hashes"].items():
        verify(ROOT / name, digest)
    config = load(reference / "config.json")
    case_registration = load(reference / "registration.json")
    mesh = Path(config["Model"]["Mesh"])
    verify(mesh, case_registration["mesh_sha256"])
    verify(reference / "config.json", case_registration["config_sha256"])
    expected_binary = load(source_run / "registration.json")["Palace_binary_sha256"]
    if sha(PALACE.with_name("palace-x86_64.bin")) != expected_binary:
        raise ValueError("Solver executable changed")
    tags, _, _, tets, _, _ = read_mesh(mesh)
    counts = topology_counts(tags, tets)
    log = (reference / "solve.stdout.log").read_text()
    for key in ("vertices", "edges", "faces", "elements"):
        row = re.search(r"^\s*" + key + r"\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)", log, re.M)
        if not row or int(row[4]) != counts["tetrahedra" if key == "elements" else key]:
            raise ValueError("Independent topology count disagrees with Palace p2 mesh statistics")
    p2, p3 = h1_dof(counts, 2), h1_dof(counts, 3)
    if result["matrix"]["H1_unknowns"] != [p2] or p2 != case_registration["expected_H1_dof"]:
        raise ValueError("Reference H1 dimension mismatch")
    limits = load(ROOT / plan["limits_source"])["limits"]
    baseline = ROOT / "reference/bb8-baseline"
    for name, digest in load(baseline / "PROVENANCE.json")["files"].items():
        verify(baseline / name, digest)
    run = ROOT / "results/glass_p3" / args.run_id
    run.mkdir(parents=True, exist_ok=False)
    proposed = deepcopy(config)
    proposed["Solver"]["Order"] = 3
    proposed["Problem"]["Output"] = str((run / "postpro").resolve())
    normalized = deepcopy(proposed)
    normalized["Solver"]["Order"] = config["Solver"]["Order"]
    normalized["Problem"]["Output"] = config["Problem"]["Output"]
    assert normalized == config
    sources = [PLAN, Path(__file__).resolve(), ROOT / plan["limits_source"], ROOT / "configs/hardware.yaml",
        ROOT / "configs/e4_convergence.json", ROOT / "scripts/e4_diagnostics.py", ROOT / "scripts/analyze_glass_convergence.py"]
    write_once(run / "registration.json", dict(registered_at=datetime.now(timezone.utc).isoformat(),
        scope="Exact-mesh resource admission before solving; not an original GC case", plan=plan, per_case_limits=limits,
        reference_mesh_sha256=sha(mesh), reference_result_sha256=sha(reference / "result.json"),
        input_source_hashes={str(p.relative_to(ROOT)): sha(p) for p in sources},
        verified_reference_hashes=verified, Palace_binary_sha256=expected_binary,
        environment=dict(python=__import__('sys').executable,
            packages={name: importlib.metadata.version(name) for name in ("numpy", "scipy", "gmsh", "PyYAML")}),
        comparison_status="PENDING_ADMISSION", maximum_requested_p3_extractions=1))
    write_once(run / "proposed_config.json", proposed)
    for p in sources:
        target = run / "sources" / p.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(p.read_bytes())
    version = execute(run, "version", [str(PALACE), "--serial", "--version"], ROOT, 60)
    if version["status"] != "PASS":
        raise ValueError("Solver version check failed")
    dryrun = execute(run, "dryrun", [str(PALACE), "--serial", "--dry-run", str(run / "proposed_config.json")], ROOT, 60)
    if dryrun["status"] != "PASS":
        raise ValueError("Proposed configuration rejected; no solve admitted")
    memory = dict(line.split(":", 1) for line in Path('/proc/meminfo').read_text().splitlines())
    peak = result["execution"]["peak_process_group_RSS_bytes"] / 1024**3
    runtime = result["execution"]["wall_seconds"]
    ratio = p3/p2
    violations = []
    if p3 > limits["prospective_H1_dof_ceiling"]:
        violations.append(dict(limit="prospective_H1_dof_ceiling", allowed=limits["prospective_H1_dof_ceiling"],
                               required=p3, excess=p3-limits["prospective_H1_dof_ceiling"]))
    forecast = dict(topology=counts, exact_H1_geometric_dof=dict(p2=p2, p3=p3),
        formula="H1(p3)=V+2E+F; before essential-BC elimination; same global count convention as the existing prospective guard",
        independent_count_matches_reference_log=True, p3_to_p2_H1_ratio=ratio,
        auxiliary_space_forecasts=dict(ND_p3=3*counts["edges"]+6*counts["faces"]+3*counts["tetrahedra"],
            RT_p3=6*counts["faces"]+12*counts["tetrahedra"]),
        empirical_planning_scenario=dict(p2_peak_group_RSS_GiB=peak, p2_runtime_seconds=runtime,
            linear_H1_scaled_p3_RSS_GiB=peak*ratio, linear_H1_scaled_p3_runtime_seconds=runtime*ratio,
            caveat="Illustrative linear scaling, NOT a measured prediction, bound, or justification to raise limits; auxiliary spaces and conditioning may scale differently"),
        host=dict(available_RAM_GiB=int(memory['MemAvailable'].split()[0])*1024/1024**3,
                  free_disk_GiB=shutil.disk_usage(ROOT).free/1024**3), violations=violations,
        admission="BLOCKED_RESOURCE_ADMISSION" if violations else "ELIGIBLE_FOR_SEPARATE_EXECUTION_REGISTRATION",
        p3_solver_executions=0, matrix_comparison="NOT RUN", phase_comparison="NOT RUN", isolated_frequency_comparison="NOT RUN",
        G4="NOT ESTABLISHED; original GC FAIL preserved", elapsed_seconds=time.monotonic()-started)
    write_once(run / "forecast.json", forecast)
    write_once(run / "reference_result.json", result)
    for name, digest in verified.items():
        if sha(ROOT / name) != digest:
            raise ValueError("Reference changed during admission review")
    destination = ROOT / "docs/experiments" / args.run_id
    destination.mkdir(exist_ok=False)
    for path in sorted(run.rglob("*")):
        if path.is_file():
            target = destination / path.relative_to(run)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(path.read_bytes())
    write_once(destination / "EXPORT_MANIFEST.json", dict(source_run=str(run.relative_to(ROOT)),
        files={str(p.relative_to(destination)): sha(p) for p in sorted(destination.rglob("*")) if p.is_file()},
        note="Admission evidence only; later note.md is outside the manifest. No p3 PDE execution."))
    print(json.dumps(forecast, indent=2))


if __name__ == "__main__":
    main()
