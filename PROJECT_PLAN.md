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

**Campaign II:** [leakage-transport and spacing readiness](docs/experiments/BB8_2026-11-24_leakage-transport/README.md).
Nominal anchored transport reproduces all six archived endpoints. The complete
fixed h12 motif fails all three gate goals; exact off-anchor risk is diagnostic
and sensitive to the declared live phases. Local microwave retuning passes the
held-out checks but CZ1 fails, so recalibrated motif execution was withheld.
Actual spacing remains open pending EM data and pointwise admission.

**November 24 pre-EM campaign:** [consolidated results and execution order](docs/experiments/BB8_2026-11-24_pre-em-campaign/README.md).
The two frozen decoders preserve the signed correlation contrast at all 60
reference-grid points. Nominal pipeline replay checks all six saved physical
endpoints and 288 rates. Archived same-geometry EM variations produce strong
fixed-control segment and first-CNOT sensitivity, without measuring the
alternative full-motif decoded rate. The new physical points still require
Dan's audited returns, target-host admission, downstream EM variation and
off-anchor leakage-coordinate validation. The literature comparison uses
[Di Bella v1](https://arxiv.org/pdf/2604.01040v1).

**Physical-spacing study registered, S0 executed:** the owner's instruction to
develop geometry→C(distance)→logical-risk transfer is implemented as
[E9S](docs/PART_9_PHYSICAL_SPACING_STUDY.md) on `research/part-9-spacing-study`.
The [readiness review](docs/reviews/E9S_2026-11-10_spacing-readiness/README.md)
records four analytic 80/100/120/160 µm candidates at fixed 2920×3000 µm chip,
unchanged stack/intended gap/overlap and fixed primary numerical exterior.
Independent rectangle-construction and inverse-C finite-difference tests pass;
the full suite is 137 PASS. S0 performs no mesh/PDE/dynamics/sampling work and
does not establish C(distance). Its source/output hashes are sealed. Full C(d)
must change local/intended terms as actually extracted, unlike the old E8
coefficient interpolation. Fixed controls are primary; recalibration is deferred.
An explicit working contrast budget and tested-point admission rule are recorded,
but capacitance precision and hardware safe distance remain null. S1 needs a
spacing-aware layered mesh adapter, complete waveform-dependency reproduction,
control-functionality review and a measured host/time/RSS/disk registration.
Both nominal full and no-parasitic gate aspirations currently fail. The final
E9 report remains a frozen earlier evidence cutoff, not a report of this campaign.

**Part 9 evidence synthesis delivered:** on `research/part-9-final-report`,
the [final package](docs/final/BB8_FINAL_2026-11-10/README.md) provides the report,
twelve-slide presentation, five figures, canonical data/claim tables and sealed
source inventory. [Delivery checks](docs/PART_9_FINAL_REPORT.md) include 133
passing tests, independent count/paired-statistic reconciliation, 75 local
links and an identical seven-product canonical rebuild in another directory.
The reporting/traceability scope is complete. Items 9.1–9.2 remain physically
unestablished: only one current-stack nominal matrix is accepted, no validated
C(distance) relation exists, and safe spacing/distance threshold are null.
No new physical or Monte Carlo campaign was run for this synthesis. E8V and
Part 9 are pending commit; the build records that worktree state explicitly.

**Frozen secondary-decoder comparison complete:** E8A is checkpointed as
`a546bc7`. On `research/part-8-decoder-comparison`,
[E8D/E8V](docs/reviews/NAVNIL_E8_DECODERS_2026-11-10/README.md) applies frozen
BP+OSD/BP+LSD to the exact same 2.6M records in 52 paired arms and evaluates both
over the existing coefficient grid. There are zero paired simultaneous-band
advantages and zero Holm-adjusted McNemar rejections. Exact finite-model
LSD-minus-OSD differences are tiny (-2.08e-5 to -2.40e-6 at reference grid
points), not an empirically resolved hardware improvement. Primary results,
physics, records, seeds, priors and flag-unaware decoder inputs are unchanged.
The native converter and DEM certify rank15 support (32768 valid sixteen-bit
words); all sixteen detectors are retained and no shot is removed. An initial
invalid-input native-LSD probe is preserved. Recovery certifies that off-support
Fourier completion cannot change any failure operator. Cumulative execution is
719.76 s/3600 s, ten/fourteen worker definitions, 130 tests passing; no new shots
or Hamiltonian propagation. This completes plan item 8.5 for the conditional
BB8 setup, without claiming an oracle/noise-aware or universal decoder ranking.

**First E8 coefficient grid complete:** E7 is checkpointed as `db32b19` on
`research/part-7-circuit-fault-integration`. On the new
`research/part-8-coupling-risk` branch,
[E8A](docs/reviews/NAVNIL_E8_2026-11-10/README.md) passes the registered
0/.25/.5/.75/1 cross-pair coefficient grid: nine new full-H references and six
validated endpoint configurations, with all controls/modes/shared nominal input
embedding/decoder fixed. All 120 time/basis decoded-rate checks pass; largest
variations are 3.23e-7 in time and 1.57e-7 in retained levels, versus 2e-4.
Independent audit recomputes 360 rates and checks fixed controls/preparation.
No factor-two point is observed; per-curve ratios to its own zero-coupling
counterpart span 0.9910--1.0216. Only 29/120 scale-versus-zero contrasts exceed
the predeclared 4e-4 floor and meet the working relative rule; 91 remain
sub-floor, including zero contrasts. Risk is not generally affine/monotonic in
the Hamiltonian coefficient. Active execution is 8919.18 s / 14400 s (2.48 h),
with 126 tests passing and no new Monte Carlo cohort. This is a counterfactual
fixed-control Hamiltonian study, not new EM, geometry-to-spacing evidence,
hardware calibration or a continuous threshold between sampled points.

**E7 closure audits complete:**
[E7C](docs/experiments/E7C_2026-11-10_closure-audit/note.md) passes all sixteen
flag sectors in twelve contexts, using 384 unit-trace pure/mixed state cases
and 192 full live-core operator checks. Random internal-wire permutations
preserve raw records, conversion, actual resets and conditional flagged data;
largest operator error is 1.33e-15. All 336 convex-channel mixture points obey
the fixed-decoder affine risk law, with maximum error 5.14e-16. Independent
readback also verifies eight full midpoint distributions and 196608 diagnostic
records. These diagnostics do not alter the original E7R 50000-shot cohorts or
intervals. The software parameter s is not physical coupling strength. The
fixed audit family closes in 301.17 active seconds of 3600, with 125 tests
passing; E7 is checkpointed as `db32b19` at its declared single-insertion scope.

**Completed Part 7 scoped integration and sampling:** Part 6 is committed as
`1d7565b` on `research/part-6-channel-validation`; the new work is on
`research/part-7-circuit-fault-integration`. The
[E7 report](docs/reviews/NAVNIL_E7_2026-11-10/README.md) records all twelve passing
coherent/flag-aware pilots and **52 arms x 50000 shots = 2.6 million decoded
shots**, with zero discarded leakage shots and the original BP+OSD settings.
Independent full-record/converter audits and exhaustive 2^18 outcome Fourier
calculations certify the conditional finite-model decoded rates. Cumulative
execution including recovery is 167.78 s / 7200 s; 41/48 worker definitions.
All Monte Carlo correlation-difference simultaneous bands include zero at this
cohort size; exact conditional model differences are reported separately.
Nominal finite-model risk ratios span 1.0273--1.0709 over registered physical
arms/hypotheses, not a spacing crossover or unique hardware prediction.

**Important E6W quantitative correction:** the independent E7 gate caught an
internal-record-wire identity mismatch when combining flag sectors. A leaked
measurement allocates extra wires; queries must be mapped by semantic
measurement index in each sector. The old E7 attempt and Part 6 commit remain
sealed. The [prospective recovery](docs/E7_RECORD_ALIGNMENT_RECOVERY.md)
recomputed all twelve references with the original Heisenberg method and the
correct mapping, without changing physical Choi blocks, matched marginals,
states, hypotheses, decoder, seeds or tolerances. Corrected event/CQ predictions
supersede E6W2's quantitative record-based tables. Source physical-process and
pair-marginal checks remain valid.

**Preceding scheduled-window loop (record predictions superseded as above):**
[E6W/E6W2](docs/reviews/NAVNIL_E6_WINDOW_2026-11-10/README.md) complete the frozen
three-round X/Z circuit-context test with measurements/resets at their actual
positions. Six saved physical references and twelve leakage/readout contexts
pass all declared local-flag observable comparisons, numerical variations and
resolved relative contrasts. Linear CPTP pair controls match complete output
pair states at insertion within 4.36e-16, independently checked on 296 physical
pair-input probes. Population-only reduction fails 36/72 cases; stronger
full-state coherence witnesses fail all twelve source/preparation checks.
Crucially, external leakage-response hypotheses change detector D2 by up to
1.978e-3 versus the 1e-3 budget. Status is therefore **conditional window-algebra
PASS, HYPOTHESIS SENSITIVE**, not calibrated hardware or unconditional full G6.
The dressed-coordinate completion and ideal external leakage extensions remain
explicit model assumptions. The loop uses 26.37 active seconds including the
preserved numerical codec failure and stable retry, within one hour and 24
cumulative definitions; no new Hamiltonian propagation is performed.

**Completed two-block transfer:** the owner-authorized eight-active-hour loop
completed via E6R2 and the prospectively registered
[E6R3 exact-control recovery](docs/reviews/NAVNIL_E6_TRANSFER_2026-11-09/README.md).
All six reference configurations and time/basis comparisons pass for the
declared ideal readout/reset/plus-preparation interface. The delivery-recommended
representation uses **20 shared intermediate data modes and five final levels
per data node**, with paired finite-reference bound 5.45e-6 and observed-reference
working bound 3.07e-5 versus 8e-5; zero resolved relative failures. The rank16/L5
aggregate-budget selection is retained separately; rank20 additionally meets the
configured initial input-compression target. Cumulative active execution is
**22281.27 s / 28800 s (6.19 h / 8 h)**, including failed/interrupted work and
the stricter input-budget audit. E6R2's 9000 s/job failure remains sealed; two
complete full-arm arrays were reused exactly. Exact pair factorization is used
only for the already disconnected control, with full-size same-split difference
5.49e-14 and Hamiltonian residual 1.91e-13. Equivalent, separately tested BLAS
contractions completed the analysis without changing trajectories or criteria.
**Full G6 remains open:** this is two motifs under explicit ideal boundary
hypotheses, not a physical scheduled BB8 window or a universal fault interface.

**Preceding reset/preparation pilot:**
[E6R](docs/experiments/E6R_2026-11-09_reset-transfer/note.md) constructs the shared
reachable data interface and completes a new 40 ns full-H driven pilot from the
reset/prepared domain. Reference rank 25 meets the 1e-6 input-compression bound;
model rank 20 meets 1e-5. Pilot isometry defect is 1.40e-12. A parent-controller
import failure after the sealed pilot is retained. A supplemental cost audit
corrects the time-step scaling in its forecast: 5.86 hours versus the registered
four-hour allowance. The full six-job family was **not admitted**; two-block
transfer and its convergence are **NOT TESTED**, not failed physical claims.
The loop closes with `PILOT_COST_LIMITATION`; full G6/E7 admission remains open.

**Latest E6 boundary/instrument update:** on `research/part-6-channel-validation`,
[E6B](docs/experiments/E6B_2026-11-09_readout-reset/note.md) preserves the inherited
surrogate's control-arm post-reset failures (up to 0.03118 trace distance).
[E6I](docs/experiments/E6I_2026-11-09_reset-instruments/note.md) constructs a
reference-derived terminal quantum-data/readout/loss instrument. L=4 passes the
absolute-only budget; L=5 is the smallest cutoff satisfying the existing
resolved-contrast criterion, with paired finite-reference bound 3.86e-6 and
observed-reference working margin 7.06e-5 versus 8e-5. Four portable instruments
retain data coherence and outcome-resolved loss. Reset escape from the original
input domain reaches 0.008616, blocking automatic round composition. These are
explicit theoretical boundary hypotheses, not hardware calibration. **Full G6
remains open.** See the [E6 review](docs/reviews/NAVNIL_E6_2026-11-09/README.md).

**Latest memory-loop update:** the
[ML loop](docs/experiments/ML_2026-11-09_coherent-memory-loop/note.md) and
[spectral successor](docs/experiments/SC_2026-11-09_spectral-closure/note.md)
completed inside the original shared six-active-hour / 24-job envelope.
Continuous three-block numerical references pass and show resolved population
return, invalidating absorbing computational-only leakage models. Targeted
second-CZ trials retain the confirmed CL parent. Snapshot ranks 64/128/256 and
spectral full-state reconstruction fail their declared criteria. The fixed
spectral candidates nevertheless reproduce **all registered instrumented BB8
endpoint contexts** within 2.92e-5 absolute event error, versus 1e-3, with zero
relative-contrast failures. Generic local-input relative tests retain five
failures. Only endpoint surrogates for the declared controls/readouts are
exported; no general state, hardware or unconditional full G6 claim is made.
See the [new Navnil review](docs/reviews/NAVNIL_ML_SC_2026-11-09/README.md).

**Latest bounded-loop update:**
[`VC_2026-11-08_frozen-controls`](docs/experiments/VC_2026-11-08_frozen-controls/note.md)
completed 24 jobs within four active hours. Frozen-reference and selected
full-sequence time/basis/isometry comparisons now pass their working thresholds.
Joint smooth controls improve full-arm overlap to 0.98984064 and average leakage
to 0.00293157 over 2030.735662 ns; functionality aspirations remain unmet.
The conditional local E6 Pauli screen fails at up to 0.086357 absolute outcome
discrepancy versus 0.001 tolerance. A coherent, input-dependent leakage reference
is retained for nominal single-pass measurements. **G6 is NOT PASSED**; actual
BB8 detector/logical, repeated-context and leakage-memory validation remains.
Historical G4/G5 decisions and accepted physics are preserved. See the
[Navnil follow-up](docs/reviews/NAVNIL_VC_2026-11-08/README.md).

**Latest Part 5 update (November 8):** the owner-directed autonomous pulse
calibration reached its registered 240-job ceiling. Full-arm two-CNOT overlap
improved from 0.027019 to 0.985702 after one common output-frame fit; average
leakage fell from 0.644729 to 0.00347956. Isolated rotations/CZs pass their
working aspirations and selected numerical comparisons. Full sequence
aspirations, time-step and isometry checks still fail; whole-map retained-level
confirmation is not run. Accepted physics and historical G4/G5 records remain
unchanged. See the [complete campaign report, selected controls and resource
benchmarks](docs/experiments/PC_2026-11-08_autonomous-calibration/note.md).
The [Navnil calibration follow-up](docs/reviews/NAVNIL_PC_2026-11-08/README.md)
summarizes the new experiments and requests advice on composition, frame/basis
interpretation and the next bounded study; reviewer response is pending.
The next bounded experiment should diagnose frozen-control full-map numerical
and composition/spectator/embedding effects; channel/QEC validation remains open.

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
**Current disposition (owner decision, November 8): the nominal h=2 um, p3
glass-stack solution is accepted as final for downstream modeling.** Use
[`data/em/bb8_glass_h2_p3_final.json`](data/em/bb8_glass_h2_p3_final.json).
Do not require further mesh/domain studies or h12/p3 accuracy to accept this
solution. Preserve all original failed/not-run criteria as historical numerical
evidence; this decision is not a retrospective convergence proof. Parts 5 and 6
still require Hamiltonian/dynamics and channel validation before scientific QEC.

**Historical status: numerical gates blocked.** The registered 12/8/5 µm and p=1/2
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

**Implementation update:** Part 5 now has a full multilevel charge Hamiltonian,
finite charge-drive/flux controls, flux-spectrum scan, coherent local schedule,
spectator/no-parasitic arms and explicit leakage accounting. The registered
[36-case experiment](docs/experiments/E5_2026-11-08_nominal-dynamics-02/note.md)
completed; isometry/static/charge-cutoff checks pass, while some endpoint-map
time-step and retained-level checks fail. The fixed 60 ns CZ / 20 ns zero-DRAG
rotation hypothesis also fails gate-functionality checks. **G5 remains OPEN**;
implementation completion is distinct from validated dynamics or gate performance.
**Historical initial-review direction:** the owner requested practical progress rather
than numerical perfection of a clearly poor pulse sequence. The
[Navnil review packet](docs/reviews/NAVNIL_E5_2026-11-08/README.md) documents the
original criteria, their rationale/limitations, all assumptions and measured
outcomes. Proposed next: use the current maps as exploratory evidence, review
the control/frame model, and perform a small isolated-operation pulse study;
confirm a promising candidate at an observable-justified numerical tolerance.
This was a prospective workflow proposal at that review, not a change to the
registered FAILs. The subsequent PC/VC records above document its execution and
the new local E6 findings. Reviewer response is pending. The original E5 maps
are not a validated E6 reduction and must not be injected into scientific QEC.

### Part 6 / E6 — Validate the reduced noise channel

**Owners:** both. **Dependencies:** E5 and E1 circuit context.

**Executed local development screen:** the bounded follow-up above provides a
numerically checked nominal reference, a coherent computational-return/erasure
instrument and exhaustive product-input local X/Z tests. Its simple Pauli
reduction is rejected. This is not full G6: retain coherence/state-dependent
leakage and validate representative BB8 observables, repeated physical contexts
and the declared range before scientific circuit-fault injection.

**Subsequent memory/context study:** ML/SC above validate the repeated numerical
reference and demonstrate a useful endpoint-only validity subrange. The
stronger state tests and wider generic relative tests remain failed, so the
success is restricted to the declared instrumented BB8 outputs. Unconditional
leakage readout/reset, other windows/controls, general round reuse and an
independent matched-marginal fault interface remain open before full G6/E7.

**Terminal boundary/instrument successor:** E6B/E6I above now test explicit
unconditional readout/reset families and validate a coherent, five-level
reference-derived terminal instrument for the initial 16D dressed input domain.
This is the delivered reduced-channel library for that restricted use. The
inherited generator's post-reset transfer failures, initial-domain nonclosure
and uncalibrated boundary hypotheses prevent arbitrary round reuse. The next
physical validation must define the actual preparation/reset interface and an
enlarged input-domain reference before repeated-round insertion. Context-specific
product POVMs match operational singles in their fixed product preparations;
they do not establish a universal process-level matched-marginal QEC control.

**Reset/preparation transfer successor:** E6R2/R3 above now supply the missing
two-motif comparison through an explicitly enlarged reachable data domain.
Both arms pass time/basis and coherent quantum-record comparisons, and the
rank20/L5 delivery additionally respects the configured input target. The old
E6R cost stop and E6R2 job-limit failure remain historical failures. The next
G6 target at that point was a correctly positioned representative BB8 scheduled
window plus an operationally matched independent process control. E6W above now
passes that conditional interface test. The remaining physical uncertainty is
the uncalibrated coordinate/readout codec and external leaked-input gate response;
arbitrary Hamiltonian reuse and hardware reset/calibration remain unestablished.
An E7 technical pilot must retain the registered leakage-response arms, the
coherent/flagged process and this exact tested insertion scope rather than
substituting a rejected Pauli reduction or claiming a unique hardware rate.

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

**Executed scoped pilot:** E7R now validates complete 32-record integration,
measurement conversion, all leakage sectors and the fixed baseline BP+OSD at
the tested first-window insertion. All twelve pilots pass and the fixed final
cohort completes. **G7 passes for that conditional single-window interface**;
this does not extend physical G6 or authorize arbitrary later-window injection.
The E7 cross-check also supersedes E6W2's cross-sector record predictions by
semantic measurement-index alignment, with all original evidence preserved.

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

**Separate decoder comparison executed:** E8V now supplies the frozen BP+LSD
secondary analysis on the identical primary cohorts and physical grid. Paired
confidence statements and multiplicity correction retain the unresolved/null
comparison. Both methods use the same baseline priors, so this is algorithm
choice under a common noise-model mismatch, not a measurement of the benefit of
an optimized physical-model-aware decoder. Native input support and spectral
off-support noninterference are explicitly certified; no detector is dropped.

**Exploratory nominal points available:** E7R provides exact finite-model
decoded rates and 50000-shot/arm estimates across 52 registered arms, preserving
all leakage-response hypotheses. Monte Carlo correlation differences remain
unresolved under the simultaneous bands. A confirmatory coupling/parameter grid
and geometry/spacing interpretation are not included in this nominal pilot.

**First registered coefficient grid executed:** E8A above now adds nine full-H
interior references to the reused zero/nominal endpoints, evaluating complete
and matched-independent processes over five coupling scales. Its conditional
numerical checks pass, with absent factor-two crossings explicitly retained.
This advances the finite-model parameter study; a physical geometry/spacing
mapping, broader parameter range or hardware logical-risk certificate is not
inferred from the coefficient grid.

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

**New prospective work:** [E9S physical-spacing protocol](docs/PART_9_PHYSICAL_SPACING_STUDY.md)
now implements registration and analytic preflight toward 9.1–9.2. Four
comparable polygon candidates pass S0 only; no matched-stack EM distance series,
downstream EM-precision certificate or engineering gate-function pass is implied.

**Executed status (November 10):** 9.3 delivered as an evidence-bounded report;
9.1 geometry–coupling transfer NOT ESTABLISHED, so the spatial translation in
9.2 is withheld. The machine-readable assessment keeps `safe_spacing_um=null`
and `distance_factor_two_threshold_um=null`. G9 report traceability passes for
the explicitly conditional claims; this does not close the outstanding physical
gates. See [package](docs/final/BB8_FINAL_2026-11-10/README.md) and
[verification scope](docs/PART_9_FINAL_REPORT.md).

9.1. Validate the geometry–coupling relation and intended-function constraints.
9.2. Translate to pL(s, overlap) only where justified, propagating numerical/model
uncertainty and avoiding unsupported inversion of nonmonotonic relations.
9.3. Prepare the report, presentation and reproducibility package with explicit
limits on coherent effects, leakage, timing, materials and transfer assumptions.

**Deliverables:** report and presentation; spacing guidance if supported.
**G9:** every conclusion has a traceable evidence chain. No threshold, universal
safe spacing or generalization beyond BB8 is claimed.

## 5. Immediate work order

**Current owner directive (November 8):** treat the completed h2/p3 solution as
the final nominal EM input. Mesh refinement and h12/p3 accuracy are no longer
prerequisites. The accepted matrix, terminal order, units and source hashes are
frozen in `data/em/bb8_glass_h2_p3_final.json`; see the run's
[`owner_acceptance.json`](docs/experiments/GF_2026-11-07_h2-p3-rs02/owner_acceptance.json).
Part 5's implementation and initial experiment are now recorded above. Continue
its numerical and control-method validation using this full matrix, retaining
relevant exchange and other couplings. Validate
dynamics/truncations and leakage, then Part 6's reduced channel before QEC
injection. Do not launch additional EM campaigns by default. Preserve the
historical convergence review rather than converting it into a certified error
claim. Keep compact evidence/configuration/source in Git and bulk mesh/fields
under ignored `results/`, with a separate backed-up archive.

The following paragraphs retain the **historical work order**, superseded where
it conflicts with the owner's final h2 acceptance above.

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

**November 7 workstation update:** the later owner-authorized
[workstation campaign](docs/experiments/GC_2026-11-07_workstation-02/note.md)
completed eight p2/p3 extractions, resolving the previously blocked exact h12
comparison. All solver/algebraic cases passed; the registered p3 non-increasing
h-change screen failed (14.55 then 33.95 Hz), so domain tests remained unrun.
The absolute conditional-phase envelope was 3.68e-5 rad. This preserves the
historical failure without interpreting it as proof of mathematical divergence;
observable-specific precision and domain dependence remain open.

The owner subsequently requested 0.5 um refinement. A
[new planar preflight](docs/experiments/GF_2026-11-07_h0p5-preflight/note.md)
forecast 685,234,900 p3 H1 DoF with the unchanged fine-band width and vertical
layers; no full 0.5 um extraction was attempted. The owner then selected 4 um.
The [new h4/p3 attempt](docs/experiments/GF_2026-11-07_h4-p3/note.md) passed its
geometry audit and started with 12,764,710 H1 DoF, six MPI ranks, fixed physical
and solver settings, and explicit host-memory monitoring. This is a separate
resource-feasibility and finite-difference diagnostic, not a retrospective
threshold change or automatic G4 admission. Its record retains completion or
failure and sends the requested generic ntfy status without personal details.
The h4/p3 attempt subsequently **failed with a kernel-confirmed global OOM kill**
at 08:04:20 local time on November 7, during matrix/multigrid assembly and before
any terminal solve. The software memory guard did not prevent the OOM; the
controller and notification watcher also exited. Failure evidence was recovered
and a generic ntfy failure notification was acknowledged after recovery. No h4
capacitance or convergence result exists, and no automatic retry was launched.
The owner then explicitly requested one micron coarser: **5 um**. After preserving
a setup-only failed launch, the
[new h5/p3 attempt](docs/experiments/GF_2026-11-07_h5-p3-02/note.md)
passed its geometry and configuration checks and started with 1,878,180 tetrahedra
and 8,582,770 H1 DoF. The worker now has its own kernel-enforced 42 GiB memory
cgroup with no swap; controller and notification watcher use separate services.
An isolated cgroup OOM integration check verified that the controller survives a
worker memory-limit kill. Physics and primary solver settings remain fixed;
completion is still uncertain and all outcomes are retained and notified.

**November 8 rs02 update:** the owner-requested
[h2/p3 extraction](docs/experiments/GF_2026-11-07_h2-p3-rs02/note.md)
completed all four terminal solves (151/151/150/150 iterations), with exit code 0
and passing geometry/algebraic checks. It used 44,450,560 H1 DoF and about
17 h 20 min; the owner removed the initial time cutoff without restarting the
solver. Fresh static-basis/cutoff checks pass. Compared with saved h12/p3,
maximum self/mutual C changes are 1.341%/4.450%, maximum unintended conditional
movement is 81.959 Hz (3.090e-5 rad over 60 ns), and maximum isolated f01 movement
is 16.876 MHz. The phase difference is within the existing 0.005 rad allocation,
but the historical mesh/order FAIL is preserved and G4 remains NOT ESTABLISHED.
The new h step is unequal and uses a different binary/dependency build without
a same-mesh bridge. Domain comparisons remain NOT RUN. Direct-flux self deficits
improved to about 5.1% but remain estimator disagreements. No successor PDE run
or downstream physical-QEC work was launched.

The capacitance accuracy and exchange-target miss remain unresolved. Do not
optimize geometry or claim gate quality before the relevant numerical gates pass.
Do not import further studies or artifacts from the earlier project; preserve
the software baseline and physical contract.

Use passed exit criteria rather than an arbitrary completion percentage. An
imported result, read-only verification, fresh rebuild and new sampling run are
different evidence levels and must stay separately labeled.
