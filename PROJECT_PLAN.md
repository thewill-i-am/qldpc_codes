# Hierarchical Research Plan — BB [[8,2,2]] Only

**William Aguilar Calvo and Dan Fiumara · ECSE 6969**

**Scope revision:** November 6, 2026, following the project owner's instruction.

## 1. Study scope and governing sources

This project studies **only the reduced BB/generalized-bicycle [[8,2,2]] code**,
using its exactly equivalent 2×2 periodic toric construction. The eight encoded
data carriers must not be confused with the total circuit size: the reference
syndrome circuit uses **8 data qubits and 8 check ancillas**. Additional physical
couplers, if chosen, do not change the code parameters.

The research question is: how does geometry-induced correlated coupling affect
BB8 logical memory failure, compared with a fixed baseline and a matched-marginal
independent control? Spacing guidance is conditional on physical-model validation.

### Sources and precedence

1. The owner's current instruction fixes the code to **[[8,2,2]] only**.
2. `C:\Users\aguilw\Downloads\Progress_Check_William_Dan (1).pdf` provides
   the physical-model, channel-validation, QEC-control and statistical methodology.
3. The earlier repository supplies only the corrected BB8 software baseline and
   its reproduction records. No additional material is authorized for import.
   Its corrected baseline is identified in
   [Part 1](docs/PART_1_BB8_BASELINE.md).

**Explicit amendment to the PDF:** its larger-code published-benchmark
reproduction requirement is removed from this project's deliverables and exit
criteria. Bravyi et al. remains background literature, not a reproduction claim
or prerequisite. No larger BB code or cross-code generalization is in scope.
The BB8/Tomita–Svore model remains a documented transfer to this reduced code;
it is not presented as reproduction of the larger Nature benchmarks.

This plan supersedes `PLAN_DEL_PROYECTO.md`. All active documentation, experiment
notes, plot labels and user-facing project text are written in English.

## 2. Current state: distinguish this project from prior work

| Component | This repository | Earlier repository |
|---|---|---|
| BB8 matrices and exact distance | Verified | Corrected baseline available; exact matrix identity checked here. |
| Canonical logical operators | Preserved and independently rebuilt | Matrix/logical certificates match the reference. |
| Four-layer syndrome schedule | Integrated and validated | 32 interactions, four disjoint eight-pair layers. |
| Memory circuits and detector models | Rebuilt twice with exact hash matches | X/Z memory and descriptive control retained. |
| Baseline Monte Carlo | Six fresh 20,000-shot runs complete | All failure counts exactly match the historical same-seed runs. |
| Geometry | Two-transmon tooling prototype | Earlier geometry/EM studies were not imported and are outside reuse scope. |
| Physical channel and logical effect | Not validated | Prior local results do not automatically establish a transferable BB8 channel. |

**Current milestone:** Part 1 / G1 is complete as a software-baseline milestone:
minimal snapshot preserved, requested venv qualified, two independent builds
matched, 120,000 shots executed, and 13/13 local checks passed. See
[the completed local record](docs/experiments/P1_2026-11-06_bb8-baseline-reproduction/note.md).
Physical realization and physical-to-logical validation remain later milestones.

**E2 update:** the local physical contract is now `READY_FOR_GEOMETRY`; see
[`docs/HARDWARE_CONTRACT.md`](docs/HARDWARE_CONTRACT.md). Public references,
actual database rows and bounded solver checks support geometry readiness only.
Coarse EM numerical diagnostics and an electrical design-target miss are retained;
EM convergence and gate/channel/physical-QEC validation remain open.

**E3 update:** local G3 passed in
[`E3_2026-11-06_deterministic-motif`](docs/experiments/E3_2026-11-06_deterministic-motif/note.md):
four spacings × two independent builds, 552 passing registered checks, identical
geometry/maps/configuration and raw meshes for every repeat pair. This closes
deterministic local geometry, not EM accuracy or electrical functionality.

**E4 update:** the bounded investigation executed 13 solver cases successfully,
but **G4 has not passed**. Independent P1, linear-solver and static-basis checks
pass; mesh/order and domain numerical gates fail. See the
[E4 record](docs/experiments/E4_2026-11-06_bounded-convergence/note.md).
Spacing contrast and E5 onward remain blocked by numerical admission.

**Single-pilot update:** the authorized fixed-mesh p=3 experiment completed
successfully and improved cross-method agreement/cost against the finest saved
p=2 comparator. Its 0.0352 rad interaction disagreement still exceeds the
0.005 rad allocation; it does not close G4. See
[the pilot report](docs/experiments/E4P3_2026-11-06_fixed-mesh-pilot/note.md).
The numerical loop stopped after the one authorized solve.

**Later authorized adaptive study:** three evidence-driven cycles/configurations
produced spatial localization, one native AMR refinement and the reserved
cross-order confirmation. G4 remains NOT PASSED. Exit is
**METHOD_OR_MODEL_REVIEW**, with a proposed (not applied) clarification of physical
enclosure versus numerical truncation; see
[the integrated record](docs/experiments/E4A_2026-11-06_adaptive-investigation/note.md).

## 3. Dependency hierarchy

```text
Part 0 / E0: Scope, conventions and experiment contract
 ├── Part 1 / E1: Adopt and reproduce the corrected BB8 baseline ──────┐
 │    ├── code, logical operators and shared IDs                     │
 │    └── schedule, memory circuits, baseline noise and decoder      │
 └── Part 2 / E2: Physical realization contract ← E1 connectivity     │
       └── Part 3 / E3: Deterministic geometry and provenance         │
            └── Part 4 / E4: Converged capacitance extraction         │
                 └── Part 5 / E5: Hamiltonian and dynamics ← E1 ─────┤
                      └── Part 6 / E6: Reduced-channel validation    │
                           └── Part 7 / E7: Circuit injection ←─────┘
                                └── Part 8 / E8: Logical-rate study
                                     └── Part 9 / E9: Spacing/report
```

Physical-contract drafting can run alongside Part 1. Final geometry needs fixed
connectivity; scheduled dynamics needs fixed operation ordering and timing.
Scientific correlated-noise sampling requires both the reproduced baseline and
an appropriately validated channel. Preparatory code does not close those gates.

## 4. Parts, deliverables and exit criteria

### Part 0 / E0 — Freeze the BB8 study contract

**Owners:** both. **Input:** amended scope and corrected BB8 reference.

0.1. Record the code, qubit/check IDs, logical-observable convention and memory
bases. Use the historical three-round X-memory experiment as the initial
reproduction target; distinguish Z-memory circuit validation from X-memory sampling.

0.2. Define pL as any measured logical-observable prediction failure per complete
memory experiment. Document initial/final boundaries and separately labeled
per-observable or alternative-round results.

0.3. Record fixed variables, varied parameters, units and provenance. Distinguish
capacitance, angular coupling λ or ω, duration and Pauli probability q.

0.4. Define the statistical design: control arms, precision objective, stopping
rule and crossover interpretation. Freeze final confirmatory settings before
collecting the corresponding results.

**Deliverables:** `docs/STUDY_CONTRACT.md` and `configs/bb8_baseline.json` are in place.
**G0:** scope and conventions are explicit; unresolved downstream choices have
owners and are resolved before use. The BB8-only scope is already fixed.

### Part 1 / E1 — Reuse and reproduce the corrected BB8 baseline

**Owner:** Dan; joint review. **Dependency:** relevant E0 conventions.
**Branch:** `research/part-1-bb8-baseline`.

1.1. Identify the corrected reference and preserve its provenance. **Read-only
audit completed:** see [the detailed reuse and acceptance plan](docs/PART_1_BB8_BASELINE.md).

1.2. Import a minimal, byte-preserved baseline snapshot with checksums. Keep its
historical results separate from newly executed results. Resolve historical
versus current validator source versions before claiming an exact source replay.
**Completed:** 33 baseline-only files preserved; the historical validator is
excluded and replaced with explicitly registered local checks.

1.3. Qualify builders and decoders in the requested environment. The current
starter depends on NumPy 1.26.4; the historical record used NumPy 2.3.3 and
qLDPC 0.3.3. Compatibility must be checked before selecting an adaptation.
**Completed:** unchanged builders/decoders run successfully with NumPy 1.26.4;
no package changes or source adaptations were needed.

1.4. Integrate code/logicals, shared IDs, four-layer schedule and X/Z memory
circuits. Rebuild and compare manifests/DEMs; verify 24 single-data Pauli
syndrome cases and the complete baseline-noise location inventory.

1.5. Reproduce the registered X-memory SI1000/BP+OSD baseline with frozen
effective settings, counts, seeds and confidence intervals. Treat BP+LSD and
generic depolarizing results as separately labeled secondary/descriptive arms.

**Deliverables:** adopted baseline snapshot, executable local interface,
environment report, rebuild evidence, registered reproduction record.
**G1:** local circuit/decoder checks pass and a justified, predeclared statistical
reproduction criterion is met. Historical passing checks alone do not close G1.
**Status: PASS**, supported by two local builds and six fresh sampling repeats.

### Part 2 / E2 — Specify a concrete physical realization

**Owner:** William, with Dan's schedule interface. **Dependencies:** E0 and E1 graph;
fixed schedule/timing before final temporal-model approval.

2.1. Choose the physical realization of each check–data interaction: native gate,
coupler/bus structure and its connection to the abstract operation.
2.2. Define materials, substrate, layers, grounds, terminals, junctions and boundaries.
2.3. Declare frequencies, anharmonicities, pulses, operation durations and allowed
recalibration. Define the intended functionality that must survive geometry changes.
2.4. Define spacing/overlap measurements and choose the first representative motif.

**Deliverables:** `docs/HARDWARE_CONTRACT.md`, `configs/hardware.yaml`,
`docs/E2_RESEARCH_NOTES.md`, revision-pinned records in `data/`, and the
executed E2 smoke record. **Status: READY_FOR_GEOMETRY (local motif).**
**G2:** a complete simulation-ready realization with explicit assumptions and
units. The historical 165 ns round is a simulation setting, not measured BB8 hardware.

### Part 3 / E3 — Generate deterministic BB8 geometry

**Owner:** William. **Dependencies:** E2 and fixed E1 connectivity.

3.1. Link all physical objects and intended interactions to shared BB8 IDs.
3.2. Select a local motif with documented environment and boundary approximations.
3.3. Generate nominal and varied spacing/overlap cases at fixed connectivity;
check shorts, collisions and preservation of intended interactions.
3.4. Export geometry and terminal definitions suitable for volume meshing.

**Deliverables:** geometry manifest, ID map, export and reproducibility evidence.
**G3:** deterministic regeneration and unambiguous physical connectivity.
Local-motif scope must remain distinct from full-device physical validation.
**Status: COMPLETE / local G3 PASS.** The registered protocol is
`docs/PART_3_GEOMETRY.md`; exact E4 input paths/hashes are in the completed
record's `e4_handoff.json`.

### Part 4 / E4 — Extract and converge capacitances

**Owner:** William. **Dependency:** E3.

4.1. Locate and verify Palace; qualify a simple electrostatic reference case.
4.2. Generate material-aware volume meshes and explicit terminal/reference boundaries.
4.3. Extract Maxwell capacitance matrices; validate order, units, symmetry,
sign conventions, energy and reference treatment.
4.4. Establish mesh and domain convergence separately using predeclared tolerances.
4.5. Evaluate a small controlled set of geometries, retaining intended as well
as unintended coupling information.

**Deliverables:** meshes, configurations, logs, matrices and convergence tables.
**G4:** geometry-dependent effects are resolved against numerical uncertainty.
Solver convergence alone is not mesh/domain convergence.
**Status: OPEN / numerical gates BLOCKED.** The registered 12/8/5 µm and p=1/2
campaign completed within budget; no resource/runtime failure explains the gate
miss. The independent implementation localizes the charge/energy discrepancy to
the direct normal-field versus variational-charge estimates. Further fixed-geometry
order/edge-resolution work is required; do not optimize geometry to hide the error.

### Part 5 / E5 — Construct the Hamiltonian and scheduled dynamics

**Owner:** William. **Dependencies:** E2, E4 and E1 schedule.

5.1. Declare the circuit Hamiltonian, junction parameters, truncations and controls.
5.2. Derive relevant interaction terms from the circuit; retain ZZ only where
justified and do not discard significant exchange or other mechanisms.
5.3. Simulate the actual operation context and a no-parasitic control; define
error relative to the intended evolution.
5.4. Check basis/time-step convergence, limiting cases and leakage where modeled.

**Deliverables:** Hamiltonian specification, reproducible dynamics and channels
indexed by physical motif and schedule location.
**G5:** validated C → H → evolution mapping. Static capacitance is not a fault probability.

### Part 6 / E6 — Validate the reduced noise channel

**Owners:** both. **Dependencies:** E5 and E1 circuit context.

6.1. Specify reduction, retained mechanisms and omitted coherent/leakage effects.
6.2. Predeclare observables, tolerance and parameter range, including detector
singles/pairs and selected logical events in a tractable representative context.
6.3. Compare coherent dynamics and the reduced channel across relevant repeated
operations, coupling strengths and durations.
6.4. Retain failures and restrict the model to its demonstrated validity range.

**Deliverables:** reduced-channel library and validation report.
**G6:** declared observables agree within tolerance in the intended study range.
For isolated H/ℏ = ωZZ ZZ/2, qZZ = sin²(ωZZ t/2) is a twirling identity,
not evidence of repeated-cycle equivalence.

### Part 7 / E7 — Integrate physics-derived circuit faults

**Owner:** Dan; physical review by William. **Dependencies:** G1 and G6.

7.1. Map each fault to qubits, round, layer and exact Stim insertion position.
7.2. Build baseline, correlated and matched-marginal independent arms with the
same code, schedule and baseline noise. Verify composed marginal probabilities
when mechanisms overlap.
7.3. Check detector/logical signatures, multi-detector events, zero-coupling
recovery and absence of double-counted noise.
7.4. Run an integration pilot and freeze the confirmatory protocol.

**Deliverables:** circuit variants, provenance map and integration checks.
**G7:** known signatures are correct and removing the added channel recovers the baseline.

### Part 8 / E8 — Estimate logical risk and compare decoders

**Owners:** Dan and joint analysis. **Dependency:** G7.

8.1. Freeze the validated coupling grid, rounds, BP+OSD configuration, assumed
noise knowledge, stopping rule and statistical methods.
8.2. Record failures, shots, seeds, pL values and pL(λ)/pL(0) for the control arms.
8.3. Report 95% uncertainty for rates and ratios, handling a shared baseline,
zero observed failures and multiple-point searches explicitly.
8.4. Evaluate pL(λ) ≥ 2pL(0) only with supporting statistical evidence; report
unobserved or unresolved crossovers honestly.
8.5. Compare BP+LSD separately on the same BB8 study; distinguish correlation
effects from decoder-model mismatch.

**Deliverables:** canonical result tables, uncertainty plots and decoder comparison.
**G8:** reproducible, statistically supported conclusions inside the validated range.

### Part 9 / E9 — Spacing interpretation and final report

**Owners:** both. **Dependencies:** E4–E6 and E8.

9.1. Validate the geometry–coupling relation and intended-function constraints.
9.2. Translate to pL(s, overlap) only where justified, propagating numerical/model
uncertainty and avoiding unsupported inversion of nonmonotonic relations.
9.3. Prepare the report, presentation and reproducibility package with explicit
limits on coherent effects, leakage, timing, materials and transfer assumptions.

**Deliverables:** report and presentation; spacing guidance if supported.
**G9:** every conclusion has a traceable evidence chain. No threshold, universal
safe spacing or generalization beyond BB8 is claimed.

## 5. Immediate work order

Parts 1, local E2 readiness and local E3 deterministic geometry are complete.
Part 4's first bounded campaign is finished with failed numerical gates. Remain
in E4. The one authorized fixed-mesh higher-order pilot is now complete and
retained as a provisional method candidate. Do not automatically extend mesh/order
studies. The later authorized adaptive investigation also remains numerically
blocked and identifies a boundary-target interpretation requiring review.
The next prioritized action is a focused review of the
[compact saved-evidence packet](docs/reviews/E4R_2026-11-06_precision-and-sensitivity/README.md):
justify G4's precision against the downstream scientific observable, use the signed
capacitance-entry attribution to select a cost-justified method, and resolve the
physical-versus-artificial boundary target. The existing 13.263 kHz allowance has
a documented pilot-budget origin but no demonstrated downstream necessity yet.
Any methodological revision and confirmation must be prospective, preserving all
current G4 failures. Expert response is pending; no automatic new solve follows.
The owner subsequently selected a [glass-covered top-ground variant](docs/models/GLASS_TOP_GROUND_V1.md):
2.2 um glass, an explicit epsilon_r=4.0 generic-glass assumption, and a 1 mm buffer
from the nominal clearance openings (2.92 x 3.00 mm footprint). This specifies the
new upper stack, and the owner confirmed bare silicon exposed to vacuum below it.
The [layered geometry implementation](docs/experiments/GG_2026-11-06_layered-geometry/note.md)
now passes 74 serialized-mesh checks and Palace configuration validation. Its
explicit vacuum exterior ends at numerical V=0 faces 1 mm beyond the stack; this
is a finite-domain approximation whose influence remains untested. The next
implementation check, one bounded EM pilot, has now been attempted. Three primary
terminal solves converged, but the 600 s cap stopped the auxiliary error-estimation
sequence before the fourth terminal and full matrix export. See the
[RESOURCE_LIMIT record](docs/experiments/GEM_2026-11-06_glass-pilot/note.md).
The owner explicitly raised the solver cap to one hour. An otherwise identical
[restart](docs/experiments/GEM_2026-11-06_glass-1h/note.md) completed in 17 min 46 s,
producing the full capacitance matrix and passing all ten algebraic checks. The
original timeout remains preserved; the authorized time amendment supersedes the
old cumulative-time restriction for this retry, with historical costs retained.
No mesh scan or preconditioner change was needed for completion. Numerical-accuracy
and scientific-precision review remain open; direct-flux self estimates differ from
energy estimates by about 18.7%. The frozen vacuum-box
contract and old E4 records remain the provenance of the completed experiments.

The requested [glass-stack convergence study](docs/experiments/GC_2026-11-06_glass-convergence/note.md)
has now completed six new configurations. Linear and static-basis checks pass.
The absolute conditional-phase allocation is satisfied on the tested differences,
but non-increasing h changes are not: 38.7 then 88.2 Hz. Self/mutual C still move
by up to 1.61%/5.93% on the last h step, with larger p1/p2 matrix differences.
The mesh/order gate is FAIL and conditional domain comparisons remain NOT RUN.
The next methodological decision is an observable-justified precision target and
a bounded nested/local in-plane test; no automatic mesh extension follows.
The subsequently requested [controlled h12 glass p2/p3 diagnostic](docs/experiments/GP3_2026-11-06_exact-h12-admission/note.md)
was checked against the same per-case limits. Exact-mesh H1 p3 dimension is
2,269,540, above the 800,000 guard, so admission is blocked and no p3 solve was
launched. This separate diagnostic changes none of the registered GC gate results;
the requested p2/p3 observable comparisons remain unresolved.
The capacitance accuracy and exchange-target miss remain unresolved. Do not
optimize geometry or claim gate quality before the relevant numerical gates pass.
Do not import further studies or artifacts from the earlier project; preserve
the software baseline and physical contract.

Use passed exit criteria rather than an arbitrary completion percentage. An
imported result, read-only verification, fresh rebuild and new sampling run are
different evidence levels and must stay separately labeled.
