# Coherence, leakage and temporal-memory loop

Registration: `ML_2026-11-09_coherent-memory-loop`, controlled by
`configs/e6_memory_loop.json` and `scripts/run_memory_loop.py`.

## Scope and resource controls

The owner requested an autonomous diagnostic/calibration/reduction loop. The
completed VC and first-CZ CL studies are reused read-only, including their
unmet targets and numerical qualifications. Accepted geometry, C/inverse C,
EJ, materials and the complete multilevel Hamiltonian remain fixed.

This new registration allows **24 total worker jobs, six active hours,
9000 s/job, two one-thread workers, 8 GiB/worker and aggregate, and 500 MiB**.
The last 300 seconds are reserved for saved-map/context analysis. There is no
automatic extension, EM run, Monte Carlo QEC, decoder tuning, commit or push.
All source snapshots, failures, admission decisions and exact-result reuse are
recorded. Controller changes are phase-specific; numerical kernels remain sealed.

## 1. Reduction-error decomposition

Use the inherited confirmed computational error map `N=Uideal† M`. Its polar
factorization `N=V S` separates a unitary factor from positive attenuation.
Compare these explicit CP computational-return/flag instruments on all 6^4
product inputs and local X/Z measurements:

- Exact coherent `V S`, with state-dependent loss `I−S²`.
- Pauli twirl of V **after S**, retaining the exact state-dependent loss.
- Coherent V with uniform survival `Tr(S²)/16`.
- Twirled V with uniform survival.
- The original Pauli twirl of N with uniform erasure.

These are declared counterfactual channels, not a unique additive attribution
of physical mechanisms. A hybrid with Pauli-uniform computational survival and
unmodified state-dependent loss would generally violate trace preservation;
that inconsistent construction is not used. No result is postselected or
renormalized.

## 2. Complete-state repeated reference and leakage diagnosis

Repeat the physical two-CNOT block three times, without resetting or projecting
the multilevel state. Preserve the absolute carrier origin, shift pulse starts
and pulse-centered detuning clocks, and accumulate all software frame events.
Each cycle's calibrated output-reference angles become tracked frame offsets
for subsequent carriers. They never jump the physical state.

The first cycle must reproduce the previously confirmed one-pass map within
1e-8 before further cycles are accepted. Record all sixteen computational input
columns, cycle-end maps, isometry defects and first-cycle physical snapshots.
The reference is confirmed in both arms at L9/dt=0.0125 and 0.00625 ns and
L11/dt=0.0125 ns, with charge cutoff 22. Compare all three endpoints with the
existing 2e-4 map/leakage and 1e-9 isometry criteria.

Diagnose fixed-dressed-subspace departure separately from isolated-idle
eigenlevel populations. The latter are not Duffing occupations or unique causal
transition assignments. Intermediate CZ departure can be intentional.

Compare continuous evolution with the operational-map product `M1^k`, not the
error-map product `(Uideal† M1)^k`. A stationary-product failure can include
absolute-clock/frame dependence as well as discarded leakage feedback. Do not
uniquely attribute it to leakage without a time-congruent projection control.
Observed increases in computational population would independently demonstrate
net population return; monotone loss does not exclude microscopic return.
In particular, a resolved positive eigenvalue of
`M_k† M_k − M_(k−1)† M_(k−1)` supplies a normalized initial-input witness.
Every absorbing trace-nonincreasing computational-only step model has
nonincreasing survival for that same input, even if its steps depend on time.
This can disprove absorbing leakage without assigning the whole stationary-map
discrepancy uniquely to leakage rather than clock/frame effects.

## 3. Diagnosis-directed calibration

The inherited CL study already optimized the first CZ. New first-cycle
diagnostics show the largest final leaked component on X1, with growth across
the second CZ. A supplemental registration therefore targets the **second CZ**:
amplitude ±5e-5 Phi0 and hold ±0.25 ns, with the first-CZ adjustment retained.
These are a hypothesis-driven local family, not proof of a unique mechanism.

Rank coarse full-model maps at L7/dt=0.025 using
`1-overlap + .5*worst_leakage + .25*average_leakage`. Require improvement ≥1e-5
and no overlap, average-leakage or worst-leakage regression exceeding 2e-4.
Fit only coarse full-arm output phases and freeze the selected angles for both
arms and all confirmations. At most one finalist receives full L9/L11/time
confirmation. Protect the repeated-reference/reduction reserve; retain the
confirmed parent if no admissible improvement is found.

Original aspirations remain overlap ≥0.99 and average/worst leakage ≤0.001.
The separate CL practical targets are historical context, not replacements.

## 4. A quantum leakage-memory reduction

Construct an orthonormal model basis containing the complete input embedding
and SVD-ranked leakage directions from **first-cycle snapshots only**. Trial
ranks are 64, 128 and 256. QR orthogonalizes a model basis, not a propagated
physical state. A geometric endpoint projection lower bound above 2e-4 rejects
an insufficient model basis without spending an ODE propagation that cannot
pass that state-error requirement.

Project the complete H, charge and cosine operators into the model. Evolve the
retained quantum state continuously through all cycles. The idle-H interaction
picture and DOP853 use rtol=1e-10, atol=1e-12; constant segments use exact small
Hermitian diagonalization. A commuting scalar phase is integrated separately
and restored, retaining the full projected dynamics. No RWA, Pauli twirl or
state normalization is introduced.
If an ODE attempt fails the unchanged isometry guard, at most one tenfold
tolerance refinement is allowed within that same job and resource allowance.
The failed attempt is saved; the basis and physical controls are not refitted.

Validate later-cycle full states, computational maps, leakage and isometry
against continuous full-H references. Cycles two/three are not used to train
the basis. Stop rank growth at a scoped pass, insufficient remaining allowance
or the registered model/job limits. A model must satisfy observed state/map
differences ≤2e-4 and isometry defect ≤1e-9; all failed ranks remain recorded.
These are finite-model comparisons, not certified continuum error bounds.

For the reduction-versus-finite-reference comparison, the full-isometry operator
error has a direct observable interpretation: if two isometries differ by at
most epsilon after one common global phase alignment, any effect 0≤E≤I has
probability difference at most 2*epsilon (a conservative bound), and subsequent
identical CPTP processing cannot increase trace distance. Thus the 2e-4 state
budget supports a conservative 4e-4 event budget, below 1e-3, subject to the
recorded isometry guard. This does not turn full-H truncation differences or EM
uncertainty into certified physical error bars. Relative-contrast tests remain
explicit observable checks.

## 5. Exact representative BB8 context tests

Use the already preserved BB8 constructor and the exact frozen serialized
three-round X/Z SI1000 circuits. One-round circuits are an explicitly separate
development context. Code, ordering, qubit IDs and p=0.001 baseline noise remain
the same across model comparisons.

The local error map is inserted before the first CX layer containing 8→4 and
9→5. One/three **gate-block folds** are distinct from one/three **syndrome rounds**;
odd gate folds have the same ideal two-CNOT target. Baseline probabilities are
not silently stretched with the longer physical window; no physical T1/Tphi
model is inferred.

Measurements are deferred to fresh record wires and resets swap in fresh |0>
wires. Clifford Heisenberg propagation and exact Pauli-noise attenuation give
all detector singles/pairs and two selected raw logical parity events plus
their union. Identity-channel detector/logical results are independently
checked against the frozen circuit's Stim detector error model.

The declared probabilities are **joint with computational return**, with a
separate global erasure flag. They are neither postselected probabilities nor
decoded logical failure rates. The leaked branch has no assigned hardware
readout/reset outcome. Compare the continuous reference, quantum-memory model,
stationary absorbing approximation, ordinary Pauli reduction and a
state-dependent-loss/incoherent-polar model. Use absolute tolerance 1e-3 and
the 20%-of-resolved-contrast criterion, retaining unresolved small contrasts.

This can establish a scoped, instrumented E6 validity range. It does not
automatically validate unconditional hardware detector events, an independently
matched-marginal fault model, arbitrary rounds/contexts or a full G6/QEC result.

## Entry points

Use the existing interpreter with OMP/OpenBLAS/MKL/NumExpr threads set to one:

```bash
/home/aguilw/quantum-metal/.venv/bin/python scripts/run_memory_loop.py register
/home/aguilw/quantum-metal/.venv/bin/python scripts/run_memory_loop.py pilot
/home/aguilw/quantum-metal/.venv/bin/python scripts/run_memory_loop.py all
```

Completed jobs resume only with matching source/definition hashes and sealed
results. The standalone context and temporal-analysis scripts consume saved
maps. Bulk states remain in ignored `results/`; compact source snapshots,
controls, comparisons, failures and manifests are exported after closure.
