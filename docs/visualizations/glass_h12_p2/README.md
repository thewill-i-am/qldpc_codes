# Actual h12/p2 Glass-Stack Structure and Mesh

These PNGs visualize the **finest p2 case from the glass convergence investigation**,
using its saved native MFEM mesh and cell recovery indicator. No new EM solve is used.

- [Structure and mesh: four-panel PNG](structure_and_mesh.png): the four-island
  pattern, actual surface triangles around the 20 um facing-tip gap, a sharp inner
  corner of X0, and a tetrahedral section through the thin glass layer.
- [Gap and recovery-indicator close-up](gap_indicator.png): the same actual section
  colored by material and by the saved per-cell recovery indicator.

## Reading the images

- The top ground and glass are hidden **only in the top-view rendering**, so the
  buried qubit islands and ground-clearance openings can be examined.
- Top views use equal x/y scales. Section plots intentionally expand the vertical
  scale; the true glass thickness is **2.2 um**, resolved by two z intervals at
  **0, 1.1 and 2.2 um**. Diagonal lines are actual tetrahedral intersections.
- The cut is at **y=-260.001 um**, 1 nm from the lower-row center to avoid slicing
  exactly along coplanar mesh faces. The top conductor and signal sheets have zero
  modeled thickness.
- Sharp conductor corners/edges, the 20 um facing-tip gap, and the stretched cells
  through the thin layer are features worth inspecting. The images alone do not
  establish which feature causes the observed capacitance changes.
- Indicator colors are the saved **all-terminal, energy-normalized recovery
  indicator per tetrahedron**, on a logarithmic scale. They are **not electric-field
  magnitude, error density, or a certified capacitance/frequency error bound**.
  Values below the displayed color minimum are clipped, as marked on the colorbar.

Source case: `results/glass_convergence/GC_2026-11-06_glass-convergence/cases/h12_p2/`.
The images and their source hashes are recorded in `provenance.json`.
The original experiment records and their sealed manifests are unchanged.

Reproduce into a new output directory:

```bash
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  .venv-physics/bin/python scripts/plot_glass_structure.py --output /tmp/opencode/glass_structure_new
```
