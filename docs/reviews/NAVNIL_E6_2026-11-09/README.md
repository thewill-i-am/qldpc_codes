# E6 review — Boundary transfer and a restricted coherent instrument

**Branch:** `research/part-6-channel-validation`, based on pushed Part 5 checkpoint
`b34ac4a`. **Date:** November 9, 2026. This packet reports new saved-state analyses,
not new Hamiltonian propagation or decoded QEC sampling.

## Main result

We now have a portable, coherent **terminal readout/reset instrument** under
explicit boundary hypotheses. Five retained levels on each data node are enough
for the existing resolved-correlation precision rule. This advances E6 within a
declared input/output scope. **Full G6 remains open because repeated-round input
compatibility and hardware boundary calibration are unresolved.**

## What changed scientifically

1. [E6B](../../experiments/E6B_2026-11-09_readout-reset/note.md) tests whether the
   earlier SC endpoint predictor transfers to unconditional readout and quantum
   state reset. It does not generally transfer: two absolute readout comparisons,
   344 resolved relative-contrast comparisons and four post-reset comparisons
   fail. Control-arm post-reset trace distance reaches 0.03118 despite adequate
   basis-span coverage and passing reference numerical checks.
2. [E6I](../../experiments/E6I_2026-11-09_reset-instruments/note.md) derives a
   quantum-data/readout/loss instrument directly from complete reference states,
   preserving coherence instead of forcing a Pauli or absorbing-erasure model.
   Four portable bundles cover full/control arms and one/three motif blocks.
3. L4 passes the original absolute-only budget. A separately registered precision
   audit preserves that decision but rejects L4 for the existing 20% contrast
   rule. L5 is the smallest common qualifying cutoff: paired finite-reference
   bound 3.86e-6; working bound including observed reference-probe paths 7.06e-5,
   versus 8e-5. The probe margin is not a uniform hardware uncertainty bound.

## Interfaces that still matter

- All-level ground reset and isolated-level X/Z measurement are declared
  hypotheses, not measured leakage response or physical reset calibration.
- The instrument maps an initial dressed 16D domain to multilevel data,
  classical records and flags. Its reset output escapes that original input
  domain by up to 0.008616; arbitrary round composition is not justified.
- Maximally mixed Choi-marginal product controls do not generally preserve
  operational singles. Preparation-specific BB8 prefix product POVMs do preserve
  them to 3.50e-10, but do not establish a universal independent quantum fault
  process for decoded QEC.
- One and three motif blocks are not full physical syndrome rounds. Gate pulses,
  accepted geometry/EM, all-six-interaction Hamiltonian, full-arm shared embedding
  and the BB8 code/schedule/SI1000/BP+OSD baseline stay fixed.

## Verification and stopping decision

Both four-job campaigns completed under their registered limits: E6B 133.987 s
and E6I 250.178 s of active execution. The independent saved-artifact audit
passes 131 + 181 sealed-file checks, 192 POVM checks and 24 instrument checks.
The software suite passes 104 tests. Parent ML/SC audits pass, retaining the
failed full-state reductions and five broader SC relative failures.

The next targeted validation should specify the physical reset/preparation
interface and enlarge the reference input domain to the states that interface
actually produces. Only then can a model be tested for repeated-round transfer
and a process-level matched-marginal control. This report closes the current
saved-state campaigns at that explicit boundary.

**Subsequent E6R attempt:** the owner authorized the reset/preparation loop.
[Its report](../../experiments/E6R_2026-11-09_reset-transfer/note.md) records a
shared reachable-domain construction and a completed 40 ns full-H pilot. The
controller then failed on a parent import; a supplemental audit corrected the
cost forecast to 5.86 h versus its four-hour limit and closed the campaign before
the full family. In that closed campaign, two-block transfer was **not tested**.
This is an operational/cost stopping decision, not physical model rejection.

**Later authorized E6R2/R3 loop:** the
[completed transfer report](../NAVNIL_E6_TRANSFER_2026-11-09/README.md) now records
passing two-motif numerical/quantum-record comparisons and a rank20/L5 delivery
meeting the contrast rule and configured input target. All attempts and analysis
recovery fit one cumulative 6.19 h of the authorized eight hours. This advances
the ideal-interface scope; scheduled BB8/hardware and full G6 claims remain open.

## Evidence

- [E6B full review](../../experiments/E6B_2026-11-09_readout-reset/review.json)
  and [closure](../../experiments/E6B_2026-11-09_readout-reset/closure.json).
- [E6I original absolute review](../../experiments/E6I_2026-11-09_reset-instruments/review.json),
  [contrast audit](../../experiments/E6I_2026-11-09_reset-instruments/contrast_precision_review.json)
  and [portable library](../../experiments/E6I_2026-11-09_reset-instruments/instrument_library.json).
- Protocols: [boundary family](../../PART_6_BOUNDARY_VALIDATION.md) and
  [reference-derived instruments](../../PART_6_RESET_INSTRUMENTS.md).
- Read-only verifier: `scripts/verify_e6_boundaries.py`.
