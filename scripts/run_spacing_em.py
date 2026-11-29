"""One four-terminal Palace extraction for an audited E9S spacing mesh.

Same numerical settings as GF_2026-11-07_h2-p3-rs02: h2 mesh, p3, BoomerAMG/CG,
Tol 1e-10, MaxIts 200, six MPI ranks x one thread, 48 GiB RLIMIT_AS per rank,
64 GiB host available-memory reserve. One attempt; failures are preserved and
never retried automatically.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
import traceback

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
SPACK = ROOT.parent / "spack/opt/spack/linux-skylake_avx512"
PALACE = SPACK / "palace-0.16.0-chre3if6nqdoikwqwnuxcxq6dwmgen6h/bin/palace-x86_64.bin"
MPI = SPACK / "openmpi-5.0.10-ebamp4hart65j263xemmcwipyoo4dsjy/bin/mpirun"
RANKS, RANK_GIB, RESERVE_GIB = 6, 48, 64
TERMINALS = ["X0", "D4", "X1", "D5"]


def load(p):
    return json.loads(p.read_text())


def save(p, x):
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(x, indent=2, allow_nan=False) + "\n")
    os.replace(tmp, p)


def sha(p):
    h = hashlib.sha256()
    with p.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024**2), b""):
            h.update(block)
    return h.hexdigest()


def avail():
    line = next(s for s in Path("/proc/meminfo").read_text().splitlines() if s.startswith("MemAvailable:"))
    return int(line.split()[1]) * 1024


def tree_rss(pid):
    rows = {}
    for p in Path("/proc").iterdir():
        if p.name.isdigit():
            try:
                f = (p / "stat").read_text().rsplit(")", 1)[1].split()
                rows[int(p.name)] = (int(f[1]), int(f[21]) * os.sysconf("SC_PAGE_SIZE"))
            except (OSError, ValueError, IndexError):
                pass
    members = {pid}
    while True:
        more = members | {p for p, (parent, _) in rows.items() if parent in members}
        if more == members:
            return sum(v for p, (_, v) in rows.items() if p in members)
        members = more


def execute(run, stage, command, monitor_memory=False):
    save(run / "status.json", dict(status="RUNNING", stage=stage, since=datetime.now(timezone.utc).isoformat()))
    start, peak, reason = time.monotonic(), 0, None
    with (run / f"{stage}.stdout.log").open("x") as out, (run / f"{stage}.stderr.log").open("x") as err:
        p = subprocess.Popen(command, cwd=ROOT, stdout=out, stderr=err, start_new_session=True)
        save(run / f"{stage}.started.json", dict(pid=p.pid, command=command, started_at=datetime.now(timezone.utc).isoformat()))
        while p.poll() is None:
            peak = max(peak, tree_rss(p.pid))
            if monitor_memory and avail() < RESERVE_GIB * 1024**3:
                reason = f"{RESERVE_GIB} GiB host available-memory reserve"
                os.killpg(p.pid, signal.SIGTERM)
                try:
                    p.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    os.killpg(p.pid, signal.SIGKILL)
                break
            time.sleep(1)
    record = dict(returncode=p.wait(), stop_reason=reason, wall_seconds=time.monotonic() - start,
                  peak_process_group_RSS_bytes=peak, sampling_interval_seconds=1, command=command,
                  note="Sampled summed RSS includes shared pages per process; not a certified peak.")
    save(run / f"{stage}.execution.json", record)
    if record["returncode"] or reason:
        raise RuntimeError(f"{stage} failed: {reason or record['returncode']}")
    return record


def analyze(run, audit):
    from e4_diagnostics import read_palace
    config = load(run / "solver_config.json")
    matrix = read_palace(run / "postpro", config, (run / "solve.stdout.log").read_text())
    c = np.asarray(matrix["C_F"])
    checks = dict(finite=bool(np.isfinite(c).all()), four_terminals=matrix["all_terminal_solves_converged"],
        H1_dimension=matrix["H1_unknowns"] == [audit["H1_p3"]],
        positive_energy=matrix["minimum_eigenvalue_F"] > 0, positive_rows=bool(np.all(c.sum(axis=1) > 0)),
        signs=matrix["max_positive_offdiagonal_F"] <= 1e-22, symmetry=matrix["symmetry_relative"] <= 1e-10,
        energy=matrix["energy_closure_relative"] <= 1e-10, inverse=matrix["inverse_consistency_relative"] <= 1e-9)
    return matrix, checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path, help="Audited spacing_geometry.py output directory")
    parser.add_argument("--spacing", type=int, required=True, choices=[80, 120, 160])
    args = parser.parse_args()
    run = args.run.resolve()
    run_id = run.name
    audit = load(run / "audit.json")
    inventory = load(run / "export/inventory.json")
    if audit["status"] != "PASS" or audit["spacing_um"] != args.spacing or not inventory["primary_plan"]:
        raise SystemExit("Mesh audit is not a passing primary audit for this spacing")
    if (run / "registration.json").exists():
        raise SystemExit("Run already registered; one attempt per run directory, no automatic retry")
    mesh = run / "export/layered.msh"
    if sha(mesh) != audit["mesh_sha256"] or sha(run / "solver_config.json") != audit["solver_configuration_sha256"]:
        raise SystemExit("Mesh or solver configuration changed after audit")
    git = lambda *a: subprocess.check_output(["git", "-c", "core.filemode=false", *a], cwd=ROOT, text=True).strip()
    sources = ["scripts/spacing_geometry.py", "scripts/validate_spacing_geometry.py", "scripts/run_spacing_em.py",
               "scripts/glass_geometry.py", "scripts/validate_glass_geometry.py", "scripts/e4_diagnostics.py",
               "docs/experiments/GF_2026-11-07_h2-p3-rs02/geometry_plan.json",
               "docs/experiments/GF_2026-11-07_h2-p3-rs02/config.json",
               "docs/experiments/E9S_2026-11-10_spacing-preflight/preflight.json", "configs/e9_spacing_study.json"]
    command = [str(MPI), "-n", str(RANKS), "bash", "-c", f"ulimit -v {RANK_GIB * 1024**2}; exec \"$@\"", "_",
               str(PALACE), str(run / "solver_config.json")]
    save(run / "registration.json", dict(
        run_id=run_id, spacing_um=args.spacing, registered_at=datetime.now(timezone.utc).isoformat(),
        hostname=socket.getfqdn(), authorization="Owner (Dan) requested the 80/120/160 um extractions with the same settings as GF_2026-11-07_h2-p3-rs02.",
        comparison_policy="Only the E9S row translation changes. Same h2 mesh plan, p3, Tol=1e-10, MaxIts=200, BoomerAMG/CG, EstimatorMG=false, AMR off, stack, exterior, boundaries, terminal order. Same server build as GF.",
        stopping_rule="One four-terminal extraction. Preserve all failures; no automatic coarsening, solver tuning or retry.",
        limits=dict(mpi_ranks=RANKS, threads_per_rank=1, rank_address_space_gib=RANK_GIB, host_reserve_gib=RESERVE_GIB,
                    time_limit_seconds=None),
        forecast=dict(reference_run="GF_2026-11-07_h2-p3-rs02", reference_wall_seconds=62372.93,
                      reference_peak_RSS_GiB=255.75, reference_H1_p3=44450560, this_H1_p3=audit["H1_p3"],
                      note="Host is shared; wall time depends on concurrent load."),
        command=command, palace_binary=str(PALACE), palace_binary_sha256=sha(PALACE), mpirun=str(MPI),
        mesh_sha256=audit["mesh_sha256"], solver_configuration_sha256=audit["solver_configuration_sha256"],
        source_commit=git("rev-parse", "HEAD"), branch=git("branch", "--show-current"),
        source_modifications=git("status", "--short"),
        source_sha256={s: sha(ROOT / s) for s in sources},
        python=sys.version, versions={n: __import__("importlib.metadata").metadata.version(n)
                                      for n in ("numpy", "scipy", "gmsh", "shapely", "PyYAML")}))
    try:
        execute(run, "dryrun", [str(PALACE), "--dry-run", str(run / "solver_config.json")])
        need = (RANKS * RANK_GIB + RESERVE_GIB + 4) * 1024**3
        if avail() < need:
            raise RuntimeError(f"Insufficient available memory: {avail()/1024**3:.1f} GiB < {need/1024**3:.0f} GiB")
        execution = execute(run, "solve", command, monitor_memory=True)
        matrix, checks = analyze(run, audit)
        status = "PASS" if all(checks.values()) else "FAIL_ALGEBRAIC_CHECKS"
        save(run / "result.json", dict(status=status, spacing_um=args.spacing, run_id=run_id, terminal_order=TERMINALS,
            mesh_sha256=audit["mesh_sha256"], solver_configuration_sha256=audit["solver_configuration_sha256"],
            matrix=matrix, algebraic_checks=checks, execution=execution,
            scope="Four-terminal numerical extraction for one E9S spacing; downstream precision, gate function and decoded risk not established."))
        save(run / "status.json", dict(status=status, finished_at=datetime.now(timezone.utc).isoformat()))
    except BaseException as error:
        traceback.print_exc()
        save(run / "result.json", dict(status="FAIL", spacing_um=args.spacing, run_id=run_id, error=str(error)))
        save(run / "status.json", dict(status="FAIL", error=str(error)))
        raise


if __name__ == "__main__":
    main()
