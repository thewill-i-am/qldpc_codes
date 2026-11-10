# E6W — Scheduled BB8 window, matched control and leakage-response sensitivity

> **Quantitative record correction:** the subsequent independent E7 check found
> that cross-sector queries used sector-specific internal wire IDs instead of
> semantic measurement indices. The detector/CQ numerical tables and descriptive
> event examples below are historical and superseded by the
> [corrected E7 reference report](../NAVNIL_E7_2026-11-10/README.md). Physical Choi,
> canonical-codec, pair-marginal and input-coherence witnesses are unchanged.
> The original Part 6 commit/export bytes remain preserved.

**Runs:** `E6W_2026-11-10_scheduled-window` and `E6W2_2026-11-10_stable-window`.
**Result:** `PASS_DECLARED_WINDOW_ALGEBRA_HYPOTHESIS_SENSITIVE`.
**Branch:** `research/part-6-channel-validation`, based on `b34ac4a`.

## Main finding

The coherent, locally flagged process reproduces the declared observables in
the **actual frozen three-round BB8 circuit context**, and a genuine linear
CPTP pair-product control matches operational pair marginals at insertion.
However, plausible declared leakage-response extensions change a detector by
**1.978e-3**, above the **1e-3** budget. Thus the simulator-interface validation
passes conditionally; a unique hardware channel or unconditional full G6 does
not follow.

## The window and its limits

Only the local first-layer edges **8->4 and 9->5** are replaced by the saved
calibrated four-mode Hamiltonian process. The other six first-layer gates and
all three subsequent interaction layers remain in place. Ancillas are measured
at the original end-of-round M instruction, then reset/prepared at the real
next-round boundary. No terminal-motif readout/reset is inserted early.
SI1000 channels, three syndrome rounds, detector/logical record indices, code
and decoder settings remain frozen. No new propagation or Monte Carlo is run.

The physical block uses the shared dressed input embedding and frozen output
frame. A specified canonical unitary coordinate completion maps that embedding
to logical binary coordinates, extending it onto the leakage complement. This
is an **explicit logical-interface/readout convention**, not a physical
undressing pulse or calibrated isolated-level leakage classifier. Local flags
are local in that completed coordinate frame. The previously validated E6R3
terminal readout instrument is not treated as an immediate first-layer reset.

Outside the four-mode block, gates are the frozen ideal Clifford operations with
two declared extensions for leaked participants: `dark` skips the CNOT; with
exactly one leaked participant, `randomize` completely depolarizes the live
partner. Leaked measurements assign one with probability 0/.5/1 before the
original measurement-bit noise. The twelve contexts are two memory bases times
two bridges times three assignments. These hypotheses are retained, not fitted
or selected as hardware truth.

## Reference, reduction and actual-boundary checks

Six source processes cover both arms and L9 dt=.0125/.00625 and L11 dt=.0125.
The reference directly contracts full multilevel states into the declared
sector-observable algebra. The reduced process uses positive sector Choi blocks,
retaining live computational coherences and four local leakage flags.

Each context checks **142 events**: 16 detector singles, 120 pairs, two raw
logical parities and their union, and first-readout singles/pair. It also checks
four unnormalized two-data-qutrit states conditioned on the first two records,
at the actual next-round reset/H boundary. These states describe the
flag-block-diagonal algebra, not arbitrary physical comp/leak coherence.

| Check | Largest discrepancy | Criterion |
|---|---:|---:|
| Local-flag event versus multilevel reference | 3.33e-16 | 1e-3 |
| Local-flag conditional flagged-data state | 3.58e-16 | 1e-3 |
| Observed reference event time/level variation | 3.82e-7 | 2e-4 |
| Observed reference conditional-state variation | 4.54e-7 | 2e-4 |
| Paired observed reference margin | 9.32e-7 | working contrast budget 8e-5 |
| Identity/deterministic Pauli versus frozen Stim DEM | 1.04e-14 | 1e-10 |

There are **zero local-flag failures, zero numerical failures and zero resolved
relative-contrast failures** across 72 process/context cases. The near-machine
precision model agreement is algebraic sufficiency for the declared ideal
continuation, not a hardware accuracy bound. The observed numerical variations
are finite-model evidence, not rigorous continuum or physical uncertainty bars.

**Failures preserved:** population-only reduction fails **36/72** combinations,
with event error up to **0.4680**. All twelve source/preparation checks reject a
stronger full-state claim: removing inter-sector coherence has a trace-distance
lower-bound witness between about **0.0305 and 0.0392**, versus 1e-3. Passing this
observable algebra does not authorize arbitrary later Hamiltonian reuse, which
could convert omitted coherence into measurable signals.

## A real operationally matched independent process

For each fixed prefix `sigma1 tensor sigma2`, derive

```text
E1(rho1) = Tr_out2 E(rho1 tensor sigma2)
E2(rho2) = Tr_out1 E(sigma1 tensor rho2)
independent = E1 tensor E2 .
```

These are **linear CPTP pair channels**, not replacement states. Both pair
Choi matrices are positive/trace preserving. Complete pair output states match
at insertion within **4.36e-16**. Independent verification varies local pair
inputs, including an entangled pair probe, and checks **296 physical pair-input
cases** against the original port isometry. The matching is preparation-specific:
it does not assert nonsignalling or identical marginals for arbitrary other
spectator inputs. Final detector singles may differ after subsequent coupled
interactions; matching is at the insertion interface.

The no-parasitic Hamiltonian arm is **not** this independent control. It retains
the full-arm input embedding and shared coordinate convention, so correlations
can remain even when cross-pair Hamiltonian coefficients are zero.

## Correlation and hypothesis sensitivity

For the full arm, reference-minus-matched-control D0 differs by about
**-1.68460e-3** in X memory throughout the six declared leakage hypotheses.
This is a raw detector probability difference, not decoded logical failure.

As a descriptive summary over all registered events, the additional correlation
contrast `(full - matched_full) - (no_parasitic - matched_no_parasitic)` has
sign-stable examples across all six hypotheses:

| Memory | Registered event | Range of additional correlation contrast |
|---|---|---:|
| X | D0_D5 | +7.57694e-4 to +9.12273e-4 |
| Z | D2_D3 | +6.22936e-4 to +8.18160e-4 |

These are descriptive strongest sign-stable examples, not a new confirmatory
event selection or a hardware/spacing threshold. The global response remains
hypothesis-sensitive:

| Memory / arm | Largest event spread over the six hypotheses | Event |
|---|---:|---|
| X / full | **1.97807e-3** | D2 |
| X / no parasitic | **1.51917e-3** | D2 |
| Z / full | 9.34037e-4 | M1 |
| Z / no parasitic | 4.68501e-4 | M1 |

The conditional flagged-data states also vary, by up to **1.64418e-3** trace
distance in the full X-memory context. Finer numerical propagation would not
resolve an unspecified physical leakage response.

## Execution, verification and stopping decision

The initial codec construction suffered cancellation near the bare embedding
and tripped its numerical guard before process admission. Preserve that run.
The stable retry constructs the same rank-one unitary using a stable direction
and denominator; only the unitary's defining direction is orthogonalized.
**No propagated state is normalized, projected or repaired.** Stable assignment
defect is below 6.87e-13 and port-map defect below 3.63e-13, with the source
isometry preserved. Original failing diagnostics remain in every process record.

The finite candidate/hypothesis loop closes after **26.37 cumulative active
seconds of 3600**, including the failed attempt and follow-up. The six initial
definitions plus eighteen retry definitions give **24/24** conservatively counted
definitions. Latest software suite: **115 tests pass**. Independent readback
checks 157 sealed base files, six source processes, 296 physical pair probes,
twelve real-schedule contexts, 72 quantum-record readbacks, 48 numerical
comparisons and twelve full-state lower-bound witnesses. Follow-up hashes and
cumulative limits are verified separately. Raw arrays remain ignored.

The scoped circuit-observable and matched-control interface is ready for a
**conditional technical E7 pilot at this exact insertion**, retaining the
leakage-response arms and coherent/flagged process. It does not justify replacing
the process by the rejected Pauli/population models, copying it to untested
windows, or reporting one decoded rate as a hardware prediction. The remaining
physical uncertainty is the coordinate/readout interface and leaked-input gate
response. Full G6 and unconditional physical-to-logical risk remain open.

## Evidence

- [Registered protocol](../../PART_6_SCHEDULED_WINDOW.md).
- [Window review](../../experiments/E6W2_2026-11-10_stable-window/review.json),
  [numerical checks](../../experiments/E6W2_2026-11-10_stable-window/numerical_checks.csv),
  [candidate checks](../../experiments/E6W2_2026-11-10_stable-window/model_checks.csv).
- [Conditional process library](../../experiments/E6W2_2026-11-10_stable-window/window_process_library.json),
  [sensitivity](../../experiments/E6W2_2026-11-10_stable-window/hypothesis_sensitivity.csv),
  [cumulative/descriptive follow-up](../../experiments/E6W2_2026-11-10_stable-window/window_followup_review.json).
- [Preserved first failure](../../experiments/E6W_2026-11-10_scheduled-window/review.json),
  [stable retry closure](../../experiments/E6W2_2026-11-10_stable-window/closure.json).
- [115-test XML](../../experiments/E6W2_2026-11-10_stable-window/software_tests.xml).

```bash
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python scripts/verify_e6_window_retry.py
```
