# E7R_2026-11-10_record-aligned-pilot — coherent/flag-aware E7 pilot

**Status:** `PASS_SCOPED_E7_INTEGRATION_AND_FIXED_SAMPLING`.
**Part 6 checkpoint:** `1d7565b2ca1749448fc4cb27682f9ec294f43a05`.
**Execution:** 29 jobs, 121.561 active seconds of 7153.784730901942.

The registered coherent window is inserted once at the validated first CX batch. All raw measurements, actual resets, SI1000 noise and the frozen flag-unaware BP+OSD decision are retained. No coherent process is Pauli-twirled and no leakage shots are discarded.

An exact small-core Clifford sampler generates complete records. Independent XOR-noise Fourier transforms over all 2^18 detector/logical outcomes certify finite-model decoded rates against the frozen exhaustive decoder table. Those exact rates are not hardware predictions or sampling confidence intervals.

Final cohort: 52 arms x 50000 shots = 2600000 shots; all pilot shots excluded.
The two independent repeat streams and both fixed main stages are retained. Per-arm Wilson intervals and conservative simultaneous exact-binomial component bands are reported; no effect-based optional stopping or averaging of leakage hypotheses occurs.

## Native and ideal-window baselines

- x / ideal_window: 3836/50000, estimate 0.07672, exact finite-model rate 0.07737504.
- x / native_stim: 3959/50000, estimate 0.07918, exact finite-model rate 0.07737504.
- z / ideal_window: 3919/50000, estimate 0.07838, exact finite-model rate 0.077483048.
- z / native_stim: 3882/50000, estimate 0.07764, exact finite-model rate 0.077483048.

## Exact finite-model leakage-hypothesis ranges

- x / full: 0.0817489463 to 0.0825135416.
- x / independent_full: 0.081004482 to 0.0824432587.
- x / no_parasitic: 0.082291441 to 0.0828580565.
- x / independent_no_parasitic: 0.0817081833 to 0.0828256537.
- z / full: 0.0805411326 to 0.0805619944.
- z / independent_full: 0.0816581864 to 0.0816730326.
- z / no_parasitic: 0.0795975253 to 0.0798036548.
- z / independent_no_parasitic: 0.0799501157 to 0.0801200364.

[Logical-rate counts and intervals](logical_rates.csv), [comparisons](comparisons.csv), [sampling provenance](sampling_counts.csv), [hypothesis sensitivity](hypothesis_sensitivity.csv).

## Scope and stopping decision

Conditional single-window integration only. The canonical logical-coordinate codec and external leaked-input gate/readout hypotheses remain those of E6W; this is not full-device dynamics, generic repeated-window injection, a coupling/spacing crossover or unconditional hardware logical risk. Decoder mismatch is deliberately fixed by using the original baseline decoder for every arm.

- [Registration](registration.json), [review](review.json), [closure](closure.json), [raw inventory](raw_inventory.json).
- [Frozen decoder lookup tables](decoder_tables.json), [protocol](../../PART_7_COHERENT_FLAG_PILOT.md).
- Read-only audit: `scripts/verify_e7_pilot.py`. Large raw samples/compiled kernels remain ignored and hash-inventoried.
