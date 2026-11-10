# E6 reference-derived terminal reset instruments

Run: `E6I_2026-11-09_reset-instruments`; controller:
`scripts/run_e6_reset_instruments.py`; configuration:
`configs/e6_reset_instruments.json`.

## Motivation and scope

E6B found that the inherited endpoint surrogate does not accurately predict
the control-arm quantum state after reset, despite geometric basis coverage.
This distinct representation study uses the complete reference isometry itself
to construct a coherent data-output instrument, then validates output-data
compression. It does not repair or relabel the failed surrogate generator.

The boundary is a **terminal motif benchmark**: ideal isolated-level X/Z
ancilla readout followed by complete all-level reset to ground. Zero/one/fair
leaked-level readout assignments remain explicit hypotheses; agreement does
not identify hardware truth. No reset is inserted prematurely into the fixed
BB8 syndrome schedule, and this is not a physical full-round simulation.

## Instrument construction

For full reference W, rotate only the two ancilla axes by the declared ideal
readout-basis operation. Slice the ancilla-level indices to obtain Kraus
operators `K_a: input(16) -> coherent data(81)`. For each two-bit record c,
the declared nonnegative level-response weights `w(c|a)` give

```text
rho -> sum_a w(c|a) K_a rho K_a† .
```

Reset ancillas are implicitly |00>. The classical record and quantum data
are both retained, including data coherences and leakage. Desired gate and
measurement backaction remain part of the implemented instrument; they are
not labeled parasitic errors or inverted through a noninvertible measurement.

For a data cutoff L, project only the data output to isolated levels 0..L-1
on each data node. All discarded probability enters a separate data-loss flag
for each record. Kraus and positive loss effects certify CP/trace preservation
up to the 1e-9 numerical guard. There is no postselection or renormalization.

## Validation and selection

Evaluate L=2/3/4/5 and the exact finite-data L=9 fallback. Choose the smallest
common cutoff satisfying every arm, fold, readout basis and leaked assignment.
The full 16x16 omitted effect gives worst-input probability pmax. The
conservative gentle-projection trace-distance bound `sqrt(pmax)+pmax` must be
<=8e-4; this bound covers the complete initial computational domain, including
entanglement with an external reference. It is a reduction bound relative to
the finite trajectory, not a hardware/reference-discretization certificate.

Also compare the classical-quantum data output directly on 16 basis probes,
all 6^2 data product inputs with plus ancillas, and each worst-loss witness.
Keep the entire two-bit outcome distribution with unnormalized conditional
data states. Check reference time and retained-level variation on those same
quantum-record outputs against 2e-4. The model and reference allocations sum
to the existing 1e-3 working event/trace budget.

L=9 is an exact algebraic rearrangement of the finite reference after the
declared boundary, not independent predictive dynamics evidence. Record that
distinction if no smaller cutoff passes.

### Supplemental contrast-precision audit

The original absolute-budget selection remains **L=4**. A separately recorded
postprocessing audit (`scripts/audit_e6_instrument_precision.py`) applies the
existing 20% resolved-contrast rule without new trajectories or changed physical
hypotheses. Summing the two arm-wise uniform trace-distance bounds bounds any
same-input, same-effect contrast error relative to the finite reference. The
required error is `0.2 * 4e-4 = 8e-5`.

L=4 fails this stronger requirement: its largest paired bound is 2.578903e-4.
**L=5 is the smallest common contrast-qualified cutoff**: its largest paired
bound is 3.860593e-6. Adding the observed time-plus-basis probe paths for both
arms and a 2e-9 guard gives a largest working bound of 7.063525e-5. This latter
margin is probe-based numerical evidence, not a uniform discretization or
hardware uncertainty certificate. The portable library uses L=5; the sealed
original review retains its L=4 absolute-only decision and all failed cutoffs.

## Reuse and validity limits

The input domain is the initial 16-dimensional dressed computational embedding.
The output may contain data levels >=2 and physical reset-ground ancillas.
Test reset escape outside that original input domain separately from coverage
by the larger surrogate basis. Domain mismatch blocks automatic Markov
composition across rounds, even for an individually valid terminal instrument.
An enlarged-input reference would be required before such reuse.

This study uses saved states only: four jobs, two one-thread workers, 600 s/job,
1800 active seconds and 128 MiB raw output. It is a new registered model family
after the fixed E6B boundary family, not an extension of E6B's four jobs.
Accepted physics, old failures, the BB8 baseline/decoder and previous artifact
bytes remain fixed. No new propagation, hardware calibration, decoded logical
risk, Monte Carlo QEC, commit or push is included.

```bash
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python scripts/run_e6_reset_instruments.py register
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python scripts/run_e6_reset_instruments.py run
```
