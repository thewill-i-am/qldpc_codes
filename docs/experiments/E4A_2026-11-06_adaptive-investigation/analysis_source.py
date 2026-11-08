"""Read-only spatial-indicator and static-sensitivity diagnostics for E4 cycles."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import time

import numpy as np
from shapely import distance, points, union_all, wkt
import yaml

from e4_diagnostics import static_model
from scipy.spatial import cKDTree
from run_e2_smoke import write_once

ROOT=Path(__file__).resolve().parents[1]


def load(path): return json.loads(path.read_text())
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def read_native_mesh(path):
    lines=[line.strip() for line in path.read_text().splitlines() if line.strip() and not line.lstrip().startswith("#")]
    if lines[0]!="MFEM mesh v1.0": raise ValueError(f"Unreviewed mesh format: {lines[0]}")
    def section(name):
        index=lines.index(name); count=int(lines[index+1]); return index+2,count
    begin,ne=section("elements"); elements=np.array([list(map(int,line.split())) for line in lines[begin:begin+ne]])
    begin,nb=section("boundary"); boundary=np.array([list(map(int,line.split())) for line in lines[begin:begin+nb]])
    begin,nv=section("vertices")
    if lines[begin]=="3":
        start=begin+1
    elif lines[begin:begin+5]==["nodes","FiniteElementSpace","FiniteElementCollection: H1_3D_P1","VDim: 3","Ordering: 1"]:
        # MFEM's linear nodal geometry prints interleaved xyz triples per vertex.
        start=begin+5
    else: raise ValueError("Unreviewed nodal geometry order or coordinate ordering")
    xyz=np.array([list(map(float,line.split())) for line in lines[start:start+nv]])
    if xyz.shape!=(nv,3): raise ValueError("Coordinate cardinality mismatch")
    if elements.shape!=(ne,6) or not np.all(elements[:,1]==4): raise ValueError("Expected tetrahedral geometry")
    if boundary.shape!=(nb,5) or not np.all(boundary[:,1]==2): raise ValueError("Expected triangular boundaries")
    return xyz,elements[:,2:],elements[:,0],boundary


def read_indicator(path,expected_count):
    text=path.read_text()
    if "FiniteElementCollection: L2_3D_P0" not in text or "VDim: 1" not in text:
        raise ValueError("Expected one piecewise-constant indicator per volume element")
    data=text.split("Ordering:",1)[1].split("\n",1)[1]
    indicator=np.fromstring(data,sep=" ")
    if len(indicator)!=expected_count or not np.isfinite(indicator).all(): raise ValueError("Indicator/mesh size mismatch")
    return indicator


def spatial_diagnostic(directory):
    mesh_path=directory/"mesh.000000"; indicator_path=directory/"indicator.gf.000000"
    xyz,tets,materials,boundary=read_native_mesh(mesh_path)
    eta=read_indicator(indicator_path,len(tets)); weights=eta**2
    coords=xyz[tets]; centers=coords.mean(axis=1)
    det=np.linalg.det(coords[:,1:]-coords[:,0:1]); volumes=abs(det)/6
    geometry=load(ROOT/"docs/experiments/E3_2026-11-06_deterministic-motif/s100/geometry.json")
    metal=[wkt.loads(row["wkt"]) for row in geometry["polygons"] if not row["subtract"]]
    edge=union_all([shape.boundary for shape in metal])
    dxy=distance(points(centers[:,:2]),edge)
    distance3d=np.sqrt(dxy**2+centers[:,2]**2)
    concentration={}
    for radius_um in (5,10,20,50,100):
        chosen=distance3d<=radius_um/1000
        concentration[str(radius_um)]=dict(element_fraction=float(chosen.mean()),volume_fraction=float(volumes[chosen].sum()/volumes.sum()),
                                          indicator_squared_fraction=float(weights[chosen].sum()/weights.sum()))
    order=np.argsort(weights)[::-1]
    fractions={str(frac):float(weights[order[:max(1,int(len(tets)*frac))]].sum()/weights.sum()) for frac in (.001,.01,.05,.1)}
    sorted_eta=np.sort(eta);cum=np.cumsum(sorted_eta**2)
    index=np.searchsorted(cum,.9*cum[-1]);threshold=sorted_eta[index]
    marked=eta>=threshold
    all_attrs=set(map(int,boundary[:,0]))
    required=set(load(ROOT/"results/e4/E4P3_2026-11-06_fixed-mesh-pilot/config.json")["Boundaries"]["Ground"]["Attributes"]+[2,3,4,5])
    field_file=next(directory.glob("V_*.gf.000000"))
    with field_file.open() as stream: header="".join(next(stream) for _ in range(4))
    match=re.search(r"FiniteElementCollection: H1_3D_P(\d+)",header)
    if not match: raise ValueError("Unreviewed potential field collection")
    return dict(mesh_sha256=sha(mesh_path),indicator_sha256=sha(indicator_path),elements=len(tets),nodes=len(xyz),
        geometry_order=1,field_order=int(match.group(1)),indicator_norm=float(np.linalg.norm(eta)),all_terminal_aggregation="RMS of separately energy-normalized indicators; verified v0.16.0 source",
        edge_distance_concentration=concentration,top_element_fraction_capture=fractions,
        material_indicator_fraction={str(attr):float(weights[materials==attr].sum()/weights.sum()) for attr in sorted(set(materials))},
        dorfler_0p1=dict(threshold_from_saved_precision=float(threshold),marked_elements=int(marked.sum()),
                        marked_fraction=float(marked.mean()),indicator_squared_fraction=float(weights[marked].sum()/weights.sum()),
                        note="Saved indicator has limited print precision; native exact-double marking may differ slightly"),
        materials_present=sorted(map(int,set(materials))),boundary_attributes_present=sorted(all_attrs),
        required_terminal_ground_attributes_present=required<=all_attrs,
        material_volumes_mm3={str(attr):float(volumes[materials==attr].sum()) for attr in sorted(set(materials))},
        limitations="Recovery indicator concentration is not a certified bound or proof that a particular mutual-C/conditional-interaction error is dominated by that region")


def mesh_conservation(before,after):
    def quantities(path):
        xyz,tets,attrs,boundary=read_native_mesh(path)
        p=xyz[tets];det=np.linalg.det(p[:,1:]-p[:,0:1]);tri=xyz[boundary[:,2:]]
        areas=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)/2
        return xyz,dict(min_signed_six_volume=float(det.min()),
            material_volumes={str(a):float(abs(det[attrs==a]).sum()/6) for a in sorted(set(attrs))},
            boundary_areas={str(a):float(areas[boundary[:,0]==a].sum()) for a in sorted(set(boundary[:,0]))})
    old,qa=quantities(before);new,qb=quantities(after)
    maxdistance=float(cKDTree(new).query(old,k=1)[0].max())
    same_materials=set(qa["material_volumes"])==set(qb["material_volumes"])
    same_boundaries=set(qa["boundary_areas"])==set(qb["boundary_areas"])
    dv=max(abs(qa["material_volumes"][a]-qb["material_volumes"].get(a,float("inf"))) for a in qa["material_volumes"])
    da=max(abs(qa["boundary_areas"][a]-qb["boundary_areas"].get(a,float("inf"))) for a in qa["boundary_areas"])
    checks=dict(material_attributes=same_materials,boundary_attributes=same_boundaries,
        material_volume=dv<=1e-8,boundary_area=da<=1e-9,old_vertices_preserved=maxdistance<=1e-6,
        positive_tets=qa["min_signed_six_volume"]>0 and qb["min_signed_six_volume"]>0)
    return dict(status="PASS" if all(checks.values()) else "FAIL",checks=checks,
        max_old_vertex_distance_mm=maxdistance,max_volume_change_mm3=dv,max_boundary_area_change_mm2=da,
        before=qa,after=qb,scope="Native readback/material and boundary conservation, not numerical accuracy")


def sensitivity_diagnostic():
    parent=ROOT/"results/e4/E4_2026-11-06_bounded-convergence/cases"
    reference=load(parent/"h8_p2/result.json")
    C=np.array(reference["matrix"]["C_F"])
    contract=yaml.safe_load((ROOT/"configs/hardware.yaml").read_text())
    pairs=["0-2","1-3","0-3","1-2"]
    def values(matrix):
        model=static_model(matrix,contract,5,18)
        if model["minimum_assignment_weight"]<.5: raise ValueError("Sensitivity diagnostic lost computational labels")
        return np.array([model["lambda_over_2pi_Hz"][key] for key in pairs])
    steps=[1e-18,5e-19];derivatives=[]
    indices=[(i,j) for i in range(4) for j in range(i,4)]
    for step in steps:
        columns=[]
        for i,j in indices:
            perturb=np.zeros_like(C);perturb[i,j]=step;perturb[j,i]=step
            columns.append((values(C+perturb)-values(C-perturb))/(2*step))
        derivatives.append(np.array(columns).T)
    J=derivatives[-1]
    comparisons={}
    for name in ("h5_p2","domain_xy_1p5","domain_xy_2p0","domain_top_1p5","domain_top_2p0","domain_bottom_1p5","domain_bottom_2p0"):
        record=load(parent/name/"result.json");other=np.array(record["matrix"]["C_F"])
        delta=np.array([other[i,j]-C[i,j] for i,j in indices]);predicted=J@delta
        actual=np.array([record["static_models"]["5"]["lambda_over_2pi_Hz"][key] for key in pairs])-values(C)
        comparisons[name]=dict(C_condition_number=float(np.linalg.cond(other)),max_C_change_F=float(np.max(abs(other-C))),
            actual_delta_lambda_over_2pi_Hz=actual.tolist(),linearized_full_matrix_delta_Hz=predicted.tolist(),
            max_linearization_residual_Hz=float(np.max(abs(predicted-actual))),
            sum_absolute_contributions_Hz=(abs(J)*abs(delta)[None,:]).sum(axis=1).tolist())
    return dict(reference="h8_p2",reference_C_condition_number=float(np.linalg.cond(C)),
        pairs=pairs,perturbed_symmetric_entries=indices,steps_F=steps,
        derivative_units="Hz/F for lambda/(2pi)",jacobian=J.tolist(),
        step_consistency_relative=float(np.max(abs(derivatives[0]-derivatives[1]))/np.max(abs(J))),
        comparisons=comparisons,
        interpretation="Directional derivative diagnostics only. Complete raw C matrices propagated without fitting/symmetrization. No probability model or confidence interval.")


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("run_directory",type=Path)
    parser.add_argument("--id",default="analysis-01");parser.add_argument("--field-directory",type=Path)
    parser.add_argument("--compare-field-directory",type=Path)
    parser.add_argument("--with-sensitivity",action="store_true")
    args=parser.parse_args();started=time.monotonic()
    directory=args.field_directory or args.run_directory/"cases/01-indicator-capture/postpro/gridfunction/electrostatic"
    result=dict(source_script_sha256=sha(Path(__file__)),spatial=spatial_diagnostic(directory))
    if args.compare_field_directory:
        result["mesh_conservation"]=mesh_conservation(args.compare_field_directory/"mesh.000000",directory/"mesh.000000")
    if args.with_sensitivity: result["sensitivity"]=sensitivity_diagnostic()
    result["analysis_wall_seconds"]=time.monotonic()-started
    write_once(args.run_directory/(args.id+".json"),result)
    print(json.dumps(dict(indicator_norm=result["spatial"]["indicator_norm"],
        concentration=result["spatial"]["edge_distance_concentration"],dorfler=result["spatial"]["dorfler_0p1"],
        conditioning=result.get("sensitivity",{}).get("reference_C_condition_number"),seconds=result["analysis_wall_seconds"]),indent=2))


if __name__=="__main__": main()
