"""Numerical-only E4 mesh variants using the unchanged E2 physical generator."""

import argparse
from copy import deepcopy
import json
from pathlib import Path

from e2_geometry import ROOT, make_motif, prepare, read_contract, shape_manifest, write_json
from validate_e3_geometry import Checks, load, verify_config, verify_mesh, verify_planar


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--mesh-um",type=float,required=True)
    parser.add_argument("--spacing-um",type=float,default=100)
    parser.add_argument("--domain-axis",choices=["xy","top","bottom"])
    parser.add_argument("--factor",type=float,default=1)
    args=parser.parse_args()
    contract=deepcopy(read_contract())
    contract["geometry"]["fine_mesh_min"]["value"]=args.mesh_um
    if args.domain_axis:
        key={"xy":"outer_xy_padding","top":"vacuum_above","bottom":"vacuum_below_substrate"}[args.domain_axis]
        contract["stack"][key]["value"]*=args.factor
    args.output.mkdir(parents=True,exist_ok=False)
    write_json(args.output/"numerical_contract.json",contract)
    design,centers,spacing=make_motif(contract,args.spacing_um)
    write_json(args.output/"placement.json",dict(centers_mm=centers,spacing_um=spacing))
    shape_manifest(design,args.output)
    config_path=prepare(design,args.output,"motif",contract,centers)
    checks=Checks(); plan=load(ROOT/"configs/e3_geometry.json")
    planar,actual,ground=verify_planar(args.output,contract,plan,spacing,checks)
    config=load(config_path); terminals=load(args.output/"terminals.json")
    verify_config(config,terminals,contract,checks)
    mesh=verify_mesh(args.output/"motif/motif.msh",config,terminals,actual,ground,contract,plan,checks)
    handoff=load(ROOT/"docs/experiments/E3_2026-11-06_deterministic-motif/e4_handoff.json")
    expected=next(row for row in handoff["inputs"] if row["spacing_um"]==spacing)
    if planar["canonical_geometry_sha256"]!=expected["geometry_sha256"]:
        raise ValueError("Physical signal/ground geometry changed during numerical study")
    write_json(args.output/"audit.json",dict(status="PASS",planar=planar,mesh=mesh,checks=checks.rows,
        numerical_only=dict(mesh_um=args.mesh_um,domain_axis=args.domain_axis,factor=args.factor),
        physical_geometry_matches_E3=True))
    print(json.dumps(dict(status="PASS",nodes=mesh["nodes"],tetrahedra=mesh["tetrahedra"],config=str(config_path)),indent=2))


if __name__=="__main__": main()
