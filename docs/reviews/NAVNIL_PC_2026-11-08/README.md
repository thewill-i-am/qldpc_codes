# Review for Navnil: Autonomous Pulse Calibration and Remaining Composition Errors

**Prepared for:** Navnil  
**Date:** November 8, 2026  
**Project:** BB [[8,2,2]], four-transmon local motif  
**Experiment:** `PC_2026-11-08_autonomous-calibration`  
**Branch:** `research/part-5-hamiltonian-dynamics`  
**Review status:** prepared for discussion; reviewer response pending.

## Executive summary

Following the [initial dynamics review](../NAVNIL_E5_2026-11-08/README.md), we
kept the accepted electrostatic/circuit model fixed and ran an autonomous,
resource-bounded pulse-calibration campaign. We calibrated microwave rotations,
pair CZs and finite CNOT compositions before repeating the complete four-mode
two-CNOT sequence with dynamic spectators.

**The main result is substantial recovery of coherent-model gate performance.**
Full-sequence average target overlap improved from **2.70% to 97.83%**, or
**98.57% after an additional common local output-frame fit**. Average final
leakage fell from **64.47% to 0.348%**. The physical sequence became longer:
**450 ns → 2350.736 ns**. This is an exploratory calibrated control variant,
not a single-variable intervention or a hardware fidelity measurement.

All four isolated rotations and both isolated CZs satisfy our working aspirations
and their selected time/basis comparisons. However, one composed pair CNOT
narrowly misses worst leakage. The complete four-mode sequence still misses its
targets and fails the time-step and isometry checks; a whole-sequence retained-level
comparison was not run. The campaign stopped at its registered **240-job ceiling**,
not because we established a physical fidelity floor or optimization plateau.

### Questions on which your advice would be most useful

1. **Composition:** given passing isolated rotations/CZs but residual CNOT and
   four-mode leakage, would you prioritize joint macro calibration, spectator-aware
   calibration, preparation/readout dressing, or a different flux trajectory?
2. **Frame convention:** is the software virtual-Z treatment described below
   appropriate for this multilevel charge model? What independent check would
   most efficiently test the pulse-centered detuning and carrier-phase convention?
3. **Numerical triage:** the full-map time difference is about 2.10e-4 against
   a working 2e-4 threshold, while leakage differences are below 5e-8. Which
   observable and precision would you require before interpreting a spectator
   contrast? How would you diagnose the approximately 1.94e-9 isometry defect?
4. **Control comparison:** what preparation/readout convention would best separate
   cross-pair Hamiltonian effects from the shared-embedding mismatch? The present
   no-parasitic arm is not a matched-marginal noise control.
5. **Next bounded study:** would you first confirm the frozen full map in retained
   level/time resolution, or jointly optimize one CNOT with spectators present?
   What minimal evidence would justify moving toward channel reduction?

## 1. Unchanged physical model and qualifications

The accepted input is
[`data/em/bb8_glass_h2_p3_final.json`](../../../data/em/bb8_glass_h2_p3_final.json),
from `GF_2026-11-07_h2-p3-rs02`. The owner accepted it as the nominal input;
this does not retrospectively pass historical EM convergence failures.

- Nodes `[X0,D4,X1,D5]`, Stim IDs `[8,4,9,5]`; intended pairs X0–D4 and X1–D5.
- Same silicon/glass/top-ground geometry, generic glass εr=4.0, C and inverse C;
  EJmax/h `[24,18,25,19]` GHz; CJ_total=0 approximation; symmetric SQUID cosine
  flux law, idle flux zero and flux limited to 0–0.3 Phi0.
- Idle frequencies approximately `[2.49086,2.15257,2.54293,2.21249]` GHz,
  anharmonicity approximately −34 MHz, intended exchange approximately 2 MHz.
- Full multilevel charge Hamiltonian
  `H=(2e)^2 n^T C^-1 n/2 − Σ EJ_i(Φ_i) cos(φ_i) + Hdrive`, using projected
  charge/cosine operators in a fixed isolated idle basis and the GHz/ns 2π factor.
  Full four-mode calculations retain all six interactions.
- No new geometry, EM extraction or decoherence model was introduced. Domain
  independence, omitted-mode/loading/package effects and hardware calibration
  remain unestablished. This local motif is not a complete BB8 device simulation.

For physical assumptions and EM history, see the
[previous review](../NAVNIL_E5_2026-11-08/README.md). This report concerns the new
calibration experiments; it does not replace that historical record.

## 2. What we ran and what we learned

| Stage | Experiment and decision | Finding |
|---|---|---|
| Implementation audit | Reproduce four old single pulses; long two-level Y test | Historical metrics agree within 2.53e-13; Y overlap 0.9999998413 |
| Microwave baselines | Amplitude fits at 20/40/80 ns; hard Gaussian vs sin² | Smoothing alone is not uniformly better |
| Microwave calibration | Signed derivative DRAG, detuning, focused fit and 160 ns follow-up | Initial isolated aspirations achieved; failed coarse time checks retained and finer checks run |
| CZ duration/envelope search | 60/150/300 ns sin², then ramp/hold seed grid and local fits | Approximately 610 ns flat-top pulses perform much better in this model |
| Finite CNOT composition | Actual Ry(π/2), X(π), CZ and frame sequence | Isolated success does not automatically transfer to a composed macro |
| Composition feedback | Joint 80 ns sin²/DRAG/detuning refinement | Better isolated finalists, but X0–D4 CNOT worst leakage regresses; keep pair-specific pulse choices |
| Four-mode confirmation | Both arms, L9/N22, dt=0.025 and 0.0125 ns | Large improvement; full aspirations/numerical checks still incomplete |
| Saved-map diagnosis | One shared output-frame fit, spectator rows and alternate static-subspace populations | Phase correction improves overlap without reducing leakage; basis interpretation needs care |

The derivative quadrature uses
`a[g cos(phase)+β g' sin(phase)] n/n01`, with
`a=scale*θ/(2π*area)` and initial DRAG scale `β0=−1/(2πα_GHz)`.
Detuning phase is centered on each pulse. Software virtual Z accumulates offsets,
subtracts them from subsequent carrier phases and rotates the output reference;
it does **not** jump the physical multilevel state. The original ideal-unitary
virtual-Z variant remains preserved separately.

### Selected controls and composition feedback

Both CZs use 20 ns ramps on each side:

| Pair | Peak flux (Phi0) | Hold (ns) | Total CZ duration (ns) |
|---|---:|---:|---:|
| X0–D4 | 0.215957710671 | 572.130746935 | 612.130746935 |
| X1–D5 | 0.211066758041 | 568.604915090 | 608.604915090 |

X0–D4 CZ overlap is 0.99947543, average leakage 7.71985e-5 and worst leakage
3.08794e-4. Its conditional phase is 3.08719255 rad, residual −0.05440011 rad
from π. X1–D5 CZ overlap is approximately 0.9984 and worst leakage approximately
0.00016. Both pass their isolated working aspirations and selected comparisons.

The final four isolated finalists use 80 ns sin² pulses. For example, D4 X(π)
has scale 1.01780142, DRAG 1.46886139 ns, detuning +0.54890125 MHz,
overlap 0.99989069 and worst leakage 0.000218382.
However, applying the refined D4 pulses to its CNOT worsened worst leakage to
0.00133216. We therefore executed **160 ns hard-Gaussian D4 pulses** and
**80 ns sin² D5 pulses**, selected using composed performance.

| Selected pair CNOT, after pair output-frame fit | Duration (ns) | Overlap | Average leakage | Worst leakage |
|---|---:|---:|---:|---:|
| X0–D4 | 1262.130747 | 0.99935393 | 0.000296876 | **0.001058310** |
| X1–D5 | 938.604915 | 0.99855604 | 0.000330396 | 0.000664179 |

X0–D4 narrowly fails the 0.001 worst-leakage aspiration. Its pair phase-fit
optimizer also reported non-success; the best evaluated point is recorded without
claiming optimizer convergence. Pair-derived corrections are shared between arms.

## 3. Complete two-CNOT sequence

All results use all 16 computational inputs, retaining leakage. For map M and
ideal U, average target overlap is
`(Tr(M†M)+|Tr(U†M)|²)/(d(d+1))`; average leakage is
`1−Tr(M†M)/d`, and worst leakage is `1−λmin(M†M)`.
Only isolated idle precession is removed; computational projection is not renormalized.

| Controls / arm | Average overlap | Average leakage | Worst leakage |
|---|---:|---:|---:|
| Original E5 / full | 2.70192% | 64.47290% | 96.27395% |
| Calibrated, pair-derived frames / full | 97.82733% | 0.347956% | 1.484085% |
| Calibrated, shared final phase fit / full | **98.57018%** | **0.347956%** | **1.484085%** |
| Original E5 / no parasitic | 2.73032% | 64.56225% | 96.11384% |
| Calibrated, pair-derived frames / no parasitic | 98.52423% | 0.190337% | 0.839309% |
| Calibrated, same final phase fit / no parasitic | 98.59104% | 0.190337% | 0.839309% |

The final four angles `[0.0588599090,0.1642453547,-0.0331194310,-0.0247312325]`
rad were fitted **only to the already evaluated full-arm map**, then applied to
both arms. This improves reported overlap, leaves leakage unchanged and is not
held-out validation. It introduces no new physical pulse or propagation.

The calibrated schedule lasts 2350.735662 ns, absolute time 540–2890.735662 ns,
including a 150 ns explicit local idle for a distant slot. This is not a full-device
round duration. Changes in duration, waveform, DRAG, detuning and frame treatment
confound single-variable attribution; longer duration could matter once a
decoherence model is included.

![Calibration results and parallel benchmark](../../experiments/PC_2026-11-08_autonomous-calibration/calibration_overview.png)

### What the no-parasitic comparison does and does not show

The control removes four cross-pair Hamiltonian coefficients while keeping
identical pulses, frames, ideal target and the **full-arm idle dressed embedding**.
The aligned map norm contrast is **0.1792035624**, invariant to the common
output-frame correction. This norm is not a fault probability or a logical error rate.

Sharing the full-arm embedding also introduces possible preparation/readout
mismatch relative to the control Hamiltonian's natural eigenbasis. Saved-state
alternate-subspace and isolated-level population diagnoses are available, but do
not replace the primary metric or demonstrate a physical error floor. A validated
matched-marginal channel comparison and QEC injection have not been performed.

## 4. Numerical evidence and unresolved checks

Working aspirations were overlap ≥0.99, average leakage ≤0.001 and worst leakage
≤0.001. Working numerical map/leakage differences were ≤2e-4, with isometry
defect ≤1e-9. These exploratory thresholds have not been rigorously derived from
the final scientific observable; historical failures remain failures.

| Check | Full arm | No-parasitic arm | Interpretation |
|---|---:|---:|---|
| Full-map dt=0.025→0.0125 ns, aligned operator norm | 0.0002101612433 | 0.0002102945399 | **FAIL** 0.0002 threshold |
| Average leakage change, same comparison | 1.43927e-8 | 8.58920e-9 | Within leakage threshold |
| Worst leakage change, same comparison | 5.25545e-9 | 4.37408e-8 | Within leakage threshold |
| Finest isometry defect | 1.93623817e-9 | 1.93422139e-9 | **FAIL** 1e-9 guard |
| Whole-sequence L9→L11 | Not run | Not run | Isolated/pair passes cannot substitute |

Isolated rotation and CZ selected time/basis comparisons pass. Full-map isometry
defects at dt=0.025 ns were approximately 9.85e-10 and 9.87e-10; they increase
at finer stepping. Accumulated floating-point error is a possible diagnostic
direction, not an established cause.

### Constant-H acceleration

A separately registered accelerator uses the full retained sparse Hamiltonian's
128/256/384/512-vector eigenprefix for constant-H segments. It retains the
orthogonal residual with unit-modulus evolution rather than dropping or
renormalizing it. A computed segment estimate
`2||tail||₂ + 2πT||HQ−QE||F + 4||Q†Q−I||F` must be ≤1e-5 or propagation falls
back to the original split method. Driven/ramp segments keep the split method.
Dense/exact, residual-preservation, fallback and frame-continuity tests passed;
actual full-model warmups checked idle-eigenstate oracles. These floating-point
estimates are not interval-certified bounds and do not override observed failures.

## 5. Resources, reproducibility and stopping decision

- **240/240 worker jobs:** 124 benchmark executions and 116 calibration/confirmation
  jobs; 130 distinct deterministic job IDs across directories. There are 2826
  scalar cache files, including repeated benchmark work, not 2826 unique candidates.
- Active phases took **6379.848 s** (106.33 min), plus 17.911 s saved-map analysis.
  The stop was the job ceiling, not exhaustion of the four-hour limit.
- On a Ryzen 5 PRO 7535U, the same 12 isolated calibration jobs took 33.037 s
  serial versus 21.360 s with six one-thread workers: **1.547×** measured speedup,
  292.14 newly simulated scalar evaluations/minute. Two workers on a separate
  40 ns four-mode workload gave **1.638×**. These include startup/I/O and are
  single observations, not universal scaling claims.
- Largest sampled aggregate RSS was 746.145 MiB against an 8 GiB limit; raw output
  at closure was 30.869 MiB against 500 MiB. Neither bound was exhausted.
- Initial recursive disk monitoring was costly on the Windows mount; incremental
  active-job monitoring improved overhead. Both benchmark versions are retained.
  One controller import failure and the subsequent exact-result reuse are preserved.
- **68 software tests passed.** Delivery verified 1363 compact export files,
  4176 raw files, 240 result seals, four full saved maps, accepted EM linked hashes,
  33 baseline provenance files and the historical E4 evaluation hash.

Initial physics/kernel registration, phase-specific controller snapshots and the
later acceleration registration distinguish workflow updates from numerical model
changes. No extra simulation was run to prepare this review. The 240-job campaign
is closed; a subsequent experiment needs its own bounded registration.

## 6. Proposed next experiment for discussion

Our suggested next step is to **freeze these controls** and run a small diagnostic
study of full-map retained-level/time/isometry behavior, with saved-map leakage
and spectator-conditioned observables specified in advance. Then choose one
composition/embedding intervention rather than launching an unrestricted search.

The practical question is how much confirmation is needed to trust the useful
control improvement and interpret the smaller full/control contrast. We would
especially value your prioritization between numerical diagnosis and joint
spectator-aware CNOT calibration. Neither a physical fidelity floor nor readiness
for channel/QEC conclusions has been established.

## Evidence and full-precision tables

All links below point to the newly versioned campaign record:

- [Complete experiment note](../../experiments/PC_2026-11-08_autonomous-calibration/note.md)
- [Major iterations and decisions](../../experiments/PC_2026-11-08_autonomous-calibration/major_iterations.csv)
- [All cached scalar trial results](../../experiments/PC_2026-11-08_autonomous-calibration/calibration_history.csv)
- [Selected controls, registrations and common phase fit](../../experiments/PC_2026-11-08_autonomous-calibration/selected_controls.json)
- [Best isolated microwave controls](../../experiments/PC_2026-11-08_autonomous-calibration/best_isolated_pulses.csv)
- [Actually executed microwave controls](../../experiments/PC_2026-11-08_autonomous-calibration/executed_sequence_pulses.csv)
- [Actual pulse/frame schedule](../../experiments/PC_2026-11-08_autonomous-calibration/actual_schedule.csv)
- [Full-sequence before/after metrics](../../experiments/PC_2026-11-08_autonomous-calibration/full_sequence_metrics.csv)
- [Numerical checks, including initial failures](../../experiments/PC_2026-11-08_autonomous-calibration/numerical_checks.csv)
- [Spectator-conditioned diagnostics](../../experiments/PC_2026-11-08_autonomous-calibration/spectator_diagnostics.csv)
- [Alternative static-subspace diagnosis](../../experiments/PC_2026-11-08_autonomous-calibration/basis_diagnosis.json)
- [Parallel benchmark results](../../experiments/PC_2026-11-08_autonomous-calibration/parallel_benchmarks.csv)
- [Resource and phase ledger](../../experiments/PC_2026-11-08_autonomous-calibration/resource_review.json)
- [Closure and stop reason](../../experiments/PC_2026-11-08_autonomous-calibration/closure.json)
- [Export hash manifest](../../experiments/PC_2026-11-08_autonomous-calibration/EXPORT_MANIFEST.json)
- [Delivery verification](../../experiments/PC_2026-11-08_autonomous-calibration/delivery_verification.json)

Bulk evolution NPZ and individual scalar caches remain in ignored `results/`,
anchored by the exported raw inventory. This packet supplies a review of coherent
model experiments; it does not imply Navnil's endorsement or hardware validation.
