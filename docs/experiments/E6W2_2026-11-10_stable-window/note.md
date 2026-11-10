# E6W2_2026-11-10_stable-window — scheduled-window validation

**Status:** `PASS_DECLARED_WINDOW_ALGEBRA_HYPOTHESIS_SENSITIVE`.
**Execution:** 18 defined jobs; 24.387 active seconds of 3600.

Only the first-layer local CX edges are replaced by the saved four-mode physical process. The other three CX layers precede the actual ancilla readout; reset stays at the true next-round boundary. The SI1000 channels and all detector/logical record positions remain fixed. No new Hamiltonian propagation is performed.

**Scope:** canonical dressed-coordinate completion and explicitly specified ideal external leakage extensions. Local flags are not hardware-calibrated leakage locations. Agreement is on the block-diagonal flag observable algebra, not all physical comp/leak coherences.

Local-flag model failures: 0; numerical failures: 0; resolved relative failures: 0.
Population-only failures retained: 36; stronger full-state lower-bound failures retained: 12.

The independent control is a product of linear CPTP pair channels constructed with fixed spectator preparations. Complete pair output states match at insertion; equality of final detector singles after later interactions is not asserted.

## Readout/bridge sensitivity

- x / full: 0.00197806576, event D2, HYPOTHESIS_SENSITIVE.
- x / no_parasitic: 0.00151917293, event D2, HYPOTHESIS_SENSITIVE.
- z / full: 0.000934037167, event M1, WITHIN_DECLARED_ABSOLUTE_BUDGET.
- z / no_parasitic: 0.000468500928, event M1, WITHIN_DECLARED_ABSOLUTE_BUDGET.

Hypothesis sensitivity does not select hardware truth. Full G6/E7 and decoded logical-risk admission remain open outside this declared conditional interface.

## Evidence

- [Review](review.json), [numerical checks](numerical_checks.csv), [model checks](model_checks.csv), [sensitivity](hypothesis_sensitivity.csv).
- [Portable conditional processes](window_process_library.json), [closure](closure.json), [manifest](EXPORT_MANIFEST.json).
- [Protocol](../../PART_6_SCHEDULED_WINDOW.md). Read-only verifier: `scripts/verify_e6_window.py`.
- Software tests: 115; failures 0; errors 0.
