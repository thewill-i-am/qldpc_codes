# BB8 pre-EM campaign — consolidated completion report

**Campaign:** `BB8_2026-11-24_pre-em-campaign` · **Submission:** December 8, 2026.  
**Branch:** `research/bb8-pre-em-campaign`, based on `d8136edbe9ed12d6c701e55ec09693433e2df3fb`.  
**Status:** nominal analysis reproduced, spacing pipeline prepared, spatial admission open.

## Executive summary

1. **Coupling question:** for the five registered counterfactual coefficients, BP+OSD and BP+LSD agree on all 60 full-minus-matched contrast signs. Each gives zero factor-two points among its 120 same-arm, same-context ratios. The sampled comparison does not establish decoder superiority.
2. **Nominal pipeline:** all six saved 100 µm physical endpoints and their fixed-frame maps were checked. Rebuilding the coherent interfaces and contracting the frozen decoders reproduces 288 arm rates to `2.78e-17`. Direct joint-distribution decoding cross-checks 96 rates to `4.03e-16`. Both nominal gate arms still miss the three functionality aspirations. The nominal result is diagnostic.
3. **Archived EM sensitivity:** between the same-geometry h12/p3 and h2/p3 archives, changes in local transition frequencies reach 16.88 MHz. A frozen first CNOT at one time/basis setting gives 49.45% mean correct dressed-basis output on h12, versus 99.85% in the archived h2 prefix. Both mesh and executable build changed. This establishes driven sensitivity at the prefix; the alternative full motif and its logical-risk sensitivity remain unmeasured.
4. **Spacing question:** not established. The 80/120/160 µm returns, corresponding EM comparisons, and pointwise validation are still required. The audit found an additional off-nominal leakage-coordinate transport issue that must be resolved before physical admission.
5. **Literature:** the comparison uses the supplied [Di Bella v1 PDF](https://arxiv.org/pdf/2604.01040v1). Di Bella already performed geometry-informed decoded simulations and layout optimization. The defensible BB8 distinction is the device-derived coherent/leakage-aware process and the preparation-specific matched pair control.

## Workstream dashboard and evidence

| Agent | Workstream | Disposition | Evidence |
|---|---|---|---|
| 0 | Coordination, scope, resources, integration | PASS for campaign packaging; no spatial admission | [Machine ledger](execution_ledger.json), [integration status](#integration-and-readiness) |
| 1 | Exact decoder comparison and numerical robustness | PASS on the registered E8V archive | [Report, X/Z curves and tables](decoder/README.md), [JSON](decoder/decoder_robustness.json) |
| 2 | C-to-risk pipeline and nominal certificate | PASS on nominal archive replay; CONDITIONAL for prospective execution | [CLI and restart](pipeline/README.md), [certificate](pipeline/nominal_frame_certificate.json), [benchmark](pipeline/frame_benchmark.json) |
| 3 | EM configuration sensitivity | PASS for static and bounded driven diagnostics; full-motif/decoded sensitivity NOT RUN | [16-matrix study](em_sensitivity/README.md), [registered h12 prefix](em_sensitivity/h12_full_h_followup/README.md) |
| 4 | Extended coupling | PASS static charging screen; propagation DEFERRED | [Registration and preflight](extended_coupling/note.md) |
| 5 | Independent scientific audit | CONDITIONAL PASS for the documented BB8 scope; Pauli FAIL and off-anchor transport unresolved | [Independent replay](audit/README.md), [pipeline adversarial audit](audit/followup_pipeline.md) |
| 6 | Di Bella and related literature | PASS for supplied v1 comparison | [Literature matrix](literature/README.md), [draft response](literature/PROFESSOR_RESPONSE.md) |
| 7 | Spacing contract and handoff | PASS for nominal/archive/template checks; physical comparison pending | [Dan's handoff](spacing/README.md), [examples](spacing/examples/), [spacing plot](spacing/spacing_results.svg) |

## Dependencies and execution ledger

```text
Frozen BB8 + ML 100 µm endpoints + corrected E7R/E7C + E8A/E8V
  ├─ saved joints/kernels + reachable decoder tables → dual-decoder recontraction
  ├─ waveform + endpoints + corrected continuation → nominal pipeline certificate
  ├─ original records/Choi/kernels and historical Pauli screens → independent audit
  └─ same-stack EM archives → static contrasts → 80 ns drive → bounded h12 prefix

Di Bella v1 + documented prior work → paper comparison and professor response
E9S geometry contract + handoff schema + nominal certificate → verified dry run
  → Dan's new audited C(d) + target-host forecast and grant → pointwise dynamics
  → fixed-frame/readout validation + matched controls + EM numerical comparisons
  → conditional decoded risk and tested-point decision

Optional: positive charging test → extended dynamics only in a separate allocation
```

E7R corrected semantic measurement-index alignment is authoritative for record
and detector quantities. E6W2's incompatible quantitative record exports are
historical; its physical Choi blocks and pair-marginal artifacts remain usable
as documented. E8V supersedes the failed E8D invalid-domain attempt. Same raw
records are used for the two decoders. The 65,536 allocated table entries are
not 65,536 native LSD predictions: both memories reach 32,768 words, all 16
input bits are retained, and the off-support completion has zero influence on
the decoded laws. The copied OSD off-support fill serves Fourier arithmetic only.

The seven agents wrote separate artifact paths on the campaign branch.
Coordinator integration added cross-workstream readback and a sealed export
bridge; the historical E7/E8 and nominal Palace packages remain authoritative.
The ledger summarizes executed work, while the [h12 registration](em_sensitivity/h12_full_h_followup/registration.json)
and [optional-grid registration](extended_coupling/registration.json) are the
respective write-once pre-execution records. Compact JSON/CSV, plots and code
are for distribution; raw archives and execution checkpoints are indexed under
ignored `results/` and are needed for full replay.

## What was actually executed

### Archive replay and engineering checks

- Exact decoder analysis recontracted **720** rates over twelve contexts,
  five coefficients, three numerical settings, two process arms and two
  decoders. Its independent direct joint-distribution check covers **96**
  nominal endpoint rates; maximum discrepancy `8.40e-15`. Replayed the same
  **2,600,000** records. All 52 simultaneous paired intervals contain zero, with
  zero Holm rejections. Neither frozen decoder uses leakage flags as inputs.
- The independent science audit separately reconverted those records,
  reconstructed **48** joint laws and the 720 rate expectations, checked
  complete matched pair marginals (worst defect `4.71e-16` in that audit),
  and reproduced both the obsolete and corrected semantic record behavior.
  These replays do not add to the sample size.
- Nominal pipeline replay checks full and no-parasitic reference/time/basis
  endpoints, including `V†W`, nominal frame phases, exact target, gate metrics,
  instruments and exact scoring. Four map/time/basis checks passed. Compact
  certificate records the input, code and local checkpoint hashes.
- The pipeline rejects malformed matrices and incomplete or mixed EM variants,
  normalizes the physical drive to the nominal charge matrix element, and
  freezes the carrier, master clock and output frame. A genuine new matrix
  changes the complete inverse, local modes and both intended couplings. The
  full/no-parasitic arms share the geometry-specific full-arm embedding;
  the matched-independent maps are rebuilt for each preparation and arm.
- An evaluated spacing handoff is derived from immutable endpoints and exact
  checkpoints, with primary BP+OSD rows and a both-decoder admission check.
  Incomplete margins remain unknown. End-to-end fixtures exercised malformed,
  partial, vetoed and valid schema cases. Those fixtures are not measurements
  of a new geometry. Recent adversarial regressions reject forged framed maps,
  wrong targets, altered phase offsets and nonmatching EM solver settings.

### New numerical work

| Work | Observed output | Runtime and peak memory |
|---|---|---|
| Decoder raw replay/recontraction | 720 rates; first implementation hit its 118 s cap, batched implementation completed | 35.79 s; 148 MiB RSS |
| Independent archived audit | Detector, raw record, control, Pauli and inference checks | 73 s; 208 MiB RSS |
| Latest nominal replay | Six saved endpoints, 288 arm rates, 96 direct joint rate checks | 46.7 s; 588 MiB RSS |
| Pipeline timing | Two 0.25 ns driven kernel timings | 5.3 s total; kernel microbenchmark |
| Archived static EM analysis | 16 same-stack matrices and 21 configuration contrasts | Compact static computation; see sensitivity package |
| Two-matrix driven check | 80 ns D4 rotation at three numerical settings; common drive/frame | 84.34 s; 112,400 KiB RSS |
| Archived h12 physical follow-up | One first-CNOT prefix, L9/N22, dt=.0125 ns; seven isometry checkpoints | 221.90 s; 229,444 KiB RSS; 4 GiB AS cap |
| Extended coefficients 1.25, 1.5, 2.0 | Positive-definite charging matrices; no driven endpoints | 7.95 s static preflight |

The complete integrated software suite passed **194 tests** in 54.75 s. The
[compact export seal](EXPORT_MANIFEST.json) covers the package, its scripts,
tests, input schema and identified authoritative sources. From the repository
root, run `python scripts/verify_bb8_pre_em_campaign.py` to verify it with no
bulk payloads. The earlier final report independently still verifies.

Execution used single numerical threads. Measured h12 primitive timing forecast
1,596 s for the complete motif, exceeding the 1,200 s active cap; the registered
fallback admitted only the prefix. The sole h12 attempt completed. This new
prefix measured a 50.40 percentage-point drop in the phase-insensitive basis
target metric; average/worst leakage moved from 0.105%/0.344% to 1.684%/6.679%.
The 39.60% vs 7.03% prefix overlap is in the common **prefix** frame before the
following corrections, and is not the nominal 98.98% full-motif overlap.
Build differences prevent a mesh-only attribution. Static changes, segment
response and a single-reference prefix cannot supply a logical EM margin.
There were zero new Palace jobs and zero new Monte Carlo shots.

## Scientific decisions and failed criteria

- **Frozen-code result.** BB `[[8,2,2]]`, eight data/eight ancillas, three rounds,
  32 check–data edges per round, one physical insertion (8→4 and 9→5 in the
  first layer). The comparator uses SI1000 p=.001 and BP+OSD product-sum,
  80 iterations, parallel OSD_0. BP+LSD uses the archived LSD_0 constructor
  and the same priors. The event is either of two logical predictions wrong.
- **Logical effect and decoder robustness.** Own-zero ratios are
  `0.990992–1.021549` (OSD) and `0.990996–1.021553` (LSD). At the nominal
  endpoint the full-minus-matched contrast is positive for every X context and
  negative for every Z context with both decoders. Differences between decoder
  rates (`−2.0771e-5` to `−2.4027e-6`) are below the `4e-4` contrast floor.
  Agreement under these common priors is not robustness to all decoders: the
  [oracle-law diagnostic](audit/followup_pipeline.md#decoder-mismatch-and-the-pauli-20-rule)
  changes the magnitude of some contrasts and is not a registered common decoder.
- **Pauli validation: FAIL.** Prescribed comparisons include product-state
  preparations, detector and logical events, explicit loss, `1e-3` absolute
  event discrepancy, a separate `2e-4` dynamics budget and a 20% relative
  prediction error on resolved coherent contrasts (historical strict
  `|Δ|>4e-4` screen). A relative test compares the predicted signed contrast
  with the coherent reference, in addition to armwise absolute event error.
  The local full-arm Pauli maximum is **0.0863570** and the BB8-context Pauli
  maximum is **0.00978402**, above the absolute guard. This justifies the
  scoped coherent/flag representation; numerical resolution does not cure a
  bad model reduction. The [audit](audit/README.md#5-pauli-criteria-and-preserved-failures)
  records the exact error frame, observables and counterexamples.
- **Gate functionality: FAIL at 100 µm.** The nominal full arm has
  98.97748% overlap, 0.29733% average leakage, 1.25405% worst leakage. Removal
  of cross terms gives 98.98531%, 0.20587%, 0.86047%. Both miss ≥99% overlap
  and ≤0.1% average/worst leakage. That does not invalidate the recorded
  conditional risk computation; it blocks an admitted engineering point.
- **Electrostatic and spatial precision: unestablished.** Historical G4 was
  not passed. The owner-selected nominal remains the input. A real C(d)
  series and downstream numerical comparisons are needed for a spacing claim.
- **Off-anchor interface: unresolved.** The independent toy test finds a
  possible flag relabeling under a tiny rank-one completion perturbation even
  with isometry/CP/TP checks. The closed nominal replay does not validate
  geometric transport of the complement. New matrix outputs remain diagnostic
  until a common continuous completion or a registered sensitivity assessment
  validates the needed flagged states and risk contrasts pointwise. Hardware
  readout, leakage response, physical-duration decoherence and later-window
  reuse likewise remain outside the demonstrated scope.

Exact finite-model probabilities remove shot noise, not discretization or
physical-model uncertainty. Numerical time/basis/EM variation and leakage
hypothesis envelopes are not statistical confidence intervals. Removing
Hamiltonian cross terms, matching pair marginals, changing decoder, changing
the EM extraction and changing geometry are distinct interventions.

## Integration and readiness

Start with [the handoff spec](spacing/README.md) and [the CLI workflow](pipeline/README.md).
The `--propagate`/`--evaluate` path is implemented and exercised with bounded
fixtures; it has not run with a genuine 80/120/160 µm matrix. The nominal
certificate reuses the accepted h2/p3 solve and saved dynamics. No mandatory
fresh h2/p3 Palace reproduction is required. Independent sensitivity variants
do not replace the accepted nominal point.

**For each new return:**

1. Read the [Dan template](spacing/examples/) and verify the actual native
   solver/mesh audit, stack, fixed chip, terminal map/order, signed F units,
   voltage-normalized energy C and matrix inverse. Seal the raw input. Run
   `--dry-run --matrix PATH`; an unavailable or failed extraction stays missing.
2. Cost the registered numerical roles on the target host and allocate compute
   by exact case/arm/role with the immutable grant, limits and attempt ledger.
   The nominal replay provides software validation, not a full-job forecast.
3. Run the two fixed physical arms on reference/time/basis settings, reuse
   verified checkpoints and stop on failed numerical or interface guards.
   Assess gate feasibility early. A separately registered recalibrated family,
   if used, has its own outcomes and cannot replace the fixed-control results.
4. Compute exact decoded risks under both decoders and all six hypotheses for
   each basis. Validate the off-anchor flag convention and matching before
   admitting interpreted results. Add actual comparable EM variants and
   propagate their downstream effects before precision-qualified decisions.
5. Export/run the renderer. Report signed full-minus-matched and each separate
   comparison. Spatial factor-two uses same-d physical no-parasitic for that
   contrast, with own-100 and ideal SI1000 as separately labeled references.
   Incomplete or threshold-straddling margins remain unresolved. No inference
   between sampled points or monotonic guarantee follows.

**Estimate.** A new primary matrix has at most six initial full-H jobs (two arms
times three settings); three primary returns give 18 before reuse or early
stopping. As planning context only, historical E8A workers took **998–3098 s**
each, suggesting **about 1.7–5.2 serial worker-hours per primary** or **5–15.5
serial worker-hours for three** at similar per-job costs. New dressed embeddings
and stationary-tail eligibility can change those times. The observed single-prefix
time does not predict the remainder. EM numerical variants can add six full-H
jobs per matrix; the prospective E9S ceiling includes failed attempts and is not
a resource grant. Exact readback is substantially cheaper than propagation; the
nominal end-to-end archive replay took under a minute. Full h12 completion may
reuse the saved prefix for the same numerical role, but independent time/basis
references require complete traversal. It is lower priority than qualifying
actual returns and closing off-anchor leakage transport.

## Answer to the two research questions

**Q1 — logical failure versus correlated coupling:** answered for the declared
finite, fixed-control BB8 coefficient grid and matched pair process. Within
that grid, the decoder swap preserves signed effects and the absence of an
observed factor-two point. It neither establishes monotonicity nor implies a
universal correlation effect.

**Q2 — a spacing-dependent crossover:** still open. The monitored x-axis in
E8 is a coefficient, not a physical distance. No admissible spacing, physical
crossover or safe separation has been found. The pipeline and handoff reduce
turnaround after Dan's matrices arrive; they do not substitute for those matrices
or their scientific admission checks.
