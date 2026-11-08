"""Bounded isolated E2 tooling smoke tests; one immutable directory per attempt."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
PALACE = Path("/home/aguilw/spack/opt/spack/linux-zen2/palace-0.16.0-7o7hmnepcg22atxfvttz4lv22n6xt2j2/bin/palace")


def write_once(path, data):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2); stream.write("\n")


def rebuild_index(directory):
    """Derived navigation only; incomplete records never overwrite immutable runs."""
    index={}
    for path in sorted(directory.iterdir()):
        if path.is_dir():
            try:
                index[path.name]=json.loads((path/"summary.json").read_text())["status"]
            except (OSError,ValueError,KeyError):
                index[path.name]="INCOMPLETE"
    return index


def execute(run, name, command, cwd, timeout=600):
    def limits():
        resource.setrlimit(resource.RLIMIT_AS, (8*1024**3, 8*1024**3))
        resource.setrlimit(resource.RLIMIT_FSIZE, (500*1024**2,500*1024**2))
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", QT_QPA_PLATFORM="offscreen", MPLBACKEND="Agg")
    full = ["/usr/bin/time", "-v", "-o", str(run/f"{name}.resources.txt"), *command]
    t0 = time.monotonic()
    with (run/f"{name}.stdout.log").open("x") as out, (run/f"{name}.stderr.log").open("x") as err:
        process = subprocess.Popen(full, cwd=cwd, env=env, stdout=out, stderr=err, start_new_session=True, preexec_fn=limits)
        try:
            code = process.wait(timeout=timeout)
            result = "PASS" if code == 0 else "FAIL"
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL); code = process.wait(); result = "RESOURCE_LIMIT"
    record = dict(command=command, cwd=str(cwd), returncode=code, status=result, wall_seconds=time.monotonic()-t0)
    write_once(run/f"{name}.execution.json",record)
    return record


def matrix_checks(config):
    import numpy as np
    cfg = json.loads(config.read_text())
    output = Path(cfg["Problem"]["Output"])
    table = np.loadtxt(output/"terminal-C.csv",delimiter=",",skiprows=1)
    c = np.atleast_2d(table)[:,1:]
    off = c.copy(); np.fill_diagonal(off,0)
    symmetry = float(np.max(abs(c-c.T))/np.max(abs(c)))
    eig = np.linalg.eigvalsh(c)
    # Palace derives this Maxwell matrix from field energy; check the quadratic form.
    volts = np.arange(1,len(c)+1,dtype=float)/len(c)
    energy = float(0.5*volts@c@volts)
    return dict(C_F=c.tolist(), C_inverse_per_F=np.linalg.inv(c).tolist(), symmetry_relative=symmetry,
                eigenvalues_F=eig.tolist(), diagnostic_voltage_V=volts.tolist(), energy_J=energy,
                checks=dict(finite=bool(np.isfinite(c).all()), positive_diagonal=bool(np.all(np.diag(c)>0)),
                            nonpositive_off_diagonal=bool(np.max(off)<=1e-22), reciprocal=symmetry<1e-10,
                            positive_energy=bool(np.min(eig)>0 and energy>0)))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case",choices=["spheres","upstream","record","motif"])
    parser.add_argument("--run-id",required=True)
    parser.add_argument("--solve",action="store_true")
    args=parser.parse_args()
    run=ROOT/"results/e2"/args.run_id
    run.mkdir(parents=True,exist_ok=False)
    write_once(run/"registration.json",dict(case=args.case,at=datetime.now(timezone.utc).isoformat(),
        config_sha256=hashlib.sha256((ROOT/"configs/hardware.yaml").read_bytes()).hexdigest(),
        source_hashes={str(path.relative_to(ROOT)):hashlib.sha256(path.read_bytes()).hexdigest()
                       for path in [Path(__file__).resolve(),ROOT/"scripts/e2_geometry.py",ROOT/"configs/hardware.yaml"]},
        python=sys.version,executable=sys.executable,
        palace_binary_sha256=hashlib.sha256(PALACE.with_name("palace-x86_64.bin").read_bytes()).hexdigest(),
        memory_gib=8,wall_seconds_per_command=600,disk_mib=500,threads=1,cache=False,
        scope="tooling only; no EM convergence or physical gate assertion", solve_requested=args.solve))
    records=[]
    try:
        if args.case=="spheres":
            source=ROOT/"external/palace/examples/spheres"
            # Official example physics and supplied mesh retained exactly; only absolute paths change.
            text=re.sub(r"//[^\n]*","",(source/"spheres.json").read_text())
            cfg=json.loads(text)
            cfg["Model"]["Mesh"]=str(source/"mesh/spheres.msh")
            cfg["Problem"]["Output"]=str(run/"postpro")
            config=run/"spheres.json"; write_once(config,cfg)
        else:
            records.append(execute(run,"export",[sys.executable,str(ROOT/"scripts/e2_geometry.py"),
                "--case",args.case,"--mesh","--output",str(run/"export")],ROOT))
            if records[-1]["status"]!="PASS":
                raise RuntimeError("Geometry/export failed; see retained logs")
            config=Path(json.loads((run/"export/export.json").read_text())["config"])
        records.append(execute(run,"dryrun",[str(PALACE),"--serial","--dry-run",str(config)],config.parent,60))
        if records[-1]["status"]!="PASS":
            raise RuntimeError("Installed Palace rejected configuration")
        disk=sum(path.stat().st_size for path in run.rglob("*") if path.is_file())
        if disk>500*1024**2: raise OSError("Disk admission exceeds registered 500 MiB; no PDE")
        if args.solve:
            records.append(execute(run,"solve",[str(PALACE),"--serial","-nt","1",str(config)],config.parent))
            if records[-1]["status"]!="PASS":
                raise RuntimeError("Solver failed or resource limit reached")
            matrices=matrix_checks(config)
            if args.case=="spheres":
                import numpy as np
                expected=np.array([[1.230518,-.4945668],[-.4945668,2.431543]])*1e-12
                error=np.abs((np.array(matrices["C_F"])-expected)/expected)
                matrices["analytic_relative_errors"]=error.tolist()
                matrices["checks"]["documented_example_5percent_envelope"]=bool(np.max(error)<.05)
            write_once(run/"matrix_checks.json",matrices)
            if not all(matrices["checks"].values()):
                raise ValueError("Matrix consistency/benchmark checks failed")
        disk=sum(path.stat().st_size for path in run.rglob("*") if path.is_file())
        if disk>500*1024**2: raise OSError("Run exceeded the registered disk budget; retained for diagnosis")
        summary=dict(status="PASS",case=args.case,commands=records,solve="PASS" if args.solve else "NOT RUN",
                     em_converged="NOT RUN",gate_validated="NOT RUN",physical_qec="NOT RUN")
    except Exception as error:
        summary=dict(status="FAIL",case=args.case,error=str(error),commands=records,
                     em_converged="NOT RUN",gate_validated="NOT RUN",physical_qec="NOT RUN")
    write_once(run/"summary.json",summary)
    print(json.dumps(summary,indent=2))
    if summary["status"]!="PASS":
        sys.exit(1)


if __name__=="__main__":
    main()
