# Part 3 / E3 — Registered Deterministic Geometry Study

## Scope and immutable inputs

The study qualifies the local four-island motif from `configs/hardware.yaml`:
X0–D4 and X1–D5, corresponding to Stim IDs [8,4,9,5]. It preserves the E2
physical assumptions and Part 1 code/schedule/noise artifacts. No additional
material is imported from the earlier project.

Machine-readable registration: `configs/e3_geometry.json`. Before the first
build, freeze this plan, the hardware contract, baseline manifests, local scripts,
the pinned SQDMetal source and the installed physical dependency versions.

Execute two fresh-process builds at each spacing: nominal 100 µm, then 80,
120 and 160 µm. This is eight geometry/mesh exports and eight Palace dry-runs.
No capacitance solve, pulse optimization, EM convergence sweep or complete BB8
layout is part of E3. The known E2 charge/energy discrepancy and useful-exchange
target miss remain unresolved E4/physical-model inputs.

## Independent validation criteria, declared before execution

1. Identify four unique signal islands and four clearances by their component
   IDs and contracted centers; attach persistent qubit/edge/terminal IDs.
2. Independently construct the expected cross as two rectangles, rather than
   accepting the generator's own PASS flags. Check dimensions, metal and clearance
   coverage, position, orientation-dependent JJ endpoints and millimetre units.
3. Verify signal separation, one connected ground, no touching/shorted conductors,
   the intended 20 µm pair gap and the selected inter-row spacing. JJ markers
   connect the declared island boundary to ground across an **open EM gap**.
4. Read the **saved mesh** into a new process. Verify all physical materials,
   positive P1 tetrahedra, face incidence, material volumes and enclosure bounds.
   Check signal/ground triangle unions against independent planar shapes; reject
   swapped/missing terminals, incomplete boundaries or material mislabeling.
5. Check actual Palace configuration units, dielectric constants, grounded
   boundaries, terminal order and TwoSided charge postprocessing against the
   frozen contract. Every export must pass the installed solver's dry-run.
6. Compare independent repeats using exact canonical-geometry hashes, exact
   placement/terminal maps, and exact configuration equality after removing only
   the two run-dependent absolute paths. Report raw mesh byte equality separately.
   Different triangulations do not by themselves fail deterministic CAD geometry,
   but each mesh must satisfy every independent geometric/semantic check.
7. Across spacing variants, only the contracted rigid row translations and
   consequent ground cutout locations may change. Preserve shapes, intended
   gaps, substrate, enclosure, materials, terminals and baseline relationships.

Tolerances: coordinates and geometry canonicalization grid **1 nm** (1e-6 mm),
area **1e-9 mm²**, volume **1e-8 mm³**, exact specified material parameters.
These tolerances test reconstruction/readback of the straight-sided geometry,
not EM error or fabrication precision. Positive tetrahedra are necessary but
not sufficient for a numerically accurate field solution.

## Resources and records

Retain E2's one-thread, 8 GiB address-space and 600 s subprocess budgets; at most
150,000 mesh nodes and 500,000 tetrahedra per build. Disk admission is 500 MiB
per build and 2 GiB for the campaign. Require 10 GiB available RAM and 3 GiB
free disk before execution. Fresh run/build directories prevent overwrites.

Keep raw logs, meshes, exports and checksums in `results/e3/<run-id>/`.
Export compact checks, metrics, provenance, ID maps and comparison results into
the experiment documentation. A failed check stops the campaign; retain the
failure and register a successor if a correction is necessary.

## G3 and handoff

G3 closes only when all registered required checks pass for all four spacings
and both independent builds. The scope is **deterministic local geometry and
solver-ready interfaces**, not preservation of a measured coupling or native
gate fidelity. Spacing changes may alter useful coupling and self-loading even
with intended gap and connectivity fixed; E4 must measure those effects.

The E4 handoff must identify the nominal validated export and its mesh/config
hashes, the three additional geometric variants, the complete provenance map,
and the unresolved numerical diagnostics from E2. E4 first investigates the
fixed-geometry field/charge calculation and mesh/domain stability before any
geometry optimization.
