# Spectral closure: failed state reconstruction, useful restricted endpoint prediction

Run: **`SC_2026-11-09_spectral-closure`**. Parent:
[`ML_2026-11-09_coherent-memory-loop`](../ML_2026-11-09_coherent-memory-loop/note.md).

## Executive result

The spectral/operator-enriched candidates **do not pass the stronger physical
full-state reconstruction criteria**. Those failures remain unchanged. However,
their fixed predictions pass **all 16 predeclared instrumented BB8 endpoint
contexts**, including absolute error, arm-wise relative error and prediction of
the resolved full/control contrasts.

The largest registered BB8 event discrepancy is **2.92127e-5**, versus **1e-3**
tolerance. This is a useful **restricted endpoint surrogate**, not a validated
general state simulator or unconditional hardware noise model. Generic local
input relative-contrast tests retain five failures at three blocks.

| Requirement | Outcome |
|---|---|
| Full-state reproduction, same physical coordinates | **FAIL**, both arms |
| Full-arm computational maps/flag metrics at tested endpoints | Within working map/leakage allocation |
| Control computational-map and worst-leakage allocation at later blocks | **FAIL** |
| Registered BB8 endpoint absolute event error | **PASS**, maximum 2.92e-5 |
| Registered BB8 arm-wise and contrast-prediction relative rules | **PASS**, zero failures |
| Broader product-input absolute X/Z outcome tests | PASS, maximum 6.73e-4 |
| Broader product-input relative-contrast tests | **FAIL**, five contrast events at three blocks |
| Original physical gate aspirations / unconditional full G6 | **Not passed** |

![State criterion versus endpoint-only agreement](memory_loop_overview.png)

The lower-left panel deliberately shows the failed state requirement. The
lower-right panel uses the separately labeled endpoint diagnosis; it does not
turn that state failure into a pass.

## 1. Why this successor was run

ML closed its snapshot-only family after the three registered ranks failed.
Good endpoint snapshot coverage was insufficient for correct Hamiltonian phase
evolution. This successor changed the model-basis construction while preserving
ML's data, physics, controls and acceptance thresholds.

The global allowance was **not extended**. SC received only the unused portion
of the original 24-job / six-active-hour / 500-MiB series envelope, with one
new fixed candidate per arm. No new physical trajectory was required: SC reused
ML's numerically confirmed complete-state references at all three endpoints.

## 2. Physics-informed basis and unchanged dynamics

At idle and the two actual CZ plateau flux settings, solve the complete retained
four-mode H for a 512-vector prefix. Select eigenvectors occupied by the
first-cycle physical states, with a 1e-5 coverage target. Include the complete
input embedding, driven charge images and fluxed cosine images. Orthogonalize
the union with a fixed 1e-10 cutoff and cap its dimension at 600.

The actual dimensions are **511 for full** and **517 for no parasitic**.
Later-cycle states are not used to construct the basis. The same sealed
interaction-picture projected-H/DOP853 implementation carries quantum leakage
memory, absolute carrier clock and software frames continuously. Scalar phases
are integrated separately and restored; no RWA or physical-state normalization
is introduced. Final ODE tolerances are about rtol=1e-11, atol=1e-13 after the
permitted isometry-driven refinement.

The basis retains exact spectral directions rather than only combinations of
sampled states. Nevertheless, full dynamical closure is not assumed: it is
tested. Both basis construction and dimension differ from ML; this is not a
matched-rank attribution or a universal performance benchmark.

Accepted C/inverse C, EJ, geometry/materials, CJ_total=0 and the symmetric SQUID
law remain unchanged. All full-H interactions and projected n/cosine operators
are retained in the reference. The control removes only four cross-pair H
coefficients, with shared full-arm dressed input embedding, controls and frames.
It remains a Hamiltonian arm, not matched-marginal independent noise.

## 3. The full-state criterion still fails

| Endpoint | Full state error | Full map error | Control state error | Control map error |
|---|---:|---:|---:|---:|
| Block 1 | 1.02125e-4 | 1.32977e-5 | 1.11845e-2 | 9.17595e-5 |
| Block 2 | 1.28756e-3 | 2.16587e-5 | 3.11365e-2 | 4.23147e-4 |
| Block 3 | 2.31484e-3 | 3.19244e-5 | 3.93723e-2 | 7.29875e-4 |

Working state/map tolerance remains 2e-4. Full-arm later state errors fail;
control state errors fail at every endpoint and its later map errors fail.
Control worst-leakage difference at block 3 is 5.97e-4, also above 2e-4.
Final isometry defects are about **1.51e-10**, comfortably below 1e-9.

Thus this is not a solver-norm failure resolved by relabeling a model. The
stronger reconstruction requirements remain failed in
[`review.json`](review.json) and [`model_checks.csv`](model_checks.csv).
No general model is admitted in [`portable_memory_models.json`](portable_memory_models.json).

## 4. Restricted endpoint observations do agree

The same fixed candidate maps, with no new fit or parameter adjustment, were
checked against the already declared output observables. This is a restricted
validity diagnosis, not a change to the failed stronger state criteria. The
sufficient full-isometry error bound is **not** invoked for these failed state
tests; the evidence is direct observable comparison.

The exact analysis uses BB8 X/Z memory with the same SI1000 p=0.001 baseline,
one/three syndrome rounds and one/three uninterrupted local gate folds. The
folded local block occupies the first CX-layer window containing 8→4 and 9→5.
For odd folds the ideal two-CNOT target is the same. Physical fold count and
syndrome-round count are separate.

Events comprise all detector singles/pairs, two selected raw logical parity
events and their union, **joint with computational return**, plus return and
an explicit global flag. The 16 layouts contain **1456 event-layout checks**.
Measurements/resets and baseline Pauli noise are handled exactly by Clifford
Heisenberg propagation, independently checked against Stim DEM responses.
There is no Monte Carlo or decoder run.

| BB8 endpoint error | Full arm maximum | Control maximum |
|---|---:|---:|
| X memory, one/three rounds, one gate fold | 2.77e-8 | 6.10e-6 |
| X memory, one/three rounds, three gate folds | 1.85e-7 | **2.92e-5** |
| Z memory, one/three rounds, one gate fold | 2.46e-8 | 1.83e-8 |
| Z memory, one/three rounds, three gate folds | 2.09e-7 | 2.57e-5 |

All pass the original 1e-3 absolute event rule. There are **zero** failures of
the arm-wise 20%-of-resolved-contrast rule and zero failures of the contrast
prediction itself. There are 168 resolved event-layout checks under the
working 4e-4 resolution floor. Maximum contrast-prediction error is 2.94e-5.

By comparison, ordinary Pauli and incoherent-polar/exact-loss approximations
retain roughly 0.98-percentage-point context errors and fail. This improvement
does not depend on making the physical gates more faithful; no new waveform
was promoted in this series.

### Why observable agreement can coexist with state failure

The full-state test compares microscopic amplitudes/phases in the whole
multilevel output. The declared endpoint readout only observes the
computational block and a total flag. It does not resolve the internal state
of the leaked sector. Different leaked-state details can therefore give nearly
the same endpoint probabilities.

This supports the tested readout prediction, not arbitrary later interventions,
other measurements, more blocks or physical leakage-state diagnostics. In
particular it does not license chaining a collapsed erasure flag between blocks.
The predictor is evolved continuously through the declared block sequence.

## 5. Wider local tests retain failures

All 6^4 product inputs with local X/Z output patterns and flag pass the absolute
1e-3 rule at blocks 1/2/3. Maximum errors at block 3 are **2.97e-6** in full and
**6.73e-4** in control. However, paired generic-input relative-contrast tests
have **five failures** at block 3. These are not hidden by the passing BB8 subset.

The predictor also reproduces the physical reference's population-return
witnesses closely: return discrepancies are below 4e-7 in the full arm and
about 1.1e-5 or less in control. This is endpoint population agreement, not
agreement of the entire leaked wavefunction. All stationary `M1^k` failures
and the original full-H witnesses remain in the temporal data.

## 6. Portable endpoint predictor

[`endpoint_surrogates.json`](endpoint_surrogates.json) specifies exact controls,
clock/frame conventions and the two restricted bundles:

- [`endpoint_surrogate_full.npz`](endpoint_surrogate_full.npz), dimension 511.
- [`endpoint_surrogate_no_parasitic.npz`](endpoint_surrogate_no_parasitic.npz), dimension 517.

Each stores the idle spectrum, projected charge/cosine operators, EJ, physical
drive normalization/frequencies and input/readout embedding. Its metadata
explicitly records **full-state FAIL** and **generic relative FAIL**. These are
endpoint surrogates, not admitted general simulators or Pauli fault channels.

The API is
`CoherentMemoryModel.from_reduced_operators(bundle, rtol=1e-11, atol=1e-13)`.
Reconstruct `CalibrationContext` with the metadata's IQ/flux pulses, internal
frames and start/end times, then call `.evolve(base, model.input_embedding, 3,
output_calibration_angles_rad)`. Returned states use reduced coordinates and
must not be interpreted as physical transmon-level populations. Returned maps
are implemented logical maps M; error maps use `(Uideal^k)† M`, a pre-ideal
insertion convention. This replay is restricted to the declared controls/range.

## 7. Shared resources and implementation record

Across ML and SC: **18/24 model/propagation definitions**, **18726.45/21600
active seconds** (312.11 min), **408.17/500 MiB raw output**. Limits were not
extended. The SC compact record is about 66.6 MiB, including the reusable
endpoint operators. No commit or push is part of this experiment.

A duplicate metadata key interrupted the first SC attempt before ODE evolution.
A separately hashed serialization-only adapter repaired it. A subsequent
compound background launch lost its controller on shell timeout; its owned
workers were terminated and the same cases resumed. Both interruptions and
their elapsed time remain charged and recorded. Numerical kernels/criteria
were not changed, and no state-failure result was overwritten.

**98 tests pass.** Six reconstructed model output states, source hashes,
reference hashes and shared resource limits were verified. The generated
manifest seals **309 files** and anchors **295 raw files**; the two endpoint
bundles retain exact stored reduced operators. The authored note is outside
the generated export manifest.

Key evidence:

- [Protocol](../../SPECTRAL_CLOSURE_PROTOCOL.md), [registration](registration.json), [closure](closure.json)
- [Unchanged full-state failures](review.json), [model checks](model_checks.csv)
- [Endpoint-only diagnosis registration](observable_diagnostic_registration.json)
- [All endpoint BB8 context results](diagnostic_bb8_context_review.json)
- [Generic-input contrast failures](local_IC_contrast_review.json)
- [Population-return and stationary-map comparisons](diagnostic_temporal_memory_review.json)
- [Delivery verification](delivery_verification.json), [export manifest](EXPORT_MANIFEST.json)

## Scientific exit

There is a useful endpoint predictor for the predeclared nominal BB8
instrumented readout subrange, while general physical-state reconstruction and
wider relative accuracy remain unvalidated. **Full G6 is not declared passed.**
Unconditional leakage readout/reset, other windows/controls and arbitrary
physical syndrome-round reuse still need explicit modeling and validation.
Raw logical parity events here are not decoded logical failure rates. Accepted
EM/circuit physics and historical failed checks remain unchanged; no physical
logical-risk, hardware calibration or universal reduced-channel claim follows.
