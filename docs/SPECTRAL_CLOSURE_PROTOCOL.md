# Spectral/operator-closure successor inside the original resource envelope

Run: `SC_2026-11-09_spectral-closure`. Configuration:
`configs/e6_spectral_closure.json`; controller:
`scripts/run_spectral_closure.py`.

## Why a distinct successor?

The ML experiment completed its registered snapshot-basis family at ranks
64/128/256. All failed the unchanged state/map validation. Endpoint coverage of
first-cycle snapshots did not imply a subspace adequate for Hamiltonian phase
evolution. ML is closed and remains failed for that family; its results are not
overwritten or relabeled.

This successor tests a different basis construction. Its maximum two new model
definitions, time and raw outputs are charged against the **unused portion of
the original series limits: 24 jobs, six active hours and 500 MiB**. ML already
used 16 definitions and about 14931.81 active seconds. Registration computes
the actual remaining allowance, reserves 300 seconds for context/temporal
analysis, and does not extend any global limit. Both arms retain the same
accepted physics, controls, frames and complete-state reference trajectories.

## Basis construction

1. Reuse the complete input embedding and first-cycle physical checkpoints.
   Later-cycle states are validation data, not basis-construction inputs.
2. Diagonalize the complete retained four-mode H at idle and the two actual CZ
   plateau flux settings, using a 512-vector prefix with fixed eigensolver seed.
3. Select occupied eigenvectors based on the first-cycle states at the matching
   flux. Require a 1e-5 Frobenius coverage target where the prefix permits it;
   report the actual residual. Retain the eigenvectors themselves rather than
   arbitrary snapshot combinations, preserving their static phase evolution.
4. Include the entire computational input space, charge images on driven nodes
   D4/D5 and cosine images on fluxed nodes X0/X1. Orthogonalize the union with
   a fixed 1e-10 singular-value cutoff. These are model-basis operations, not
   repairs or projections of the physical reference state.
5. Admit at most dimension 600. An overlarge basis receives an explicit resource
   admission rejection. The actual dimension is reported separately from the cap.

This is closure enrichment, not a theorem of exact invariance under every
time-dependent operator. Predictive validation remains mandatory.

## Dynamics and acceptance

Reuse the sealed complete projected-H interaction-picture/DOP853 implementation,
including separately integrated/restored scalar phases, quantum leakage memory,
absolute carrier clock and accumulated software frames. No RWA, Pauli twirl,
absorbing state, state normalization or accepted-physics change is introduced.

The numerical/state requirements remain 2e-4 state and map differences,
2e-4 leakage differences and 1e-9 isometry defect at all three endpoints.
Reuse ML's independently confirmed time/basis references. The same nominal
one/three-block X/Z and instrumented BB8 context tests retain 1e-3 absolute
event tolerance and the 20%-of-resolved-contrast rules, including contrast
prediction itself. Model errors relative to the finite reference do not certify
continuum EM or hardware-model accuracy.

The portable operator bundle contains the idle spectrum, projected charge and
cosine operators, physical drive normalizations/frequencies and input/readout
embedding. It represents a stateful quantum model for the declared controls;
it is not a stationary Pauli/erasure fault probability.

## Implementation interruptions and resumption

The first attempt stopped before ODE propagation because spectral pretraining
already contained a `source_snapshots` field that the legacy writer appended
again. A separately hashed serialization adapter removes that duplicate key;
the numerical basis, H and solver are unchanged. The original error/attempts
remain recorded.

A compound asynchronous shell launch subsequently lost its controller on tool
timeout. Its two owned workers were terminated to restore resource monitoring.
Partial attempts remain and their elapsed wall time is charged. The same two
unsealed candidate definitions resumed with new attempts; there is no new
candidate or resource allowance. The controller is launched directly thereafter.

## Scope

Exact Clifford/Pauli-noise analysis engines from ML are reused without changing
their mathematics or thresholds; a registered wrapper changes only the run-id
and input/output routing. Events remain joint with computational return plus an
explicit flag, not decoded or unconditional hardware logical failure rates.
Leaked-state hardware readout/reset, other windows/controls and arbitrary
syndrome-round memory remain outside any demonstrated validity range. No
Monte Carlo QEC, EM extraction, commit or push is included.

## Restricted endpoint diagnosis after full-state failure

The stronger full-state criterion remains failed for the tested spectral
candidates. Their fixed, numerically isometric outputs are additionally compared
with the already declared readout observables, without fitting or changing
thresholds. This diagnosis may establish empirical endpoint agreement in the
predeclared BB8 context subrange; it does not turn the full-state FAIL into PASS.
The sufficient full-isometry error bound is not invoked for failed state tests.

Keep generic product-input absolute/relative checks separate from the BB8
context checks. A passing restricted endpoint surrogate is labeled accordingly
and is not admitted as a general physical-state simulator, stationary noise
channel, arbitrary-control model or unconditional hardware logical-risk model.
