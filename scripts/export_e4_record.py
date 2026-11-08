"""Preserve compact evidence for a finished E4 investigation, including failed gates."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re

import numpy as np
from scipy.constants import e, h
from scipy.linalg import eigh_tridiagonal
import yaml

ROOT=Path(__file__).resolve().parents[1]


def load(path): return json.loads(path.read_text())
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def exchange_diagnostic(run):
    registration=load(run/"registration.json")
    contract_path=ROOT/"configs/hardware.yaml"
    if sha(contract_path)!=registration["input_source_hashes"]["configs/hardware.yaml"]:
        raise ValueError("Frozen electrical assumptions changed")
    contract=yaml.safe_load(contract_path.read_text())
    ids=contract["geometry"]["terminal_order"]
    cases={}
    for path in sorted(run.glob("cases/*/result.json")):
        record=load(path)
        if record["status"]!="PASS": continue
        inverse=np.array(record["matrix"]["C_inverse_per_F"])
        n=np.arange(-18,19,dtype=float); n01=[]
        for index,name in enumerate(ids):
            EC=e*e/(2*h)*inverse[index,index]
            EJ=contract["electrical"]["EJmax_over_h"]["value"][name]*1e9
            _,vectors=eigh_tridiagonal(4*EC*n*n,np.full(36,-EJ/2))
            n01.append(float(abs(vectors[:,0]@(n*vectors[:,1]))))
        coupling=4*e*e/h*inverse*np.outer(n01,n01); np.fill_diagonal(coupling,0)
        cases[path.parent.name]=dict(node_order=ids,n01=n01,bare_transition_exchange_over_2pi_Hz=coupling.tolist(),
                                   source_result_sha256=sha(path))
    out=ROOT/"docs/experiments"/run.name/"exchange_diagnostic.json"
    with out.open("x",encoding="utf-8") as stream:
        json.dump(dict(scope="Post-run saved-matrix diagnostic; product-basis one-excitation matrix elements, not measured/dressed gate rates or a new G4 gate",
                       source_script_sha256=sha(Path(__file__)),cases=cases),stream,indent=2);stream.write("\n")
    for key in ("h12_p1","h12_p2","h8_p2","h5_p2"):
        values=cases[key]["bare_transition_exchange_over_2pi_Hz"]
        print(key, "useful_exchange_MHz", values[0][1]/1e6,values[2][3]/1e6)


def export(run):
    registration=load(run/"registration.json"); evaluation=load(run/"evaluation.json")
    for name,expected in registration["input_source_hashes"].items():
        if sha(ROOT/name)!=expected: raise ValueError(f"Frozen source/input changed: {name}")
    target=ROOT/"docs/experiments"/run.name
    target.mkdir(parents=True,exist_ok=False)
    def save(name,data):
        with (target/name).open("x",encoding="utf-8") as stream:
            json.dump(data,stream,indent=2); stream.write("\n")
    for name in ("registration.json","evaluation.json"):
        with (target/name).open("xb") as stream: stream.write((run/name).read_bytes())
    cases={}; rows=[]; resources={}; matrix_changes={}; symmetry={}; basic_checks=[]
    for path in sorted(run.glob("cases/*/result.json")):
        record=load(path); name=path.parent.name
        for relative,expected in record["files"].items():
            if sha(path.parent/relative)!=expected: raise ValueError(f"Raw case changed: {name}/{relative}")
        compact={key:value for key,value in record.items() if key not in ("mesh_audit","files")}
        if "mesh_audit" in record:
            audit=record["mesh_audit"]
            compact["mesh_audit_summary"]=dict(status=audit["status"],physical_geometry_matches_E3=audit["physical_geometry_matches_E3"],
                mesh=audit["mesh"],geometry_sha256=audit["planar"]["canonical_geometry_sha256"],checks_passed=len(audit["checks"]))
        compact["original_result_sha256"]=sha(path)
        cases[name]=compact
        resources[name]={p.name:p.read_text() for p in path.parent.glob("*.resources.txt")}
        for key,passed in record.get("basic_checks",{}).items():
            basic_checks.append(dict(scope=name,check=key,status="PASS" if passed else "FAIL"))
        if "matrix" not in record: continue
        C=np.array(record["matrix"]["C_F"]); Q=np.array(record["matrix"]["C_charge_F"])
        spec=record["specification"]
        for i in range(4):
            for j in range(i,4):
                rows.append(dict(case=name,mesh_um=spec["mesh_um"],order=spec["order"],i=i,j=j,C_F=C[i,j],
                    charge_C_F=Q[i,j],inverse_C_per_F=record["matrix"]["C_inverse_per_F"][i][j],status=record["status"]))
        # Saved-data diagnostic only: the unloaded electrostatic motif is reflection
        # symmetric in x and y. Do not symmetrize/rescale the actual matrix.
        symmetry[name]={}
        for axis,perm in (("x",[1,0,3,2]),("y",[2,3,0,1])):
            delta=C-C[np.ix_(perm,perm)]
            symmetry[name][axis]=dict(max_abs_F=float(np.max(abs(delta))),relative_to_max_C=float(np.max(abs(delta))/np.max(abs(C))))
    comparisons=[("h12_p1","h8_p1"),("h8_p1","h5_p1"),("h12_p2","h8_p2"),("h8_p2","h5_p2"),
                 ("h12_p1","h12_p2"),("h8_p1","h8_p2"),("h5_p1","h5_p2"),("h12_p1","h12_p1_tight")]
    comparisons += [("h8_p2",name) for name in cases if name.startswith("domain_")]
    for a,b in comparisons:
        if a not in cases or b not in cases or "matrix" not in cases[a] or "matrix" not in cases[b]: continue
        A=np.array(cases[a]["matrix"]["C_F"]); B=np.array(cases[b]["matrix"]["C_F"])
        Ai=np.array(cases[a]["matrix"]["C_inverse_per_F"]); Bi=np.array(cases[b]["matrix"]["C_inverse_per_F"])
        af=np.array([q["f01_Hz"] for q in cases[a]["static_models"]["5"]["isolated"]])
        bf=np.array([q["f01_Hz"] for q in cases[b]["static_models"]["5"]["isolated"]])
        matrix_changes[f"{a}__{b}"]=dict(C_absolute_change_F=(B-A).tolist(),C_relative_change=((B-A)/A).tolist(),
            inverse_absolute_change_per_F=(Bi-Ai).tolist(),inverse_relative_change=((Bi-Ai)/Ai).tolist(),
            isolated_frequency_change_Hz=(bf-af).tolist())
    with (target/"matrix_metrics.csv").open("x",newline="",encoding="utf-8") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n"); writer.writeheader(); writer.writerows(rows)
    with (target/"checks.csv").open("x",newline="",encoding="utf-8") as stream:
        writer=csv.DictWriter(stream,fieldnames=["scope","check","status"],lineterminator="\n"); writer.writeheader()
        writer.writerows(basic_checks)
        writer.writerows(dict(scope="G4",check=name,status=result["status"]) for name,result in evaluation["gates"].items())
    peak=[]
    for group in resources.values():
        for text in group.values():
            match=re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)",text)
            if match: peak.append(int(match.group(1)))
    active=sum(record["case_wall_seconds"] for record in cases.values())
    disk=sum(p.stat().st_size for p in run.rglob("*") if p.is_file())
    summary=dict(investigation="FINISHED_WITH_BLOCKING_NUMERICAL_GATES",G4=evaluation["g4"],
        executed_cases=len(cases),successful_solver_cases=sum(row["status"]=="PASS" for row in cases.values()),
        phase_gate_statuses={name:row["status"] for name,row in evaluation["gates"].items()},
        summed_active_case_seconds=active,maximum_measured_child_RSS_KiB=max(peak),raw_disk_bytes=disk,
        resource_budget_status="PASS" if active<=registration["plan"]["resource_limits"]["maximum_campaign_wall_seconds"]
            and disk<=registration["plan"]["resource_limits"]["disk_mib_campaign"]*1024**2 else "FAIL",
        geometry_or_EJ_optimization="NOT RUN",spacing_contrast="NOT RUN",physical_QEC="NOT RUN",
        source_registration_sha256=sha(run/"registration.json"),source_evaluation_sha256=sha(run/"evaluation.json"))
    save("summary.json",summary); save("cases.json",cases); save("resources.json",resources)
    save("matrix_changes.json",matrix_changes)
    save("reflection_diagnostic.json",dict(scope="Post-run diagnostic of stored matrices, not a preregistered acceptance gate; no matrix symmetrization performed",cases=symmetry))
    save("raw_inventory.json",{str(p.relative_to(run)):sha(p) for p in sorted(run.rglob("*")) if p.is_file()})
    save("EXPORT_MANIFEST.json",dict(source_run=str(run.relative_to(ROOT)),
        files={p.name:sha(p) for p in sorted(target.iterdir()) if p.is_file()},
        note="Registration/evaluation are byte copies. Other files are compact derived views of immutable per-case raw records."))
    print(json.dumps(summary,indent=2))
    for name in ("h12_p1","h12_p2","h8_p2","h5_p2"):
        C=np.array(cases[name]["matrix"]["C_F"]);Q=np.array(cases[name]["matrix"]["C_charge_F"])
        print(name, "self_C_fF",np.diag(C)*1e15,"charge_deficit_percent",100*(1-np.diag(Q)/np.diag(C)))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("run_directory",type=Path)
    parser.add_argument("--exchange-only",action="store_true")
    args=parser.parse_args()
    (exchange_diagnostic if args.exchange_only else export)(args.run_directory.resolve())
