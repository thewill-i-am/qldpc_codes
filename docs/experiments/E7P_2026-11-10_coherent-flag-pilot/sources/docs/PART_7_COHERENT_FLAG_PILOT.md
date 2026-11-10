# E7P — Coherent/flag-aware circuit integration and fixed-decoder sampling loop

Part 6 checkpoint `1d7565b` is committed on `research/part-6-channel-validation`.
This new experiment runs on `research/part-7-circuit-fault-integration` and uses
only the conditional first-window scope demonstrated by E6W2. No operation is
copied onto later windows or all 32 edges.

## Exact integration

Preserve all 32 raw measurements, actual measurement/reset ordering, SI1000
noise and original measurement-to-detector/logical converter. Sample every
local-flag sector with its full probability and retain coherent live-sector
density matrices. Conditional branch normalization is part of complete quantum
trajectory sampling, not computational-return postselection. Only bounded
floating-point probability corrections <=1e-9 are permitted and recorded.

The deferred raw-record observables commute. Gaussian elimination on their
environment-X components separates uniform environment bits from commuting
Pauli measurements of the <=4-qubit arbitrary coherent core. Joint Born
probabilities of those core measurements are evaluated directly. The actual
Pauli-noise channels are sampled categorically, including mutually exclusive
two-qubit errors and complete depolarization in the `randomize` extension.
This is an exact sampler for the declared hybrid model, not a Pauli twirl of
the physical four-mode process.

As an independent integration certificate, factor only the declared Pauli
noise into equivalent binary XOR mechanisms and use a Walsh-Hadamard transform
over the full 16-detector/two-logical-bit space. An exhaustive 65536-entry table
of the unchanged baseline BP+OSD decision gives a positive decoded-failure POVM
for each input sector. This computes exact finite-model rates and checks the
sampled complete joint distribution, not merely detector singles.

## Frozen arms and decoder

- Baseline via an ideal local window and an independent native Stim baseline.
- Full physical process; preparation-specific matched independent pair process.
- No-parasitic Hamiltonian process and its own matched independent pair process.
- All twelve X/Z memory, dark/randomize bridge and 0/.5/1 leaked-readout contexts.
- The baseline SI1000 DEM, BP+OSD product-sum/80 iterations/OSD_0 settings and
  one-thread decoder stay fixed for every arm. Flags are recorded but the frozen
  decoder receives only its original 16 detector bits. This is a deliberately
  flag-unaware baseline decoder comparison; no erasure-side-information tuning.

## Pilot admission

Before scientific sampling, check:

1. Exhaustive decoder lookup agrees with direct decoding on repeated/reordered
   probes, and effective settings match the saved G1 contract.
2. All raw record singles and fixed random parity probes of the ideal-window
   model recover independent full-circuit Heisenberg responses within 1e-10,
   including deterministic X5/Z4 insertion signatures. The original Stim
   converter agrees bit-for-bit on arbitrary 32-bit records.
3. All 142 E6W observables for every physical/control arm agree within 1e-9.
   The full 2^18 reference joint distribution independently reproduces the
   decoded-failure POVM. Time/basis decoded-risk variations must be <=2e-4.
4. A 1024-shot pilot per physical/control arm passes a predeclared simultaneous
   Hoeffding sanity bound at family false-alarm .001. This gate is not an effect
   significance test and pilot shots are excluded from the final cohort.

## Fixed sampling loop and uncertainty

After all pilots pass and the measured cost forecast fits, run 5000 then 50000
**total** shots per arm, split into two independent repeat streams (2500 then
22500 additional shots per repeat). Seeds are deterministic hashes of the
registered master seed, context, arm, stage and repeat. Native Stim baselines
provide independent final 50000-shot checks. Primary failures include any
incorrect decoded logical bit in every sector; no leakage shots are discarded.

Report counts, shots, flag frequencies, per-arm 95% Wilson intervals and exact
Clopper-Pearson bands Bonferroni-adjusted across the 52 final arms. Derive
conservative simultaneous differences/ratios from those bands; retain infinite
ratio bounds if a denominator includes zero. Exact finite-model rates are
reported separately from Monte Carlo estimates and their uncertainty. No
effect-based optional stopping, decoder retuning or hypothesis averaging occurs.

## Limits and stopping

At most 48 jobs, 7200 active seconds, 1800 s/job and 512 MiB raw output; two
single-thread workers and 8 GiB aggregate ceiling. Reserve 180 s for final
analysis. Preserve failed attempts and stop at a failed gate, resource cap or
the fixed final cohort. Tests/export/read-only verification are separate.
The loop may yield resolved conditional model differences without establishing
a unique hardware prediction: E6W leakage-response/coordinate assumptions and
its full-state limitations remain. No new Hamiltonian/EM, coupling sweep,
spacing threshold, decoder change, push or further commit is included.
