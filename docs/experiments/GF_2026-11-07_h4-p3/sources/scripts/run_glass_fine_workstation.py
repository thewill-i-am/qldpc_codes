"""One owner-requested h4/p3 attempt with audited geometry and memory safeguards."""

from pathlib import Path
import shutil
import sys
import time
import traceback

import gmsh
import numpy as np
import scipy
import shapely
import yaml

from analyze_glass_convergence import comparison, spectra
from e4_diagnostics import read_palace
from glass_geometry import build
from notify_simulation_completion import identity
from run_glass_workstation import ROOT, PLAN as WORKSTATION_PLAN, execute, load, now, sha, write
from validate_e3_geometry import Checks
from validate_glass_geometry import audit

PLAN = ROOT / "configs/glass_h4_workstation.json"


def finalize(run, record, result):
    successful = result["status"] == "PASS"
    execution = result.get("execution", {})
    lines = ["# Requested 4 um glass-stack p3 attempt", "", f"**Outcome: {result['status']}.**", "",
        "This is a new owner-authorized local mesh rebuild and resource-feasibility attempt. The prior 0.5 um planar preflight was too large; the owner then selected 4 um. Historical GC/GP3/workstation results remain unchanged.", "",
        "The near-edge mesh length changes from 12 to 4 um. The 20 um fine-band width, 250 um far size, original vertical layers, physical stack, numerical exterior, terminals, material parameters, EJ and static Hamiltonian are fixed. The actual Palace configuration retains p3, six MPI ranks, one thread per rank, Tol=1e-10, MaxIts=200, Jacobi estimator and AMR off.", "",
        "The exact column-topology forecast is 486,936 mesh vertices, 2,794,224 tetrahedra and 12,764,710 global H1 p3 DoF. Linear H1 scaling of measured h12/p3 cost suggests 75.84 GiB summed RSS and 6025 s; these are illustrative planning scenarios, not bounds. Available host RAM was about 43 GiB. The owner-authorized attempt is monitored with a 50 GiB aggregate RSS limit and a 2 GiB host available-memory reserve.", ""]
    if execution:
        lines += [f"Measured launcher interval: **{execution['wall_seconds']:.2f} s**. Sampled peak summed process-tree RSS: **{execution['peak_process_group_RSS_bytes']/1024**3:.3f} GiB**. Stop reason: **{execution.get('stop_reason')}**.", ""]
    if successful:
        diff = result["comparisons"]["h12_p3__h4_p3"]
        lines += [f"Compared with the preserved h12/p3 result, maximum absolute C movement is **{diff['max_abs_C_change_fF']:.6g} fF**, maximum self/mutual relative movements are **{100*diff['max_self_relative_change']:.6g}% / {100*diff['max_mutual_relative_change']:.6g}%**, and maximum conditional-frequency movement is **{diff['conditional']['max_Hz']:.6g} Hz**, or **{diff['conditional']['max_phase_rad']:.6g} rad** over 60 ns.", "",
            "All algebraic and static-model diagnostics are retained in result.json. Signed C/inverse changes and isolated transition shifts are reported for all available p3 references. A new finite difference does not itself establish a continuum limit, certified error, hardware calibration, spacing contrast or overall G4 closure.", ""]
    else:
        lines += [f"The attempt did not produce an admitted complete result: `{result.get('error')}`.", "",
            "Any partial fields and terminal outputs remain raw diagnostics. They are not a completed capacitance extraction or convergence conclusion. No automatic mesh or solver substitution follows.", ""]
    lines += ["Large meshes and fields remain in the matching ignored results/glass_convergence directory. Compact registration, audit, solver logs, configuration, source snapshots and result hashes are preserved here. Sampled summed RSS counts shared pages per process and is not unique physical memory or a certified peak. No stochastic sampling or physical-QEC validation is claimed. The requested old-machine venv is absent; the existing repository venv is used without additional dependency changes.", ""]
    (record / "note.md").write_text("\n".join(lines))
    for filename in ("registration.json", "geometry_plan.json", "audit.json", "config.json", "result.json", "solve.stdout.log", "solve.stderr.log", "solve.execution.json", "dryrun.execution.json"):
        source = run / filename
        if source.exists():
            shutil.copyfile(source, record / filename)
    if (run / "export/inventory.json").exists():
        shutil.copyfile(run / "export/inventory.json", record / "mesh_inventory.json")
    write(record / "raw_inventory.json", {str(p.relative_to(run)): dict(bytes=p.stat().st_size,sha256=sha(p))
        for p in sorted(run.rglob("*")) if p.is_file() and not p.name.startswith("notification") and p.name != "campaign.log"})
    write(record / "EXPORT_MANIFEST.json", dict(files={str(p.relative_to(record)):sha(p) for p in sorted(record.rglob("*")) if p.is_file()}))
    if successful:
        write(run / "closure.json", dict(at=now(),status="COMPLETED",result_sha256=sha(run / "result.json")))


def main():
    plan = load(PLAN)
    workstation = load(WORKSTATION_PLAN)
    plan.update({k:workstation[k] for k in ("palace","launcher")})
    run = ROOT / "results/glass_convergence" / plan["run_id"]
    record = ROOT / "docs/experiments" / plan["run_id"]
    run.mkdir(parents=True,exist_ok=False)
    record.mkdir(parents=True,exist_ok=False)
    write(run / "controller.json",dict(pid=__import__('os').getpid(),start_ticks=identity(__import__('os').getpid())))
    forecast_dir = ROOT / plan["forecast"]
    forecast = load(forecast_dir / "forecast.json")
    geometry = load(forecast_dir / "geometry_plan.json")
    geometry["limits"].update(mesh_max_nodes=1000000,mesh_max_tetrahedra=5000000,prospective_H1_dof_ceiling=20000000)
    write(run / "geometry_plan.json",geometry)
    sources = [PLAN, Path(__file__), ROOT / "scripts/run_glass_workstation.py", ROOT / "scripts/glass_geometry.py",
        ROOT / "scripts/validate_glass_geometry.py", ROOT / "scripts/validate_e3_geometry.py", ROOT / "scripts/e4_diagnostics.py",
        ROOT / "scripts/analyze_glass_convergence.py", ROOT / "configs/hardware.yaml", ROOT / "configs/e4_convergence.json",
        ROOT / "configs/hardware_glass_top_ground_v1.yaml", forecast_dir / "forecast.json", forecast_dir / "geometry_plan.json"]
    for source in sources:
        target = record / "sources" / source.relative_to(ROOT)
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,target)
    write(run / "registration.json",dict(at=now(),plan=plan,forecast=forecast,
        source_commit=__import__('subprocess').check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
        source_modifications=__import__('subprocess').check_output(["git","status","--short"],cwd=ROOT,text=True),
        source_hashes={str(p.relative_to(ROOT)):sha(p) for p in sources},
        binary_sha256=sha(Path(plan["palace"]).with_name("palace-x86_64.bin")),
        environment=dict(python=sys.version,executable=sys.executable,numpy=np.__version__,scipy=scipy.__version__,gmsh=gmsh.__version__,yaml=yaml.__version__,shapely=shapely.__version__)))
    (record / "note.md").write_text("# Requested 4 um glass-stack p3 attempt\n\n**RUNNING.** New audited mesh and one memory-monitored p3 attempt; no convergence conclusion yet. See the registered configuration and raw campaign.log.\n")
    started=time.monotonic()
    result=dict(case="h4_p3",status="FAIL")
    try:
        if forecast["H1_p3"] > plan["limits"]["prospective_H1_dof_ceiling"]:
            raise ValueError("Registered prospective H1 limit exceeded")
        print(f"{now()} Building h4 mesh",flush=True)
        build(run / "export",run / "geometry_plan.json")
        if sha(run / "export/planar.msh") != forecast["planar_mesh_sha256"]:
            raise ValueError("Planar mesh differs from exact topology forecast")
        checks=Checks()
        audited=audit(run / "export",run / "geometry_plan.json",checks)
        if audited["nodes"] != forecast["column_topology"]["vertices"] or audited["tetrahedra"] != forecast["column_topology"]["tetrahedra"]:
            raise ValueError("Serialized topology differs from forecast")
        write(run / "audit.json",dict(status="PASS",checks=checks.rows,**audited))
        config=load(ROOT / plan["reference_run"] / "cases/h12_p3/config.json")
        config["Model"]["Mesh"]=str(run / "export/layered.msh")
        config["Problem"]["Output"]=str(run / "postpro")
        write(run / "config.json",config)
        execute(run,"dryrun",[plan["palace"],"--serial","--dry-run",str(run / "config.json")],plan)
        print(f"{now()} Starting monitored p3 extraction",flush=True)
        execute(run,"solve",[plan["palace"],"--launcher",plan["launcher"],"-np",str(plan["mpi_ranks"]),"-nt","1",str(run / "config.json")],plan)
        result["execution"]=load(run / "solve.execution.json")
        matrix=read_palace(run / "postpro",config,(run / "solve.stdout.log").read_text())
        C=np.asarray(matrix["C_F"])
        checks=dict(finite=bool(np.isfinite(C).all()),four_terminal_solves=matrix["all_terminal_solves_converged"],
            H1_dimension=matrix["H1_unknowns"]==[forecast["H1_p3"]],positive_energy=matrix["minimum_eigenvalue_F"]>0,
            signs=matrix["max_positive_offdiagonal_F"]<=1e-22,energy=matrix["energy_closure_relative"]<=1e-10,
            inverse=matrix["inverse_consistency_relative"]<=1e-9,symmetry=matrix["symmetry_relative"]<=1e-10)
        result.update(matrix=matrix,algebraic_checks=checks)
        if not all(checks.values()):
            raise ValueError("Algebraic checks failed")
        result.update(spectra(C))
        result["comparisons"]={}
        for name in ("h20_p3","h16_p3","h12_p3"):
            ref=load(ROOT / plan["reference_run"] / "cases" / name / "result.json")
            diff=comparison(ref,result)
            a=np.asarray(ref["matrix"]["C_inverse_per_F"])
            b=np.asarray(matrix["C_inverse_per_F"])
            diff["delta_inverse_per_F"]=(b-a).tolist()
            diff["relative_inverse_change"]=[[None if x==0 else float((y-x)/x) for x,y in zip(aa,bb)] for aa,bb in zip(a,b)]
            diff["isolated_f01_change_Hz"]=[y["f01_Hz"]-x["f01_Hz"] for x,y in zip(ref["static_models"]["5"]["isolated"],result["static_models"]["5"]["isolated"])]
            result["comparisons"][name+"__h4_p3"]=diff
        result["status"]="PASS"
    except Exception as error:
        result["error"]=str(error)
        traceback.print_exc()
        if (run / "solve.execution.json").exists():
            result["execution"]=load(run / "solve.execution.json")
    result["whole_attempt_seconds"]=time.monotonic()-started
    result["files"]={str(p.relative_to(run)):sha(p) for p in sorted(run.rglob("*")) if p.is_file() and p.name!="campaign.log" and not p.name.startswith("notification")}
    write(run / "result.json",result)
    finalize(run,record,result)
    print(f"{now()} Final outcome: {result['status']}",flush=True)
    if result["status"]!="PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
