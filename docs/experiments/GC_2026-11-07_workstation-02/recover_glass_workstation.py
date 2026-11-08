"""Recover a completed Palace solve whose controller exited before finalization."""

import json
from pathlib import Path
import re

import numpy as np

from analyze_glass_convergence import spectra
from e4_diagnostics import read_palace
from run_glass_workstation import ROOT, load, now, sha, write


def main():
    run = ROOT / "results/glass_convergence/GC_2026-11-07_workstation-02"
    case = run / "cases/h12_p2"
    if (case / "result.json").exists() or (case / "solve.execution.json").exists():
        raise ValueError("Recovery cannot overwrite finalized evidence")
    config = load(case / "config.json")
    registered = load(case / "registration.json")
    if sha(case / "config.json") != registered["config_sha256"] or sha(Path(config["Model"]["Mesh"])) != registered["mesh_sha256"]:
        raise ValueError("Registered input changed")
    log = (case / "solve.stdout.log").read_text()
    total = re.search(r"^Total\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*$", log, re.MULTILINE)
    if total is None or "terminal-C.csv" not in {p.name for p in (case / "postpro").iterdir()}:
        raise ValueError("No completed timing report and matrix")
    matrix = read_palace(case / "postpro", config, log)
    C = np.asarray(matrix["C_F"])
    checks = dict(finite=bool(np.isfinite(C).all()), four_terminal_solves=matrix["all_terminal_solves_converged"],
        H1_dimension=matrix["H1_unknowns"] == [registered["expected_H1_dof"]], positive_energy=matrix["minimum_eigenvalue_F"] > 0,
        signs=matrix["max_positive_offdiagonal_F"] <= 1e-22, energy=matrix["energy_closure_relative"] <= 1e-10,
        inverse=matrix["inverse_consistency_relative"] <= 1e-9, symmetry=matrix["symmetry_relative"] <= 1e-10)
    if not all(checks.values()):
        raise ValueError(f"Recovered algebraic checks failed: {checks}")
    execution = dict(command=load(case / "solve.started.json")["command"], returncode=None, status="RECOVERED_COMPLETED_OUTPUT",
        wall_seconds=float(total.group(2)), peak_process_group_RSS_bytes=None, sampling_interval_seconds=None,
        note="Controller interrupted before writing execution summary. Palace's final maximum-rank Total timing is used; launcher interval, exit code and sampled peak RSS are unavailable and are not inferred. All four solves and final matrices independently validated.")
    write(case / "recovery.json", dict(at=now(), reason="Session/controller interruption after Palace completed", checks=checks,
        recovery_source_sha256=sha(Path(__file__)), log_sha256=sha(case / "solve.stdout.log")))
    write(case / "solve.execution.json", execution)
    result = dict(case="h12_p2", status="PASS", execution=execution, matrix=matrix, algebraic_checks=checks, **spectra(C))
    result["files"] = {str(p.relative_to(case)): sha(p) for p in sorted(case.rglob("*")) if p.is_file()}
    write(case / "result.json", result)
    print(json.dumps(dict(status=result["status"], algebraic_checks=checks, recovered_solver_seconds=execution["wall_seconds"], peak_RSS="UNAVAILABLE"), indent=2))


if __name__ == "__main__":
    main()
