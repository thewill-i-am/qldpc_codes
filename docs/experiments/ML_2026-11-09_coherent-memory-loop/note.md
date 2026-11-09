# Coherence, leakage return and the failure of snapshot-only memory models

Run: **`ML_2026-11-09_coherent-memory-loop`**.

The bounded ML experiment is closed. Repeated full-H numerical checks pass,
the targeted control trials retain the confirmed parent, and all three
snapshot-memory ranks fail their declared validation. Ordinary Pauli and
incoherent-polar reductions also fail the actual instrumented BB8 context tests.
These failures are retained. The distinct spectral/operator-closure successor
is registered separately under the unused original series resource allowance.

## Main findings

1. **Coherence is important, even after preserving exact input-dependent loss.**
   A valid CP diagnostic that removes polar-unitary coherence but keeps the
   exact attenuation produces up to 7.70 percentage points of local outcome
   error. Uniformizing loss while retaining coherence produces up to 0.91 points.
   These maxima use different inputs and are not additive physical attributions.
2. **Leakage can return.** For a normalized initial-input witness, computational
   population increases by about 0.60 percentage points between the first and
   second blocks. No absorbing trace-nonincreasing computational-only model can
   reproduce that survival increase, even with time-dependent steps.
3. **A stationary one-pass map is insufficient.** `M1^3` misses some three-block
   local probabilities by 6.04 percentage points in the full arm and 5.79 in the
   control. This discrepancy can include both leakage feedback and laboratory
   clock/frame dependence; it is not uniquely assigned to one mechanism.
4. **Snapshot coverage is not dynamical closure.** A basis can cover the training
   endpoint accurately yet give incorrect Hamiltonian phases and later maps.
   The failed 64/128/256-state models demonstrate this rather than fix it.

![Diagnostics, repeated dynamics, model failures and code-context tests](memory_loop_overview.png)

## Reference and unchanged physics

The inherited reference is the completed, numerically confirmed
`CL_2026-11-09_first-CZ-local-loop`, which retained the smooth 80 ns rotations and
added 1 ns to the first CZ hold. It trades slightly lower average overlap for
lower worst leakage under its declared objective. Its original targets remain
unmet; its separate practical targets are not substituted for ours.

Accepted C/inverse C, EJ `[24,18,25,19]` GHz, materials/geometry, CJ_total=0,
symmetric SQUID law and all full-H charge/cosine operators remain fixed.
No new EM or decoherence model was introduced. Nodes `[X0,D4,X1,D5]` map to
Stim IDs `[8,4,9,5]`. The no-parasitic arm removes only four cross-pair
interaction coefficients and uses the same full-arm dressed input embedding,
physical controls, carriers, frames, target and durations. It is not a
matched-marginal independent fault model.

## 1. Valid CP reduction diagnostics

With `N=Uideal† M=V S`, compare the exact coherent computational-return map and
flag against explicitly trace-consistent alternatives:

| Diagnostic, maximum absolute local outcome error | Full | No parasitic |
|---|---:|---:|
| Remove V coherence, retain exact S and input-dependent loss | 0.0769573 | 0.0655698 |
| Retain V, replace loss with uniform survival | 0.0090641 | 0.0062375 |
| Original Pauli twirl of N with uniform erasure | 0.0770171 | See full-precision record |

All 6^4 product inputs and local X/Z outputs are used. The polar reconstruction
and unitary checks are at floating-point precision; probability normalization
defects are below 5e-15. A hybrid with Pauli-uniform computational survival and
unmodified state-dependent flag probability would generally fail trace
preservation; that inconsistent model is not used.

Full precision and counterexamples: [decomposition](reduction_decomposition.json).

## 2. Continuous repeated dynamics and leakage mechanisms

The complete multilevel state is carried through three uninterrupted physical
gate blocks. Carrier origin remains fixed, detuning stays pulse-centered, and
all software frames, including calibrated output angles, accumulate into later
carriers. No state jump, computational projection, leakage reset or norm repair
is applied at a block boundary. The first block reproduces the prior one-pass
map within 9.4e-12 at matching resolution.

| Full arm, finest saved reference | One block | Two blocks | Three blocks |
|---|---:|---:|---:|
| Average target overlap | 98.97748% | 97.60200% | 94.86249% |
| Average final leakage | 0.29733% | 0.53673% | 1.00726% |
| Worst computational-input leakage | 1.25405% | 3.49874% | 7.04813% |

These are repeated gate blocks, not three physical syndrome rounds. The ideal
two-CNOT target is raised to the appropriate power. All 16 input columns and
their relative coherences are retained. Metrics never renormalize computational
return. The local block duration is 2031.735662 ns.

All twelve endpoint time/basis comparisons pass the unchanged working 2e-4
map/leakage rule. The largest time-step map difference is **3.136e-5** and the
largest L9→L11 difference is **1.574e-5**. Finest propagated-isometry defects
remain below 3e-10, against 1e-9. Retained-level comparison is at dt=0.0125 ns;
the finest selected maps are L9/N22/dt=0.00625 ns. These are comparative
finite-model checks, not certified physical or continuum error bars.

### Where the final leaked component appears

First-cycle snapshots show average fixed-dressed-subspace departure near
0.00105 after the first macro/idle, rising to about 0.00281 after the second CZ
and 0.00297 at the final boundary. The largest final outside-subspace
isolated-idle level population is on X1 (node 2); leading worst-state components
include level labels `(0,1,2,1)`, `(0,0,2,0)` and `(0,1,2,0)`.

These are full multilevel isolated-idle eigenlevel labels, not Duffing numbers
or a unique causal transition assignment. Intermediate CZ departure can be
intentional. The evidence motivates targeting the second CZ after the completed
first-CZ loop, rather than proves it alone caused all final error.

### Return witnesses

A positive eigenvalue of `M_k†M_k−M_(k−1)†M_(k−1)` gives an initial state whose
computational survival increases. Finest full-arm witnesses give **0.00598490**
for block 1→2 and **0.00163240** for block 2→3; the control gives 0.00623281 and
0.00191479. Average leakage can still increase while some inputs recover.

Every absorbing computational-only trace-nonincreasing step model has
nonincreasing survival for the same input. Thus these resolved witnesses rule
out that class, independently of identifying the entire stationary-map error's
cause. [Temporal tests and witness vectors](temporal_memory_review.json).

## 3. Directed calibration trials

Four new full-model exploratory jobs vary the second CZ amplitude by ±5e-5
Phi0 and hold by ±0.25 ns, retaining the confirmed first-CZ setting. They use
the declared overlap/leakage objective and regression guards. Coarse full-arm
output-phase fits are preserved. None improves the guarded objective, so no
new waveform is promoted and no unnecessary finalist confirmation is run.

Original aspirations remain overlap ≥0.99 and average/worst leakage ≤0.001,
unmet in both arms. This finite local search does not prove a physical floor.
See [calibration decisions and all fits](calibration_review.json).

## 4. Snapshot-memory family: all ranks fail

The model basis includes the whole computational embedding and SVD-ranked
leakage directions from first-cycle snapshots only. It evolves the unchanged
projected full H, retaining quantum leakage memory and the absolute clock.
Later-cycle states are validation data, not basis-construction inputs.

| Rank | Full arm | Control | Outcome |
|---|---:|---:|---|
| 64 | Endpoint projection lower bound 0.00381 | 0.00188 | Cannot meet the 2e-4 state budget; no ODE needed |
| 128 | Three-block state error 1.94197 | 1.15424 | Dynamics FAIL despite good training coverage |
| 256 | Three-block state error 0.48586 | 0.16604 | Improved, still FAIL |

For example, rank 128's full-arm training snapshot error is below 8e-5, yet
its first-block propagated state error exceeds one. Interpolating snapshot
vectors does not ensure a subspace adequate for the Hamiltonian generator.
No failed rank is exported as an admitted portable model.

Numerical ODE norm failures are distinguished from model errors. The registered
single tenfold tolerance refinement resolves rank-256 isometry drift, while
large state/map errors persist. Neither a failed attempt nor a physical
reference is renormalized. [All model trials](memory_model_review.json).

## 5. Actual BB8 context checks

Exact Clifford/Pauli-noise analysis uses the frozen three-round X/Z SI1000
circuits and explicit one-round development contexts, with the same p=0.001
baseline and schedule. The error map is inserted before the first CX layer
containing 8→4 and 9→5. Odd one/three gate folds retain the same ideal target;
fold count and syndrome-round count are distinct.

Measurements are deferred to record wires and resets swap in fresh |0> wires.
Identity detector/logical responses and selected deterministic Pauli sanity
checks agree with independent Stim DEM calculations to about 1e-14.

The declared events are **joint with computational return**, plus an explicit
flag: all detector singles/pairs and two raw logical parity events/union.
They are not postselected probabilities or decoded logical failure rates.
The leaked branch has no assigned hardware readout/reset result.

Ordinary Pauli reduction misses some registered events by **0.0097840**;
removing polar-unitary coherence while retaining exact loss misses by
**0.0098807**, versus a 0.001 tolerance. The latter preserves flag probability,
so adjusting the mean leakage rate alone cannot resolve its detector/logical
event discrepancy. Relative-contrast failures are retained as well.

No snapshot quantum-memory model was admitted, and **full G6 is not passed**.
[Context results, circuits and events](bb8_context_review.json).

## 6. Resources, verification and successor

ML used **16/24 definitions**, **14931.81/21600 active seconds**, approximately
236.90 MiB raw output and at most 2293.88 MiB sampled parent-plus-worker RSS.
Its 22 physical evolution archives and four propagated reduced-model archives
were read back; geometric rank rejections are separately retained. All 96
software tests pass.

The export seals **746 files** and the inventory anchors **789 raw files**.
Bulk states remain ignored; compact controls, maps, all failures, source
snapshots, numerical comparisons and exact context events are preserved.

- [Protocol](../../COHERENT_MEMORY_LOOP_PROTOCOL.md)
- [Closure and resource account](closure.json)
- [Physical cycles](physical_cycles.csv), [repeated numerical checks](repeated_numerical_checks.csv)
- [Model checks](memory_model_checks.csv), [context comparisons](context_checks.csv)
- [Delivery verification](delivery_verification.json), [export manifest](EXPORT_MANIFEST.json)
- [Successor protocol](../../SPECTRAL_CLOSURE_PROTOCOL.md)

The successor `SC_2026-11-09_spectral-closure` tests a spectral/operator-enriched
basis under the **unused original series allowance**, not a fresh six-hour
budget. It preserves ML's failed three-rank family and changes neither accepted
physics nor acceptance tolerances. Its outcome belongs to a separate record.
The authored note is outside this generated export manifest.
