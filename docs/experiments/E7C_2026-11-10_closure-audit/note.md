# E7C_2026-11-10_closure-audit — E7 software closure

**Status:** `PASS_E7_SECTOR_AND_CHANNEL_MIXTURE_CLOSURE`.
Execution: 12 jobs, 301.173 active seconds of 3600.

The parent E7R 50000-shot cohorts, intervals, sources and stopping decision remain unchanged. This is a separate representation-only audit, not a physical coupling sweep.

- sector_state_cases: 384
- sector_operator_cases: 192
- mixture_cases: 336
- maximum_operator_error: 1.3322676295501878e-15
- maximum_character_error: 1.887379141862766e-15
- maximum_conditional_data_error: 2.7755575615628914e-17
- maximum_affine_rate_error: 5.134781488891349e-16
- maximum_full_distribution_error: 5.551115123125783e-16
- diagnostic_sampling_shots: 196608

Complete flag sectors are tested without rare-event dilution. Fresh-wire renaming preserves physical labels, actual resets, raw records and conditional data. The convex parameter s mixes entire channels; it is not geometry, coupling strength or an amplitude interpolation.

The original single-insertion codec/leakage-response qualifications remain. Passing does not calibrate hardware or validate arbitrary later-window reuse.

- [Registration](registration.json), [review](review.json), [resource closure](closure.json).
- [Protocol](../../E7_CLOSURE_AUDIT.md). Read-only audit: `scripts/verify_e7_closure.py`.
