# E7P_2026-11-10_coherent-flag-pilot — coherent/flag-aware E7 pilot

**Status:** `INTEGRATION_OR_RESOURCE_LIMITATION`.
**Part 6 checkpoint:** `1d7565b2ca1749448fc4cb27682f9ec294f43a05`.
**Execution:** 14 jobs, 46.215 active seconds of 7200.

The registered coherent window is inserted once at the validated first CX batch. All raw measurements, actual resets, SI1000 noise and the frozen flag-unaware BP+OSD decision are retained. No coherent process is Pauli-twirled and no leakage shots are discarded.

An exact small-core Clifford sampler generates complete records. Independent XOR-noise Fourier transforms over all 2^18 detector/logical outcomes certify finite-model decoded rates against the frozen exhaustive decoder table. Those exact rates are not hardware predictions or sampling confidence intervals.


Integration/resource limitation: `RuntimeError: Job failed at /mnt/c/Users/aguilw/qldpc-correlated-noise/results/e7/E7P_2026-11-10_coherent-flag-pilot/jobs/217c512c7bc3b4950aab7b465838600a4d7ce34edbe232054ee0ced8c14614ea: AssertionError: ('full', 'reference', 0.0014224223983343443)`. Completed and failed attempts are retained; no unconfirmed final cohort is inferred.

## Scope and stopping decision

Conditional single-window integration only. The canonical logical-coordinate codec and external leaked-input gate/readout hypotheses remain those of E6W; this is not full-device dynamics, generic repeated-window injection, a coupling/spacing crossover or unconditional hardware logical risk. Decoder mismatch is deliberately fixed by using the original baseline decoder for every arm.

- [Registration](registration.json), [review](review.json), [closure](closure.json), [raw inventory](raw_inventory.json).
- [Frozen decoder lookup tables](decoder_tables.json), [protocol](../../PART_7_COHERENT_FLAG_PILOT.md).
- Read-only audit: `scripts/verify_e7_pilot.py`. Large raw samples/compiled kernels remain ignored and hash-inventoried.
