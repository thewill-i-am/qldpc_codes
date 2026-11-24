# Geometry-to-spacing assessment

**Decision: NOT ESTABLISHED. No safe spacing or distance threshold is inferred.**

## Evidence that exists

- Deterministic E3 polygon/mesh construction at {{geometry_spacings_um}} µm,
  with repeats. These are structural checks, not spacing-dependent couplings.
- One current-stack owner-accepted final matrix at nominal pair spacing
  {{nominal_spacing_um}} µm. Its near-edge mesh length is {{em_mesh_um}} µm;
  that mesh parameter must not be relabeled as device separation.
- A five-point Hamiltonian/inverse-capacitance coefficient grid, preserving
  diagonal energies, intended interactions, input embedding and controls.
- Conditional decoded-risk comparisons using corrected E7/E8 interfaces.

## Missing transfer relation

There is no matched-stack, accepted multigeometry series C(d,overlap) with
intended-function and downstream precision validation. Historical vacuum-stack
extracts, glass mesh/order refinements and different boundary models cannot be
treated as comparable spacing samples. Generated derived matrices in a
coefficient interpolation are not geometry-dependent EM extractions.

The coefficient grid a=0/.25/.5/.75/1 has no assigned distance function d(a).
In particular, a=0 is a Hamiltonian control, not evidence of infinite spacing.
Risk is not generally monotonic, so inverting it would also be unsupported.

## Machine-readable outcome

`metrics.json` and `spacing_assessment.json` record:

```text
geometry_coupling_map_validated = false
safe_spacing_um = null
distance_factor_two_threshold_um = null
coefficient_grid_is_distance_grid = false
```

The absence of a factor-two point in the registered coefficient range is not
a proof of a safe geometry or of no crossover elsewhere/between samples.

## Requirements for a later spacing study

The next physical transfer would require multiple accepted geometries under
the same dielectric/ground/loading/termination assumptions, comparable C(d)
extractions with downstream-relevant precision, intended-gate functionality
checks, declared fixed-control versus recalibrated arms and the same leakage/
decoder policies. Numerical, model and sampling uncertainties must remain
distinct. These are missing inputs, **not new solves run by this report**.

The owner's final nominal-matrix decision is retained. Its acceptance does not
retroactively pass historical G4 convergence and does not authorize automatic
EM/mesh extensions.

Sources: [E3 geometry]({{repo}}/docs/experiments/E3_2026-11-06_deterministic-motif/report.json),
[nominal stack]({{repo}}/configs/hardware_glass_top_ground_v1.yaml),
[accepted matrix]({{repo}}/data/em/bb8_glass_h2_p3_final.json),
[registered coefficient policy]({{repo}}/docs/PART_8_FIXED_CONTROL_COUPLING.md).
