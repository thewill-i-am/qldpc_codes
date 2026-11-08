"""Rebuild and run the owner-authorized fixed glass p2/p3 workstation study."""

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

import gmsh
import numpy as np
import scipy
import shapely
import yaml

from analyze_glass_convergence import comparison, spectra
from e4_diagnostics import read_palace
from glass_geometry import build
from run_glass_convergence import core_signature, geometry_plan_for_case
from validate_e3_geometry import Checks, read_mesh
from validate_glass_geometry import audit

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / "docs/experiments/GC_2026-11-06_glass-convergence"
PLAN = ROOT / "configs/glass_workstation_convergence.json"


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def now():
    return datetime.now(timezone.utc).isoformat()


def group_rss(pgid):
    processes = {}
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            status = (entry / "stat").read_text().rsplit(")", 1)[1].split()
            processes[int(entry.name)] = (int(status[1]), int((entry / "statm").read_text().split()[1]) * os.sysconf("SC_PAGE_SIZE"))
        except (OSError, ProcessLookupError, ValueError):
            pass
    descendants = {pgid}
    while True:
        expanded = descendants | {pid for pid, (parent, _) in processes.items() if parent in descendants}
        if expanded == descendants:
            break
        descendants = expanded
    return sum(rss for pid, (_, rss) in processes.items() if pid in descendants)


def available():
    return int(next(line.split()[1] for line in Path("/proc/meminfo").read_text().splitlines()
                    if line.startswith("MemAvailable:"))) * 1024


def execute(case, name, command, plan):
    start = time.monotonic()
    peak = 0
    reason = None
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    with (case / f"{name}.stdout.log").open("x") as out, (case / f"{name}.stderr.log").open("x") as err:
        process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=out, stderr=err, start_new_session=True)
        write(case / f"{name}.started.json", dict(at=now(), pid=process.pid, command=command))
        while process.poll() is None:
            peak = max(peak, group_rss(process.pid))
            if time.monotonic() - start > plan["limits"]["seconds_per_solve"]:
                reason = "registered wall-time limit"
            elif peak > plan["limits"]["peak_group_rss_gib"] * 1024**3:
                reason = "registered aggregate RSS limit"
            elif available() < plan["limits"]["minimum_host_available_gib"] * 1024**3:
                reason = "host memory reserve"
            if reason:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                break
            time.sleep(0.5)
        code = process.wait()
    result = dict(command=command, returncode=code, status="PASS" if code == 0 and reason is None else "FAIL",
                  stop_reason=reason, wall_seconds=time.monotonic()-start, peak_process_group_RSS_bytes=peak,
                  sampling_interval_seconds=0.5, note="Sampled summed RSS, including shared pages per process; not unique physical memory")
    write(case / f"{name}.execution.json", result)
    if result["status"] != "PASS":
        raise RuntimeError(f"{name} failed in {case}; see retained logs")
    return result


def mesh_for(run, key, plan):
    directory = run / "meshes" / key
    directory.mkdir(parents=True, exist_ok=True)
    if key.startswith("domain_"):
        geometry = geometry_plan_for_case(load(ROOT / "configs/glass_convergence.json"), key)
        geometry["limits"]["mesh_max_tetrahedra"] = 2000000
        geometry["limits"]["mesh_max_nodes"] = 500000
        geometry["limits"]["prospective_H1_dof_ceiling"] = plan["limits"]["prospective_H1_dof_ceiling"]
    else:
        source = {"h12": HISTORY / "cases/h12_p2/geometry_plan.json",
                  "h16": HISTORY / "cases/h16_p2/geometry_plan.json",
                  "vertical_h16": HISTORY / "cases/vertical_h16/geometry_plan.json",
                  "h20": ROOT / "configs/glass_top_ground_geometry.json"}[key]
        geometry = load(source)
    path = directory / "geometry_plan.json"
    if not path.exists():
        write(path, geometry)
    elif load(path) != geometry:
        raise ValueError("Existing mesh plan differs")
    export = directory / "export"
    if not export.exists():
        build(export, path)
    checks = Checks()
    audited = audit(export, path, checks)
    if not (directory / "audit.json").exists():
        write(directory / "audit.json", dict(status="PASS", checks=checks.rows, **audited))
    if not key.startswith("domain_"):
        historical = {"h12": HISTORY / "cases/h12_p2/preparation.json",
                      "h16": HISTORY / "cases/h16_p2/preparation.json",
                      "vertical_h16": HISTORY / "cases/vertical_h16/preparation.json",
                      "h20": ROOT / "docs/experiments/GEM_2026-11-06_glass-1h/registration.json"}[key]
        if key == "h20":
            expected = load(ROOT / "docs/experiments/GG_2026-11-06_layered-geometry/cases/GG_2026-11-06_layered-02/export/inventory.json")["mesh_sha256"]
        else:
            expected = load(historical)["mesh_sha256"]
        if sha(export / "layered.msh") != expected:
            raise ValueError(f"{key}: historical mesh hash mismatch")
    else:
        base = run / "meshes/h16/export/layered.msh"
        first = core_signature(base, [2920, 3000], [-1.280, 1.0022])
        second = core_signature(export / "layered.msh", [2920, 3000], [-1.280, 1.0022])
        if first != second:
            raise ValueError("Domain near-device core changed")
        if not (directory / "core_check.json").exists():
            write(directory / "core_check.json", dict(reference=first, candidate=second))
    tags, _, _, tets, _, _ = read_mesh(export / "layered.msh")
    edges = np.unique(np.sort(np.concatenate([tets[:, [i, j]] for i in range(4) for j in range(i)]), axis=1), axis=0)
    faces = np.unique(np.sort(np.concatenate([tets[:, [i, j, k]] for i in range(4) for j in range(i) for k in range(j)]), axis=1), axis=0)
    dimensions = {2: len(tags)+len(edges), 3: len(tags)+2*len(edges)+len(faces)}
    return export, dimensions


def solve(run, name, plan):
    case = run / "cases" / name
    if (case / "result.json").exists():
        result = load(case / "result.json")
        if result["status"] != "PASS":
            raise RuntimeError(f"Existing failed attempt: {case}")
        for filename, digest in result["files"].items():
            if sha(case / filename) != digest:
                raise ValueError(f"Changed case evidence: {filename}")
        return result
    case.mkdir(parents=True, exist_ok=False)
    print(f"{now()} Preparing {name}", flush=True)
    key, order = (name.rsplit("_p", 1)[0], int(name.rsplit("_p", 1)[1])) if "_p" in name else (name, 3)
    export, dims = mesh_for(run, key, plan)
    if dims[order] > plan["limits"]["prospective_H1_dof_ceiling"]:
        raise ValueError("Prospective H1 ceiling exceeded")
    config = load(HISTORY / "cases/h12_p2/config.json")
    config["Model"]["Mesh"] = str(export / "layered.msh")
    config["Problem"]["Output"] = str(case / "postpro")
    config["Solver"]["Order"] = order
    write(case / "config.json", config)
    write(case / "registration.json", dict(at=now(), expected_H1_dof=dims[order], mesh_sha256=sha(export / "layered.msh"),
          config_sha256=sha(case / "config.json"), mpi_ranks=plan["mpi_ranks"]))
    execute(case, "dryrun", [plan["palace"], "--serial", "--dry-run", str(case / "config.json")], plan)
    command = [plan["palace"], "--launcher", plan["launcher"], "-np", str(plan["mpi_ranks"]), "-nt", "1", str(case / "config.json")]
    execution = execute(case, "solve", command, plan)
    matrix = read_palace(case / "postpro", config, (case / "solve.stdout.log").read_text())
    C = np.asarray(matrix["C_F"])
    checks = dict(finite=bool(np.isfinite(C).all()), four_terminal_solves=matrix["all_terminal_solves_converged"],
        H1_dimension=matrix["H1_unknowns"] == [dims[order]], positive_energy=matrix["minimum_eigenvalue_F"] > 0,
        signs=matrix["max_positive_offdiagonal_F"] <= 1e-22, energy=matrix["energy_closure_relative"] <= 1e-10,
        inverse=matrix["inverse_consistency_relative"] <= 1e-9, symmetry=matrix["symmetry_relative"] <= 1e-10)
    result = dict(case=name, status="PASS" if all(checks.values()) else "FAIL", execution=execution, matrix=matrix,
                  algebraic_checks=checks, **spectra(C))
    result["files"] = {str(p.relative_to(case)): sha(p) for p in sorted(case.rglob("*")) if p.is_file()}
    write(case / "result.json", result)
    print(f"{now()} Completed {name}: {result['status']}, {execution['wall_seconds']:.1f} s, {execution['peak_process_group_RSS_bytes']/1024**3:.2f} GiB", flush=True)
    if result["status"] != "PASS":
        raise ValueError("Algebraic checks failed")
    return result


def report(cases):
    pairs = [(f"{h}_p2", f"{h}_p3") for h in ("h20", "h16", "h12", "vertical_h16")]
    pairs += [(f"{a}_p{p}", f"{b}_p{p}") for p in (2, 3) for a, b in (("h20", "h16"), ("h16", "h12"), ("h16", "vertical_h16"))]
    comparisons = {}
    for a, b in pairs:
        if a not in cases or b not in cases:
            continue
        diff = comparison(cases[a], cases[b])
        inv_a = np.asarray(cases[a]["matrix"]["C_inverse_per_F"])
        inv_b = np.asarray(cases[b]["matrix"]["C_inverse_per_F"])
        diff["delta_inverse_per_F"] = (inv_b-inv_a).tolist()
        diff["relative_inverse_change"] = [[None if x == 0 else float((y-x)/x) for x, y in zip(row_a, row_b)] for row_a, row_b in zip(inv_a, inv_b)]
        diff["isolated_f01_change_Hz"] = [y["f01_Hz"]-x["f01_Hz"] for x, y in zip(cases[a]["static_models"]["5"]["isolated"], cases[b]["static_models"]["5"]["isolated"])]
        comparisons[f"{a}__{b}"] = diff
    first = comparisons["h20_p3__h16_p3"]["conditional"]
    last = comparisons["h16_p3__h12_p3"]["conditional"]
    envelope = max(last["max_phase_rad"], comparisons["h12_p2__h12_p3"]["conditional"]["max_phase_rad"]) + comparisons["h16_p3__vertical_h16_p3"]["conditional"]["max_phase_rad"]
    basis = all(r["basis_phase_rad"]+r["charge_phase_rad"] <= .001 and r["minimum_assignment_weight"] >= .5 for r in cases.values())
    mesh = last["max_Hz"] <= first["max_Hz"] and envelope <= .005
    return dict(comparisons=comparisons, p3_nonincreasing_h_changes=last["max_Hz"] <= first["max_Hz"],
                p3_mesh_order_phase_envelope_rad=envelope, p3_mesh_order="PASS" if mesh else "FAIL",
                static_basis="PASS" if basis else "FAIL", domain_admitted=bool(mesh and basis),
                historical_GC_mesh_order="FAIL (preserved)", G4="NOT ESTABLISHED", uncertainty="Deterministic finite differences; no sampling confidence intervals or certified error bounds")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    plan = load(PLAN)
    run = ROOT / "results/glass_convergence" / plan["run_id"]
    run.mkdir(parents=True, exist_ok=True)
    record = ROOT / "docs/experiments" / plan["run_id"]
    record.mkdir(parents=True, exist_ok=True)
    if not (run / "registration.json").exists():
        sources = list((ROOT / "scripts").glob("*.py")) + list((ROOT / "configs").glob("*"))
        sources += [p for p in HISTORY.rglob("*") if p.is_file()]
        sources += [ROOT / "docs/experiments/E3_2026-11-06_deterministic-motif/s100/geometry.json"]
        registration = dict(at=now(), plan=plan, source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            source_modifications=subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True),
            input_hashes={str(p.relative_to(ROOT)): sha(p) for p in sources if p.is_file()},
            palace_binary_sha256=sha(Path(plan["palace"]).with_name("palace-x86_64.bin")),
            environment=dict(python=sys.version, executable=sys.executable, numpy=np.__version__, scipy=scipy.__version__,
                             gmsh=gmsh.__version__, shapely=shapely.__version__, yaml=yaml.__version__),
            host_memory=Path("/proc/meminfo").read_text(), requested_old_venv_exists=Path("/home/aguilw/quantum-metal/.venv").exists())
        write(run / "registration.json", registration)
        write(record / "registration.json", registration)
        for name in ("scripts/run_glass_workstation.py", "configs/glass_workstation_convergence.json"):
            (record / Path(name).name).write_bytes((ROOT / name).read_bytes())
    elif not args.resume:
        raise ValueError("Run already registered; use --resume")
    registration = load(run / "registration.json")
    for name, digest in registration["input_hashes"].items():
        if sha(ROOT / name) != digest:
            raise ValueError(f"Frozen input changed: {name}")
    cases = {name: solve(run, name, plan) for name in plan["case_order"]}
    review = report(cases)
    write(run / "discretization_review.json", review)
    if review["domain_admitted"]:
        domains = {name: solve(run, name, plan) for name in plan["domain_cases"]}
        review["domain_comparisons"] = {name: comparison(cases["h16_p3"], row) for name, row in domains.items()}
        envelope = sum(max(row["conditional"]["max_phase_rad"] for name, row in review["domain_comparisons"].items() if name.startswith("domain_"+axis+"_")) for axis in ("xy", "top", "bottom"))
        review["domain_phase_envelope_rad"] = envelope
        review["domain"] = "PASS" if envelope <= .003 else "FAIL"
        cases.update(domains)
    else:
        review["domain"] = "NOT RUN: registered prerequisite failed"
    review["historical_h12_p2_bridge"] = comparison(load(HISTORY / "cases/h12_p2/result.json"), cases["h12_p2"])
    write(run / "evaluation.json", review)
    write(record / "evaluation.json", review)
    for name, row in cases.items():
        target = record / "cases" / name
        target.mkdir(parents=True)
        write(target / "result.json", row)
        for filename in ("config.json", "registration.json", "solve.stdout.log", "solve.stderr.log", "solve.execution.json"):
            (target / filename).write_bytes((run / "cases" / name / filename).read_bytes())
    write(run / "closure.json", dict(at=now(), status="COMPLETED", cases=list(cases), evaluation_sha256=sha(run / "evaluation.json")))
    print(json.dumps({k: v for k, v in review.items() if "comparisons" not in k and "bridge" not in k}, indent=2), flush=True)


if __name__ == "__main__":
    main()
