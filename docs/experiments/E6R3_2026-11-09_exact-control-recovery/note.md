# E6R3_2026-11-09_exact-control-recovery — reset/preparation transfer

**Scientific status:** `PASS_DECLARED_TWO_BLOCK_TRANSFER`.
**Execution:** 7/7 successful/defined jobs; 9021.686 active seconds of 28800.

The old E6R basis, domain selection and pilot are reused with exact-byte provenance. New full-H propagation starts from the declared reset/plus-prepared domain, with absolute carrier time and software offsets retained.

The physical boundary remains an ideal isolated-level X readout, unbiased leaked assignment, all-level ground reset and ideal lab-frame H01 preparation. This is a two-motif benchmark, not a full BB8 syndrome-round simulation or hardware reset calibration.

## Decisions

Candidate rank 16, output levels 5; paired finite-reference compression bound 3.19560717e-05, observed-reference working bound 5.72088413e-05 versus 8e-5.
A candidate is portable only when the scientific status is PASS; a selected candidate alone does not override failed numerical checks.
- full / time: PASS; maximum quantum-record distance 1.04449463e-05.
- full / basis: PASS; maximum quantum-record distance 1.82458843e-06.
- no_parasitic / time: PASS; maximum quantum-record distance 1.08025613e-05.
- no_parasitic / basis: PASS; maximum quantum-record distance 2.17667351e-06.

Uniform compression bounds concern the finite reference. Time/basis margins are observed on the declared probes, not rigorous hardware or continuum uncertainty bounds. No generic round reuse, decoded QEC result or automatic full G6 admission is inferred.

## Evidence

- [Review](review.json), [closure](closure.json), [jobs](worker_jobs.csv), [instrument library](instrument_library.json).
- [Registration](registration.json), [manifest](EXPORT_MANIFEST.json), [delivery checks](delivery_verification.json).
- Protocol: [authorized eight-hour successor](../../PART_6_RESET_TRANSFER_8H.md).

Software tests: 109; failures 0; errors 0.
Read-only verification: `scripts/verify_e6_reset_transfer_8h.py`.
