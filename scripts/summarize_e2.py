"""Compact evidence export and small saved-mesh/electrical diagnostics for E2."""

from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import subprocess

import numpy as np
from scipy.constants import e, h, c
from scipy.linalg import eigh_tridiagonal
import yaml

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"docs/experiments/E2_physical_realization"


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def load(path): return json.loads(path.read_text())
def save(path, data): path.write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")


def inspect_mesh(path):
    import gmsh
    gmsh.initialize(); gmsh.option.setNumber("General.Terminal",0); gmsh.open(str(path))
    node_ids,xyz,_=gmsh.model.mesh.getNodes()
    lookup={int(tag):point for tag,point in zip(node_ids,xyz.reshape(-1,3))}
    groups=[]
    for dim,tag in gmsh.model.getPhysicalGroups(3):
        volumes=[]; min_det=np.inf; count=0
        for entity in gmsh.model.getEntitiesForPhysicalGroup(dim,tag):
            types,element_tags,node_tags=gmsh.model.mesh.getElements(3,int(entity))
            for kind,tags,vertices in zip(types,element_tags,node_tags):
                if kind!=4: raise ValueError("Expected P1 tetrahedra for this saved motif audit")
                points=np.array([lookup[int(node)] for node in vertices]).reshape(-1,4,3)
                det=np.linalg.det(points[:,1:,:]-points[:,0:1,:])
                min_det=min(min_det,float(det.min())); count+=len(tags)
                volumes.append(float(np.abs(det).sum()/6))
        groups.append(dict(attribute=int(tag),name=gmsh.model.getPhysicalName(dim,tag),
                           tetrahedra=count,volume_mm3=sum(volumes),minimum_signed_six_volume_mm3=min_det))
    gmsh.finalize()
    return groups


def diagnostics():
    run=ROOT/"results/e2/E2-07-two-sided-charge"
    post=run/"export/motif/postpro"
    C=np.loadtxt(post/"terminal-C.csv",delimiter=",",skiprows=1)[:,1:]
    inv=np.linalg.inv(C)
    voltage=np.loadtxt(post/"terminal-V.csv",delimiter=",",skiprows=1)[:,1]
    energy=np.loadtxt(post/"domain-E.csv",delimiter=",",skiprows=1)[:,1]
    flux=np.loadtxt(post/"surface-F.csv",delimiter=",",skiprows=1)[:,1:]
    charge_C=(flux/voltage[:,None]).T
    energy_error=np.abs(energy-0.5*np.diag(C)*voltage**2)/energy
    contract=yaml.safe_load((ROOT/"configs/hardware.yaml").read_text())
    ids=contract["geometry"]["terminal_order"]
    ECS=e*e/(2*h)*np.diag(inv)  # Hz, not rad/s
    isolated=[]; charge01=[]
    for i,node in enumerate(ids):
        EJ=contract["electrical"]["EJmax_over_h"]["value"][node]*1e9
        spectra=[]
        for cutoff in [10,14,18]:
            charges=np.arange(-cutoff,cutoff+1,dtype=float)
            energies,states=eigh_tridiagonal(4*ECS[i]*charges**2,np.full(2*cutoff,-EJ/2))
            spectra.append(dict(cutoff=cutoff,f01_Hz=float(energies[1]-energies[0]),
                                 alpha_Hz=float(energies[2]-2*energies[1]+energies[0])))
        n01=abs(states[:,0]@(charges*states[:,1])); charge01.append(n01)
        isolated.append(dict(node=node,EC_over_h_Hz=float(ECS[i]),EJ_over_h_Hz=EJ,n01=float(n01),
                              spectra=spectra,classification="isolated charge-basis diagnostic on unconverged C; not dressed gate parameters"))
    exchange=np.zeros_like(C)
    for i in range(len(C)):
        for j in range(i): exchange[i,j]=exchange[j,i]=4*e*e/h*inv[i,j]*charge01[i]*charge01[j]
    expected=np.array([[1.230518,-.4945668],[-.4945668,2.431543]])*1e-12
    spheres=load(ROOT/"results/e2/E2-01-palace-spheres/matrix_checks.json")
    mesh=inspect_mesh(run/"export/motif/motif.msh")
    mesh_checks=dict(positive_tet_orientation=all(x["minimum_signed_six_volume_mm3"]>0 for x in mesh),
                     silicon_volume=any(x["name"]=="dielectric_substrate" and abs(x["volume_mm3"]-1.12)<1e-8 for x in mesh),
                     vacuum_volume=any(x["name"]=="air_box" and abs(x["volume_mm3"]-7.6608)<1e-8 for x in mesh))
    return dict(motif_run=run.name, max_energy_closure_relative=float(energy_error.max()),
        actual_excitation_voltage_V=voltage.tolist(), energy_closure_PASS=bool(energy_error.max()<1e-10),
        C_energy_F=C.tolist(),C_charge_F=charge_C.tolist(),C_inverse_per_F=inv.tolist(),
        charge_vs_energy_relative=np.abs((charge_C-C)/C).tolist(),
        charge_vs_energy_status="UNRESOLVED_NUMERICAL_DIAGNOSTIC; no convergence claimed",
        mesh_material_audit=mesh,mesh_checks=mesh_checks, isolated_spectra=isolated,
        exchange_estimate_over_2pi_Hz=exchange.tolist(),
        intended_exchange_target_MHz=[5,40], intended_exchange_target_status="PASS" if all(5e6<=exchange[i,j]<=40e6 for i,j in [(0,1),(2,3)]) else "FAIL",
        intended_exchange_target_scope="diagnostic design target, not E2 geometry-admission gate; retain inputs without optimization",
        longest_lumped_feature_to_wavelength=1e-3/(c/(7e9*np.sqrt((11.45+1)/2))),
        spheres_analytic_F=expected.tolist(),spheres_computed_F=spheres["C_F"],
        pending=["mesh/domain accuracy", "dressed interaction and gate validation", "readout loading", "physical QEC"])


def main():
    # This is a derived evidence index; the underlying per-attempt run directories
    # are immutable. Rebuilding the index must not overwrite any original run.
    OUT.mkdir(parents=True,exist_ok=True)
    runs=[]
    for run in sorted((ROOT/"results/e2").glob("E2-*")):
        if not (run/"summary.json").exists(): continue
        record=load(run/"summary.json")
        record["run_id"]=run.name
        record["registration"]=load(run/"registration.json")
        record["files"]={str(path.relative_to(run)):sha(path) for path in sorted(run.rglob("*")) if path.is_file()}
        record["total_bytes"]=sum(path.stat().st_size for path in run.rglob("*") if path.is_file())
        record["resources"]={path.name:path.read_text() for path in run.glob("*.resources.txt")}
        for name in ["matrix_checks.json","export/mesh_inventory.json","export/terminals.json"]:
            if (run/name).exists(): record[name]=load(run/name)
        runs.append(record)
    save(OUT/"smoke_tests.json",runs)
    diag=diagnostics(); save(OUT/"electrical_diagnostics.json",diag)
    save(OUT/"contract_validation.json",load(ROOT/"results/e2/contract_validation.json"))
    ownership=load(ROOT/"results/e2/E2-09-ownership-readback/export/geometry.json")
    save(OUT/"geometry_ownership.json",ownership)
    environment=dict(python=subprocess.check_output([str(ROOT/".venv-physics/bin/python"),"--version"],text=True).strip(),
        physical_packages={d.metadata["Name"]:d.version for d in importlib.metadata.distributions()},
        cpu=subprocess.check_output(["lscpu"],text=True), memory=subprocess.check_output(["free","-b"],text=True),
        disk=subprocess.check_output(["df","-h",str(ROOT)],text=True))
    save(OUT/"environment.json",environment)
    envdir=ROOT/"environment"; envdir.mkdir(exist_ok=True)
    requirements=subprocess.check_output(["uv","pip","freeze","--python",str(ROOT/".venv-physics/bin/python")],text=True)
    (envdir/"requirements-physics.txt").write_text(requirements)
    revisions=load(ROOT/"data/reference_revisions.json")
    used={
      "SQDMetal":["README.md","pyproject.toml","doc-sphinx/source/examples/Palace_Capacitance_Xmon_Gmsh.ipynb",
        "doc-sphinx/source/examples/two_transmon.ipynb","doc-sphinx/source/examples/2_transmons_wRes_comp.ipynb",
        "doc-sphinx/source/examples/Palace_Eigenmode_Transmon_Res.ipynb","doc-sphinx/source/examples/Palace_Eigenmode_FloatingTransmon.ipynb",
        "SQDMetal/PALACE/Capacitance_Simulation.py","SQDMetal/PALACE/Model.py","SQDMetal/Utilities/Materials.py",
        "SQDMetal/PALACE/Utilities/GMSH_Geometry_Builder.py","SQDMetal/PALACE/Utilities/GMSH_Mesh_Builder.py",
        "SQDMetal/Utilities/GeometryProcessors/GeomQiskitMetal.py"],
      "SQuADDS":["README.md","pyproject.toml","tutorials/Tutorial-1_Getting_Started_with_SQuADDS.ipynb",
        "tutorials/Tutorial-7_Simulate_designs_with_palace.ipynb","squadds/core/db.py","squadds/core/db_catalog.py"],
      "HAL":["README.md","pyproject.toml","hal/settings.py","hal/routing/routing_algo.py"],
      "QDesignOptimizer":["README.md","pyproject.toml","src/qdesignoptimizer/anmod_optimizer.py","src/qdesignoptimizer/sim_capacitance_matrix.py"],
      "palace":["docs/src/examples/spheres.md","examples/spheres/spheres.json","examples/spheres/mesh/spheres.msh",
        "docs/src/config/boundaries.md","palace/drivers/electrostaticsolver.cpp"]}
    for repo in revisions["repositories"]:
        repo["license"]="MIT" if repo["name"] in ("HAL","SQuADDS") else "Apache-2.0"
        repo["files_consulted"]={name:sha(ROOT/"external"/repo["name"]/name) for name in used[repo["name"]] if (ROOT/"external"/repo["name"]/name).exists()}
    revisions["primary_documents"]=load(ROOT/"external/evidence/downloads.json")
    revisions["access_notes"]=["APS Applied harvest fulltext returned 401; public author arXiv v2 with matching DOI was read instead",
        "First HAL supplement hostname failed DNS; actual linked static-content.springer.com supplement downloaded",
        "Dataset viewer rounds inductances; exact revision-pinned raw records retained",
        "Local Spack source stage no longer exists; cloned Palace v0.16.0 exactly matching installed 869ee5c"]
    save(ROOT/"data/reference_revisions.json",revisions)
    save(OUT/"provenance.json",dict(at=datetime.now(timezone.utc).isoformat(),
        source_commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
        uncommitted_sources={str(path.relative_to(ROOT)):sha(path) for path in [ROOT/"configs/hardware.yaml",*sorted((ROOT/"scripts").glob("*e2*.py")),ROOT/"scripts/validate_hardware.py"]},
        status="READY_FOR_GEOMETRY",scope="local four-node motif only; no hardware/QEC validation",
        archives="raw mesh/config/logs retained under ignored results/e2; hashes and compact evidence exported here"))
    print(json.dumps(dict(runs=len(runs),energy_closure=diag["max_energy_closure_relative"],
        mesh_checks=diag["mesh_checks"],intended_exchange_target=diag["intended_exchange_target_status"],
        intended_exchange_MHz=[diag["exchange_estimate_over_2pi_Hz"][0][1]/1e6,diag["exchange_estimate_over_2pi_Hz"][2][3]/1e6]),indent=2))


if __name__=="__main__": main()
