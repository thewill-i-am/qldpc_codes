# E6W_2026-11-10_scheduled-window — scheduled-window validation

**Status:** `RESOURCE_OR_INTERFACE_LIMITATION`.
**Execution:** 6 defined jobs; 1.646 active seconds of 3600.

Only the first-layer local CX edges are replaced by the saved four-mode physical process. The other three CX layers precede the actual ancilla readout; reset stays at the true next-round boundary. The SI1000 channels and all detector/logical record positions remain fixed. No new Hamiltonian propagation is performed.

**Scope:** canonical dressed-coordinate completion and explicitly specified ideal external leakage extensions. Local flags are not hardware-calibrated leakage locations. Agreement is on the block-diagonal flag observable algebra, not all physical comp/leak coherences.

Local-flag model failures: not evaluated; numerical failures: not evaluated; resolved relative failures: not evaluated.
Population-only failures retained: not evaluated; stronger full-state lower-bound failures retained: not evaluated.

The independent control is a product of linear CPTP pair channels constructed with fixed spectator preparations. Complete pair output states match at insertion; equality of final detector singles after later interactions is not asserted.

## Readout/bridge sensitivity


Hypothesis sensitivity does not select hardware truth. Full G6/E7 and decoded logical-risk admission remain open outside this declared conditional interface.

## Evidence

- [Review](review.json), [numerical checks](numerical_checks.csv), [model checks](model_checks.csv), [sensitivity](hypothesis_sensitivity.csv).
- [Portable conditional processes](window_process_library.json), [closure](closure.json), [manifest](EXPORT_MANIFEST.json).
- [Protocol](../../PART_6_SCHEDULED_WINDOW.md). Read-only verifier: `scripts/verify_e6_window.py`.
- Software tests: 113; failures 0; errors 0.

Execution/interface limitation: `RuntimeError: Job failed at /mnt/c/Users/aguilw/qldpc-correlated-noise/results/e6/E6W_2026-11-10_scheduled-window/jobs/3b9fb7d8ced5203ebeadc5128592c4a74b1f587dd3b7e8031a13944eab5cff77: AssertionError: `.
