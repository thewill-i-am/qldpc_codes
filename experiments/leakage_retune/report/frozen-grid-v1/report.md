# Leakage after gap-specific retuning

**4/4 reference gates meet all three scalar targets. 8/8 numerical refinement checks pass.**
Both numerical comparisons pass at every tested spacing.

[One-page comparison (PDF)](comparison.pdf) · [Role data (CSV)](roles.csv) · [Refinement data (CSV)](refinements.csv) · [Typed summary (JSON)](summary.json) · [SHA-256 manifest](manifest.json)

## What changed at the reference resolution?

Full arm, one block, nine levels per mode, maximum step 0.00625 ns. Each cell shows **original → retuned**. All three columns are percentages; the limits are 0.10% mean leakage, 0.10% worst leakage and 99% minimum overlap.

| Gap (µm) | Mean leakage (%) | Coherent worst leakage (%) | Target overlap (%) | Scalar gate |
|---:|---:|---:|---:|:---|
| 80 | 0.40538 → 0.01803 | 1.80137 → 0.06894 | 98.65667 → 99.06470 | FAIL → PASS |
| 100 | 0.29733 → 0.01087 | 1.25405 → 0.04172 | 98.97748 → 99.15173 | FAIL → PASS |
| 120 | 0.23202 → 0.00751 | 0.93378 → 0.02862 | 99.21614 → 99.15237 | FAIL → PASS |
| 160 | 0.16309 → 0.00413 | 0.58860 → 0.01568 | 98.98974 → 99.31783 | FAIL → PASS |

A positive reduction means less leakage. Percentage points (pp) are absolute; the parenthesized percentages use the original leakage as denominator.

| Gap (µm) | Mean reduction, pp (relative) | Worst reduction, pp (relative) | Overlap gain, pp |
|---:|---:|---:|---:|
| 80 | +0.38735 (+95.55%) | +1.73244 (+96.17%) | +0.40802 |
| 100 | +0.28647 (+96.35%) | +1.21233 (+96.67%) | +0.17425 |
| 120 | +0.22451 (+96.76%) | +0.90516 (+96.94%) | -0.06377 |
| 160 | +0.15897 (+97.47%) | +0.57292 (+97.34%) | +0.32809 |

## Does the retuned endpoint converge?

Change only one resolution parameter at a time. **Time:** L9/0.0125 vs L9/0.00625 ns. **Basis:** L9/0.0125 vs L11/0.0125 ns. Only one global phase may be aligned. Map operator norm ≤ 2×10⁻⁴; absolute mean and worst leakage shifts each ≤ 2×10⁻⁴ **in probability fraction** (0.020 pp); full-column isometry defect < 10⁻⁹. Overlap shift is diagnostic, not an additional refinement cutoff.

| Gap (µm) | Time vs | Map norm | Mean shift (fraction) | Worst shift (fraction) | Overlap shift (fraction) | Isometry norm | Numerical check |
|---:|---|---:|---:|---:|---:|---:|---|
| 80 | reference | 1.78329e-05 | 1.14851e-10 | 7.57784e-10 | 1.78942e-08 | 7.418e-11 | PASS |
| 80 | basis | 1.25063e-05 | 1.42347e-07 | 2.33826e-06 | 5.40059e-07 | 4.589e-11 | PASS |
| 100 | reference | 1.72984e-05 | 2.92555e-12 | 4.18477e-10 | 1.96436e-08 | 1.292e-10 | PASS |
| 100 | basis | 7.97187e-06 | 8.46769e-08 | 1.52543e-06 | 3.16541e-07 | 6.437e-11 | PASS |
| 120 | reference | 1.74204e-05 | 9.61311e-11 | 4.06941e-10 | 1.78535e-08 | 6.793e-11 | PASS |
| 120 | basis | 5.60546e-06 | 6.62571e-08 | 1.08655e-06 | 2.20047e-07 | 7.648e-11 | PASS |
| 160 | reference | 1.76049e-05 | 1.17922e-10 | 2.38804e-10 | 2.56669e-08 | 7.642e-11 | PASS |
| 160 | basis | 3.09298e-06 | 3.2847e-08 | 1.9431e-07 | 1.03644e-07 | 6.645e-11 | PASS |

Largest shifts across the eight comparisons: map norm 1.78329e-05; mean loss 1.42347e-07, worst loss 2.33826e-06 and overlap 5.40059e-07 (absolute probability fractions). Maximum isometry defect across all 12 roles: 1.29205e-10.

## Method and scope

The original study drove every spacing with one waveform. This experiment froze one waveform per spacing before validation. Each simulation covers the same 2031.735662024877 ns block: two physical CZs, eight microwave rotations, settling intervals, and the intervening 150 ns idle. Each CZ hold has 65 anchors with raised-cosine interpolation; the correction is bounded by ±0.015 Φ₀. IQ controls and virtual frames are part of the pinned candidate. There is no phase fit on readback.

The full four-mode Hamiltonian includes all six couplings, with charge states −22…22 (N22). All 16 idle-dressed inputs propagate to the same dressed computational readout. In the fixed nominal rotating frame, the projected map M is compared to the two-CNOT target X0→D4 and X1→D5. For its singular values s, mean loss is 1 − mean(s²), and worst loss is 1 − min(s²): the maximum over arbitrary **coherent superpositions**, not the largest loss among basis inputs. Target overlap is the Haar mean including lost population. There is no projection renormalization, erasure, or selective reset.

These are deterministic closed-system gate-block simulations. The checks do not model device bandwidth, control-line transfer functions, or decoherence, and give no QEC or logical-error inference.

A separate [frozen-control delivery stress test](../../sensitivity/README.md) used a reduced full-chronology model. At all four gaps, common ±0.1% microwave gain passed, while shifting the base amplitudes of both CZ pulses by ±0.0001 Φ₀ failed the overlap and both leakage targets. Worst leakage across those flux perturbations ranged from 0.6755% to 1.3161%. These are specified perturbations, not measured device errors; nominal gate success is sensitive to flux delivery.

## Evidence and reproduction

The 80, 120 and 160 µm originals are the archived Q2 `gates.full/<role>` records. The nominal 100 µm original is the selected ML full-arm **first cycle**: `finest_results.full` for the reference, `reference_results.full` for time, and the registered L11 full job for basis. Every row of `roles.csv` compares like resolutions. Role-specific source paths, field selectors and hashes are in `summary.json`.

| Gap (µm) | Frozen waveform | Original reference | Retuned scalar gates: reference / time / basis | Compact readbacks |
|---:|---|---|---|---|
| 80 | [gap80_v1](../../modulation/pilots/gap80_v1.json) | [baseline](../../../../docs/experiments/E9S_2026-11-29_q2-intake/lecture-data/d80-three-role-exact-diagnostic.json) | PASS / PASS / PASS | [reference](readback/d80-reference/) · [time](readback/d80-time/) · [basis](readback/d80-basis/) |
| 100 | [gap100_v1](../../modulation/pilots/gap100_v1.json) | [baseline](../../../../docs/experiments/ML_2026-11-09_coherent-memory-loop/jobs/dadcac0f6d5e022a63da58c91185fb1dd9e9ab02534009f00b7b253d6948c60a/result.json) | PASS / PASS / PASS | [reference](readback/d100-reference/) · [time](readback/d100-time/) · [basis](readback/d100-basis/) |
| 120 | [gap120_v1](../../modulation/pilots/gap120_v1.json) | [baseline](../../../../docs/experiments/E9S_2026-11-29_q2-intake/lecture-data/d120-three-role-exact-diagnostic.json) | PASS / PASS / PASS | [reference](readback/d120-reference/) · [time](readback/d120-time/) · [basis](readback/d120-basis/) |
| 160 | [gap160_margin](../../modulation/pilots/gap160_margin.json) | [baseline](../../../../docs/experiments/E9S_2026-11-30_d160/d160-three-role-exact-diagnostic.json) | PASS / PASS / PASS | [reference](readback/d160-reference/) · [time](readback/d160-time/) · [basis](readback/d160-basis/) |

[Freeze decision](../../FREEZE.md) · [Training method](../../modulation/README.md) · [Frozen grid](../../final_grid.py) · [Replay](../../validation/replay.py) · [Endpoint audit](../../validation/endpoint.py) · [Original tolerances](../../../../configs/e6_memory_loop.json)

See [run instructions](../README.md). The compact package retains the original plan, result, controls and candidate bytes, the endpoint file hash, and the 16-dimensional maps, target, frame, witness and Gram matrices. Use `summarize.py --verify` to recheck the tables without the large physical columns.
