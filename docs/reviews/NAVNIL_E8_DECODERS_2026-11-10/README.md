# E8.5 — Frozen BP+OSD versus BP+LSD, paired records and exact rates

**Committed coupling-grid checkpoint:** `a546bc721ddb1532d4a3f0d8b77f499c13f21450`
on `research/part-8-coupling-risk`.
**Current branch:** `research/part-8-decoder-comparison`.
**Runs:** E8D and E8V within one active-hour allowance.
**Status:** `PASS_REGISTERED_DECODER_COMPARISON`.

## Main result

Both decoders are evaluated on the **same 2.6 million original raw records**,
with the original 52 arms, 50000 shots/arm, seeds and leakage sectors retained.
No new shots, Hamiltonian propagation, physical-channel changes or decoder
parameter optimization occurs. There are **zero resolved paired simultaneous-
interval advantages and zero Holm-adjusted McNemar rejections**. Decisions are
not identical, but this cohort does not establish statistical superiority.

Exact reference-grid finite-model LSD-minus-OSD rate differences range from
**-2.0771e-5 to -2.4027e-6**. Those tiny conditional improvements are below the
project's 4e-4 resolved-contrast floor. They are not substituted for empirical
significance or interpreted as a calibrated hardware advantage.

## What stays fixed

Use the exact G1 `decoders.json` constructors: product-sum BP, 80 iterations,
parallel schedule, one thread, baseline SI1000 DEM/priors; primary OSD_0 versus
secondary LSD_0 with its saved bits-per-step and always-run settings. Neither
receives extra leakage flags. The physical process, preparation, controls,
measurement/reset ordering, coordinate codec and all external leakage-response
hypotheses remain those of corrected E7/E8. The primary estimates and intervals
are preserved unchanged.

This measures **algorithm choice under a shared baseline-model mismatch**.
Neither decoder is supplied an oracle correlated/leakage-aware physical prior.
A near-null comparison does not prove that the common prior is correct or that
either decoder is optimal for the physical channel.

## Native input-domain defect and recovery

The first E8D attempt attempted all 65536 sixteen-bit strings. A separate native
probe returned zero syndrome immediately, but did not return within eight
seconds for `[1,0]`, which violates the baseline detector relation. That initial
attempt and its charged 606 s execution are retained as a domain failure,
**not a decoder performance benchmark**.

The original converter has rank15: its image is **32768 valid sixteen-bit
words**, exactly equal to the baseline DEM detector-column span. The global
detector parity identity holds for every possible 32-bit measurement record,
independent of physics or leakage model. Keep **all sixteen detectors** and the
same check matrix/priors; invoke native LSD only on its certified input space.
No observations are filtered, discarded, projected to another syndrome or
re-simulated.

The published decision NPZ has separate arrays:

- `reachable`: exact native domain mask, 32768 true entries.
- `native_lsd`: actual native predictions there, **255 sentinel** elsewhere
  meaning undefined/not evaluated, not a logical guess.
- `lsd`: a total **Fourier-only mathematical extension**, equal to primary
  values outside the domain. It must not be interpreted as native LSD output
  on impossible inputs.
- `osd`: the unchanged primary decision table.

Every context independently changes all off-support fills and verifies that all
sixteen decoded-failure operators stay unchanged; maximum observed operator
difference is **2.50e-16** versus 1e-10. The separate audit also freshly checks
twelve such operators. All **2.6M actual records are explicitly verified in the
domain**. Thus no unreachable completion can affect the paired counts or exact
physical-model risk, and no detector/decoder setting is changed to make the
backend terminate.

## Complete supported decision comparison

| Memory | Valid native inputs | Different BP+OSD/BP+LSD predictions |
|---|---:|---:|
| X | 32768 | 5998 |
| Z | 32768 | 6025 |

These are domain-wide counts, not frequency-weighted error probabilities.
Different guesses can both be wrong, or trade nearly equal logical classes;
they do not imply a comparable difference in logical risk. Structural decoder
identity is **not** observed or claimed.

## Paired analysis and uncertainty

For each actual shot, count n00 (both correct), n01 (only LSD wrong), n10 (only
OSD wrong) and n11 (both wrong). The primary outcome is any of two decoded
logical observables wrong. Every arm retains all 50000 shots and all leakage
sectors. The estimate is `(n01-n10)/N`, not a difference of independent samples.

Conservative simultaneous95 intervals derive from exact Clopper-Pearson bands
on the two discordant-category probabilities at alpha=.05/(2*52), followed by
their difference. This does not assume independent estimates on paired shots.
Exact two-sided McNemar tests are Holm-adjusted over the predeclared 52 arms.
One raw p-value reaches about 0.0467, but **none survives multiplicity correction**;
no arm is selected after looking at its result.

For the representative dark/unbiased context:

| Memory / process | OSD failures | LSD failures | Paired LSD-minus-OSD estimate | Simultaneous95 interval |
|---|---:|---:|---:|---:|
| X / full | 4082 | 4082 | 0 | [-0.002521, 0.002521] |
| X / matched independent | 4158 | 4151 | -0.00014 | [-0.002568, 0.002288] |
| Z / full | 4107 | 4139 | +0.00064 | [-0.001865, 0.003144] |
| Z / matched independent | 4055 | 4031 | -0.00048 | [-0.002878, 0.001918] |

All 52 simultaneous intervals contain zero; all Holm-adjusted p-values are 1
in this run. Positive or negative Monte Carlo signs are not treated as a
decoder ranking. Exact conditional rates are reported separately:

| Ideal/native baseline model | BP+OSD | BP+LSD |
|---|---:|---:|
| X | 0.07737503956 | 0.07736745530 |
| Z | 0.07748304780 | 0.07747870681 |

No extra cohort is generated to make a tiny improvement significant.

## Exact grid and independent audit

The same physical processes at five coefficient scales and three numerical
settings feed the unchanged coherent kernels. Only the final classical decision
function changes. Positive failure POVMs and complete saved 2^18 endpoint joint
distributions check both algorithms. All **240 time/basis decoder comparisons**
pass; largest decoded variation is **3.23e-7** versus 2e-4. Primary grid rates
reproduce within the predeclared 1e-10 guard. The tiny secondary changes do not
alter the prior grid's qualitative scope or absent registered factor-two point.

Independent readback recomputes paired counts and intervals from all **2.6M raw
records**, freshly checks **6298 observed native secondary decisions**, verifies
**96 complete-joint endpoint rates** and certifies domain/support noninterference.
Latest software suite: **130 tests pass**, including exact converter/DEM support
and arbitrary off-support-fill operator tests.

Cumulative execution, including the preserved invalid-input attempt, is
**719.76 s / 3600 s**. Two native table jobs and six fixed two-context workers
give **10/14 conservative cumulative definitions**; twelve immutable context
views are not extra computations or data. No new physics, raw-record edits,
seed changes, primary-result updates, hypothesis selection or additional shots.

## Stopping decision and next readiness

Plan item **8.5 is complete for the registered conditional BB8 setup**. Retain
the unresolved paired comparison and tiny exact model differences; do not tune
orders/priors until an improvement appears. The primary BP+OSD study remains
the main result, with this secondary analysis separate.

The next numbered stage is **Part 9 evidence-bounded interpretation/reporting**.
The current coefficient grid is not a geometry-to-coupling-to-spacing map,
and risk is nonmonotonic in some model curves. A unique safe spacing or hardware
threshold cannot be manufactured by inverting this grid. The final report can
state conditional results and missing physical inputs; new EM is not launched
automatically under the owner's frozen-nominal-matrix directive.

## Evidence

- [Original comparison protocol](../../PART_8_DECODER_COMPARISON.md),
  [prospective native-domain recovery](../../E8_DECODER_DOMAIN_RECOVERY.md).
- [Main review](../../experiments/E8V_2026-11-10_reachable-decoder-comparison/review.json),
  [paired counts/intervals](../../experiments/E8V_2026-11-10_reachable-decoder-comparison/paired_counts.csv),
  [exact grid](../../experiments/E8V_2026-11-10_reachable-decoder-comparison/exact_decoder_grid.csv),
  [numerical checks](../../experiments/E8V_2026-11-10_reachable-decoder-comparison/numerical_checks.csv).
- [Native-domain certificate](../../experiments/E8V_2026-11-10_reachable-decoder-comparison/decoder_domain_note.md),
  [decision tables](../../experiments/E8V_2026-11-10_reachable-decoder-comparison/decoder_tables.json),
  [cumulative closure](../../experiments/E8V_2026-11-10_reachable-decoder-comparison/DOMAIN_RECOVERY_CLOSURE.json).
- [First domain failure](../../experiments/E8D_2026-11-10_frozen-decoder-comparison/domain_failure_registration.json),
  [130-test XML](../../experiments/E8V_2026-11-10_reachable-decoder-comparison/software_tests.xml).

```bash
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python scripts/verify_e8_decoder_domain.py
```
