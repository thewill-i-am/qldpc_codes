# Final BB8 glass-stack mesh handoff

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
| X0 | 583.560573324 | -1.030762385 | -0.241450095 | -0.068289038 |
| D4 | -1.030762385 | 583.557804628 | -0.068289502 | -0.241451646 |
| X1 | -0.241450095 | -0.068289502 | 583.559375126 | -1.030752953 |
| D5 | -0.068289038 | -0.241451646 | -1.030752953 | 583.560653318 |

The CSV/JSON files retain more precision. This is the **energy-derived Palace matrix**, without correction or fitting; it is not an Elmer output. The source passed all four terminal solves and algebraic checks. Its final use was accepted by the owner. No new simulation, material calibration or channel/QEC validation is implied by this export.

## Optional Elmer interchange

A .sif is Elmer's solver input, not the Gmsh mesh. The draft describes these volumes, relative permittivities and boundary roles. To prepare an Elmer mesh on a machine with ElmerGrid:

```sh
sh convert_mesh.sh
```

The converter command is `ElmerGrid 14 2 layered.msh -out elmer_mesh -scale 0.001 0.001 0.001`. It converts millimetres to metres **once**. Do not also apply a coordinate scaling in the SIF. Verify converted volume and surface IDs against `physical_groups.csv`; if ElmerGrid renumbers them, update `Target Bodies`/`Target Boundaries` accordingly. Confirm both sides of internal conductor sheets and all dielectric interfaces survive conversion. Inspect `mesh.header`, `mesh.elements`, `mesh.boundary`, and `mesh.names` if produced.

The draft requests p3 but its support in the installed Elmer solver is untested. Its solver/preconditioner is not Palace's BoomerAMG setup; no numerical equivalence or resource sizing is asserted. Do not interpret a future Elmer run as the accepted Palace result. Converting/viewing is sufficient for sharing the mesh.

## Provenance and integrity

Mesh SHA-256: `74df7c0d017539bac9bb02883e6a0f477801806f4b13552a7c9aa6275cf941e8`. Verify the full package with `sha256sum -c SHA256SUMS` after extraction. The compact repository folder omits the large mesh; the ignored full handoff folder/archive contains it. Do not commit the mesh/archive or private notification configuration.

Primary format references: [Elmer Solver Manual](https://www.nic.funet.fi/index/elmer/doc/ElmerSolverManual.pdf), [CSC capacitance example](https://github.com/ElmerCSC/elmer-elmag/blob/main/CapacitanceOfTwoBalls/case.sif), [Gmsh manual](https://gmsh.info/doc/texinfo/gmsh.html), [CERN Gmsh-to-Elmer instructions](https://garfieldpp.web.cern.ch/tutorials/pdf/garfield_elmer_doc.pdf).
