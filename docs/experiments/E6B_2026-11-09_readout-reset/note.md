# E6B — Readout/reset transfer of the inherited endpoint surrogate

**Run:** `E6B_2026-11-09_readout-reset`. **Status:** fixed boundary family completed;
general boundary transfer is not validated. This is a new saved-state analysis
on `research/part-6-channel-validation`, based on `b34ac4a`.

## Scope and method

The [registered protocol](../../PART_6_BOUNDARY_VALIDATION.md) compares complete
ML reference states with SC reconstructed states at one and three motif blocks,
for full and no-parasitic arms. Physics, controls and the shared full-arm dressed
input embedding are inherited unchanged. No new propagation is performed.

Twelve readout hypotheses per case combine X/Z readout, leaked-level assignment
zero/one/unbiased and direct isolated-level versus nested computational/leakage
readout. Branch probabilities are unconditional. Reset families are complete
all-level ground reset and computational reset preserving the leaked block.
The probes include every 6^4 product input. These are theoretical boundary
hypotheses, not measured device responses.

## Results

| Arm / blocks | Largest readout probability error | All-level reset trace distance | Partial-reset trace distance |
|---|---:|---:|---:|
| Full / 1 | 4.653e-7 | 5.397e-5 | 5.589e-5 |
| Full / 3 | 6.001e-6 | 3.363e-4 | 4.068e-4 |
| No parasitic / 1 | 1.359e-4 | **9.614e-3** | **9.638e-3** |
| No parasitic / 3 | **1.091e-3** | **3.104e-2** | **3.118e-2** |

Against the 1e-3 absolute budget, **two of 48 readout comparisons and four of
eight post-reset state comparisons fail**. The registered resolved-contrast
checks retain **344 failing input/outcome comparisons**; these are deterministic
checks, not Monte Carlo failure counts or logical error rates.

All readout/reference and reset/reference numerical checks pass. The largest
reset reference variation is 1.541e-4 versus 2e-4. Both reset families remain
geometrically covered by the larger SC basis, so span coverage does not validate
the surrogate generator's state predictions.

## Matched-marginal lesson

The product control derived from maximally mixed spectator Choi marginals
preserves that convention, but its operational single-bit marginals differ by
as much as **0.17250** on tested inputs. For the fixed noisy BB8 prefix product
preparations, separately constructed linear product POVMs match operational
singles within **3.50e-10**. This is a preparation-specific endpoint control,
not a universal matched-marginal quantum fault process for repeated rounds.

## Closure and evidence

Four jobs used **133.987 active seconds** of 3600, with **15.607 MiB** raw output
against 256 MiB. No additional surrogate search was admitted. The successor
[E6I](../E6I_2026-11-09_reset-instruments/note.md) changes representation by
deriving an instrument directly from the reference; it preserves these failures.

- [Readout checks](readout_checks.csv), [reset checks](reset_checks.csv),
  [contrast checks](contrast_checks.csv), [overview](overview.png).
- [Complete review](review.json), [resource closure](closure.json),
  [sealed manifest](EXPORT_MANIFEST.json), [delivery checks](delivery_verification.json).
- Independent read-only audit: `scripts/verify_e6_boundaries.py`; 131 sealed files
  and 192 POVM positivity/normalization checks pass, with reset-probe maxima and
  failure labels read back from saved CSVs. This verifies delivery consistency;
  it does not convert scientific failures into passes.

Full G6 remains open. There is no decoded QEC or hardware logical-risk result.
