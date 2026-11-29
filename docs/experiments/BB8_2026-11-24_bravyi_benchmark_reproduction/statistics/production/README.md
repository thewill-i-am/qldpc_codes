# Campaign VI · Final fixed-N statistics

**All three points met the registered precision limit.** Against the matched
Nature Fig. 3a coordinates, `p=0.004` was consistent under the frozen ratio
rule. The primary point `p=0.003` and the third point `p=0.005` were
inconclusive. No point met the rule for a graph-coordinate discrepancy.

[Compact JSON](summary.json) · [CSV](summary.csv) · [Full analysis](analysis.json) ·
[Matched reference coordinates](matched_references.json) · [SHA-256 manifest](manifest.json)

| Physical `p` | Failures / shots | Local normalized `p_L` (95% CI) | Relative wider side | Local CI overlaps graph y range? | Conditional local/reference ratio | Frozen interpretation |
|---:|---:|---:|---:|:---:|---:|---|
| 0.003 (primary) | 536 / 18,400 | 0.00491507 [0.00450851, 0.00534820] | 8.81% | No; below | [0.782662, 0.990945] | **Inconclusive:** crosses the lower 0.80 limit. |
| 0.004 | 450 / 5,000 | 0.01559556 [0.01419581, 0.01709295] | 9.60% | Yes | [0.938640, 1.206302] | **Graph-coordinate consistent:** fully inside [0.80, 1.25]. |
| 0.005 | 526 / 2,400 | 0.04039377 [0.03706203, 0.04392791] | 8.75% | No; above | [1.092391, 1.381943] | **Inconclusive:** crosses the upper 1.25 limit. |

The [frozen method](../README.md#agreement-decision-pointwise) used six noisy
cycles for BB `[[72,12,6]]`, one block union-failure indicator per shot, and
the exact transformation of both binomial CI endpoints. The two ideal
closing cycles are excluded from the normalization. The matched marker's
horizontal range contains each frozen `p`: respectively
`[0.00299604, 0.00300962]`, `[0.00399535, 0.00401345]`, and
`[0.00499495, 0.00501757]`. The run matches the registered released-source
protocol in the local compatibility environment; the authors' historical
environment and streams are unknown.

The ratio bounds divide the local 95% CI endpoints by the opposite endpoints
of the graph's **plotting-coordinate** range. Direct interval overlap asks a
different question from containment in the practical ratio band: lack of
overlap at `0.003` and `0.005` does not suffice for a discrepancy verdict.
Author counts and pointwise sampling CIs are unavailable; the reference
coordinate range does not account for that unknown sampling uncertainty.
These are conditional pointwise comparisons of the three displayed markers.
They do not establish two-sample equivalence, a curve-wide result, or a BB8 result.

## Measured figures

| Figure | Files | Reading |
|---|---|---|
| Normalized comparison | [PDF](comparison.pdf) · [PNG](comparison.png) | Local exact 95% CI versus separate graph x/y coordinate uncertainty. |
| Relative discrepancy | [PDF](discrepancy.pdf) · [PNG](discrepancy.png) | Conditional ratio bounds as percentages relative to the reference; green marks the practical band, −20% to +25%. |
| Runtime | [PDF](runtime.pdf) · [PNG](runtime.png) | Setup and replay wall durations versus the sum of production-worker durations; the latter is not elapsed campaign wall time. |

The campaign clock recorded **1,296.240 s** elapsed and **5,623.755 allocated
worker-seconds**. The three setup-only missing supervisor exits were matched
to completed setup records; the verifier confirmed all online and replay
jobs and the terminal readback. All 132 unique production chunks were
recounted: **25,800 shots and 1,512 failures**, with all three 40-shot matched
replays excluded. The earlier [planning checks](../FIXED_N_PLANNING.md) remain
prospective records.

## Rebuild and verification

From the repository root, use a fresh output directory:

```sh
c=docs/experiments/BB8_2026-11-24_bravyi_benchmark_reproduction
python "$c/production/verify_ledger.py"
python scripts/analyze_bravyi_benchmark.py \
  --design "$c/production_design.json" \
  --paper-reference "$c/paper/nature_fig3a_bb72_raw_reference.json" \
  --production-registration "$c/production/registration.json" \
  --production-readback "$c/production/readback/0000.json" \
  --output-dir /tmp/opencode/cvi-statistics-rebuild \
  --label 'Campaign VI · fixed-N BB72 production'
```

The portable ledger audit verified 418 files. A separate readback counted
the raw outcome strings, recomputed both binomial endpoints by inverting
binomial tails, and checked the transformed intervals and ratio bounds.
All six figure files were opened or decoded and all manifest hashes checked.
