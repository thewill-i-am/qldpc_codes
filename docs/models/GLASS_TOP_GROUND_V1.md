# BB8 Glass-Covered Top-Ground Variant v1

**Status: layered geometry and full EM extraction completed; convergence comparisons
show unresolved in-plane/order sensitivity. G4 remains NOT ESTABLISHED.** See the
[implementation record](../experiments/GG_2026-11-06_layered-geometry/note.md) and
[initial interrupted pilot](../experiments/GEM_2026-11-06_glass-pilot/note.md) and
[completed extraction](../experiments/GEM_2026-11-06_glass-1h/note.md), and
[convergence investigation](../experiments/GC_2026-11-06_glass-convergence/note.md).

The owner selected a simplified glass-covered stack with a **2.2 um dielectric
thickness**, an ideal ground conductor above it, and a **1 mm lateral buffer**.
The specification is [`configs/hardware_glass_top_ground_v1.yaml`](../../configs/hardware_glass_top_ground_v1.yaml).
It is the preserved initial stack specification, separate from the frozen vacuum-box
hardware contract. Its original implementation flags describe that earlier stage.
The current executable geometry policy is
[`configs/glass_top_ground_geometry.json`](../../configs/glass_top_ground_geometry.json).

## Adopted dimensions and material assumption

| Item | Specification |
|---|---|
| Four-island metal footprint | 860 x 940 um at nominal 100 um pair spacing |
| Footprint including ground-clearance openings | 920 x 1000 um |
| Lateral buffer | 1000 um from each side of the clearance-opening bounds |
| Silicon / coplanar ground / glass / top-ground lateral extent | **2920 x 3000 um**, centered at the origin |
| Silicon | 280 um thick, epsilon_r=11.45; z=-280 to 0 um; bare underside exposed to vacuum |
| Qubit islands and coplanar ground | Ideal zero-thickness PEC sheets at z=0 |
| Glass | **2.2 um thick**, z=0 to +2.2 um; homogeneous and isotropic |
| Glass permittivity | **epsilon_r=4.0**, explicit generic-glass modeling assumption |
| Top ground | Ideal PEC sheet at z=+2.2 um, connected to the same reference ground |

"Glass" does not uniquely identify a composition or dielectric constant. The
epsilon_r=4.0 value is an explicit approximation, not a measured cryogenic value
or a claim about a modern process. The installed SQDMetal material table has no
named bulk-glass entry; this model needs an explicitly supplied numeric material.
Its silicon-oxide **interface** entry is not adopted as a bulk glass specification.
Loss tangent zero is an electrostatic-only placeholder, not a lossless-glass claim.

```text
z = +2.2 um    ideal top ground, V=0
              glass, epsilon_r=4.0, full 2.92 x 3.00 mm footprint
z =  0        four signal islands + surrounding coplanar ground
              silicon, epsilon_r=11.45
z = -280 um   substrate underside
```

The cover is modeled as planarized glass filling the space immediately above
the entire patterned surface, including the clearance openings, with no vacuum
gap. The 2.2 um separation is between the modeled PEC planes. The top electrode
is ground, not a fifth dynamical island. All four signal terminals remain distinct.
The existing motif's EJ, idle flux, explicit CJ=0 approximation and unloaded
control/readout interfaces remain inherited hypotheses.

## Boundary meaning and implementation scope

The top conductor has an explicit physical role. The owner confirmed bare silicon
exposed to vacuum underneath. The implemented domain contains vacuum around the
sides, below the substrate and above the finite top ground. Numerical outer faces
are 1 mm beyond the lateral chip edges, substrate underside and top ground, at
x=+/-2.46 mm, y=+/-2.50 mm, z=-1.28 and +1.0022 mm. They impose V=0 as a finite
approximation to exterior potential decay, not physical package metal or an exact
open boundary. Their influence remains untested. The substrate underside itself
is a silicon-vacuum interface, not a grounded face.

The existing geometry adapter reads `configs/hardware.yaml` and hard-codes a
vacuum topping region. Changing a material name or replacing 560 with 2.2 in that
adapter would not by itself implement the declared silicon/glass/exterior regions
and finite top ground. This YAML is therefore explicitly a **stack specification**,
not a runnable Palace configuration or an automatically merged hardware override.

The new `scripts/glass_geometry.py` implements the three-material layered mesh and
physical top-ground map. Independent serialized readback passed 74 checks with
47,760 nodes, 268,962 tetrahedra and two cells through the glass. The accepted
configuration was used for an initial time-limited pilot, followed by an explicit
owner-authorized increase from 600 to 3600 s. The otherwise identical restart
completed all four primary solves (31 iterations each) and full matrix export in
17 min 46 s. Energy-derived diagonal C entries are about 618.4 fF; direct-flux self
estimates are about 18.7% lower. Algebraic checks passed, while numerical stability
was assessed in the subsequent registered convergence study. Six comparisons
found negligible linear-tolerance and small vertical sensitivity, but the final
in-plane refinement still changed self/mutual C by up to 1.61%/5.93%, and the
registered h-trend failed. Domain independence remains untested. The complete
timing report attributes about 81% of baseline runtime to auxiliary error-estimation
solves; a same-matrix multigrid control did not reduce measured runtime.
The original E4 precision rationale is still under review; choosing a new physical
stack does not resolve that numerical-method question. Existing experiments and
their G4 failures retain their original interpretation and bytes.

## Original specification checks

[The validation record](GLASS_TOP_GROUND_V1.validation.json) reports **16 passing
checks**, including footprint bounds derived from the saved polygons, exactly
1000 um clearance-to-edge margins on all four sides, contiguous layer coordinates,
the top-ground height and frozen input hashes. All 33 baseline inputs matched
provenance. These checks validate the specification and arithmetic, not a generated
mesh, extracted capacitance or the physical accuracy of the glass approximation.
