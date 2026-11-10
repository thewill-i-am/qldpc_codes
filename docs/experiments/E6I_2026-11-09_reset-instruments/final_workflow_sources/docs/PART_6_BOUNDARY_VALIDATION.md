# Part 6: Readout, reset and marginal-control closure

Branch: `research/part-6-channel-validation`, created from `b34ac4a`.
Run: `E6B_2026-11-09_readout-reset`.
Configuration: `configs/e6_boundary_validation.json`.

## Question and inherited limitations

The SC endpoint surrogate passes the declared instrumented BB8 readout subset,
but fails general full-state reconstruction and broader relative tests. Its
readout flag is not a measured hardware leakage herald. This experiment tests
the remaining boundary assumptions explicitly rather than promoting the
surrogate's validity to other outputs or across reset boundaries.

All inputs are saved complete-state reference and surrogate trajectories at
one/three uninterrupted gate folds. Accepted EM/circuit physics and controls
remain fixed. No new Hamiltonian propagation, decoder run or QEC Monte Carlo
is performed. Hypotheses are not selected as hardware truth because they agree.

## Registered readout family

Test Z/X readout under three mappings of isolated levels >=2: report zero,
report one, or a fair classical bit. X readout is an ideal Hadamard on levels
0/1 with identity on higher levels; this is a declared boundary hypothesis.

Two complete CP measurement families are evaluated:

1. Direct isolated-level measurement after extending the calibrated logical
   output reference by identity on the dressed computational complement.
2. A nested measurement that dephases dressed computational return versus its
   complement, measures the calibrated logical computational branch and the
   declared level measurement on the leaked branch, then **sums both branches**.

Both produce unconditional local binary distributions, with no flag
postselection or probability renormalization. They need not describe the same
hardware instrument. Compare reference/surrogate probabilities over all 6^4
product inputs, the ancilla-plus/data-input subset, and resolved arm contrasts.

## Terminal reset family

Ancilla axes are 0 and 2; data axes are 1 and 3. Compare:

- All-level ground reset: trace out each ancilla and prepare isolated |0>.
- Computational-only reset: Kraus |0><0|, |0><1|, and the identity projector on
  levels >=2; leaked-block quantum coherences are retained.

Compare complete post-reset states, not merely reset populations: exact data
density matrices for ground reset and thin-QR low-rank trace norms for partial
reset. There is no D-by-D density allocation for the latter. Check all 6^4
inputs and report the ancilla-plus/data subset separately.

Calculate the worst-input probability of post-reset reference states lying
outside the surrogate basis. The 4e-8 escape threshold corresponds to a 2e-4
purified projection-amplitude budget. Failure means reduced-space reuse across
that reset is not admitted; no state is projected back and normalized to force
closure.

## Reference confirmation for these new observables

Old computational-map convergence is not automatically transferred to readout
of the leaked state or post-reset density matrices. Using saved trajectories,
compare L9 dt=0.0125/0.00625 and L9/L11 at dt=0.0125 for the new POVM effects and
reset outputs. State spaces are lifted by zero-padding only for comparison,
without changing norm or discarding higher-level reference population.

Reference boundary differences must be <=2e-4. Numerical trace/normalization
guards remain 1e-9, model probability and reset trace-distance tolerances are
1e-3, and relative contrast tolerance is 20% above the registered 4e-4 working
resolution floor. Retain unresolved and failed checks.

## Independent marginal controls

Remove the intended operation before forming error-frame measurement controls.
The ideal inverse acts on the dressed computational block and is extended by
identity on its orthogonal complement; this is an explicit analysis convention,
not an additional physical gate or measured leaked-level response.
Construct genuine product POVMs from local Choi marginals with other input
qubits maximally mixed. Verify that convention numerically and test whether
operational marginals remain matched across actual input preparations.

Also construct fixed-context product controls from exact noisy BB8 X/Z
pre-window product spectator states, extracted from the frozen circuit prefix.
Each context defines one fixed linear CP measurement channel. No incoming-state
dependent refitting or nonlinear product of measured probabilities is called a
quantum channel. Verify marginal equality at each fixed preparation.

These are local readout controls. They are not silently a validated Pauli or
process-level matched-marginal QEC fault interface.

## Resources, stopping and reproduction

At most four worker definitions, two one-thread workers, 1500 s/job, one active
hour, 8 GiB per worker/aggregate and 256 MiB raw output. Complete the fixed
hypothesis family or stop on a concrete CP/numerical inconsistency or resource
limit. Preserve all inherited failures. Full G6 is not automatically passed.

```bash
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python scripts/run_e6_boundary_validation.py register
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python scripts/run_e6_boundary_validation.py run
```

No commit or push is included unless requested. Reports, source snapshots,
input hashes and exact matrices are retained; bulk inherited states remain in
their original ignored result directories.
