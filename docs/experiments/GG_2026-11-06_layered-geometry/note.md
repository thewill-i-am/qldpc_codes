# Glass/Top-Ground Layered Geometry — Implementation Record

**Status: GEOMETRY_AUDITED_CONFIG_ACCEPTED. EM solve: NOT RUN.**

Accepted attempt: **`GG_2026-11-06_layered-02`**. The four-island motif now has an
explicit silicon/glass/vacuum volume mesh and finite physical top ground. This
record establishes geometry and configuration readiness for a bounded pilot,
not convergence, capacitance accuracy, or compliance with G4.

![Layered geometry, top view and vertically expanded section](geometry.png)

## 1. Implemented physical stack and exterior

The owner selected glass at 2.2 um, a grounded top conductor and a 1 mm lateral
buffer, then explicitly confirmed **bare silicon exposed to vacuum underneath**.
The initial stack specification remains in `configs/hardware_glass_top_ground_v1.yaml`.
Its historical implementation flags describe the pre-implementation stage. The
executable geometry policy is now `configs/glass_top_ground_geometry.json`.

| Region/boundary | Implementation |
|---|---|
| Chip footprint | 2.92 x 3.00 mm, centered; 1 mm margins from the clearance-opening bounds |
| Silicon | z=-280 to 0 um; epsilon_r=11.45; volume 2.4528 mm³ |
| Glass | z=0 to +2.2 um; explicit generic-glass epsilon_r=4.0; volume 0.019272 mm³ |
| Signals | Four original cross polygons at z=0, ordered [X0,D4,X1,D5] |
| Physical grounds | Coplanar sheet outside clearances at z=0; complete finite top sheet at z=+2.2 um |
| Exposed surfaces | Silicon sides/underside and glass sides meet vacuum through ordinary dielectric interfaces |
| Vacuum | Around the finite chip, below the bare substrate, and above the finite top ground; volume 53.670048 mm³ |

Both ground sheets share an ideal zero-potential reference. No ground via, backside
metal, floating top electrode, loss model, loading interface or additional quantum
mode has been introduced. JJ markers remain symbolic open gaps. Material and
electrical hypotheses retain the qualifications of the stack specification.

### Numerical exterior — distinct from physical ground

The initial outer boundary is **1 mm beyond each lateral chip edge, 1 mm below
the substrate underside and 1 mm above the physical top ground**. Its bounds are:

```text
x = [-2460, +2460] um
y = [-2500, +2500] um
z = [-1280, +1002.2] um
```

The six outer faces impose V=0 as a finite approximation to potential decay in the
exterior. They are **numerical truncation surfaces, not physical package metal or
an exact infinite-domain condition**. Their influence has not been evaluated.
The bare substrate at z=-280 um is an internal silicon-vacuum interface, not one
of these grounded faces. Physical top-ground height stays fixed in any future
numerical exterior study. Changing its height or the glass thickness changes the
device instead.

## 2. Meshing implementation

`scripts/glass_geometry.py` constructs a conforming planar partition from the
saved, hash-verified E3 cross/clearance polygons, expanding only the chip ground
to the specified footprint. Gmsh generates the 2D triangulation at 20 um near
signal edges, grading to 250 um farther away. This is an initial implementation
mesh policy, not an admitted EM accuracy level.

The partition is extruded through prescribed graded z layers. A global vertex
ordering splits each triangular prism into three tetrahedra with matching shared
face diagonals. The glass has planes at **0, 1.1 and 2.2 um**: two aligned cells
through its thickness. Silicon and exterior vacuum have coarser layers away from
the patterned surface. This avoids applying a 2.2 um isotropic mesh everywhere.

| Mesh quantity | Accepted value |
|---|---:|
| Planar vertices / triangles | 1,990 / 3,898 |
| Vertical intervals | 23 |
| Serialized 3D nodes | **47,760** |
| Tetrahedra | **268,962** |
| Glass tetrahedra | 19,404 |
| Silicon tetrahedra | 77,616 |
| Vacuum tetrahedra | 171,942 |
| Geometric H1 p2 dimension, before essential-BC elimination | **370,219** |
| Minimum tetrahedral mean-ratio quality | 0.012578 |
| Maximum edge / minimum altitude | 303.028 |

The stretched elements are intentional. Positive Jacobians, finite shape metrics,
minimum mean ratio 1e-4 and maximum edge/altitude 2000 are implementation guards;
passing them does not establish good conditioning or discretization accuracy.
The p2 size is below the prospective 800k-DoF guard. Actual solve memory, iterations
and sensitivity remain unmeasured.

The mesh uses millimetres with Palace `L0=0.001`, linear geometric tetrahedra and
initial field order p2. Internal conductor sheets share conforming vertices across
their two adjacent material volumes. The electrostatic H1 potential is continuous;
the sheet potential is essential data. Explicit interface faces are exported and
automatic cracking/interface insertion are disabled at the correct `Model` level.

## 3. Independent readback and configuration checks

`scripts/validate_glass_geometry.py` reopens the serialized Gmsh mesh and passed
**74 checks**, including:

- Unique nodes, positive tetrahedral volume, manifold faces and shared interface
  triangulations; complete volume and exterior-face coverage.
- Exactly three material assignments with independent spatial/volume checks.
- Full silicon/glass and material/vacuum interface coverage, including the bare
  substrate underside; interface triangles match their adjacent volume elements.
- Independent rectangular reconstruction of each signal cross, exact ground/top
  footprints, distinct terminal-node sets and no signal-ground node intersections.
- Glass z coordinates, explicit permittivities, ordered terminal maps, two-sided
  flux configuration, and separation of physical ground from numerical far faces.
- Mesh size, shape guards and the prospective p2 dimension.

Surface attributes are signals 1–4, coplanar ground 101, physical top ground 102,
outer numerical faces 111–116, and dielectric interfaces 201–204. The latter are
**not** included in Ground or Terminal conditions. Material attributes 1/2/3 mean
vacuum/silicon/glass; material and surface attribute namespaces are distinct.

Installed Palace v0.16.0 accepted the final configuration with `--dry-run`.
Source `palace/main.cpp:212–225` shows that this checks configuration/schema and
mesh-path existence only. It **does not import the mesh, build finite-element
spaces, assemble or solve the PDE**. Gmsh readback and the independent audit are
the mesh checks performed here; the first actual Palace solve remains pending.

The full project test suite passed: **31 tests in 1.47 s**. Five new focused tests
cover prism-face conformity, omitted/misplaced glass layers, vacuum/material
classification, grounded-interface/configuration mistakes, and inverted/degenerate
element detection.

## 4. Retained failure, reproducibility and cost

Attempt 01 generated and audited the mesh, but Palace rejected three advanced
mesh options incorrectly nested under `Model.Refinement`. Version-matched
`configfile.cpp:357–374` and the installed schema require those keys directly under
`Model`. The builder/audit and a focused regression check were corrected. This was
a configuration implementation error, not a PDE failure or a reason to change
the physical model.

Attempt 02 rebuilt the same geometry and passed all stages. The two serialized
meshes are **byte-identical**, SHA-256:

```text
f6aa91ebfc0e7072c4f2734e5fcf05b2bb82c7f630e653f8d5440233bac83d85
```

The authoritative actual mesh hash is in each `export/inventory.json` and
`audit.json`; all raw artifacts are covered by their run's `raw_inventory.json`.

The successful build took about **1.42 s / 124.5 MiB peak RSS**; independent audit
about **3.50 s / 318.9 MiB**. Total runner wall time across both retained attempts
was **9.927 s**, within the separately recorded 240 s geometry-work allowance.
Per-command limits stayed one thread, 8 GiB address space and at most 600 s; raw
artifacts stayed below 500 MiB/attempt. These are geometry costs, not EM solve
estimates. The old E4 ledger and its original failed gates were preserved.

## 5. Files, reproduction and readiness

Accepted raw mesh/configuration:

```text
results/glass_geometry/GG_2026-11-06_layered-02/export/layered.msh
results/glass_geometry/GG_2026-11-06_layered-02/export/palace.json
```

Compact configs, audits, logs, command/resource records and cycle-specific source
snapshots are under this record's `cases/`. Large meshes remain under ignored
`results/glass_geometry/`. `EXPORT_MANIFEST.json` hashes the exported evidence;
this later report is outside the sealed export.

Final delivery verification matched **60 compact-file hashes and 58 raw-file
hashes**, confirmed the accepted source snapshots and identical mesh bytes, and
verified all 33 frozen baseline inputs and the unchanged original G4 evaluation.
Tracked whitespace and frozen-file comparisons passed.

Reproduce geometry/audit/configuration validation with a new run identifier:

```bash
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  .venv-physics/bin/python scripts/run_glass_geometry.py --run-id GG_new_unique_id
```

The runner refuses to overwrite an attempt, records sources before meshing, and
retains failures. It has no solve option. The next numerical action is **one bounded
EM pilot on the accepted geometry** to test import/setup, algebraic convergence,
matrix conventions and actual resource use. Mesh/order/domain accuracy and the
scientific precision rationale remain separate subsequent questions. No new C
matrix, spectrum, G4 PASS or gate/channel/QEC claim follows from this geometry record.
