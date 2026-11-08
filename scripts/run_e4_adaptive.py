"""Finite E4 successor using existing solver/analysis helpers; no background supervisor."""

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import resource
import signal
import subprocess
import sys
import time

import numpy as np
import yaml

from e4_diagnostics import read_palace, model_series, phase_movement
from run_e2_smoke import PALACE, execute, write_once
from run_e4_convergence import admission

ROOT=Path(__file__).resolve().parents[1]
PLAN=ROOT/"configs/e4_adaptive.json"


def load(path): return json.loads(path.read_text())
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def previous_cost():
    old=ROOT/"results/e4/E4_2026-11-06_bounded-convergence"
    pilot=ROOT/"results/e4/E4P3_2026-11-06_fixed-mesh-pilot"
    old_seconds=sum(load(path)["case_wall_seconds"] for path in old.glob("cases/*/result.json"))
    registered=datetime.fromisoformat(load(pilot/"registration.json")["registered_at"]).timestamp()
    child_seconds=sum(load(path)["wall_seconds"] for path in pilot.glob("*.execution.json"))
    # Conservatively include the original pilot's full post-registration wall interval.
    pilot_seconds=max(child_seconds,(pilot/"result.json").stat().st_mtime-registered)
    capture_seconds=load(ROOT/"external/evidence/e4_adaptive/sources.json")["active_capture_seconds"]
    return dict(original_E4_seconds=old_seconds,p3_seconds=pilot_seconds,source_capture_seconds=capture_seconds,
                total_seconds=old_seconds+pilot_seconds+capture_seconds)


def active_palace():
    output=subprocess.check_output(["ps","-eo","pid,comm,args"],text=True)
    return [line for line in output.splitlines() if "palace-x86_64.bin" in line and "ps -eo" not in line]


def remaining(run):
    registration=load(run/"registration.json")
    cost=registration["prior_cost"]["total_seconds"]
    cost+=sum(load(path).get("whole_case_wall_seconds",0) for path in run.glob("cases/*/result.json"))
    cost+=sum(load(path).get("analysis_wall_seconds",0) for path in run.glob("analysis-*.json"))
    return registration["plan"]["cumulative_active_seconds"]-cost


def register_amr_decision(run):
    analysis=load(run/"analysis-01.json"); spatial=analysis["spatial"]
    marked=spatial["dorfler_0p1"]["marked_elements"]
    if spatial["edge_distance_concentration"]["20"]["indicator_squared_fraction"]<.5:
        raise ValueError("No dominant near-edge recovery indicator; do not launch this AMR hypothesis")
    if not spatial["required_terminal_ground_attributes_present"]:
        raise ValueError("Captured mesh lost terminal/ground attributes")
    write_once(run/"cycle-02.json",dict(cycle=2,registered_at=datetime.now(timezone.utc).isoformat(),runner_sha256=sha(Path(__file__)),
        hypotheses=["Localized refinement reduces the field-recovery deficit at modest cost", "Global recovery reduction does not materially stabilize the small interaction observable", "Conforming closure or high-order memory defeats the bounded resource estimate"],
        selected_test="One native conforming AMR step, p=3, theta=0.1; initial solve plus final solve, all four excitations each",
        evidence_analysis_sha256=sha(run/"analysis-01.json"),marked_elements_estimate=marked,
        prediction="Recorded mark set covers about 10% of squared recovery indicator. Indicator decrease is informative but not certified C or lambda error.",
        resource_estimate="Initial 136-140 s plus similar/slightly larger adapted solve: 300-360 s, estimated 3.2 GiB RSS; closure guarded",
        estimate_seconds=360,reserve_confirmation_seconds=240,remaining_seconds=remaining(run),
        fixed="CAD/material/BC/terminal/EJ/flux model and field p=3",changed_family="One indicator-driven local conforming h-refinement",
        decision_rule="Retain actual C/inverse/conditional-lambda shifts, indicator change and cost. Do not change G4 or infer continuum accuracy from a smaller indicator.",
        final_confirmation="Preselected p=2 on the resulting adapted mesh; no selection among explored results"))


def register_confirmation(run):
    analysis=load(run/"analysis-02.json")
    if analysis["mesh_conservation"]["status"]!="PASS": raise ValueError("Adapted material/boundary conservation failed")
    previous=load(run/"cases/02-local-amr/result.json")
    if previous["status"]!="PASS": raise ValueError("No successful AMR result")
    mesh=run/"cases/02-local-amr/postpro/gridfunction/electrostatic/mesh.000000"
    write_once(run/"cycle-03.json",dict(cycle=3,registered_at=datetime.now(timezone.utc).isoformat(),runner_sha256=sha(Path(__file__)),
        hypotheses=["Cross-order sensitivity remains above the existing interaction budget on the adapted mesh", "The p=3 local result is stable against an independently solved lower-order approximation", "Saved-mesh continuation introduces a representation or boundary mismatch"],
        selected_test="Predeclared independent p=2 solve on the already-produced conforming AMR mesh; no further adaptation",
        evidence_sha256=sha(run/"analysis-02.json"),adapted_mesh_sha256=sha(mesh),
        fixed="Same adapted vertex/element coordinates, material and terminal attrs, BCs and Hamiltonian inputs",
        changed_family="Field polynomial order only; disable duplicate preprocessing of a saved already-cracked mesh",
        representation_options={"CrackInternalBoundaryElements":False,"RefineCrackElements":False,"AddInterfaceBoundaryElements":False},
        source_for_options="Palace v0.16.0 configfile.cpp:357-374 and geodata.cpp mesh preprocessing; native output is in original input length units",
        estimate_seconds=240,estimate_RSS_gib=2.2,remaining_seconds=remaining(run),
        decision_rule="Compare complete C, inverse C and unchanged conditional lambda; preserve original 0.005 rad allocation and all previous FAILs. This confirmation was reserved before cycle 2, not chosen for favorable output."))


def register(run):
    if active_palace(): raise RuntimeError("A Palace execution is active; no competing case admitted")
    pilot=ROOT/"results/e4/E4P3_2026-11-06_fixed-mesh-pilot"
    result=load(pilot/"result.json")
    if result["status"]!="PASS" or result["PDE_solves_attempted"]!=1: raise ValueError("p=3 not verified complete")
    for name,expected in result["files"].items():
        if sha(pilot/name)!=expected: raise ValueError(f"p=3 input/output changed: {name}")
    run.mkdir(parents=True,exist_ok=False)
    sources=[PLAN,ROOT/"configs/hardware.yaml",ROOT/"configs/e4_convergence.json",ROOT/"scripts/e4_diagnostics.py",
             ROOT/"scripts/run_e2_smoke.py"]
    plan=load(PLAN);cost=previous_cost()
    write_once(run/"registration.json",dict(plan=plan,prior_cost=cost,
        registered_at=datetime.now(timezone.utc).isoformat(),registered_before_successor_PDE=True,
        source_commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
        source_worktree=subprocess.check_output(["git","status","--short"],cwd=ROOT,text=True),
        input_source_hashes={str(path.relative_to(ROOT)):sha(path) for path in sources},
        initial_runner_sha256=sha(Path(__file__)),
        runner_policy="Explicit runner snapshot/hash per cycle; derived analysis changes do not require repeating unchanged EM solves",
        sources=load(ROOT/"external/evidence/e4_adaptive/sources.json"),
        parent_result_sha256=sha(pilot/"result.json"),Palace_binary_sha256=sha(PALACE.with_name("palace-x86_64.bin")),
        active_Palace_processes=[],environment={name:importlib.metadata.version(name) for name in ("numpy","scipy","gmsh","PyYAML")},
        remaining_seconds_before_reserve=plan["cumulative_active_seconds"]-cost["total_seconds"]))
    (run/"runner-00.py").write_bytes(Path(__file__).read_bytes())
    write_once(run/"cycle-01.json",dict(cycle=1,registered_at=datetime.now(timezone.utc).isoformat(),
        runner_sha256=sha(Path(__file__)),hypotheses=plan["cycle_1"]["hypotheses"],
        selected_test=plan["cycle_1"]["test"],expected_discrimination={
          "edge_concentration":"Large indicator-squared fraction in a small edge/interface region supports localized refinement, not a certified observable-error bound",
          "replay_change":"Any changed matrix beyond output precision weakens output-only equivalence and stops use of new fields",
          "conditioning":"Well-conditioned C with large spectrum sensitivities weakens inverse-conditioning as the main explanation"},
        fixed="p=3, same raw mesh, CAD, materials, terminal/ground attrs, BCs, EJ and linear tolerance",
        changes="Output format and one saved terminal field only; aggregate indicator still covers all four solves",
        estimate_seconds=170,estimate_RSS_gib=3.2,reserve_confirmation_seconds=240,
        prior_source_findings="v0.16.0 averages squared indicators over all terminal excitations; MaxSize is checked after solves"))
    print(json.dumps(dict(run=str(run),prior_cost=cost,remaining=remaining(run),finalization_reserve=plan["finalization_reserve_seconds"]),indent=2))


def process_memory(group):
    group_rss=0
    for proc in Path("/proc").iterdir():
        if not proc.name.isdigit(): continue
        try:
            stat=(proc/"stat").read_text().rsplit(")",1)[1].split()
            if int(stat[2])==group: group_rss+=int(stat[21])*os.sysconf("SC_PAGE_SIZE")
        except (OSError,ValueError,IndexError): pass
    own=next(int(line.split()[1])*1024 for line in Path("/proc/self/status").read_text().splitlines() if line.startswith("VmRSS:"))
    return group_rss,own


def guarded_solve(case, config, timeout, limits):
    """Finite monitoring for this one process group; no resident/background service."""
    def set_limits():
        resource.setrlimit(resource.RLIMIT_AS,(limits["address_space_gib"]*1024**3,)*2)
        resource.setrlimit(resource.RLIMIT_FSIZE,(limits["disk_mib_per_case"]*1024**2,)*2)
    command=[str(PALACE),"--serial","-nt","1",str(config)]
    env=dict(os.environ,OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1")
    started=time.monotonic(); peak_group=peak_total=0; stopped=None
    stdout=case/"solve.stdout.log"
    with stdout.open("x") as out,(case/"solve.stderr.log").open("x") as err:
        process=subprocess.Popen(["/usr/bin/time","-v","-o",str(case/"solve.resources.txt"),"stdbuf","-oL","-eL",*command],
            cwd=case,env=env,stdout=out,stderr=err,start_new_session=True,preexec_fn=set_limits)
        while process.poll() is None:
            group,own=process_memory(process.pid);peak_group=max(peak_group,group);peak_total=max(peak_total,group+own)
            text=stdout.read_text(errors="replace")
            elements=[int(x) for x in re.findall(r"final = (\d+)",text)]
            dofs=[int(x) for x in re.findall(r"H1 \(p = \d+\): (\d+)",text)]
            if time.monotonic()-started>=timeout: stopped="remaining wall-time budget"
            elif elements and max(elements)>limits["mesh_max_tetrahedra"]: stopped="adapted mesh element budget"
            elif dofs and max(dofs)>limits["prospective_H1_dof_ceiling"]: stopped="prospective H1 DoF budget"
            elif sum(p.stat().st_size for p in case.rglob("*") if p.is_file())>limits["disk_mib_per_case"]*1024**2: stopped="case disk budget"
            if stopped:
                os.killpg(process.pid,signal.SIGTERM)
                try: process.wait(timeout=5)
                except subprocess.TimeoutExpired: os.killpg(process.pid,signal.SIGKILL)
                break
            time.sleep(.2)
        code=process.wait()
    record=dict(command=command,returncode=code,status="RESOURCE_LIMIT" if stopped else ("PASS" if code==0 else "FAIL"),
        stop_reason=stopped,wall_seconds=time.monotonic()-started,peak_process_group_RSS_bytes=peak_group,
        peak_group_plus_driver_RSS_bytes=peak_total,sampling_interval_seconds=.2,
        note="DoF/mesh guard stops after reported counts; AS limit is enforced by OS; MaxSize is not a pre-allocation guarantee")
    write_once(case/"solve.execution.json",record)
    return record


def execute_case(run,name,cycle,kind):
    registration=load(run/"registration.json");plan=registration["plan"]
    if active_palace(): raise RuntimeError("Another Palace process is active")
    if len(list(run.glob("cases/*/config.json")))>=plan["maximum_new_palace_configurations"]: raise RuntimeError("Configuration ceiling reached")
    if not 1<=cycle<=plan["maximum_cycles"]: raise ValueError("Cycle ceiling exceeded")
    for relative,expected in registration["input_source_hashes"].items():
        if sha(ROOT/relative)!=expected: raise ValueError(f"Registered source changed: {relative}")
    if not (run/f"cycle-{cycle:02d}.json").exists(): raise RuntimeError("Register the cycle decision before execution")
    if load(run/f"cycle-{cycle:02d}.json")["runner_sha256"]!=sha(Path(__file__)):
        raise ValueError("Runner version differs from the current cycle registration")
    source=ROOT/"results/e4/E4P3_2026-11-06_fixed-mesh-pilot"
    config=load(source/"config.json")
    if kind not in ("capture","amr","confirm"): raise ValueError("Unknown selected test")
    case=run/"cases"/name;case.mkdir(parents=True,exist_ok=False)
    (case/"runner.py").write_bytes(Path(__file__).read_bytes())
    started=time.monotonic();before_self=resource.getrusage(resource.RUSAGE_SELF);before_child=resource.getrusage(resource.RUSAGE_CHILDREN)
    report=dict(case=name,cycle=cycle,kind=kind,status="REGISTERED",Palace_configurations=1)
    available=remaining(run)-plan["finalization_reserve_seconds"]
    decision=load(run/f"cycle-{cycle:02d}.json")
    reserve_confirm=plan["reserved_confirmation"]["reserved_seconds"] if kind=="amr" else 0
    if available<decision.get("estimate_seconds",170)+reserve_confirm:
        raise RuntimeError("Insufficient remaining budget for selected test and reserved confirmation")
    config["Problem"]["Output"]=str(case/"postpro")
    config["Problem"]["OutputFormats"]={"GridFunction":True,"Paraview":False}
    config["Solver"]["Electrostatic"]["Save"]=1
    if kind=="amr":
        choice=plan["conditional_cycle_2"]
        config["Model"]["Refinement"].update({key:choice[key] for key in
            ("MaxIts","Nonconformal","UpdateFraction","MaxSize","SaveAdaptIterations","SaveAdaptMesh")})
    elif kind=="confirm":
        prior=run/"cases/02-local-amr"
        if load(prior/"result.json")["status"]!="PASS": raise RuntimeError("No successful adapted solve to confirm")
        config["Model"]["Mesh"]=str(prior/"postpro/gridfunction/electrostatic/mesh.000000")
        if sha(Path(config["Model"]["Mesh"]))!=decision["adapted_mesh_sha256"]: raise ValueError("Confirmation mesh identity differs")
        config["Model"]["Refinement"]={"UniformLevels":0,"MaxIts":0}
        # Saved conforming mesh is already Palace-preprocessed; avoid cracking or
        # adding the same internal interface boundaries a second time.
        config["Model"].update(CrackInternalBoundaryElements=False,RefineCrackElements=False,AddInterfaceBoundaryElements=False)
        config["Solver"]["Order"]=2
    write_once(case/"config.json",config)
    write_once(case/"registration.json",dict(registered_at=datetime.now(timezone.utc).isoformat(),cycle=cycle,
        input_config_sha256=sha(source/"config.json"),mesh_sha256=sha(Path(config["Model"]["Mesh"])),
        config_sha256=sha(case/"config.json"),remaining_seconds=remaining(run),host=admission(load(ROOT/"configs/e4_convergence.json")),
        purpose=decision["selected_test"]))
    try:
        if execute(case,"dryrun",[str(PALACE),"--serial","--dry-run",str(case/"config.json")],case,60)["status"]!="PASS":
            raise RuntimeError("Installed schema/configuration rejection")
        solve=guarded_solve(case,case/"config.json",min(600,available-reserve_confirm-10),plan["limits"])
        report["execution"]=solve
        if solve["status"]!="PASS": raise RuntimeError(f"Execution {solve['status']}: {solve['stop_reason']}")
        log=(case/"solve.stdout.log").read_text()
        final_log=log.rsplit("Proceeding with solve/estimate iteration",1)[-1]
        matrix=read_palace(case/"postpro",config,final_log)
        old=load(source/"result.json")
        delta=float(np.max(abs(np.array(matrix["C_F"])-np.array(old["matrix"]["C_F"]))))
        report.update(matrix=matrix,C_replay_max_absolute_difference_F=delta)
        if kind=="capture" and delta>1e-24: raise ValueError("Output-only replay changed C beyond recorded output precision")
        if kind!="capture":
            original_plan=load(ROOT/"configs/e4_convergence.json")
            hardware=yaml.safe_load((ROOT/"configs/hardware.yaml").read_text())
            report["static_models"]=model_series(np.array(matrix["C_F"]),hardware,original_plan)
            report["change_from_original_p3"]=phase_movement(report["static_models"],old["static_models"],original_plan)
            fine=load(ROOT/"results/e4/E4_2026-11-06_bounded-convergence/cases/h5_p2/result.json")
            report["difference_from_fine_p2"]=phase_movement(report["static_models"],fine["static_models"],original_plan)
            if kind=="confirm":
                adapted=load(run/"cases/02-local-amr/result.json")
                report["cross_order_on_adapted_mesh"]=phase_movement(report["static_models"],adapted["static_models"],original_plan)
        report["dof_sequence"]=[int(x) for x in re.findall(r"H1 \(p = \d+\): (\d+)",log)]
        report["all_PCG_iterations"]=[int(x) for x in re.findall(r"PCG solver converged in (\d+) iterations",log)]
        limits=load(ROOT/"configs/e4_convergence.json")["diagnostic_checks"]
        report["basic_checks"]=dict(solves=matrix["all_terminal_solves_converged"],positive=matrix["minimum_eigenvalue_F"]>0,
            energy=matrix["energy_closure_relative"]<=limits["energy_voltage_closure_relative_tolerance"],
            symmetry=matrix["symmetry_relative"]<=limits["symmetry_relative_tolerance"],
            inverse=matrix["inverse_consistency_relative"]<=limits["matrix_inverse_relative_tolerance"],
            signs=matrix["max_positive_offdiagonal_F"]<=limits["positive_offdiagonal_absolute_tolerance_F"])
        if not all(report["basic_checks"].values()): raise ValueError("Final terminal solve/matrix invalid")
        report["status"]="PASS"
    except Exception as error:
        report.update(status=report.get("execution",{}).get("status","FAIL"),error=str(error))
        if report["status"]=="PASS": report["status"]="FAIL"
    after_self=resource.getrusage(resource.RUSAGE_SELF);after_child=resource.getrusage(resource.RUSAGE_CHILDREN)
    report.update(whole_case_wall_seconds=time.monotonic()-started,
        driver_CPU_seconds=(after_self.ru_utime+after_self.ru_stime-before_self.ru_utime-before_self.ru_stime),
        children_CPU_seconds=(after_child.ru_utime+after_child.ru_stime-before_child.ru_utime-before_child.ru_stime),
        driver_max_RSS_KiB=after_self.ru_maxrss,children_max_RSS_KiB=after_child.ru_maxrss,
        files={str(p.relative_to(case)):sha(p) for p in sorted(case.rglob("*")) if p.is_file()})
    write_once(case/"result.json",report)
    print(json.dumps({key:report.get(key) for key in ("case","status","C_replay_max_absolute_difference_F","whole_case_wall_seconds","error")},indent=2))
    print(f"Remaining cumulative active budget: {remaining(run):.2f} s (includes finalization reserve)")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("action",choices=["register","capture","register-amr","amr","register-confirm","confirm"])
    parser.add_argument("--run-id",required=True);args=parser.parse_args()
    if Path(args.run_id).name!=args.run_id: raise ValueError("Single run-directory name required")
    run=ROOT/"results/e4"/args.run_id
    if args.action=="register": register(run)
    elif args.action=="register-amr": register_amr_decision(run)
    elif args.action=="register-confirm": register_confirmation(run)
    else:
        resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,8*1024**3))
        resource.setrlimit(resource.RLIMIT_CPU,(600,600))
        case,cycle,kind={"capture":("01-indicator-capture",1,"capture"),"amr":("02-local-amr",2,"amr"),"confirm":("03-cross-order-confirmation",3,"confirm")}[args.action]
        execute_case(run,case,cycle,kind)
