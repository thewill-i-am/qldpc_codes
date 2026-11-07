"""One user-authorized p=3 solve on immutable E3 mesh, with no automatic refinement."""

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
import resource
import subprocess
import sys

import numpy as np
import yaml

from e4_diagnostics import model_series, phase_movement, read_palace
from run_e2_smoke import PALACE, execute, write_once
from run_e4_convergence import admission

ROOT=Path(__file__).resolve().parents[1]


def load(path): return json.loads(path.read_text())
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def peak_rss(path):
    match=re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)",path.read_text())
    return int(match.group(1)) if match else None


def run_pilot(run_id):
    if Path(run_id).name!=run_id: raise ValueError("Run ID must be one directory name")
    plan_path=ROOT/"configs/e4_p3_pilot.json"
    plan=load(plan_path)
    parent=ROOT/"results/e4"/plan["parent_run"]
    source=parent/"cases"/plan["source_case"]
    source_config=load(source/"config.json")
    mesh=Path(source_config["Model"]["Mesh"])
    e4plan=load(ROOT/"configs/e4_convergence.json")
    hardware=yaml.safe_load((ROOT/"configs/hardware.yaml").read_text())
    references={name:load(parent/"cases"/name/"result.json") for name in plan["comparison_cases"]}
    if sha(mesh)!=plan["mesh_sha256"]: raise ValueError("Fixed mesh hash mismatch")
    for name,record in references.items():
        if record["status"]!="PASS": raise ValueError(f"Reference case is incomplete: {name}")
        for relative,expected in record["files"].items():
            if sha(parent/"cases"/name/relative)!=expected: raise ValueError(f"Reference artifact changed: {name}/{relative}")
    run=ROOT/"results/e4"/run_id
    run.mkdir(parents=True,exist_ok=False)
    config=deepcopy(source_config)
    config["Solver"]["Order"]=plan["new_fem_order"]
    config["Problem"]["Output"]=str(run/"postpro")
    restored=deepcopy(config)
    restored["Solver"]["Order"]=source_config["Solver"]["Order"]
    restored["Problem"]["Output"]=source_config["Problem"]["Output"]
    if restored!=source_config: raise ValueError("An unregistered configuration field changed")
    write_once(run/"config.json",config)
    inputs=[plan_path,ROOT/"configs/hardware.yaml",ROOT/"configs/e4_convergence.json",
            ROOT/"scripts/run_e4_p3_pilot.py",ROOT/"scripts/e4_diagnostics.py",
            ROOT/"scripts/run_e2_smoke.py",ROOT/"scripts/run_e4_convergence.py",source/"config.json"]
    registration=dict(registered_at=datetime.now(timezone.utc).isoformat(),registered_before_PDE=True,plan=plan,
        source_commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
        source_worktree=subprocess.check_output(["git","status","--short"],cwd=ROOT,text=True),
        input_hashes={str(path.relative_to(ROOT)):sha(path) for path in inputs},mesh_sha256=sha(mesh),
        config_sha256=sha(run/"config.json"),Palace_binary_sha256=sha(PALACE.with_name("palace-x86_64.bin")),
        parent_result_hashes={name:sha(parent/"cases"/name/"result.json") for name in references},
        actual_changes={"Solver.Order":[source_config["Solver"]["Order"],3],
                        "Problem.Output":[source_config["Problem"]["Output"],config["Problem"]["Output"]]},
        environment=dict(python=sys.version,executable=sys.executable,packages={name:importlib.metadata.version(name)
                         for name in ["numpy","scipy","gmsh","PyYAML"]}),host=admission(e4plan))
    write_once(run/"registration.json",registration)
    report=dict(run_id=run_id,status="RUNNING",PDE_solves_attempted=0,G4="NOT PASSED")
    try:
        dry=execute(run,"dryrun",[str(PALACE),"--serial","--dry-run",str(run/"config.json")],run,60)
        if dry["status"]!="PASS": raise RuntimeError("Installed Palace rejected p=3 configuration")
        report["PDE_solves_attempted"]=1
        solve=execute(run,"solve",[str(PALACE),"--serial","-nt","1",str(run/"config.json")],run,600)
        report["execution"]=solve
        if solve["status"]!="PASS":
            if solve["status"]=="RESOURCE_LIMIT": raise TimeoutError("600-second solve limit reached; no retry")
            text=(run/"solve.stderr.log").read_text()+(run/"solve.stdout.log").read_text()
            if any(token in text for token in ("bad_alloc","Cannot allocate","Out of memory")):
                raise MemoryError("Memory allocation failed under the 8 GiB cap; no retry")
            raise RuntimeError("Solve failed; retained logs, no retry")
        matrix=read_palace(run/"postpro",config,(run/"solve.stdout.log").read_text())
        report["matrix"]=matrix
        thresholds=e4plan["diagnostic_checks"]
        checks=dict(solver=matrix["all_terminal_solves_converged"],positive=matrix["minimum_eigenvalue_F"]>0,
            signs=matrix["max_positive_offdiagonal_F"]<=thresholds["positive_offdiagonal_absolute_tolerance_F"],
            symmetry=matrix["symmetry_relative"]<=thresholds["symmetry_relative_tolerance"],
            inverse=matrix["inverse_consistency_relative"]<=thresholds["matrix_inverse_relative_tolerance"],
            energy=matrix["energy_closure_relative"]<=thresholds["energy_voltage_closure_relative_tolerance"],
            mesh_unchanged=sha(mesh)==registration["mesh_sha256"],
            inputs_unchanged=all(sha(ROOT/name)==expected for name,expected in registration["input_hashes"].items()))
        report["checks"]=checks
        if not all(checks.values()): raise ValueError("Basic matrix or frozen-input check failed")
        series=model_series(np.array(matrix["C_F"]),hardware,e4plan)
        report["static_models"]=series
        if any(model["minimum_assignment_weight"]<e4plan["conditional_static_model"]["minimum_assignment_weight"] for model in series.values()):
            raise ValueError("Conditional static label admission failed")
        C=np.array(matrix["C_F"]); comparisons={}
        for name,record in references.items():
            old=np.array(record["matrix"]["C_F"])
            movement=phase_movement(series,record["static_models"],e4plan)
            comparisons[name]=dict(C_absolute_difference_F=(C-old).tolist(),
                max_C_difference_F=float(np.max(abs(C-old))),
                inverse_C_absolute_difference_per_F=(np.array(matrix["C_inverse_per_F"])-np.array(record["matrix"]["C_inverse_per_F"])).tolist(),
                isolated_frequency_difference_Hz=[a["f01_Hz"]-b["f01_Hz"] for a,b in zip(series["5"]["isolated"],record["static_models"]["5"]["isolated"])],
                interaction=movement)
        previous_C=float(np.max(abs(np.array(references["h12_p2"]["matrix"]["C_F"])-np.array(references["h5_p2"]["matrix"]["C_F"]))))
        previous_lambda=phase_movement(references["h12_p2"]["static_models"],references["h5_p2"]["static_models"],e4plan)
        C_ratio=comparisons["h5_p2"]["max_C_difference_F"]/previous_C
        lambda_ratio=comparisons["h5_p2"]["interaction"]["max_Hz"]/previous_lambda["max_Hz"]
        old_time=load(parent/"cases/h5_p2/solve.execution.json")["wall_seconds"]
        new_rss=peak_rss(run/"solve.resources.txt"); old_rss=peak_rss(parent/"cases/h5_p2/solve.resources.txt")
        improvement=C_ratio<=.5 and lambda_ratio<=.5
        efficiency=solve["wall_seconds"]<=old_time and new_rss is not None and old_rss is not None and new_rss<=old_rss
        report.update(status="PASS",comparisons=comparisons,assessment=dict(C_disagreement_ratio=C_ratio,
            lambda_disagreement_ratio=lambda_ratio,material_agreement_improvement=improvement,
            lower_or_equal_solver_cost=efficiency,wall_seconds=solve["wall_seconds"],reference_wall_seconds=old_time,
            peak_RSS_KiB=new_rss,reference_peak_RSS_KiB=old_rss,
            phase_disagreement_with_h5_p2_rad=comparisons["h5_p2"]["interaction"]["max_phase_rad"],
            diagnostic_phase_budget_rad=e4plan["numerical_acceptance"]["phase_error_budget_rad"]["mesh_and_order"],
            decision="PROMISING_METHOD_CANDIDATE_NOT_CONVERGENCE" if improvement and efficiency else "MIXED_OR_INSUFFICIENT_BENEFIT",
            limitation="Agreement with another finite-resolution method is not ground-truth accuracy; original G4 failures remain"))
        size=sum(path.stat().st_size for path in run.rglob("*") if path.is_file())
        if size>500*1024**2: raise OSError("Registered 500 MiB disk budget exceeded")
        report["disk_bytes"]=size
    except (MemoryError,TimeoutError) as error: report.update(status="RESOURCE_LIMIT",error=str(error))
    except Exception as error: report.update(status="FAIL",error=str(error))
    report["files"]={str(path.relative_to(run)):sha(path) for path in sorted(run.rglob("*")) if path.is_file()}
    report["stopped_after_one_attempt"]=True
    write_once(run/"result.json",report)
    print(json.dumps({key:report.get(key) for key in ("run_id","status","PDE_solves_attempted","assessment","error","G4")},indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--run-id",required=True)
    resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,8*1024**3))
    resource.setrlimit(resource.RLIMIT_CPU,(600,600))
    run_pilot(parser.parse_args().run_id)
