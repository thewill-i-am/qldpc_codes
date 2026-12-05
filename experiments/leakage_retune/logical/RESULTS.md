# Logical failure after leakage retuning

Full process versus the published 100 µm pulse policy at the **same gap**. One complete three-round BB8 shot fails if either logical prediction is wrong. Rates are **percent**; Δ in the following table is **old minus new** in percentage points (pp). Positive is a reduction. Reference L9/N22/0.00625 ns, dressed flags, dark continuation, fair leaked bit, SI1000 0.001, frozen BP+OSD. Only the first-layer two-CNOT insertion is replaced; no reset intervention.

| Gap (µm) | Memory | Original full (%) | Retuned full (%) | Δ (pp) | Retuned own-matched (%) | Retuned cross terms off (%) |
|---:|:---:|---:|---:|---:|---:|---:|
| 80 | X | 8.166494 | 7.830599 | +0.335896 | 7.828315 | 7.824653 |
| 80 | Z | 8.139629 | 8.337958 | -0.198330 | 8.381601 | 8.399237 |
| 100 | X | 8.182180 | 7.809944 | +0.372236 | 7.808521 | 7.792547 |
| 100 | Z | 8.054116 | 8.416342 | -0.362226 | 8.448767 | 8.436435 |
| 120 | X | 8.062495 | 7.792156 | +0.270339 | 7.790909 | 7.780978 |
| 120 | Z | 7.992236 | 8.458359 | -0.466123 | 8.483605 | 8.459601 |
| 160 | X | 8.014433 | 7.772982 | +0.241451 | 7.772188 | 7.764833 |
| 160 | Z | 7.948059 | 8.338274 | -0.390215 | 8.352661 | 8.331194 |

Retuning lowers the full-process failure rate in X and raises it in Z for every matched reference context, under both decoders. With these pulses, 160 µm has the lowest BP+OSD X rate and 80 µm the lowest Z rate in all six response rules at each resolution. The dark/fair Z advantage of 80 over 160 µm is only 0.000315 pp. Each geometry has its own pulse here; this is a ranking of layout–pulse combinations. The two gate policies differ in their whole coherent output, not solely in how much they leak.

Across 96 same-gap reference comparisons, retuned full/off ranges from 0.99270198 to 1.00234978. The largest is at 100 µm, X, dark/0.0, BP_OSD. Across the five nominal Q1 settings, BP+OSD full and own-matched ratios to each curve’s own zero range from 0.99254539 to 1.00546428. Q1 uses the pulse trained at 100 µm and a=1, not retrained at each strength.

## Where did the Z change occur?

The contributions below are unconditional pieces of the total failure probability. They use the preexisting endpoint leakage convention and are not the effect of an intervention. The difference in the no-endpoint-leak branch includes changes in branch weight and surviving state; it does not uniquely identify a Pauli fault or exclude a transient excursion.

| Gap (µm) | Basis | Δ joint failure with leakage (pp) | Δ joint failure without leakage (pp) | Net Δ (pp) |
|---:|:---:|---:|---:|---:|
| 80 | X | +0.220786 | +0.115110 | +0.335896 |
| 80 | Z | +0.177814 | -0.376144 | -0.198330 |
| 100 | X | +0.160656 | +0.211581 | +0.372236 |
| 100 | Z | +0.128327 | -0.490552 | -0.362226 |
| 120 | X | +0.117096 | +0.153243 | +0.270339 |
| 120 | Z | +0.098420 | -0.564544 | -0.466123 |
| 160 | X | +0.070454 | +0.170997 | +0.241451 |
| 160 | Z | +0.068551 | -0.458766 | -0.390215 |

## Reproduction

[One-page plots](logical_failure.pdf) · [288 four-gap rows](four-gap-v1/rates.csv) · [five-strength Q1 rows](q1-v1/rates.csv) · [nominal sector diagnostics](four-gap-v1/reference_sectors.csv) · [Monte Carlo](four-gap-v1/mc.csv) · [input hashes](four-gap-v1/receipt.json).

The physical arms share identical drives, frames and full-derived coordinates at a given gap; the off arm removes only the four cross-pair terms after inversion. Each arm has its own matched product of the actual flagged pair marginals. The full/off arms cover the three original numerical roles. Interior Q1 points are reference-step only. Upper-level and time-step comparisons do not establish physical device calibration.

The scorer used the unchanged archived circuit measurement mapping and frozen reachable-domain decisions (16 detectors, two logical bits). It built all 16 subnormalized flagged states, integrated the unchanged suffix exactly, and cross-checked the 8 reference dark/fair cells for each arm/decoder with independent full joint laws (max absolute discrepancy 4.02e-16). A separate fixed-N sample used 50,000 shots per gap/basis/arm for dark/fair, 1,600,000 unique records, shared across decoders. Wilson intervals are marginal 95%, not simultaneous tests. Six-response ranges are modeling assumptions, not statistical intervals.

From the isolated worktree root: `py=/home/aguilw/quantum-metal/.venv/bin/python; "$py" -I -B experiments/leakage_retune/logical/report.py` verifies both compact archives and regenerates these tables/figure. See [workflow and raw replay](README.md). No new pulse optimization or robustness study was used.
