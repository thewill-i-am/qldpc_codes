# Navnil: Leakage Return, Failed State Models and a Restricted BB8 Endpoint Predictor

- **For:** Navnil; reviewer response pending.
- **Runs:** `ML_2026-11-09_coherent-memory-loop` and `SC_2026-11-09_spectral-closure`.
- **Scope:** BB [[8,2,2]], accepted four-transmon nominal coherent model.
- **Previous review:** [VC dynamics/channel follow-up](../NAVNIL_VC_2026-11-08/README.md).

## Executive conclusion

We ran the diagnostic/calibration/repeated-dynamics loop. The main new evidence
is that leakage can return, so an absorbing computational-only model is
inadequate. Snapshot-only reductions fail even when their training endpoints
are well covered. A spectral/operator-enriched predictor also fails full-state
reconstruction, but its **fixed endpoint predictions pass all registered BB8
instrumented contexts**, with maximum event discrepancy **2.92e-5** against
**1e-3** tolerance and zero relative-contrast failures.

This is a restricted output-prediction result. We preserve full-state failures
and five broader local-input relative failures. We are not declaring a general
state simulator, unconditional hardware channel or full G6 valid.

## 1. What was held fixed?

Accepted geometry/materials, C/inverse C, EJ, CJ_total=0, the SQUID flux law and
the complete multilevel charge Hamiltonian remain unchanged. The confirmed
first-CZ CL reference is reused read-only. Its single-block full-arm overlap is
98.9775%, average leakage 0.2973% and worst leakage 1.2541%. Physical aspirations
remain unmet. New second-CZ local trials did not improve the guarded objective,
so no new waveform was promoted.

The control removes only cross-pair interaction coefficients, retaining the
same physical pulses, clock, frames, ideal target and full-arm dressed input
embedding. It remains a Hamiltonian control, not independent matched-marginal
noise or a different EM extraction.

## 2. What appears to be failing?

Valid CP counterfactuals separate two effects without discarding leakage:

- Removing polar-unitary coherence while preserving exact attenuation changes
  some local probabilities by **7.70 percentage points**.
- Uniformizing loss while keeping coherence changes some by **0.91 points**.
- These are non-additive diagnostics with different worst inputs.

First-cycle outside-subspace populations are largest on X1 and rise across the
second CZ, motivating the new targeted trials. Isolated-idle level labels are
not unique causal transitions; intentional CZ excursions remain distinguished
from final leakage.

## 3. Repeated evolution: memory really matters

Three physical blocks are propagated continuously, with complete multilevel
state, fixed absolute RF origin, pulse-centered detuning and accumulated
software frames. There is no intermediate projection/reset or norm repair.
First-cycle maps reproduce the prior reference within 9.4e-12. All endpoint
time/basis/isometry checks pass their unchanged working criteria; largest map
differences are 3.14e-5 in time and 1.57e-5 in retained level.

Full-arm average leakage rises from **0.297% to 1.007%** over three blocks,
with worst leakage reaching **7.048%**. Yet some normalized initial states
recover computational population: a block 1→2 witness recovers **0.5985
percentage points**. This is impossible for any absorbing trace-nonincreasing
computational-only step model. Average loss can grow while particular inputs
recover.

Stationary operational-map products `M1^3` miss some local probabilities by
**6.04 percentage points**. We do not use the incorrect error-map power
`(Uideal† M1)^3`. Stationary error can include clock/frame effects as well as
leakage feedback; the return witness isolates the failure of absorption itself.

## 4. What model replacements were tested?

| Family | Outcome |
|---|---|
| Snapshot-trained ranks 64/128/256 | All fail; good snapshot coverage does not guarantee phase-accurate dynamics |
| Spectral/operator-enriched dimensions 511/517 | Much better computational endpoints, but full-state reconstruction still fails |
| Fixed spectral endpoint predictions in all declared BB8 contexts | **PASS**, maximum event error 2.92e-5; zero absolute/relative-contrast failures |
| Broader local-input absolute X/Z checks | PASS, maximum 6.73e-4 |
| Broader local-input relative-contrast checks | **FAIL**, five events at three blocks |

The spectral family retains occupied eigenvectors of complete H at idle and
the two plateau fluxes, the whole input embedding and physical drive/flux
operator images. The projected H retains quantum leakage memory and the same
laboratory clock. It is not RWA, Pauli twirling or state normalization.

At three blocks, full-state operator errors remain **0.00231 / 0.03937** for
full/control, above **0.0002**. Those failures are not relabeled. Different
microscopic leakage-sector phases can nevertheless give nearly the same
computational-return/flag endpoint observations. The narrower result is direct
empirical comparison, not an invocation of a failed full-isometry error bound.

Basis construction and dimension both changed; no equal-rank causal benchmark
of the two families was performed. Only first-cycle states construct either
basis; later-cycle states are validation targets, not fitted values.

## 5. What do the BB8 checks actually mean?

The exact frozen X/Z SI1000 circuits are tested with one/three syndrome rounds
and one/three local gate folds, at the first CX-layer window containing 8→4 and
9→5. Gate folds and syndrome rounds are separate variables. All detector
singles/pairs and two selected raw logical parity events/union are checked
**joint with computational return**, plus an explicit erasure flag.

There are **16 layouts / 1456 event-layout checks**. Measurements/resets are
handled by deferred-record Clifford analysis, with identity and selected Pauli
sanity checks independently matching Stim DEM calculations at about 1e-14.
Baseline p=0.001, code and schedule are identical across comparisons.

Ordinary Pauli and incoherent-polar/exact-loss models still fail at roughly
0.98-percentage-point event error. The endpoint surrogate passes the existing
absolute 0.1-point tolerance and 20%-of-resolved-contrast checks. No parameters
or output phases are fitted to these observable results.

The flag is an analysis instrument, not a demonstrated hardware leakage herald.
Its branch has no assigned unconditional hardware readout/reset result. These
are not postselected rates, decoded logical failure probabilities, arbitrary
round-transfer claims or a matched-marginal fault comparison.

## Advice requested

1. Is this restricted endpoint validity range useful for the next E6 milestone,
   while the physical-state criterion remains explicitly failed?
2. Which leakage readout/reset boundary model should be specified next before
   testing physical syndrome-round reuse or an unconditional fault interface?
3. Would you prioritize stronger Hamiltonian-closure enrichment, more intra-pulse
   training data, or directly observable-targeted reduction for this weakly
   anharmonic four-mode system?
4. How should the shared full-arm dressed preparation be handled when interpreting
   the full/no-parasitic contrast, before constructing a matched-marginal control?

## Evidence and resources

The series used **18/24 definitions**, **312.11/360 active minutes** and
**408.17/500 MiB raw output**. The successor used only the unused original
envelope. ML's failed family and all implementation interruptions remain
recorded. Accepted physics and scientific tolerances did not change.
**98 tests pass.**

- [ML complete report and failures](../../experiments/ML_2026-11-09_coherent-memory-loop/note.md)
- [SC restricted-validity report](../../experiments/SC_2026-11-09_spectral-closure/note.md)
- [Failed state criteria](../../experiments/SC_2026-11-09_spectral-closure/model_checks.csv)
- [All BB8 endpoint results](../../experiments/SC_2026-11-09_spectral-closure/diagnostic_bb8_context_review.json)
- [Broader relative failures](../../experiments/SC_2026-11-09_spectral-closure/local_IC_contrast_review.json)
- [Return witnesses and endpoint predictions](../../experiments/SC_2026-11-09_spectral-closure/diagnostic_temporal_memory_review.json)
- [Portable restricted endpoint operators](../../experiments/SC_2026-11-09_spectral-closure/endpoint_surrogates.json)
- [Shared resource closure](../../experiments/SC_2026-11-09_spectral-closure/closure.json)
- [Delivery verification](../../experiments/SC_2026-11-09_spectral-closure/delivery_verification.json)

Prepared for discussion; no reviewer endorsement, hardware calibration or
unconditional full G6/QEC conclusion is implied.
