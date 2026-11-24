# E8V_2026-11-10_reachable-decoder-comparison — frozen decoder comparison

**Status:** `PASS_REGISTERED_DECODER_COMPARISON`.
Execution: 8 jobs, 113.765 active seconds of 3600.

Both methods use the same baseline DEM/priors, frozen BP+OSD/BP+LSD configurations and flag-unaware input. Physical channels, records, hypotheses, seeds and original primary intervals remain unchanged. No new shots or Hamiltonian propagation.

- x: 5998 differing decisions out of 65536; identical=False.
- z: 6025 differing decisions out of 65536; identical=False.
Paired arms: 52; paired records: 2600000; interval resolutions: {'LSD_LOWER': 0, 'LSD_HIGHER': 0, 'UNRESOLVED': 52}; Holm rejections: 0.

[Paired counts and intervals](paired_counts.csv), [exact conditional grid](exact_decoder_grid.csv), [numerical checks](numerical_checks.csv).

Same baseline-model mismatch is present for both methods; no oracle correlated/leakage-aware prior is introduced. These are conditional BB8 results, not universal decoder ordering or hardware/spacing claims.

- [Registration](registration.json), [review](review.json), [closure](closure.json), [decision tables](decoder_tables.json).
- [Protocol](../../PART_8_DECODER_COMPARISON.md). Read-only audit: `scripts/verify_e8_decoder_comparison.py`.
