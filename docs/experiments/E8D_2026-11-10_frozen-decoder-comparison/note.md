# E8D_2026-11-10_frozen-decoder-comparison — frozen decoder comparison

**Status:** `DECODER_INPUT_DOMAIN_LIMITATION`.
Execution: 2 jobs, 606.000 active seconds of 3600.

Both methods use the same baseline DEM/priors, frozen BP+OSD/BP+LSD configurations and flag-unaware input. Physical channels, records, hypotheses, seeds and original primary intervals remain unchanged. No new shots or Hamiltonian propagation.


Limitation: `Exhaustive 16-bit enumeration includes 32768 impossible syndromes; native LSD does not return on the isolated invalid input. Reachable converter/DEM support must be certified before lookup.`. Partial and failed outcomes retained.

Same baseline-model mismatch is present for both methods; no oracle correlated/leakage-aware prior is introduced. These are conditional BB8 results, not universal decoder ordering or hardware/spacing claims.

- [Registration](registration.json), [review](review.json), [closure](closure.json), [decision tables](decoder_tables.json).
- [Protocol](../../PART_8_DECODER_COMPARISON.md). Read-only audit: `scripts/verify_e8_decoder_comparison.py`.
