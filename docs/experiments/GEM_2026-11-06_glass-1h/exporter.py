"""Preserve a complete or interrupted glass EM pilot without inventing missing outputs."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re

import numpy as np

from run_e4_adaptive import active_palace

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def terminal_progress(log, names, matrix_exported=False):
    starts = list(re.finditer(r"It (\d+)/(\d+): Index = (\d+) \(elapsed time = ([\d.eE+\-]+) s\)", log))
    rows = {i: dict(terminal=i, node=name, started=False, primary_converged=False, PCG_iterations=None,
                   loop_elapsed_at_start_seconds=None, error_estimation_reached=False,
                   error_estimation_returned=False) for i, name in enumerate(names, 1)}
    for position, start in enumerate(starts):
        index = int(start[3])
        if index not in rows or int(start[2]) != len(names):
            raise ValueError("Unexpected terminal index/count in log")
        segment = log[start.end():starts[position+1].start() if position+1 < len(starts) else len(log)]
        converged = re.findall(r"PCG solver converged in (\d+) iterations", segment)
        if len(converged) > 1:
            raise ValueError("Unexpected multiple primary convergence records")
        reached = "Updating solution error estimates" in segment
        rows[index].update(started=True, primary_converged=bool(converged),
            PCG_iterations=int(converged[0]) if converged else None,
            loop_elapsed_at_start_seconds=float(start[4]), error_estimation_reached=reached,
            error_estimation_returned=reached and (position+1 < len(starts) or matrix_exported))
    return list(rows.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", args.run_id):
        parser.error("Use a simple run identifier")
    if active_palace():
        raise RuntimeError("Wait for Palace termination before preserving final output hashes")
    run = ROOT / "results/glass_em" / args.run_id
    result, registration = load(run / "result.json"), load(run / "registration.json")
    for name, digest in result["files"].items():
        if sha(run / name) != digest:
            raise ValueError(f"Recorded artifact changed: {name}")
    for name, digest in registration["input_source_hashes"].items():
        if sha(ROOT / name) != digest:
            raise ValueError(f"Registered source changed: {name}")
    required = ["terminal-C.csv", "terminal-Cinv.csv", "terminal-Cm.csv", "terminal-V.csv"]
    available = {name: (run / "postpro" / name).exists() for name in required}
    complete = all(available.values())
    progress = terminal_progress((run / "solve.stdout.log").read_text(), registration["node_order"], complete)
    energy_path, flux_path = run / "postpro/domain-E.csv", run / "postpro/surface-F.csv"
    energies = np.atleast_2d(np.loadtxt(energy_path, delimiter=",", skiprows=1)) if energy_path.exists() else np.empty((0, 5))
    flux = np.atleast_2d(np.loadtxt(flux_path, delimiter=",", skiprows=1)) if flux_path.exists() else np.empty((0, 5))
    if not np.isfinite(energies).all() or not np.isfinite(flux).all() or not np.array_equal(energies[:, 0], flux[:, 0]):
        raise ValueError("Partial CSVs have inconsistent terminal IDs or nonfinite values")
    for row in progress:
        selected = energies[energies[:, 0] == row["terminal"]]
        row["saved_energy_J"] = float(selected[0, 1]) if len(selected) == 1 else None
        if len(selected) > 1 or (len(selected) and not row["primary_converged"]):
            raise ValueError("Energy row inconsistent with primary convergence log")
    if result["status"] == "PASS" and not complete:
        raise ValueError("Cannot classify an incomplete matrix extraction as PASS")
    destination = ROOT / "docs/experiments" / args.run_id
    destination.mkdir(exist_ok=False)
    # Native field arrays remain in results with their original hashes.
    for source in sorted(run.rglob("*")):
        relative = source.relative_to(run)
        if not source.is_file() or "gridfunction" in relative.parts:
            continue
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(source.read_bytes())
    with (destination / "terminal_progress.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(progress[0]))
        writer.writeheader()
        writer.writerows(progress)
    consulted = [ROOT / "external/palace/palace/drivers/electrostaticsolver.cpp",
        ROOT / "external/palace/palace/linalg/errorestimator.cpp", ROOT / "external/palace/palace/utils/configfile.hpp",
        ROOT / "external/palace/palace/utils/configfile.cpp", ROOT / "external/palace/docs/src/config/solver.md"]
    execution = result.get("execution", {})
    interrupted = result["status"] == "RESOURCE_LIMIT"
    matrix_checks_status = "NOT RUN" if not result.get("algebraic_checks") else "PASS" if all(result["algebraic_checks"].values()) else "FAIL"
    closure = dict(status=result["status"], Palace_executions=result["Palace_executions_attempted"],
        primary_terminal_solves_converged=sum(row["primary_converged"] for row in progress),
        required_terminal_solves=len(progress), terminal_progress=progress, matrix_files_present=available,
        full_matrix_status="EXPORTED" if complete else "NOT PRODUCED",
        matrix_checks_status=matrix_checks_status,
        wall_seconds=execution.get("wall_seconds"),
        sampled_peak_process_group_RSS_GiB=execution.get("peak_process_group_RSS_bytes", 0)/1024**3,
        final_log_stage="Completed full matrix export" if complete else "Updating error estimate after terminal 3" if interrupted and progress[2]["error_estimation_reached"] and not progress[3]["started"] else "See solver log",
        estimator_defaults=dict(EstimatorTol=1e-6, EstimatorMaxIts=10000, EstimatorMG=False,
            scope="Defaults used by this registered configuration; independent of primary MaxIts=200"),
        runtime_interpretation="Completed run; see solver timing table for stage costs" if complete else "Interrupted run; see terminal progress and solver log. Missing final stage timings cannot be inferred from primary convergence alone",
        cpu_accounting="solve.resources.txt is empty after process-group termination; RUSAGE_CHILDREN is incomplete for terminated grandchildren and must not be quoted as total solver CPU time" if not (run / "solve.resources.txt").stat().st_size else "See solve.resources.txt",
        next_method_candidate="Review completed timing and diagnostics before defining numerical-convergence comparisons" if complete else "Review estimator method/runtime before another attempt; no automatic change",
        consulted_source_sha256={str(path.relative_to(ROOT)): sha(path) for path in consulted},
        G4=result["G4"], previous_G4=result["prior_G4"],
        remaining_conservative_allowance_seconds=result["remaining_conservative_allowance_seconds"])
    if registration.get("budget", {}).get("policy") == "EXPLICIT_OWNER_TIME_EXTENSION":
        closure["budget_interpretation"] = "Remaining time is from the explicitly authorized retry allowance, including separate preflight/finalization; historical costs remain in registration"
    with (destination / "closure.json").open("x") as stream:
        json.dump(closure, stream, indent=2, allow_nan=False)
        stream.write("\n")
    with (destination / "exporter.py").open("xb") as stream:
        stream.write(Path(__file__).read_bytes())
    manifest = {str(path.relative_to(destination)): sha(path) for path in sorted(destination.rglob("*")) if path.is_file()}
    with (destination / "EXPORT_MANIFEST.json").open("x") as stream:
        json.dump(dict(files=manifest, source_run=str(run.relative_to(ROOT)),
            note="Raw field files retained under results and hashed in result.json; later note.md is outside this export"), stream, indent=2)
        stream.write("\n")
    print(json.dumps({key: closure[key] for key in ("status", "primary_terminal_solves_converged", "full_matrix_status", "wall_seconds", "sampled_peak_process_group_RSS_GiB", "final_log_stage")}, indent=2))


if __name__ == "__main__":
    main()
