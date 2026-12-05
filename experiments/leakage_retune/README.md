# BB8 · gap-specific leakage recalibration

**Result:** each gap-specific waveform meets the three endpoint targets (mean and coherent worst leakage ≤0.10%, overlap ≥99%) at all three full-H validation resolutions. All eight numerical comparisons pass. These are closed-system simulations at nominal control delivery; a deterministic flux-offset stress test fails, so the controls are not qualified for hardware delivery.

| Gap | Original worst leakage | Retuned worst leakage | Retuned mean leakage | Retuned overlap | Final pulse file |
|---:|---:|---:|---:|---:|---|
| 80 µm | 1.80137% | 0.06894% | 0.01803% | 99.06470% | [80 µm](modulation/pilots/gap80_v1.json) |
| 100 µm | 1.25405% | 0.04172% | 0.01087% | 99.15173% | [100 µm](modulation/pilots/gap100_v1.json) |
| 120 µm | 0.93378% | 0.02862% | 0.00751% | 99.15237% | [120 µm](modulation/pilots/gap120_v1.json) |
| 160 µm | 0.58860% | 0.01568% | 0.00413% | 99.31783% | [160 µm](modulation/pilots/gap160_margin.json) |

Reference: N22, nine levels per transmon, maximum time step 0.00625 ns. The 120 µm overlap decreased by 0.06377 percentage points relative to the original gate, while remaining above target. The 65-anchor flux-hold family, not the preliminary flat-hold seeds under `by_gap/`, supplies the final waveforms. Each final file contains both CZs, the eight IQ drives and the explicit frame updates.

- [Before/after plot](report/frozen-grid-v1/comparison.pdf) · [gate report and comparisons](report/frozen-grid-v1/report.md) · [all 12 before/after rows](report/frozen-grid-v1/roles.csv) · [resolution checks](report/frozen-grid-v1/refinements.csv)
- [Three-round decoded logical failure with the new pulses](logical/RESULTS.md) · [four-gap and five-strength figure](logical/logical_failure.pdf) · [per-context logical probabilities](logical/four-gap-v1/rates.csv)
- [Model and selection](modulation/COMMISSIONING.md) · [freeze pins and thresholds](FREEZE.md) · [physical replay](validation/README.md) · [verify the compact package](report/README.md)
- [Delivery sensitivity](sensitivity/README.md) · [20 signed perturbations/controls, including the four zero-error controls](sensitivity/panel.csv)

The gate result is for one complete two-CNOT block under the same 2031.735662 ns clock. The subsequent circuit analysis used those exact frozen waveforms and the unchanged BB8 decoder: in the reference grid the new pulses lowered failure in X and raised it in Z at all four gaps and for all six leakage-response rules. These are conditional finite-model probabilities.
