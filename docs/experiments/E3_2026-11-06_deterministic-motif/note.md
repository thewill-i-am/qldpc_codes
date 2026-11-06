# E3 — Deterministic Local BB8 Geometry

**Status: COMPLETE / G3 PASS — local four-island geometry only.**

## 1. Question, registration and scope

Can the E2-contracted X0–D4 / X1–D5 motif be independently regenerated at its
nominal and declared spacings with identical geometry, persistent terminal
ownership and valid material-aware volume meshes?

The protocol was frozen in `configs/e3_geometry.json` and
`docs/PART_3_GEOMETRY.md` before the first build. `registration.json` records
the registration time, source HEAD `5bf7fd3`, uncommitted implementation state,
per-file source/input hashes, physical dependency versions, pinned SQDMetal
revision, Palace binary hash and host resource admission. The input contract
`configs/hardware.yaml` and all 33 imported BB8 baseline files were unchanged.

Scope: four local islands, two intended capacitive edges and the same unloaded
physical assumptions as E2. No new external references or prior-project artifacts
were imported. E3 did not execute a PDE solve, optimize geometry or controls,
change the QEC baseline, or claim complete-device BB8 routing.

## 2. Execution and controls

Run ID: `E3_2026-11-06_deterministic-motif`.

```bash
.venv-physics/bin/python scripts/run_e3_geometry.py \
  --run-id E3_2026-11-06_deterministic-motif
```

This ID now exists and is immutable. Use a new ID for an independent reproduction.
The runner reused the unchanged E2 exporter, bounded subprocess helper and
installed Palace 0.16.0. Every build and every saved-artifact audit ran in a fresh
process with one thread and PYTHONHASHSEED=0. No cached geometry or mesh was reused.

Cases: s=100 µm nominal, then s=80,120,160 µm; two independent builds each.
All cases kept 20 µm intended horizontal gaps, shape dimensions, material
parameters, enclosure, grounded plane, node/terminal definitions and baseline
IDs fixed. Only the declared rigid row translations and ground cutout positions
changed. This does not imply that electrical self-loading or useful coupling
remains unchanged when E4 solves the geometries.

Tolerances were fixed before execution: 1 nm coordinate/canonicalization grid,
1e-9 mm² area readback and 1e-8 mm³ volume readback; exact material parameters.
These are representation/readback tolerances, not fabrication rules or EM error bars.

## 3. Results

**552 PASS / 0 FAIL / 0 NOT RUN for the registered E3 checks:**
40 campaign/execution checks plus 64 independent artifact checks × 8 builds.
These are validation checks, not statistically independent samples.

| Spacing | Repeats | Saved mesh nodes | Tetrahedra | Geometry/map/config identity | Raw mesh byte identity |
|---:|---:|---:|---:|---|---|
| 100 µm | 2 | 17,613 | 95,066 | PASS | Identical |
| 80 µm | 2 | 17,475 | 94,423 | PASS | Identical |
| 120 µm | 2 | 17,746 | 95,941 | PASS | Identical |
| 160 µm | 2 | 17,701 | 95,500 | PASS | Identical |

All eight Palace configuration dry-runs passed. The campaign took **44.93 s**,
with maximum measured subprocess RSS **340.66 MiB** and approximately **38.4 MiB**
of raw artifacts. All registered limits held: 8 GiB address space, 600 s per
subprocess, 150k nodes/500k tetrahedra per build, 500 MiB per build and 2 GiB total.
The QEC environment was unchanged. The automated suite passed **17 tests**,
including five new negative/reference tests for E3 validation.

### What was independently checked

- The expected cross and clearances were reconstructed analytically from two
  rectangles, without calling the generator's shape construction or trusting
  its own PASS flags. Each signal area is 0.0243 mm².
- Four unique signals, four clearances and four symbolic JJ gaps were identified
  at their contracted centers. The common ground is one connected polygon;
  neither touching nor overlapping conductors are permitted. JJ markers reach
  the correct signal/ground boundaries across open gaps, without becoming metal.
- Intended gaps remain 20 µm; the measured inter-row edge gaps equal each selected s.
- The serialized mesh was reopened independently. Every volume element is a
  positive P1 tetrahedron, every volume face has incidence one or two, all
  physical surface triangles belong to volume faces, and each tetrahedron is
  assigned exactly one material.
- Silicon/vacuum volumes reproduce 1.12/7.6608 mm³. Enclosure bounds and material
  permittivities match the contract. The six labeled outer boundaries cover
  exactly the exterior tetrahedral faces.
- Triangle unions for every signal and grounded sheet reproduce the correct
  planar polygons. The check would detect missing/swapped terminal surfaces,
  rather than accepting terminal labels alone.
- Signal indices [1,2,3,4] map persistently to [X0,D4,X1,D5], Stim [8,4,9,5].
  Both intended edges match baseline layer 1. TwoSided charge postprocessing,
  grounded boundary partition and L0=1e-3 are explicit and consistent.
- Independent repeats match canonical geometry, placement, terminal maps and
  configuration exactly after removing only run-dependent mesh/output paths.
  Raw mesh byte identity was additionally observed for every pair, although
  it was not a prerequisite for deterministic physical geometry.

### Saved versus in-memory node counts

The nominal saved mesh has 17,613 nodes. E2's exporter reported 20,567 Gmsh
nodes before serialization. These measure different representations; E3 uses
the serialized physical mesh as its readback source. Its tetrahedron count,
material volumes, signal/ground coverage and complete outer-boundary coverage
all pass independently. No equality between those two node counters was assumed
or used as evidence of a missing physical region.

## 4. Artifacts and reproducibility

- `registration.json`: byte-preserved original registration and frozen inputs.
- `checks.csv`: all 552 scoped campaign/readback checks and observations.
- `metrics.csv`: byte-preserved per-build node/element counts and hashes.
- `report.json`: per-case audit measurements, commands, resource logs,
  repeat comparisons and full raw-artifact hash inventory.
- `s80/`, `s100/`, `s120/`, `s160/`: byte-preserved first-repeat geometry,
  placement, terminal mapping and original Palace configuration for each case.
- `EXPORT_MANIFEST.json`: hashes of this compact evidence package, created before
  this interpretation note; also identifies the original raw summary hash.
- `e4_handoff.json`: exact immutable mesh/config paths and hashes for the next phase.

Raw meshes and process outputs remain in `results/e3/<run-id>/`. Those directories
are immutable; future PDE outputs belong in new E4 directories, with copied or
referenced inputs verified against the handoff hashes. The compact evidence
is versioned separately from large regenerable meshes.

## 5. G3 interpretation and E4 handoff

**G3 closes for deterministic local geometry and unambiguous solver interfaces.**
It does not establish physical intended-gate functionality, fabrication,
mesh/domain convergence, channel reduction validity or physical QEC performance.
All those stages remain `NOT RUN` within this campaign.

The primary E4 starting point is the validated nominal 100 µm export; its mesh hash is:

```text
2468429e0e363c254d8782ffe77b52453c219f95041e470b5957a63097924e80
```

E4 first investigates the fixed-geometry field/charge calculation and numerical
resolution. Preserve E2's unresolved approximately 58–59% charge/energy
self-capacitance discrepancy and approximately 61 MHz useful-exchange estimate
that missed the 5–40 MHz target. E3 did not recompute or resolve either finding.
Do not optimize geometry, rescale matrices, or transfer a channel to all BB8
interactions before the relevant numerical and physical validations pass.
