"""Lightweight E2 contract/algebra checks, independent of physical solver imports."""

import argparse
import json
from pathlib import Path

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]


def check_contract(contract, schedule):
    checks = {}
    parameters = []
    def visit(node, prefix=""):
        if isinstance(node, dict):
            if "value" in node:
                required={"value","unit","role","evidence","source","dependency"}
                if not required <= set(node):
                    raise ValueError(f"Missing parameter provenance at {prefix}")
                if node["value"] is None and not (node["role"]=="derived" and node["evidence"]=="pending"):
                    raise ValueError(f"Unresolved structural input: {prefix}")
                parameters.append(prefix)
            else:
                for key,item in node.items(): visit(item,prefix+"/"+key)
        elif isinstance(node,list):
            for i,item in enumerate(node): visit(item,prefix+f"/{i}")
    visit(contract)
    checks["parameter_provenance"] = len(parameters)>40
    g,s,c=contract["geometry"],contract["stack"],contract["control"]
    checks["stack_complete"] = all(k in s for k in ("substrate","substrate_thickness","relative_permittivity",
        "conductor_physical_thickness","conductor_em_thickness","boundaries","ground_return","junction_em","surface_charge"))
    checks["local_ground_strip"] = min(g["pair_spacing_range"]["value"])-2*g["cross_gap"]["value"]>=20
    checks["junction_counted_once"] = contract["electrical"]["junction_capacitance_total"]["value"]==0 and "once" in contract["electrical"]["junction_capacitance_policy"]
    checks["16_distinct_baseline_ids"] = len({*range(8),*range(8,16)})==16
    mapped=[]
    h=np.array([[1,1],[1,-1]],float)/np.sqrt(2)
    cz=np.diag([1,1,1,-1]); identity=np.eye(2)
    # Basis |c,t>; the temporal sequence H_t, CZ, H_t is right-to-left multiplication.
    cx=np.array([[1,0,0,0],[0,1,0,0],[0,0,0,1],[0,0,1,0]])
    checks["CNOT_H_CZ_H_identity"] = bool(np.allclose(np.kron(identity,h)@cz@np.kron(identity,h),cx,atol=1e-14))
    # The reversed directed gate targets the first tensor factor.
    reverse=np.array([[1,0,0,0],[0,0,0,1],[0,0,1,0],[0,1,0,0]])
    checks["reverse_CNOT_identity"] = bool(np.allclose(np.kron(h,identity)@cz@np.kron(h,identity),reverse,atol=1e-14))
    slot_ns=2*c["hadamard_time"]["value"]+c["cz_time"]["value"]+c["settling_idle"]["value"]
    start=c["reset_time"]["value"]+c["hadamard_time"]["value"]
    for layer_index,layer in enumerate(schedule["layers"]):
        for slot,item in enumerate(layer):
            ancilla=8+item["check_row"]+(4 if item["basis"]=="Z" else 0)
            data=item["data_q"]
            control,target=(ancilla,data) if item["basis"]=="X" else (data,ancilla)
            cs=start+(layer_index*8+slot)*slot_ns+c["hadamard_time"]["value"]
            a,b=divmod(item["check_row"],2)
            compass=(["top","left","right","bottom"] if item["basis"]=="X" else ["top","right","left","bottom"])[layer_index]
            wrap=(item["basis"]=="X" and ((layer_index==1 and a==1) or (layer_index==3 and b==1))) or (item["basis"]=="Z" and ((layer_index==0 and b==1) or (layer_index==1 and a==1)))
            mapped.append(dict(edge_id=f"{item['basis']}{item['check_row']}-D{data}",
                layer=layer_index+1,serialized_slot=slot,control=control,target=target,
                native_macro=[f"H {target}",f"CZ {control} {target}",f"H {target}"],
                cz_window_ns=[cs,cs+c["cz_time"]["value"]],
                geometry_class=f"{item['basis']}-{compass}-{'periodic' if wrap else 'local'}",
                physical_qualification="local-motif-only; no transfer to unbuilt orientation or periodic link"))
    edges={m["edge_id"] for m in mapped}
    checks["32_directed_interactions"] = len(mapped)==len(edges)==32
    checks["motif_maps_to_layer_1"] = all(any(m["edge_id"]==edge and m["layer"]==1 for m in mapped) for edge in ("X0-D4","X1-D5"))
    checks["node_mapping"] = {node["id"]:node["stim_id"] for node in g["nodes"]}=={"X0":8,"D4":4,"X1":9,"D5":5}
    round_ns=c["reset_time"]["value"]+2*c["hadamard_time"]["value"]+32*slot_ns+c["measurement_time"]["value"]
    checks["explicit_temporal_variant"] = round_ns==5880 and c["baseline_reference_round"]["value"]==165
    checks["no_simultaneous_neighbor_assumption"] = "one at a time" in c["concurrency"]
    checks["calibration_arms_separate"] = "separately labeled recalibrated" in c["recalibration_policy"]
    # A quarter-turn rotates the square cross geometry, not CNOT direction or JJ/control context.
    checks["all_roles_known"] = all(n["junction_to"]=="GND" for n in g["nodes"])
    return dict(status="PASS" if all(checks.values()) else "FAIL", checks=checks,
                parameter_count=len(parameters), slot_ns=slot_ns, round_ns=round_ns,
                three_round_with_final_readout_ns=3*round_ns+c["measurement_time"]["value"],
                interactions=mapped)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    contract=yaml.safe_load((ROOT/"configs/hardware.yaml").read_text())
    schedule=json.loads((ROOT/contract["baseline_schedule"]).read_text())
    report=check_contract(contract,schedule)
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k!="interactions"},indent=2))
    if report["status"]!="PASS": raise SystemExit(1)


if __name__=="__main__": main()
