# E8A_2026-11-10_fixed-control-coupling — fixed-control coupling coefficients

**Status:** `PASS_DECLARED_FIXED_CONTROL_COUPLING_GRID`.
Execution: 9 new jobs, 8919.179 active seconds of 14400; six endpoint configurations reused.

Only four cross-pair charge coefficients vary. Diagonal energies, intended interactions, EJ, modes, shared nominal input embedding, controls, baseline noise and decoder stay fixed. The coefficient parameter is not a convex channel-mixture parameter or a geometry/spacing map.

Admitted factor-two registered points: 0.
Rates are exact for the declared finite hybrid model; numerical checks are observed reference variations, not certified hardware uncertainty. No new Monte Carlo cohort or confidence interval is fabricated.

- [Registration](registration.json), [review](review.json), [closure](closure.json), [grid](logical_risk_grid.csv), [numerics](numerical_checks.csv).
- [Protocol](../../PART_8_FIXED_CONTROL_COUPLING.md). Read-only verifier: `scripts/verify_e8_coupling.py`.
