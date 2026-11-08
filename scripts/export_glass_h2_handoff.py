"""Export the accepted Palace mesh metadata and an unvalidated Elmer SIF draft."""
import csv
import hashlib
import json
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parents[1]
DOC=ROOT/'docs/handoffs/bb8_glass_h2_p3'
PACKAGE=ROOT/'results/collaborator_h2_p3'


def save(path,value):
    path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')


def main():
    artifact=json.loads((ROOT/'data/em/bb8_glass_h2_p3_final.json').read_text())
    record=ROOT/'docs/experiments/GF_2026-11-07_h2-p3-rs02'
    config=json.loads((record/'config.json').read_text())
    geometry=json.loads((record/'geometry_plan.json').read_text())
    DOC.mkdir(parents=True,exist_ok=True);PACKAGE.mkdir(parents=True,exist_ok=True)
    ids=artifact['terminal_order']
    for unit,scale in [('F',1),('fF',1e15)]:
        with (DOC/f'capacitance_matrix_{unit}.csv').open('w',newline='') as stream:
            out=csv.writer(stream,lineterminator='\n');out.writerow(['terminal',*ids])
            for name,row in zip(ids,artifact['C_F']):out.writerow([name,*[format(v*scale,'.15g') for v in row]])
    shutil.copyfile(ROOT/'data/em/bb8_glass_h2_p3_final.json',DOC/'final_solution.json')
    shutil.copyfile(record/'geometry_plan.json',DOC/'geometry_plan.json')
    shutil.copyfile(ROOT/'configs/hardware_glass_top_ground_v1.yaml',DOC/'physical_stack.yaml')
    config['Model']['Mesh']='layered.msh';config['Problem']['Output']='palace_replay_output'
    save(DOC/'palace_replay.json',config)
    groups={1:'X0',2:'D4',3:'X1',4:'D5',101:'coplanar_ground',102:'top_ground',111:'outer_x_neg',112:'outer_x_pos',113:'outer_y_neg',114:'outer_y_pos',115:'outer_z_neg',116:'outer_z_pos',201:'silicon_glass_gaps',202:'bare_substrate_bottom',203:'bare_substrate_sides',204:'glass_vacuum_sides'}
    with (DOC/'physical_groups.csv').open('w',newline='') as stream:
        out=csv.writer(stream,lineterminator='\n');out.writerow(['dimension','physical_id','name','role'])
        for i,name in [(1,'vacuum'),(2,'silicon'),(3,'glass')]:out.writerow([3,i,name,'dielectric volume'])
        for i,name in groups.items():out.writerow([2,i,name,'signal' if i<5 else 'ground' if i in [101,102,*range(111,117)] else 'dielectric interface; do not ground'])
    sif=['! DRAFT ELMER INTERCHANGE INPUT: generated after the Palace solve; NOT EXECUTED.',
         '! This file does not contain the mesh or the accepted simulation results.',
         '! Use layered.msh unchanged for Gmsh viewing. Convert to elmer_mesh before Elmer use.',
         '! Conversion scales original millimetre coordinates to metres exactly once.',
         '! Verify converted body/boundary IDs before using the targets below.',
         '! Source: GF_2026-11-07_h2-p3-rs02; accepted energy-C matrix in companion CSV/JSON.',
         '! Stack: Si -280..0 um eps_r=11.45; glass 0..2.2 um eps_r=4; exterior vacuum.',
         '! Zero-thickness signals/coplanar ground z=0; top ground z=2.2 um.',
         '! p=3 requested here; installed Elmer support and solver equivalence are unverified.',
         '! Different solver/preconditioner: this is not a validated Palace reproduction.',
         '! Accepted Palace Maxwell C in fF, terminal order X0 D4 X1 D5:']
    sif += ['! '+ ' '.join(f'{v*1e15:.12g}' for v in row) for row in artifact['C_F']]
    sif += ['''
Header
  CHECK KEYWORDS Warn
  Mesh DB "." "elmer_mesh"
  Results Directory "elmer_results"
End

Simulation
  Coordinate System = Cartesian 3D
  Coordinate Mapping(3) = 1 2 3
  Simulation Type = Steady State
  Steady State Max Iterations = 1
  Output Intervals = 1
  Max Output Level = 4
End

Constants
  Permittivity Of Vacuum = 8.8541878128e-12
End
''']
    for i,name,eps in [(1,'Vacuum',1.0),(2,'Silicon',11.45),(3,'Generic glass',4.0)]:
        sif += [f'''Body {i}
  Name = "{name}"
  Target Bodies(1) = {i}
  Equation = 1
  Material = {i}
End

Material {i}
  Name = "{name}"
  Relative Permittivity = {eps}
End
''']
    sif += ['''Equation 1
  Name = "Electrostatics"
  Active Solvers(1) = 1
End

Solver 1
  Equation = "Electrostatics"
  Procedure = "StatElecSolve" "StatElecSolver"
  Variable = "Potential"
  Variable DOFs = 1
  Element = "p:3"
  Calculate Electric Field = Logical True
  Calculate Electric Energy = Logical True
  Calculate Capacitance Matrix = Logical True
  Capacitance Bodies = Integer 4
  Capacitance Matrix Filename = String "elmer_capacitance_UNVALIDATED.dat"
  Nonlinear System Max Iterations = 1
  Linear System Solver = Iterative
  Linear System Iterative Method = CG
  Linear System Preconditioning = ILU1
  Linear System Max Iterations = 200
  Linear System Convergence Tolerance = 1.0e-10
End

Boundary Condition 1
  Name = "Common physical and truncation reference ground"
  Target Boundaries(8) = 101 102 111 112 113 114 115 116
  Potential = Real 0.0
  Capacitance Body = Integer 0
End
''']
    for i,name in enumerate(ids,1):
        sif += [f'''Boundary Condition {i+1}
  Name = "{name}"
  Target Boundaries(1) = {i}
  Capacitance Body = Integer {i}
End
''']
    sif += ['! No voltage BC on dielectric interfaces 201..204; preserve material continuity.\n']
    (DOC/'bb8_glass_h2_p3.sif').write_text('\n'.join(sif))
    (DOC/'convert_mesh.sh').write_text('''#!/bin/sh
# Convert only. This script does not launch a solver.
set -eu
cd "$(dirname "$0")"
command -v ElmerGrid >/dev/null 2>&1 || { echo "Install ElmerGrid to convert; Gmsh viewing needs no conversion." >&2; exit 1; }
test ! -e elmer_mesh || { echo "elmer_mesh already exists; refusing to overwrite it." >&2; exit 1; }
ElmerGrid 14 2 layered.msh -out elmer_mesh -scale 0.001 0.001 0.001
mkdir -p elmer_results
echo "Conversion finished. Verify all body/boundary IDs against physical_groups.csv."
echo "The .sif is an unvalidated draft. No Elmer solve has been launched."
''')
    (DOC/'convert_mesh.sh').chmod(0o755)
    matrix='\n'.join('| '+name+' | '+' | '.join(f'{v*1e15:.9f}' for v in row)+' |' for name,row in zip(ids,artifact['C_F']))
    (DOC/'README.md').write_text(f'''# Final BB8 glass-stack mesh handoff

Owner-accepted final **h=2 um, p=3 Palace solution**, run `GF_2026-11-07_h2-p3-rs02`.

## What the files mean

- `layered.msh`: the exact Gmsh 2.2 ASCII mesh used by Palace, not a remesh or a preview. Coordinates are **millimetres**. File size 578,712,638 bytes (about 552 MiB); 1,694,016 nodes and 9,734,934 linear tetrahedra. Palace's p3 potential space has 44,450,560 global DoF. Linear geometry order and p3 solution order are distinct.
- `palace_replay.json`: the original Palace configuration with portable mesh/output paths; it is the native solver input for this result.
- `bb8_glass_h2_p3.sif`: an **unvalidated Elmer input draft**, created after the Palace run. It references `elmer_mesh`, which must first be converted from `layered.msh`. It is not a mesh file and was not used to obtain the accepted C matrix. ElmerGrid/ElmerSolver are not installed on either checked host. No Elmer conversion or solve has been performed.
- `capacitance_matrix_F.csv`, `capacitance_matrix_fF.csv`, `final_solution.json`: accepted Palace results, with terminal order and units. No rerun is necessary to examine them.
- `physical_groups.csv`, `physical_stack.yaml`, `geometry_plan.json`: physical tags, layer definitions and the original mesh recipe. The historical geometry plan contains p2/default solver settings; the **actual p3 solve configuration is palace_replay.json**. Stack YAML execution flags are historical specification metadata, not this completed run's status.

## View the exact mesh

Extract the full handoff archive, then open `layered.msh` in Gmsh (File > Open), or:

```sh
gmsh layered.msh
```

Use physical groups/visibility to isolate silicon, glass, terminals and grounds. Hide the glass/top ground for a top view of the buried islands; use a clipping plane for a section. The actual thickness ratio is extreme: glass is 2.2 um while the lateral chip is millimetres wide. The mesh is large and may take time and substantial RAM to load. Viewing does not require a PDE solve.

## Layers and boundaries

Coordinates below use z=0 at the four signal islands and coplanar ground. Chip footprint: **2.92 x 3.00 mm**, centred at (0,0). The exterior box spans x=-2.46..2.46 mm, y=-2.50..2.50 mm and z=-1.280..1.0022 mm.

| Region | z interval (um) | Relative permittivity | Mesh volume tag |
|---|---|---:|---:|
| Lower exterior vacuum | -1280 to -280 | 1 | 1 |
| Silicon substrate, inside chip | -280 to 0 | 11.45 | 2 |
| Continuous generic glass, inside chip | 0 to 2.2 | 4 | 3 |
| Upper exterior vacuum | 2.2 to 1002.2 | 1 | 1 |
| Lateral exterior vacuum | Outside the finite chip across all heights | 1 | 1 |

Signals X0/D4/X1/D5 and coplanar ground are ideal **zero-thickness PEC sheets at z=0**. The top ground is an ideal sheet at z=2.2 um over the chip. Both physical grounds are a common 0 V reference. No backside metal is modeled. Silicon/glass-vacuum surfaces are dielectric interfaces, not grounded walls. Six remote box faces have V=0 as numerical truncation boundaries.

Near-edge **in-plane** mesh length is 2 um in the unchanged 20 um fine band; far size is 250 um. This is not an isotropic 2 um mesh throughout the box. Glass has planes at z=0, 1.1 and 2.2 um; all other graded vertical planes are listed in `geometry_plan.json`.

Volume physical tags: 1 vacuum, 2 silicon, 3 glass. Surface tags 1..4 are X0,D4,X1,D5; 101 coplanar ground; 102 top ground; 111..116 remote box faces; 201..204 dielectric interfaces. Volume and surface tag namespaces are separate.

## Accepted signed Maxwell capacitance matrix (fF)

Convention: **q = C V**, in terminal order **X0, D4, X1, D5**. Negative off-diagonals are expected. A positive two-node mutual circuit capacitance is -C_ij. Keep the complete matrix and terminal ordering.

| | X0 | D4 | X1 | D5 |
|---|---:|---:|---:|---:|
{matrix}

The CSV/JSON files retain more precision. This is the **energy-derived Palace matrix**, without correction or fitting; it is not an Elmer output. The source passed all four terminal solves and algebraic checks. Its final use was accepted by the owner. No new simulation, material calibration or channel/QEC validation is implied by this export.

## Optional Elmer interchange

A .sif is Elmer's solver input, not the Gmsh mesh. The draft describes these volumes, relative permittivities and boundary roles. To prepare an Elmer mesh on a machine with ElmerGrid:

```sh
sh convert_mesh.sh
```

The converter command is `ElmerGrid 14 2 layered.msh -out elmer_mesh -scale 0.001 0.001 0.001`. It converts millimetres to metres **once**. Do not also apply a coordinate scaling in the SIF. Verify converted volume and surface IDs against `physical_groups.csv`; if ElmerGrid renumbers them, update `Target Bodies`/`Target Boundaries` accordingly. Confirm both sides of internal conductor sheets and all dielectric interfaces survive conversion. Inspect `mesh.header`, `mesh.elements`, `mesh.boundary`, and `mesh.names` if produced.

The draft requests p3 but its support in the installed Elmer solver is untested. Its solver/preconditioner is not Palace's BoomerAMG setup; no numerical equivalence or resource sizing is asserted. Do not interpret a future Elmer run as the accepted Palace result. Converting/viewing is sufficient for sharing the mesh.

## Provenance and integrity

Mesh SHA-256: `{artifact['mesh_sha256']}`. Verify the full package with `sha256sum -c SHA256SUMS` after extraction. The compact repository folder omits the large mesh; the ignored full handoff folder/archive contains it. Do not commit the mesh/archive or private notification configuration.

Primary format references: [Elmer Solver Manual](https://www.nic.funet.fi/index/elmer/doc/ElmerSolverManual.pdf), [CSC capacitance example](https://github.com/ElmerCSC/elmer-elmag/blob/main/CapacitanceOfTwoBalls/case.sif), [Gmsh manual](https://gmsh.info/doc/texinfo/gmsh.html), [CERN Gmsh-to-Elmer instructions](https://garfieldpp.web.cern.ch/tutorials/pdf/garfield_elmer_doc.pdf).
''')
    save(DOC/'handoff_metadata.json',dict(source_run=artifact['run_id'],mesh_sha256=artifact['mesh_sha256'],mesh_bytes=578712638,mesh_units='mm',sif_status='DRAFT_NOT_EXECUTED',elmer_mesh_status='NOT_CONVERTED; ElmerGrid unavailable',results_origin='Palace changeset 869ee5c, owner-accepted final solution',source_result_sha256=artifact['source_result_sha256'],file_roles={'bb8_glass_h2_p3.sif':'Unvalidated solver-input translation, not a mesh or original solver input','layered.msh':'Exact original Gmsh mesh in full package only','capacitance_matrix_F.csv':'Accepted signed Maxwell matrix in farads'}))
    for p in DOC.iterdir():
        if p.is_file():shutil.copy2(p,PACKAGE/p.name)
    print('Compact handoff:',DOC)


if __name__=='__main__':
    main()
