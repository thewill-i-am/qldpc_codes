# E6R2 — Authorized eight-hour reset/preparation successor

The owner authorized this new campaign after E6R closed at cost admission.
`E6R2_2026-11-09_reset-transfer-8h` preserves that closed record and reuses its
sealed shared data basis (reference rank25, initial model rank20), first-block
references and successful 40 ns pilot. No scientific tolerances or physical
boundary hypotheses are changed from [E6R](PART_6_RESET_TRANSFER.md).

The new controller explicitly installs the project source import path in its
parent process. Forecasts include `pilot_dt/target_dt` for every configuration,
before safety factor two and 900 s/configuration eigensystem reserves. The
existing baseline forecast is about 21092 s; an additional 900 s analysis reserve
is required for admission. There is no pilot rerun or claim of a new pilot.

## Loop and limits

- Six complete second-block jobs: both arms, L9 dt=.0125/.00625 and L11 dt=.0125.
- If the registered time comparison fails, one finer L9 dt=.003125 pair.
- If the registered basis comparison fails, one L11 dt=.00625 pair.
- Stop after scoped success, the predeclared refinement family, a concrete
  numerical/model limitation or any enforced resource cap. Preserve all failures.
- At most 12 new jobs, **28800 active seconds**, 9000 s/job and 512 MiB raw output.
  Two single-thread workers, 8 GiB aggregate ceiling and 4 GiB host reserve.
  Propagation admission reserves 900 s for analysis; active session accounting
  includes controller, workers and in-session scientific analysis. Tests, export
  and independent readback are separately reported. The old pilot's execution
  remains charged to E6R and is explicitly marked as reused.

## Scientific decisions

Retain the complete initial dressed 16D domain, both classical readout records,
coherent multilevel data and separate first-input/second-output loss flags.
Compare all 6^4 product inputs for joint probabilities and the registered 52
quantum-record probes. Select input rank then output cutoff lexicographically,
preserving every failed candidate. Bounds and numerical criteria are unchanged:
1e-3 absolute budget, 2e-4 reference comparison budget, 1e-9 isometry guard and
20% resolved-contrast rule above 4e-4. Uniform compression bounds concern the
finite reference; numerical margins remain observed on declared probes.

The original analyzer is reused without physics changes. Its historical base
configuration hash is supplemented with the effective eight-hour campaign hash
and source registration. Export and independent readback execute automatically
after the loop closes, including partial/resource-limited outcomes. No library
is admitted unless the declared scientific comparisons pass.

This tests a specified ideal two-motif interface, not hardware calibration,
arbitrary round composition, a complete BB8 syndrome window or automatic full
G6/E7 admission. No accepted physics, controls, code/decoder baseline or old
artifact bytes change. No EM, QEC Monte Carlo, commit or push is included.
