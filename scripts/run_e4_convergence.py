"""Finite registered E4 campaign, immutable per-case outputs and explicit G4 gates."""

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import resource
import shutil
import subprocess
import sys
import time

import numpy as np
import yaml

from e4_diagnostics import independent_p1, model_series, phase_movement, read_palace
from run_e2_smoke import PALACE, execute, write_once

ROOT=Path(__file__).resolve().parents[1]
PLAN=ROOT/"configs/e4_convergence.json"


def load(path): return json.loads(path.read_text())
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def frozen_sources():
    paths=[PLAN,ROOT/"configs/hardware.yaml",ROOT/"docs/PART_4_EM_CONVERGENCE.md",
           ROOT/"docs/experiments/E3_2026-11-06_deterministic-motif/e4_handoff.json",
           ROOT/"scripts/run_e4_convergence.py",ROOT/"scripts/e4_mesh.py",ROOT/"scripts/e4_diagnostics.py",
           ROOT/"scripts/e2_geometry.py",ROOT/"scripts/run_e2_smoke.py",ROOT/"scripts/validate_e3_geometry.py",
           ROOT/"tests/test_e4_diagnostics.py"]
    return {str(p.relative_to(ROOT)):sha(p) for p in paths}


def admission(plan):
    mem=dict(line.split(":",1) for line in Path("/proc/meminfo").read_text().splitlines())
    available=int(mem["MemAvailable"].split()[0])*1024; disk=shutil.disk_usage(ROOT).free
    limits=plan["resource_limits"]
    if available<limits["minimum_available_ram_gib"]*1024**3 or disk<limits["minimum_free_disk_gib"]*1024**3:
        raise MemoryError("Host admission failed; no budget increase")
    return dict(available_ram_bytes=available,free_disk_bytes=disk)


def register(run):
    run.mkdir(parents=True,exist_ok=False)
    plan=load(PLAN); handoff=load(ROOT/plan["e3_handoff"])
    for row in handoff["inputs"]:
        for key in ("mesh","config"):
            if sha(ROOT/row[key])!=row[key+"_sha256"]: raise ValueError(f"E3 {key} changed")
    source_files=["palace/drivers/electrostaticsolver.cpp","palace/fem/coefficient.hpp",
        "palace/models/surfacepostoperator.cpp","palace/models/postoperatorcsv.cpp"]
    versions={name:importlib.metadata.version(name) for name in ("numpy","scipy","gmsh","quantum-metal","shapely","PyYAML")}
    registration=dict(registered_at=datetime.now(timezone.utc).isoformat(),registered_before_solves=True,
        source_commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
        worktree=subprocess.check_output(["git","status","--short"],cwd=ROOT,text=True),
        input_source_hashes=frozen_sources(),environment=dict(python=sys.version,executable=sys.executable,packages=versions),
        Palace_binary_sha256=sha(PALACE.with_name("palace-x86_64.bin")),
        Palace_source_commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT/"external/palace",text=True).strip(),
        Palace_source_files={p:sha(ROOT/"external/palace"/p) for p in source_files},plan=plan,handoff=handoff,host=admission(plan))
    write_once(run/"registration.json",registration)
    print(f"Registered E4 before new solves: {run}")


def specifications(plan):
    cases={}
    for mesh in plan["mesh_lengths_um"]:
        for order in plan["fem_orders"]:
            cases[f"h{mesh}_p{order}"]=dict(mesh_um=mesh,order=order,spacing_um=100,tolerance=plan["linear_tolerance"])
    cases["h12_p1_tight"]=dict(mesh_um=12,order=1,spacing_um=100,tolerance=plan["tight_linear_tolerance"])
    for axis in plan["domain_axes"]:
        for factor in plan["domain_factors"]:
            cases[f"domain_{axis}_{str(factor).replace('.','p')}"]=dict(mesh_um=plan["domain_mesh_length_um"],
                order=plan["domain_fem_order"],spacing_um=100,tolerance=plan["linear_tolerance"],axis=axis,factor=factor)
    for spacing in plan["spacing_contrast_um"]:
        for mesh in plan["mesh_lengths_um"][-2:]:
            cases[f"contrast_s{spacing}_h{mesh}"]=dict(mesh_um=mesh,order=2,spacing_um=spacing,tolerance=plan["linear_tolerance"])
    return cases


def read_cases(run):
    return {p.parent.name:load(p) for p in (run/"cases").glob("*/result.json")}


def evaluate(run):
    registration=load(run/"registration.json"); plan=registration["plan"]; cases=read_cases(run)
    budgets=plan["numerical_acceptance"]["phase_error_budget_rad"]
    results={}
    def passed(name): return name in cases and cases[name]["status"]=="PASS"
    def models(name): return cases[name]["static_models"]
    if all(passed(name) for name in ("h12_p1","h12_p1_tight")):
        movement=phase_movement(models("h12_p1"),models("h12_p1_tight"),plan)
        results["linear_solver"]=dict(status="PASS" if movement["max_phase_rad"]<=budgets["linear_solver"] else "FAIL",**movement)
    else: results["linear_solver"]=dict(status="NOT RUN")
    if passed("h12_p1"):
        report=cases["h12_p1"].get("independent_P1",{})
        results["independent_P1"]=dict(status="PASS" if report.get("checks") and all(report["checks"].values()) else "FAIL",report=report)
    else: results["independent_P1"]=dict(status="NOT RUN")
    required=[f"h{mesh}_p2" for mesh in plan["mesh_lengths_um"]]+["h5_p1"]
    if all(passed(name) for name in required):
        early=phase_movement(models("h12_p2"),models("h8_p2"),plan)
        late=phase_movement(models("h8_p2"),models("h5_p2"),plan)
        order=phase_movement(models("h5_p1"),models("h5_p2"),plan)
        envelope=max(late["max_phase_rad"],order["max_phase_rad"])
        results["mesh_and_order"]=dict(status="PASS" if envelope<=budgets["mesh_and_order"] and late["max_phase_rad"]<=early["max_phase_rad"] else "FAIL",
            first_step=early,last_step=late,order_step=order,phase_envelope_rad=envelope,budget_rad=budgets["mesh_and_order"])
    else: results["mesh_and_order"]=dict(status="NOT RUN",missing=[name for name in required if not passed(name)])
    domain_names=[name for name in specifications(plan) if name.startswith("domain_")]
    if passed("h8_p2") and all(passed(name) for name in domain_names):
        changes={name:phase_movement(models("h8_p2"),models(name),plan) for name in domain_names}
        total=sum(max(changes[name]["max_phase_rad"] for name in domain_names if name.startswith(f"domain_{axis}_")) for axis in plan["domain_axes"])
        results["domain"]=dict(status="PASS" if total<=budgets["domain"] else "FAIL",changes=changes,phase_envelope_rad=total,budget_rad=budgets["domain"])
    else: results["domain"]=dict(status="NOT RUN",missing=[name for name in domain_names if not passed(name)])
    accepted=[(name,record) for name,record in cases.items() if record["status"]=="PASS"]
    basis={}
    for name,record in accepted:
        series=record["static_models"]
        basis[name]=phase_movement({"5":series["4"]},{"5":series["5"]},plan)
    results["static_basis"]=dict(status="PASS" if basis and all(r["max_phase_rad"]<=budgets["static_basis"] for r in basis.values()) else "FAIL",changes=basis,budget_rad=budgets["static_basis"])
    precontrast=all(result["status"]=="PASS" for result in results.values())
    results["precontrast_admission"]={"status":"PASS" if precontrast else "BLOCKED"}
    contrasts=[name for name in specifications(plan) if name.startswith("contrast_")]
    if precontrast and all(passed(name) for name in contrasts):
        finest=phase_movement(models("contrast_s80_h5"),models("contrast_s160_h5"),plan)
        errors={str(spacing):phase_movement(models(f"contrast_s{spacing}_h8"),models(f"contrast_s{spacing}_h5"),plan)
                for spacing in plan["spacing_contrast_um"]}
        extra=(results["domain"]["phase_envelope_rad"]+results["linear_solver"]["max_phase_rad"]+max(r["max_phase_rad"] for r in basis.values()))
        error_phase=sum(r["max_phase_rad"] for r in errors.values())+2*extra
        resolved=finest["max_phase_rad"]>0 and error_phase<=.2*finest["max_phase_rad"]
        results["spacing_contrast"]=dict(status="PASS" if resolved else "FAIL",contrast=finest,mesh_errors=errors,combined_phase_envelope_rad=error_phase)
    else: results["spacing_contrast"]=dict(status="NOT RUN",reason="Required numerical prerequisites missing or failed")
    return dict(status="COMPLETE" if results["spacing_contrast"]["status"]=="PASS" else "BLOCKED",
                g4="PASS" if results["spacing_contrast"]["status"]=="PASS" else "NOT PASSED",gates=results,
                case_statuses={name:row["status"] for name,row in cases.items()})


def run_case(run, name):
    started=time.monotonic()
    registration=load(run/"registration.json"); plan=registration["plan"]
    if frozen_sources()!=registration["input_source_hashes"]: raise ValueError("Registered source/inputs changed; use a successor run")
    spec=specifications(plan)[name]; case=run/"cases"/name; case.mkdir(parents=True,exist_ok=False)
    hardware=yaml.safe_load((ROOT/"configs/hardware.yaml").read_text())
    record=dict(case=name,specification=spec,started_at=datetime.now(timezone.utc).isoformat(),status="RUNNING")
    os.environ["PYTHONHASHSEED"]="0"
    write_once(case/"case_registration.json",dict(**record,host=admission(plan)))
    try:
        elapsed=sum(load(p).get("case_wall_seconds",0) for p in run.glob("cases/*/result.json"))
        if elapsed>=plan["resource_limits"]["maximum_campaign_wall_seconds"]: raise TimeoutError("Registered campaign CPU-work wall budget reached")
        campaign_size=sum(p.stat().st_size for p in run.rglob("*") if p.is_file())
        if campaign_size>plan["resource_limits"]["disk_mib_campaign"]*1024**2:
            raise OSError("Registered campaign disk budget reached")
        if name.startswith("contrast_") and evaluate(run)["gates"]["precontrast_admission"]["status"]!="PASS":
            raise LookupError("Contrast blocked by nominal numerical gates")
        if spec.get("axis") and not (run/"cases/h8_p2/result.json").exists():
            raise LookupError("Domain comparison needs the nominal h8 p2 case")
        if spec["mesh_um"]==12 and not spec.get("axis") and spec["spacing_um"]==100:
            source=next(row for row in registration["handoff"]["inputs"] if row["preferred_for_E4"])
            mesh=ROOT/source["mesh"]; config=load(ROOT/source["config"])
            if sha(mesh)!=source["mesh_sha256"]: raise ValueError("Handoff mesh changed")
            record["mesh_provenance"]="Verified immutable E3 mesh"
        elif spec["order"]==2 and not spec.get("axis") and spec["spacing_um"]==100:
            exported=run/"cases"/f"h{spec['mesh_um']}_p1"/"export"
            if not (exported/"audit.json").exists(): raise LookupError("No admitted lower-order mesh to reuse")
            mesh=exported/"motif/motif.msh"; config=load(exported/"motif/motif.json")
            record["mesh_provenance"]="Same exact independently audited mesh as p1; fresh p2 solve"
        else:
            command=[sys.executable,str(ROOT/"scripts/e4_mesh.py"),"--output",str(case/"export"),"--mesh-um",str(spec["mesh_um"]),"--spacing-um",str(spec["spacing_um"])]
            if spec.get("axis"): command += ["--domain-axis",spec["axis"],"--factor",str(spec["factor"])]
            execution=execute(case,"mesh",command,ROOT)
            if execution["status"]!="PASS":
                text=(case/"mesh.stderr.log").read_text()
                if "Registered mesh admission exceeded" in text: raise MemoryError("Mesh exceeds registered node/tetrahedron budget; no PDE launched")
                raise RuntimeError("Mesh/export validation failed; retained logs")
            exported=case/"export"; mesh=exported/"motif/motif.msh"; config=load(exported/"motif/motif.json")
            record["mesh_audit"]=load(exported/"audit.json")
        record["mesh_sha256"]=sha(mesh)
        config["Model"]["Mesh"]=str(mesh)
        config["Problem"]["Output"]=str(case/"postpro")
        config["Solver"]["Order"]=spec["order"]
        config["Solver"]["Linear"]["Tol"]=spec["tolerance"]
        config["Solver"]["Electrostatic"]["Save"]=0
        write_once(case/"config.json",config)
        record["config_sha256"]=sha(case/"config.json")
        if sum(p.stat().st_size for p in case.rglob("*") if p.is_file())>plan["resource_limits"]["disk_mib_per_case"]*1024**2:
            raise OSError("Case disk admission exceeded; no PDE launched")
        if execute(case,"dryrun",[str(PALACE),"--serial","--dry-run",str(case/"config.json")],case,60)["status"]!="PASS":
            raise RuntimeError("Palace configuration rejected")
        execution=execute(case,"solve",[str(PALACE),"--serial","-nt","1",str(case/"config.json")],case)
        if execution["status"]!="PASS":
            if execution["status"]=="RESOURCE_LIMIT": raise TimeoutError("Per-solve wall budget reached")
            text=(case/"solve.stderr.log").read_text()+(case/"solve.stdout.log").read_text()
            if any(word in text for word in ("bad_alloc","Cannot allocate","Out of memory")): raise MemoryError("Solver memory allocation failed under registered cap")
            raise RuntimeError("Palace solve failed; inspect retained logs")
        report=read_palace(case/"postpro",config,(case/"solve.stdout.log").read_text()); record["matrix"]=report
        thresholds=plan["diagnostic_checks"]
        basic=dict(converged=report["all_terminal_solves_converged"],positive=report["minimum_eigenvalue_F"]>0,
            signs=report["max_positive_offdiagonal_F"]<=thresholds["positive_offdiagonal_absolute_tolerance_F"],
            symmetry=report["symmetry_relative"]<=thresholds["symmetry_relative_tolerance"],
            inverse=report["inverse_consistency_relative"]<=thresholds["matrix_inverse_relative_tolerance"],
            energy=report["energy_closure_relative"]<=thresholds["energy_voltage_closure_relative_tolerance"])
        record["basic_checks"]=basic
        if not all(basic.values()): raise ValueError("Basic matrix/solver checks failed")
        if name=="h12_p1":
            independent=independent_p1(mesh,config)
            C=np.array(report["C_F"]); Q=np.array(report["C_charge_F"])
            differences=dict(matrix_relative=float(np.max(abs(np.array(independent["C_energy_F"])-C))/np.max(abs(C))),
                direct_flux_relative=float(np.max(abs(np.array(independent["C_direct_flux_F"])-Q))/np.max(abs(Q))))
            independent.update(differences)
            independent["checks"]=dict(matrix=differences["matrix_relative"]<=thresholds["independent_P1_matrix_relative_tolerance"],
                flux=differences["direct_flux_relative"]<=thresholds["independent_P1_direct_flux_relative_tolerance"],
                energy_reaction=independent["energy_reaction_relative"]<=thresholds["energy_and_reaction_identity_relative_tolerance"])
            record["independent_P1"]=independent
        record["static_models"]=model_series(np.array(report["C_F"]),hardware,plan)
        if any(model["minimum_assignment_weight"]<plan["conditional_static_model"]["minimum_assignment_weight"] for model in record["static_models"].values()):
            raise ValueError("Dressed-label assignment below declared threshold; no reliable static diagnostic")
        size=sum(p.stat().st_size for p in case.rglob("*") if p.is_file())
        if size>plan["resource_limits"]["disk_mib_per_case"]*1024**2: raise OSError("Case disk budget exceeded")
        record.update(status="PASS",completed_at=datetime.now(timezone.utc).isoformat(),disk_bytes=size)
    except (MemoryError,TimeoutError) as error: record.update(status="RESOURCE_LIMIT",error=str(error))
    except LookupError as error: record.update(status="BLOCKED_PREREQUISITE",error=str(error))
    except Exception as error: record.update(status="FAIL",error=str(error))
    record["case_wall_seconds"]=time.monotonic()-started
    record["files"]={str(p.relative_to(case)):sha(p) for p in sorted(case.rglob("*")) if p.is_file()}
    write_once(case/"result.json",record)
    print(json.dumps(dict(case=name,status=record["status"],error=record.get("error"),
        independent_P1=record.get("independent_P1",{}).get("checks"),
        C_diagonal_fF=(np.diag(record["matrix"]["C_F"])*1e15).tolist() if "matrix" in record else None),indent=2))
    return record


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["register","case","evaluate"])
    parser.add_argument("--run-id",required=True)
    parser.add_argument("--case")
    args=parser.parse_args()
    if Path(args.run_id).name!=args.run_id: raise ValueError("Run ID must be a single directory name")
    run=ROOT/"results/e4"/args.run_id
    if args.action=="register": register(run)
    elif args.action=="case":
        resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,8*1024**3))
        resource.setrlimit(resource.RLIMIT_CPU,(600,600))
        run_case(run,args.case)
    else:
        result=evaluate(run)
        write_once(run/"evaluation.json",result)
        print(json.dumps(result,indent=2))


if __name__=="__main__": main()
