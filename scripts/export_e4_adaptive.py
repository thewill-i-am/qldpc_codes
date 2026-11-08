"""Compact successor evidence, one case table and unchanged-G4 closure record."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import time

import numpy as np

from run_e4_adaptive import remaining
from run_e2_smoke import write_once

ROOT=Path(__file__).resolve().parents[1]


def load(path): return json.loads(path.read_text())
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("run_directory",type=Path)
    args=parser.parse_args();run=args.run_directory.resolve();started=time.monotonic()
    registration=load(run/"registration.json")
    for name,expected in registration["input_source_hashes"].items():
        if sha(ROOT/name)!=expected: raise ValueError(f"Registered physical/analysis input changed: {name}")
    cases={path.parent.name:load(path) for path in sorted(run.glob("cases/*/result.json"))}
    if len(cases)>10: raise ValueError("Configuration ceiling exceeded")
    for name,record in cases.items():
        for relative,expected in record["files"].items():
            if sha(run/"cases"/name/relative)!=expected: raise ValueError(f"Raw output changed: {name}/{relative}")
    old=load(run/"analysis-01.json");new=load(run/"analysis-01-v2.json")
    if old["spatial"]!=new["spatial"] or old["sensitivity"]!=new["sensitivity"]:
        raise ValueError("Reanalysis changed cycle-1 results")
    for number in (2,3):
        if load(run/f"analysis-0{number}.json")["mesh_conservation"]["status"]!="PASS":
            raise ValueError("Native mesh/material/boundary conservation failed")
    original=ROOT/"results/e4/E4_2026-11-06_bounded-convergence/evaluation.json"
    evaluation=load(original)
    if evaluation["g4"]!="NOT PASSED": raise ValueError("Unexpected original G4 status")
    target=ROOT/"docs/experiments"/run.name;target.mkdir(parents=True,exist_ok=False)
    def preserve(relative,data):
        out=target/relative;out.parent.mkdir(parents=True,exist_ok=True)
        with out.open("xb") as stream: stream.write(data)
    for name in ["registration.json","cycle-01.json","cycle-02.json","cycle-03.json",
                 "analysis-00-parser-failure.json","analysis-01.json","analysis-01-v2.json","analysis-02.json","analysis-03.json"]:
        preserve(name,(run/name).read_bytes())
    preserve("analysis_source.py",(ROOT/"scripts/analyze_e4_adaptive.py").read_bytes())
    rows=[]
    parent=ROOT/"results/e4/E4P3_2026-11-06_fixed-mesh-pilot"
    baseline=load(parent/"result.json")
    parent_metadata=load(parent/"postpro/palace.json")
    C=np.array(baseline["matrix"]["C_F"]);Q=np.array(baseline["matrix"]["C_charge_F"])
    rows.append(dict(case="previous-p3",controlled_change="field p2 to p3 on same seed",h_um=12,p=3,
        H1_DoF=baseline["matrix"]["H1_unknowns"][-1],tetrahedra=95066,domain="fixed nominal grounded box",
        C00_fF=C[0,0]*1e15,C01_fF=C[0,1]*1e15,C02_fF=C[0,2]*1e15,
        lambda02_over2pi_kHz=baseline["static_models"]["5"]["lambda_over_2pi_Hz"]["0-2"]/1000,
        estimator_self_gap_max_percent=float(np.max(abs(np.diag(Q)/np.diag(C)-1))*100),
        elapsed_seconds=baseline["execution"]["wall_seconds"],peak_group_RSS_GiB=baseline["assessment"]["peak_RSS_KiB"]/1024**2,
        phase_comparison_rad=baseline["assessment"]["phase_disagreement_with_h5_p2_rad"],
        criterion="original G4 not passed",classification="useful improvement, not convergence"))
    for name,record in cases.items():
        case=run/"cases"/name
        for filename in ["registration.json","config.json","result.json","solve.execution.json","solve.resources.txt","solve.stdout.log","solve.stderr.log","runner.py"]:
            if (case/filename).is_file(): preserve(f"cases/{name}/{filename}",(case/filename).read_bytes())
        for path in sorted((case/"postpro").glob("*.csv")):
            preserve(f"cases/{name}/postpro/{path.name}",path.read_bytes())
        metadata=load(case/"postpro/palace.json")
        C=np.array(record["matrix"]["C_F"]);Q=np.array(record["matrix"]["C_charge_F"])
        model=record.get("static_models",baseline["static_models"])
        comparison=record.get("cross_order_on_adapted_mesh",record.get("change_from_original_p3",{}))
        rows.append(dict(case=name,controlled_change=record["kind"],h_um="12 seed; local AMR" if record["kind"]!="capture" else "12",
            p=2 if record["kind"]=="confirm" else 3,H1_DoF=record.get("dof_sequence",record["matrix"]["H1_unknowns"])[-1],
            tetrahedra=metadata["Problem"]["MeshElements"],domain="fixed nominal grounded box",
            C00_fF=C[0,0]*1e15,C01_fF=C[0,1]*1e15,C02_fF=C[0,2]*1e15,
            lambda02_over2pi_kHz=model["5"]["lambda_over_2pi_Hz"]["0-2"]/1000,
            estimator_self_gap_max_percent=float(np.max(abs(np.diag(Q)/np.diag(C)-1))*100),
            elapsed_seconds=record["whole_case_wall_seconds"],peak_group_RSS_GiB=record["execution"]["peak_process_group_RSS_bytes"]/1024**3,
            phase_comparison_rad=comparison.get("max_phase_rad",0),criterion="unchanged 0.005 rad diagnostic allocation; not a certified bound",
            classification={"capture":"useful discrimination: unchanged C and spatial indicator","amr":"useful improvement: recovery indicator; lambda unresolved","confirm":"stable-cross-order hypothesis weakened"}[record["kind"]]))
    with (target/"cases.csv").open("x",newline="",encoding="utf-8") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n");writer.writeheader();writer.writerows(rows)
    closure=dict(exit_state="METHOD_OR_MODEL_REVIEW",numerical_progress="PROGRESS_BUT_BLOCKED",G4="NOT PASSED",
        reason="Contract calls the six grounded walls an enclosure with a ground return, while original G4 treats their movement as numerical truncation. Target needs explicit review; no reinterpretation applied.",
        cycles_executed=3,new_palace_configurations=3,remaining_cumulative_seconds=remaining(run),
        finalization_reserve_seconds=registration["plan"]["finalization_reserve_seconds"],
        old_evaluation_sha256=sha(original),unchanged_old_gates={name:gate["status"] for name,gate in evaluation["gates"].items()},
        new_AMR_step_phase_rad=cases["02-local-amr"]["change_from_original_p3"]["max_phase_rad"],
        new_adapted_cross_order_phase_rad=cases["03-cross-order-confirmation"]["cross_order_on_adapted_mesh"]["max_phase_rad"],
        achieved="all-terminal localization, conditioned full-matrix sensitivity, native-AMR resource measurement, reserved cross-order confirmation",
        not_claimed=["certified continuum error","pure boundary-only effect","G4 success","gate/channel/QEC validation"],
        next_action="Review and approve an explicit boundary-target/G4 interpretation: recommended finite grounded-box nominal model, with wall-size changes labeled model sensitivity; require a new prospective confirmation before any future pass.")
    write_once(run/"closure.json",closure);preserve("closure.json",(run/"closure.json").read_bytes())
    inventory={str(p.relative_to(run)):sha(p) for p in sorted(run.rglob("*")) if p.is_file()}
    write_once(target/"raw_inventory.json",inventory)
    write_once(target/"EXPORT_MANIFEST.json",dict(source_run=str(run.relative_to(ROOT)),
        files={str(p.relative_to(target)):sha(p) for p in sorted(target.rglob("*")) if p.is_file()},
        note="Selected immutable records/CSVs and source snapshots are preserved. cases.csv and closure are derived; large fields/meshes remain under results with hashes."))
    print(json.dumps(closure,indent=2));print(f"Compact record: {target}")


if __name__=="__main__": main()
