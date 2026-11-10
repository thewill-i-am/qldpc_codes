# E8A — First fixed-control coupling-coefficient/logical-risk grid

**E7 checkpoint:** `db32b197c47ad54ee6054b7aad87507dbaa1fd05` on
`research/part-7-circuit-fault-integration`.
**Current branch:** `research/part-8-coupling-risk`.
**Run:** `E8A_2026-11-10_fixed-control-coupling`.
**Status:** `PASS_DECLARED_FIXED_CONTROL_COUPLING_GRID`.

## Parameter and scope

This is a new Hamiltonian study, distinct from the E7 closure test's convex
channel mixture s. For coefficient scale a in **0/.25/.5/.75/1**, scale only
the four cross-pair inverse-capacitance/charge coefficients:

```text
H_a(t) = H_no_parasitic(t) + a [H_full(t) - H_no_parasitic(t)] .
```

Keep diagonal charging energies, intended X0--D4/X1--D5 interactions, local
modes, EJ, CJ=0 assumption, pulse waveforms, carrier/frame convention and the
**same nominal full-arm input embedding** fixed. The decoder and SI1000 circuit
remain those of corrected E7; no new physical gate positions are modeled.
Positive-energy inverse matrices interpolate between two positive-definite
endpoints. Derived nodal matrices also have nonpositive off-diagonals and
positive ground row sums at the registered points, but they are diagnostics,
**not new EM solutions or a validated spacing map**.

No RWA/Duffing/ZZ-only replacement is made. New references use the complete
retained charge Hamiltonian and validated propagation algorithm. No physical
state is reset/projected/repaired inside the motif. Preparation and frames are
not refitted at intermediate coupling strengths.

## Registered execution and reference quality

Reuse the six previously validated a=0/no-parasitic and a=1/full configurations.
New propagation runs a=.25/.5/.75 at L9 dt=.0125/.00625 and L11 dt=.0125: **nine
new full-H jobs**, each evolving all sixteen dressed computational inputs.
No conditional finer step is required. The stable canonical codec and local
flag Choi representation remain those of corrected E7. Operational matched
pair controls are rederived for each process and memory preparation.

The frozen decoded-failure POVMs from the fully audited E7 circuit evaluate
all twelve memory/bridge/readout contexts. These are exact finite-model
expectations of the propagated process, with observed numerical-reference
variation; no new Monte Carlo shots or confidence intervals are invented.

| Check | Largest discrepancy | Working guard |
|---|---:|---:|
| Decoded-risk time variation | 3.2221e-7 | 2e-4 |
| Decoded-risk retained-level variation | 1.5605e-7 | 2e-4 |
| Propagated isometry | 9.7438e-11 | 1e-9 |
| Reused endpoint rates versus E7 | 5.5512e-17 | 1e-10 |
| Operational pair output-state marginals | 4.3512e-16 | 1e-9 |

All **120 pointwise numerical comparisons** pass. Independent readback
recomputes **360 rates**, checks nine new source input embeddings byte-for-byte,
verifies waveforms/frames exactly against the nominal source, and checks sixty
pair output-state marginals. The Hamiltonian factory's unit test verifies its
endpoint identities and coefficient-affine law, while preserving original mode
objects and never mutating the nominal system.

## Correlated-process rate envelope over the six leakage hypotheses

Ranges below are **model-hypothesis envelopes**, not statistical confidence
intervals or a calibrated hardware uncertainty envelope.

| Scale a | X-memory pL (%) | Z-memory pL (%) |
|---:|---:|---:|
| 0 | 8.2291--8.2858 | 7.9598--7.9804 |
| .25 | 8.2203--8.2777 | 7.9406--7.9606 |
| .5 | 8.2072--8.2683 | 7.9493--7.9656 |
| .75 | 8.1911--8.2587 | 7.9868--7.9967 |
| 1 | 8.1749--8.2514 | 8.0541--8.0562 |

In the registered model, the X-memory endpoint a=1 has lower risk than its
physical a=0 counterpart for every leakage hypothesis. Z memory has a small
dip at a=.25 before rising toward a=1. These are fixed-control conditional
results, not a recommendation to add parasitic coupling or choose an optimal
device spacing. The small reductions at intermediate Z points are below the
declared contrast floor.

The physical zero-coupling reference is **not the ideal SI1000 baseline**:
it retains imperfect pulses, intended interactions, shared nominal preparation
and coordinate convention. The matched-independent curve is normalized to
its own zero-coefficient matched counterpart. The CSV also retains ideal-
baseline ratios separately.

## Ratios, resolution and absent crossing

Across all registered correlated/matched curves, ratios to their respective
zero-coefficient counterparts span **0.990992--1.021549**. For the correlated
endpoint specifically:

- X: pL(1)/pL(0) = **0.992312--0.995842**.
- Z: pL(1)/pL(0) = **1.009503--1.011855**.

There are **zero admitted factor-two points** among the five registered scales.
No crossing between samples or outside [0,1] is inferred. The existing 4e-4
resolved-contrast floor and 20% relative numerical rule remain: **29/120**
scale-versus-zero entries are working numerically resolved, while **91/120**
remain below the floor (including the zero contrasts). Exact finite-model
values are retained for all points, without relabeling weak effects as resolved.

As a descriptive check, the largest departure from the endpoint secant is
about **-9.9854e-4** for matched-independent Z memory at a=.5, dark bridge and
unbiased leaked readout. The risk is not generally affine or monotonic in a
Hamiltonian coefficient, despite the Hamiltonian itself being coefficient-
affine. E7C's affine law concerns a different object: a convex mixture of entire
channels. No new parameter was selected based on this descriptive departure.

## Resource closure and remaining qualifications

The fixed family completes in **8919.18 active seconds = 2.48 h**, below the
registered 14400 s/four-hour ceiling. Nine of at most twelve new jobs were
used; raw output is **59.91 MiB** against 256 MiB. Latest suite: **126 tests pass**.
The original E7R Monte Carlo cohorts and confidence intervals are unchanged.

This advances the conditional model's coupling/risk study. It does not
establish physical readout/leakage calibration, arbitrary later-window reuse,
a geometry-to-coupling-to-spacing conversion or unconditional chip logical
risk. The E7 semantic measurement-index correction remains in force. The
coordinate codec and external leaked-input gate/readout hypotheses remain
explicit, and their model envelope is not a rigorous hardware bound.

## Evidence

- [Registered protocol](../../PART_8_FIXED_CONTROL_COUPLING.md),
  [registration and coefficient reports](../../experiments/E8A_2026-11-10_fixed-control-coupling/registration.json).
- [Complete risk grid](../../experiments/E8A_2026-11-10_fixed-control-coupling/logical_risk_grid.csv),
  [numerical checks](../../experiments/E8A_2026-11-10_fixed-control-coupling/numerical_checks.csv),
  [review](../../experiments/E8A_2026-11-10_fixed-control-coupling/review.json).
- [Fixed-control/input and marginal audit](../../experiments/E8A_2026-11-10_fixed-control-coupling/FOLLOWUP_REVIEW.json),
  [resource closure](../../experiments/E8A_2026-11-10_fixed-control-coupling/closure.json),
  [126-test XML](../../experiments/E8A_2026-11-10_fixed-control-coupling/software_tests.xml).
- [E7 closure](../../experiments/E7C_2026-11-10_closure-audit/note.md) and
  [corrected E7 risk/record report](../NAVNIL_E7_2026-11-10/README.md).

```bash
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python scripts/verify_e8_followup.py
```
