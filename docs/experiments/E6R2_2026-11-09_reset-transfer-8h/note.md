# E6R2_2026-11-09_reset-transfer-8h — reset/preparation transfer

**Scientific status:** `RESOURCE_OR_EXECUTION_LIMITATION`.
**Execution:** 2/6 successful/defined jobs; 13250.816 active seconds of 28800.

The old E6R basis, domain selection and pilot are reused with exact-byte provenance. New full-H propagation starts from the declared reset/plus-prepared domain, with absolute carrier time and software offsets retained.

The physical boundary remains an ideal isolated-level X readout, unbiased leaked assignment, all-level ground reset and ideal lab-frame H01 preparation. This is a two-motif benchmark, not a full BB8 syndrome-round simulation or hardware reset calibration.

## Decisions

Execution limitation: `TimeoutError: Per-job wall limit reached`. Partial results and attempted jobs are preserved.

Uniform compression bounds concern the finite reference. Time/basis margins are observed on the declared probes, not rigorous hardware or continuum uncertainty bounds. No generic round reuse, decoded QEC result or automatic full G6 admission is inferred.

## Evidence

- [Review](review.json), [closure](closure.json), [jobs](worker_jobs.csv), [instrument library](instrument_library.json).
- [Registration](registration.json), [manifest](EXPORT_MANIFEST.json), [delivery checks](delivery_verification.json).
- Protocol: [authorized eight-hour successor](../../PART_6_RESET_TRANSFER_8H.md).

Software tests: 107; failures 0; errors 0.
Read-only verification: `scripts/verify_e6_reset_transfer_8h.py`.
