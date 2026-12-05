# Frozen waveform delivery-error panel

At **each of 80, 100, 120 and 160 µm**, both common IQ gain errors passed all three endpoint criteria. Both common CZ base-amplitude offsets failed **each** criterion. The zero-error control passed at every gap. This is secondary evidence from a deterministic reduced-model screen: the counts describe the specified cases, not hardware yield, confidence bounds, or a continuous tolerance interval.

| Gap (µm) | Zero: mean final leakage | Zero: coherent worst final leakage | Zero: target overlap | Nonzero cases passing | Including zero |
|---:|---:|---:|---:|---:|---:|
| 80  | 0.00017996 | 0.00068766 | 0.99064504 | 2/4 (50%) | 3/5 (60%) |
| 100 | 0.00010848 | 0.00041623 | 0.99151544 | 2/4 (50%) | 3/5 (60%) |
| 120 | 0.00007491 | 0.00028530 | 0.99152170 | 2/4 (50%) | 3/5 (60%) |
| 160 | 0.00004114 | 0.00015621 | 0.99317636 | 2/4 (50%) | 3/5 (60%) |

Metrics are **fractions**. Across the eight flux-offset cases, mean leakage ranged from 0.001594 to 0.003107, coherent worst leakage from 0.006755 to 0.013161, and overlap from 0.545754 to 0.578113. Across the eight IQ-gain cases, the lowest overlap was 0.990618 and the largest worst leakage was 0.000688. [panel.csv](panel.csv) gives unrounded metrics, individual threshold decisions and refinement differences for every gap and case; [summary.csv](summary.csv) gives the two denominators. [Run metadata](run.json) identifies the originating screen and waveform pins.

## Exactly what was tested

One waveform per geometry, verified against the SHA-256 pins in [final_grid.py](../final_grid.py): `gap80_v1`, `gap100_v1`, `gap120_v1`, `gap160_margin`. Each was scored at these five discrete points, one error type at a time:

| Case | Change to both CZ drives | Common gain on all eight IQ pulses |
|---|---|---:|
| `zero` | none | 1 |
| `flux_minus`, `flux_plus` | add −0.0001 or +0.0001 Φ₀ to each base amplitude `A` | 1 |
| `iq_minus`, `iq_plus` | none | 0.999 or 1.001 |

Multiplying each complete CZ drive by 1.001 would violate the 0.015 Φ₀ absolute anchor allowance: peak absolute offsets are 0.015 Φ₀ at 80/100/120 µm and 0.014988276 Φ₀ at 160 µm. The tested fallback changes the ramp height (`(A + δ) × ramp_shape`) and translates the hold (`A + δ + c(t)`), retaining the original 65 corrections per hold, cosine interpolation, ramp shapes, zero drive endpoints and idle. It is neither a constant DC bias throughout the schedule nor a complete-drive gain. IQ gain multiplies each `scale`, affecting I and the DRAG quadrature together. No clipping, smoothing or combined flux/IQ error was tested.

The two CZ slots, eight rotations, settling intervals and 150 ns idle retain their absolute times: 540 to 2571.735662024877 ns, duration **2031.735662024877 ns**. Carriers, detunings, pulse phases and origins, all internal reference frames, and the output calibration angles are the frozen values. There was no fit or reselection.

## Metrics and numerical check

The 210-state four-mode model propagates all 16 input columns through the complete chronology. From the final unnormalized computational map `M`, mean leakage is `1 − tr(M†M)/16`; worst leakage is `1 − λmin(M†M)` over coherent input superpositions. Target overlap is the Haar-average overlap with the ideal two-CNOT target including population loss. Passing requires **mean ≤ 0.001, worst ≤ 0.001 and overlap ≥ 0.99**. The separate full-column isometry guard was below 6.4e−13 throughout.

All reported scores use 32 exact spectral midpoint exponentials per hold-anchor interval, 256 steps per flank, 0.25 ns IQ steps, 41 flux knots and 9 local levels (total-excitation cap 6). At 16 versus 32 hold substeps **no individual threshold decision changed** in any of the 20 cases. The largest absolute changes were 1.27e−5 in mean leakage, 5.18e−5 in worst leakage and 3.92e−5 in overlap (upper bounds rounded outward). This is a hold-discretization check within the reduced screen. It does not test a full-tensor model or validate hardware error sizes.

## Reproduce

From the isolated worktree root, with a fresh output destination (`panel.py` refuses to overwrite its CSVs or provenance):

```bash
taskset -c 8 prlimit --as=2147483648:2147483648 -- timeout 1500s \
  /home/aguilw/quantum-metal/.venv/bin/python -IB experiments/leakage_retune/sensitivity/panel.py
```

The script imports only the pins from the grid driver and uses the existing reduced endpoint and scoring routines. Matching nominal commissioning rows were reused at 16 substeps for every gap and at 32 for 80 µm. All 16 nonzero cases are new; no matching four-freeze stress panel was found. [run.json](../../../results/leakage_retune/sensitivity/run.json) records source hashes, grid parameters, environment and reuse. The serial run used CPU 8, one BLAS thread, a 2 GiB address-space limit, 458188 KiB peak RSS and 449 s elapsed. There is no sampling or random seed.
