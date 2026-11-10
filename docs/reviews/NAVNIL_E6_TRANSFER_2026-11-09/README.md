# E6 transfer loop — Completed two-motif readout/reset/preparation validation

**Branch:** `research/part-6-channel-validation`, from `b34ac4a`.
**Runs:** E6R2 and E6R3, under **one cumulative eight-active-hour authorization**.
**Result:** PASS for the declared ideal two-motif interface. **Full G6 remains open.**

## What this establishes

The terminal instrument's output can now feed a second frozen physical motif
through an explicitly enlarged reachable data domain, rather than being
artificially projected back into the initial dressed computational subspace.
New full-H propagation tests both full and no-parasitic arms at the original
time/level configurations. The retained output includes both two-bit readout
records, coherent multilevel data and distinct first/second loss flags.

The boundary is ideal isolated-level X readout, unbiased leaked-level bit
assignment, all-level ground reset and instantaneous lab-frame H01 ancilla
preparation. Absolute carrier time and software offsets continue. Data are not
redressed or renormalized. These are declared theoretical hypotheses, not
measured hardware reset or a complete BB8 syndrome-round model.

## Reference checks

The shared reference domain has 25 joint data modes, trained only from the saved
first-boundary states of both arms and their numerical configurations. Omitted
support is analytically bounded; it is not described as explicitly propagated.
The second-block comparisons use new physical propagation.

| Arm | Check | Maximum quantum-record trace distance | Working threshold |
|---|---|---:|---:|
| Full | L9 dt=.00625 versus .0125 | 1.04449e-5 | 2e-4 |
| Full | L11 versus L9, dt=.0125 | 1.82459e-6 | 2e-4 |
| No parasitic | L9 dt=.00625 versus .0125 | 1.08026e-5 | 2e-4 |
| No parasitic | L11 versus L9, dt=.0125 | 2.17667e-6 | 2e-4 |

All pass. Largest propagated reference isometry defect is **7.034e-11** versus
1e-9. Comparisons retain unnormalized conditional data and both readout records;
there is no discarded-branch postselection.

## Recommended reduced instrument

The predeclared aggregate-budget prefix search selects **rank16/L5**. That
representation passes its total budget, but its input compression alone exceeds
the separately configured 1e-5 initial input target. A supplemental audit keeps
the original decision intact and requires that target as well. The
**delivery-recommended representation is rank20/L5**:

- 20 **joint data modes** in the intermediate interface, not 20 levels per node.
- Five retained isolated levels on each final data node: output dimension 25.
- Complete initial dressed input dimension16, order X0,D4,X1,D5.
- Two readout records, plus first-loss-with-absent-second-record and
  second-loss-resolved-by-both-records flags.

| Quantity | Full arm | No-parasitic arm |
|---|---:|---:|
| Initial input-compression bound | 1.06588e-6 | 1.01480e-6 |
| Input + final-output compression bound | 2.85253e-6 | 2.17087e-6 |
| Direct worst declared quantum-probe discrepancy | 1.29756e-6 | 9.85555e-7 |
| Working absolute bound including observed reference margins | 1.53457e-5 | 1.53581e-5 |

The **paired finite-reference comparison bound is 5.45103e-6**. Including the
observed time/basis margins and guards gives **3.07038e-5**, below the existing
`20% * 4e-4 = 8e-5` requirement. There are **zero resolved relative-contrast
failures** across all 6^4 product inputs and the declared joint-record events.
Direct quantum comparisons use 52 probes; the compression bounds use complete
omitted-input effects. They are finite-reference reduction statements, while
reference numerical margins remain probe-based evidence, not uniform hardware
or continuum uncertainty certificates.

The [recommended library](../../experiments/E6R3_2026-11-09_exact-control-recovery/domain_budget_instrument_library.json)
contains two bundles, about 2.20 MiB combined. For first record c, use
`sigma_c = sum_a w1[c,a] A[a] rho A[a]†`; for second record e, use
`sum_b w2[e,b] K2[b] sigma_c K2[b]†`. First loss is `Tr(first_lost[c] rho)`
with no fabricated second result; second loss is `Tr(second_lost[c,e] rho)`.
Keep densities unnormalized. Both CP loss effects and trace preservation are
independently checked. The original rank16 aggregate library remains preserved.

## Recovery history and resource accounting

1. **E6R2:** two full-arm L9 jobs completed in 4248.89 s and 7764.79 s. Its
   L11 attempt reached the registered 9000 s/job limit. The failure and partial
   attempts remain sealed; they are not relabeled as passing execution.
2. **Prospective E6R3 recovery:** subtract E6R2's **13250.816 s** from the existing
   owner allowance. Reuse the two completed arrays exactly. Retry the missing
   full-arm L11 job under a newly registered 12000 s/job ceiling, bounded by the
   remaining aggregate time; it completes in **6314.956 s**.
3. **Exact control factorization:** only the already disconnected no-parasitic
   Hamiltonian is `H01 tensor I + I tensor H23`. Copy the original modes and
   coefficients exactly and propagate complete retained pair unitaries, acting
   on the entangled data interface. This is not an isolated-gate approximation
   or a replacement of the full-arm Hamiltonian. Full-size same-split operator
   difference is **5.49e-14**; sparse-H tensor-sum residual **1.91e-13**. The three
   control jobs complete in **105.82, 52.79 and 80.37 s**.
4. **Analysis-only recovery:** NumPy's default intermediate limit selected a
   70.86-billion-flop scalar contraction per L11 quantum probe. Preserve and
   charge the interrupted analysis; resume the identical equations with a
   bounded 10-million-element intermediate allowance. The new contraction is
   tested on complex mixed inputs and both loss flags. The complete optimized
   analysis takes **44.54 s**; no trajectory is repeated or modified.
5. **Stricter input-target audit:** select rank20 from the already tested family
   and independently reconstruct its effects; **8.77 s** additional analysis.

Final cumulative execution, including failed/interrupted work and the stricter
audit, is **22281.267 s = 6.189 h**, below **28800 s = eight active hours**.
Seven local recovery definitions include two reused results and one method
validation. Conservative cumulative definitions are **11/12**. Tests, export and
read-only verification are separate, as declared. The older E6R pilot remains
charged to its earlier closed campaign, not rerun or double-counted here.

## Independent verification and stopping decision

The latest software suite passes **110 tests**. The read-only audit verifies the
154-file base export plus supplemental manifests, reconstructs seven job
isometries, checks both original and recommended composite instruments against
source tensors, reconstructs four factorized states, checks exact reuse and
cumulative resources, independently evaluates 1296 product inputs and recomputes
each arm's worst declared quantum-probe discrepancy by explicit branch sums.

The bounded loop stops at **declared two-motif success**, without additional
physical optimization or a relaxed tolerance. The next G6 target is a correctly
positioned representative **BB8 scheduled window** and a process-level independent
control matched to its operational marginals. Actual readout/reset calibration,
arbitrary round reuse and decoded logical risk are not established here.

**Subsequent scheduled-window study:** the
[E6W report](../NAVNIL_E6_WINDOW_2026-11-10/README.md) now passes the conditional
real-schedule observable interface and operational pair-marginal control. It
also resolves a concrete leakage-response sensitivity above 1e-3 and retains
stronger full-state failures. This does not retrospectively change the declared
ideal two-motif scope of the transfer result above.

## Evidence and reproduction

- [Original scientific review](../../experiments/E6R3_2026-11-09_exact-control-recovery/review.json),
  [reference checks](../../experiments/E6R3_2026-11-09_exact-control-recovery/reference_checks.csv).
- [Stricter input-budget review](../../experiments/E6R3_2026-11-09_exact-control-recovery/domain_budget_review.json),
  [recommended library](../../experiments/E6R3_2026-11-09_exact-control-recovery/domain_budget_instrument_library.json).
- [Cumulative base closure](../../experiments/E6R3_2026-11-09_exact-control-recovery/AGGREGATE_CLOSURE.json),
  [stricter audit including final cumulative time](../../experiments/E6R3_2026-11-09_exact-control-recovery/domain_budget_review.json).
- [Interrupted-analysis registration](../../experiments/E6R3_2026-11-09_exact-control-recovery/analysis_interruption_registration.json),
  [optimized-analysis registration](../../experiments/E6R3_2026-11-09_exact-control-recovery/analysis_contraction_registration.json).
- [110-test XML](../../experiments/E6R3_2026-11-09_exact-control-recovery/analysis_optimization_tests.xml).
- Protocols: [E6R2](../../PART_6_RESET_TRANSFER_8H.md),
  [prospective exact-control recovery](../../PART_6_RESET_TRANSFER_RECOVERY.md).

```bash
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python scripts/verify_e6_transfer_domain_budget.py
```
