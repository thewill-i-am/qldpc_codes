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
    registered=load(run/"registration.json")
    plan=registered["plan"]
    forecast=registered["forecast"]
    near=load(run/"geometry_plan.json")["mesh"]["in_plane_near_um"]
    case=f"h{near:g}_p3"
    successful = result["status"] == "PASS"
    execution = result.get("execution", {})
    lines = [f"# Requested {near:g} um glass-stack p3 attempt", "", f"**Outcome: {result['status']}.**", "",
        "This is a new owner-authorized local mesh rebuild and resource-feasibility attempt. Historical failed attempts and workstation results remain unchanged.", "",
        f"The near-edge mesh length changes from 12 to {near:g} um. The 20 um fine-band width, 250 um far size, original vertical layers, physical stack, numerical exterior, terminals, material parameters, EJ and static Hamiltonian are fixed. The actual Palace configuration retains p3, six MPI ranks, one thread per rank, Tol=1e-10, MaxIts=200, Jacobi estimator and AMR off.", "",
        f"The exact topology forecast is {forecast['column_topology']['vertices']:,} mesh vertices, {forecast['column_topology']['tetrahedra']:,} tetrahedra and {forecast['H1_p3']:,} global H1 p3 DoF. Linear H1 scaling of measured h12/p3 cost suggests {forecast['illustrative_H1_scaled_RSS_GiB']:.2f} GiB summed RSS and {forecast['illustrative_H1_scaled_seconds']:.0f} s; these are illustrative planning scenarios, not bounds.", ""]
    if "systemd" in plan:
        lines += [f"The Palace worker runs in a separate systemd user service with kernel-enforced MemoryMax={plan['systemd']['memory_max_gib']} GiB, MemorySwapMax=0 and OOMPolicy=kill. The controller and notification watcher are in separate services. The previous software-only monitor did not protect the h4 attempt; this new mechanism was verified using an isolated 32 MiB test that was killed by its own cgroup limit while the controller survived. Host available-memory reserve: {plan['limits']['minimum_host_available_gib']} GiB.", ""]
    if execution:
        lines += [f"Measured launcher interval: **{execution['wall_seconds']:.2f} s**. Sampled peak summed process-tree RSS: **{execution['peak_process_group_RSS_bytes']/1024**3:.3f} GiB**. Stop reason: **{execution.get('stop_reason')}**.", ""]
    if successful:
        diff = result["comparisons"]["h12_p3__"+case]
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
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan",type=Path,default=PLAN)
    args=parser.parse_args()
    plan_path=args.plan.resolve()
    plan = load(plan_path)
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
    sources = [plan_path, Path(__file__), ROOT / "scripts/run_glass_workstation.py", ROOT / "scripts/glass_geometry.py",
        ROOT / "scripts/validate_glass_geometry.py", ROOT / "scripts/validate_e3_geometry.py", ROOT / "scripts/e4_diagnostics.py",
        ROOT / "scripts/analyze_glass_convergence.py", ROOT / "configs/hardware.yaml", ROOT / "configs/e4_convergence.json",
        ROOT / "configs/hardware_glass_top_ground_v1.yaml", forecast_dir / "forecast.json", forecast_dir / "geometry_plan.json"]
    if "systemd" in plan:
        sources.append(ROOT/"scripts/palace_systemd_guard.py")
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
    near=geometry["mesh"]["in_plane_near_um"]
    case=f"h{near:g}_p3"
    (record / "note.md").write_text(f"# Requested {near:g} um glass-stack p3 attempt\n\n**RUNNING.** New audited mesh and one memory-limited p3 attempt; no convergence conclusion yet.\n")
    started=time.monotonic()
    result=dict(case=case,status="FAIL")
    try:
        if forecast["H1_p3"] > plan["limits"]["prospective_H1_dof_ceiling"]:
            raise ValueError("Registered prospective H1 limit exceeded")
        print(f"{now()} Building h{near:g} mesh",flush=True)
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
        command=[plan["palace"],"--launcher",plan["launcher"],"-np",str(plan["mpi_ranks"]),"-nt","1",str(run / "config.json")]
        if "systemd" in plan:
            from palace_systemd_guard import execute_guarded
            execute_guarded(run,"solve",command,plan)
        else:
            execute(run,"solve",command,plan)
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
            result["comparisons"][name+"__"+case]=diff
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
