# E2 Evidence Record — Physical Realization and Smoke Tests

**Date:** November 6, 2026. **Branch:** `research/part-2-physical-realization`.
**Decision:** `READY_FOR_GEOMETRY` for the contracted local BB8 motif.
**Source HEAD:** `7328a51`; implementation is uncommitted and source hashes are
recorded in `provenance.json`. No commit or push was performed for this task.

## Executed work

| Attempt / check | Status | Observed evidence |
|---|---|---|
| E2-01 official Palace two-sphere benchmark | PASS | Unchanged supplied geometry/mesh, p=3; extracted C within documented ~0.6/1.9/3.5% analytic deviations. 25.6 s, ~665 MiB peak RSS. |
| E2-02 SQDMetal Xmon export | FAIL | Unused notebook `MetalGUI` import required absent optional PySide6. No solver execution. Original failure retained. |
| E2-03 headless successor | PASS | Removed unused GUI import/calls and changed paths only; original geometry/material/mesh/FEM settings exported and accepted by Palace dry-run. |
| E2-04 real SQuADDS row 2 | PASS | Original geometry options instantiated; explicitly new 2 mm crop/Si boundary assumptions; mesh and config exported, dry-run passed. PDE NOT RUN. |
| E2-05 four-island motif | PASS, tooling scope | 20,567 Gmsh nodes / 95,066 tetrahedra; four mapped signal terminals; p=1 solve ~6.3 s / 370 MiB RSS. Default sheet-flux averaging subsequently identified as unsuitable for net charge. |
| E2-06 original SQDMetal example solve | PASS | Original physics/mesh/FEM preserved after headless/path adaptation; solve ~109.5 s / 1.52 GiB RSS. Not a new convergence study. |
| E2-07 corrected sheet charge postprocessing | PASS, tooling scope | `TwoSided=true` per Palace 0.16.0 docs; same energy matrix. Charge-based entries still differ substantially; diagnostic retained. |
| E2-08 final contract export | PASS | Final contract hashed, fresh geometry/mesh export and installed-solver dry-run pass. No further PDE. |
| E2-09 explicit polygon-ownership readback | PASS | Corrected a pandas column/method ambiguity in the local manifest/plot check; four actual signal polygons and four clearances independently verified, no shorts, 20 µm useful gap and 100 µm row gap. Fresh export/dry-run pass; earlier metadata-level ownership checks are superseded. |
| Contract provenance and directed gate mapping | PASS | 63 parameter records, 14 light checks, all 32 Tanner edges mapped; both CNOT directions satisfy H–CZ–H. |
| Immutable writes/recovery | PASS | Two successive run records, overwrite rejection, interrupted JSON preserved and index reconstruction succeeds. |
| Saved material/element audit | PASS | All tetrahedral orientations positive; silicon/vacuum volumes equal 1.12/7.6608 mm³. |
| Matrix signs, reciprocity, positivity, voltage/energy units | PASS | Symmetric energy matrix with positive spectrum; 19.40954 V actual excitation; field-energy closure 6.14e-13 relative. |
| Initial useful-exchange design band | FAIL, diagnostic target | Leading estimates 61.23/61.41 MHz exceed the predeclared 5–40 MHz target; inputs not changed to force agreement. |
| Mesh/domain convergence | NOT RUN | One coarse motif mesh; charge-based self entries are 57.9–59.3% below energy-based entries. |
| Physical CZ fidelity, reduced-channel validity, physical QEC | NOT RUN | Outside E2. |

The 12 automated tests include the seven existing baseline tests and five new
contract/data/history tests. Passing them does not override the numerical and
physical limitations above.

## Commands and isolation

The public clones are pinned in `data/reference_revisions.json`. The requested
QEC environment was left unchanged. The independent `.venv-physics/` was created
with the same Python interpreter version and necessary open-source geometry/API
dependencies; its exact packages are in `environment/requirements-physics.txt`.
SQDMetal is loaded from the pinned checkout via an explicit source path. No
SQuADDS SDK, HAL, QDesignOptimizer, GUI, HFSS or COMSOL installation was required.
The `mph` wrapper was imported transitively, but no COMSOL engine ran.

Representative commands, from the project root:

```bash
.venv-physics/bin/python scripts/collect_e2_references.py
.venv-physics/bin/python scripts/run_e2_smoke.py spheres --run-id E2-01-palace-spheres --solve
.venv-physics/bin/python scripts/run_e2_smoke.py upstream --run-id E2-06-sqd-example-solve --solve
.venv-physics/bin/python scripts/run_e2_smoke.py motif --run-id E2-07-two-sided-charge --solve
.venv-physics/bin/python scripts/validate_hardware.py --output results/e2/contract_validation.json
/home/aguilw/quantum-metal/.venv/bin/python -m pytest -q
```

These IDs already exist; choose a new ID for a new execution. Exact subprocess
commands, status/exit codes, timers, resource logs, config/mesh hashes and output
inventories are preserved in `smoke_tests.json`; raw artifacts remain under
`results/e2/<attempt>/`. The final attempt additionally records exact local
script/config and Palace-binary hashes at registration. Earlier attempts retain
their config hashes, command/log/output evidence and the documented adapter
correction; they are not presented as source-identical executions of the final adapter.

During final image review, `row.subtract` was found to refer to pandas' method,
not the boolean `subtract` column. That made the local plotting/manifest classifier
wrong and its signal-ownership checks vacuous. The classifier now uses
`row["subtract"]`, rejects empty signal sets and has an independent four-island
readback regression test. The external SQDMetal exporter already used keyed column
access, so this correction did not change its geometry/solver model. E2-09 supplies
the valid ownership evidence; earlier raw manifests/plots are retained as produced.

Each subprocess is bounded by one thread, 8 GiB address space, 600 s wall time,
and a 500 MiB file-size bound. Motif meshes are admitted before solving at
≤150k nodes/500k tetrahedra. Final runner also checks accumulated run disk use
against 500 MiB before and after PDE. No budget was increased during the task.

## Pilot data and interpretation

The final coarse motif energy-based Maxwell matrix has diagonals approximately
147.34, 147.13, 145.69 and 146.97 fF in [X0,D4,X1,D5] order. Useful mutual
magnitudes are about 3.969 and 3.848 fF. All entries, inverse C, charge-integral
comparison and small charge-basis diagnostics are in `electrical_diagnostics.json`.

The charge-basis forward calculation keeps the original EJ hypotheses and uses
the actual coarse C inverse. Isolated frequencies are about 4.891, 4.220, 5.022
and 4.341 GHz, with anharmonicities around −140 to −142 MHz. Cutoffs 10/14/18
were compared only for these small isolated spectra. These are not calibrated,
dressed multiqubit gate parameters; coupled dynamics was not run.

The energy/charge discrepancy cannot be fixed by a global multiplier or by
renaming mutual capacitance as ZZ. The next numerical task must inspect singular
edge integration, finite-element order and local refinement at unchanged geometry,
then domain sensitivity. The electrical target miss is diagnostic until those
uncertainties are resolved. It does not invalidate the ability to build/export
the motif, but it prevents adopting its current matrix for a gate-quality claim.

The two-sphere benchmark only checks its own electrostatic pipeline. It cannot
certify a complex thin-sheet transmon model. Statistical confidence intervals,
mesh stability and physical-model error are different quantities.

## Why E2 can close, and what follows

The selected local motif has explicit materials, node/terminal ownership, lengths,
heights, JJ convention, control interfaces, timeline, sweep definition and an
executed compatible export/solver path. No structural value needed to build
that motif is hidden. This meets E2's geometry-readiness criterion while retaining
the failed diagnostic target and unfinished convergence/gate checks.

Full BB8 routing, realistic control/readout loading, spectral selectivity and
physical channel transfer remain unvalidated. The explicit serial physical
variant is 5.88 µs/round, not the preserved 165 ns baseline. The full physical
comparison must use consistent timing/decoherence controls.

Start Part 3:

```bash
.venv-physics/bin/python scripts/run_e2_smoke.py motif --run-id P3-01-nominal-geometry
```

This creates a bounded nominal geometry/mesh export and solver dry-run. Proceed
with independent deterministic regeneration before expanding EM studies; do not
start geometry optimization or import additional work from the earlier repository.
