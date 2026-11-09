# Autonomous pulse calibration — BB8 four-transmon motif

**Run:** `PC_2026-11-08_autonomous-calibration` · November 8, 2026  
**Exit:** `SUBSTANTIAL_IMPROVEMENT_WITH_REMAINING_FAILURES`  
**Stop:** registered **240/240 worker-job ceiling**, including benchmark repeats.

The coherent model's complete two-CNOT sequence improved substantially, but its
final functionality aspirations and full-map numerical checks **did not pass**.
All calculations are finished for this registration. Remaining wall-time and
memory capacity do not authorize extending the job ceiling.

## Principal result

All rows retain loss from the shared idle-dressed computational subspace; no
projection renormalization is used. Percentages below refer to deterministic
coherent-model maps, not hardware measurements or statistical confidence bounds.

| Sequence / arm | Average target overlap | Average leakage | Worst leakage |
|---|---:|---:|---:|
| Original E5, full | 2.70192% | 64.47290% | 96.27395% |
| Calibrated, full, pair-derived frames | 97.82733% | 0.347956% | 1.484085% |
| Calibrated, full, additional common output-frame fit | **98.57018%** | **0.347956%** | **1.484085%** |
| Original E5, no parasitic | 2.73032% | 64.56225% | 96.11384% |
| Calibrated, no parasitic, pair-derived frames | 98.52423% | 0.190337% | 0.839309% |
| Calibrated, no parasitic, same additional common fit | 98.59104% | 0.190337% | 0.839309% |

The additional four angles were fitted **only to the already evaluated full-arm
map**, then applied identically to both arms. This is a reported output-reference
change, with unchanged physical states and leakage, not held-out validation.
The shared-phase angles are `[0.0588599090, 0.1642453547, -0.0331194310,
-0.0247312325]` rad. Exact values and fit trials are in
[`common_phase_review.json`](common_phase_review.json).

Original duration was 450 ns; the new local schedule is **2350.735662 ns**
(absolute time 540–2890.735662 ns). Duration, envelopes, DRAG, detuning and
virtual-frame implementation changed together. This before/after comparison
therefore does not attribute the improvement to a single intervention or
establish a hardware timing advantage. The explicit distant slot still contains
150 ns of local idle; this is not a complete-device schedule claim.

![Results and measured parallel benchmark](calibration_overview.png)

## Fixed physics and metric conventions

- Owner-accepted capacitance input remains
  [`bb8_glass_h2_p3_final.json`](../../../data/em/bb8_glass_h2_p3_final.json),
  sourced from `GF_2026-11-07_h2-p3-rs02`. Geometry, material assumptions, C,
  EJmax/h `[24,18,25,19]` GHz, CJ_total=0 approximation, idle flux and symmetric
  SQUID law are unchanged. No new EM extraction was performed.
- Node order is `[X0,D4,X1,D5]`, Stim IDs `[8,4,9,5]`. The complete charge
  Hamiltonian retains all six interactions and projected charge/cosine operators;
  no Duffing, RWA or ZZ-only substitution was introduced.
- The no-parasitic arm removes only the four cross-pair interaction coefficients.
  It uses the **same full-arm idle dressed input/output embedding**, controls,
  reference phases and ideal two-CNOT target. This is not an independent
  matched-marginal noise control.
- With computational map M and ideal U, the reported overlap is
  `(Tr(M†M)+|Tr(U†M)|²)/(d(d+1))`. Average leakage is
  `1-Tr(M†M)/d`; worst leakage is `1-λmin(M†M)`. Only isolated idle precession
  is removed. Map differences align one global phase.
- Working aspirations were overlap ≥0.99 and average/worst leakage ≤0.001.
  Working map/leakage numerical differences were ≤2e-4, isometry defect ≤1e-9.
  These are exploratory allocations, not hardware specifications or a new
  observable-derived proof of precision. Historical G4/G5 outcomes are retained.

## Iterations, decisions and retained regressions

1. **Implementation audit.** Four historical single pulses reproduced their
   original metrics within 2.53e-13. A long two-level Y rotation achieved
   0.9999998413 overlap, checking normalization, quadrature and frame signs.
   Carrier detuning is centered on each pulse. Software virtual Z accumulates
   phase offsets, adjusts subsequent carriers and changes the output reference;
   it does not physically jump the multilevel state. The old ideal-unitary
   virtual-Z implementation remains separately preserved.
2. **Microwave search.** Amplitude fits at 20/40/80 ns, hard-Gaussian versus
   sin² envelopes, signed derivative DRAG, detuning and focused residual fits
   were evaluated. Smoothing alone was not uniformly better. A 160 ns
   hard-Gaussian follow-up produced the initial passing isolated finalists.
   Initial dt=0.05→0.025 ns map checks failed; finer confirmations were run
   and both the initial failures and later passes remain in
   [`numerical_checks.csv`](numerical_checks.csv).
3. **CZ search.** Intended-pair restrictions preserve the full-inverse charging
   diagonals and intended charge-charge coefficient. Sin² pulses at 60/150/300 ns
   gave poor returns. A 20 ns ramp / variable flat-top family, seed grid and
   amplitude/hold fits produced passing isolated pair CZs:

   | Pair | Peak flux (Phi0) | Ramp each side (ns) | Hold (ns) | Total (ns) |
   |---|---:|---:|---:|---:|
   | X0–D4 | 0.21595771067088135 | 20 | 572.1307469348549 | 612.1307469348549 |
   | X1–D5 | 0.21106675804137393 | 20 | 568.6049150900221 | 608.6049150900221 |

   Pair X0–D4 finest overlap is 0.99947543, average leakage 7.71985e-5,
   worst leakage 3.08794e-4. Its conditional phase is 3.08719255 rad,
   residual −0.05440011 rad from π. Pair X1–D5 overlap is approximately
   0.9984, worst leakage approximately 0.00016. Both satisfy the registered
   isolated aspirations and selected time/basis comparisons. Full precision,
   phase corrections and search histories are in [`cz_selection.json`](cz_selection.json).
4. **Actual finite CNOT composition.** H is compiled from Ry(π/2), then X(π),
   around the calibrated CZ with software-frame corrections. Pair-only output
   phase fits were reused in both four-mode arms. Good isolated gates did not
   automatically compose into passing CNOTs.
5. **Composition feedback.** Joint smooth sin²/DRAG/detuning refinement at 80 ns
   improved all four isolated finalists, with L9/L11 and dt=0.025/0.0125 ns
   confirmations. But using these pulses on X0–D4 regressed worst CNOT leakage
   to 0.00133216. The executed schedule therefore uses the original **160 ns
   D4 hard-Gaussian** pulses and refined **80 ns D5 sin²** pulses, selected by
   a loss-aware score rather than isolated quality or duration alone.

   | Executed pair CNOT, after pair output-frame fit | Overlap | Average leakage | Worst leakage | Aspiration |
   |---|---:|---:|---:|---|
   | X0–D4, 1262.130747 ns | 0.99935393 | 0.000296876 | **0.001058310** | FAIL worst leakage |
   | X1–D5, 938.604915 ns | 0.99855604 | 0.000330396 | 0.000664179 | PASS |

   Pair X0–D4's output-phase optimizer reported non-success; the best evaluated
   point is preserved explicitly, not relabeled optimizer convergence.
6. **Four-mode confirmation.** Four shared-control cases were evaluated at
   L9/N22 and dt=0.025/0.0125 ns, two arms each. One ran sequentially to measure
   actual memory; subsequent work admitted at most two workers. Final common
   output-phase and static-subspace diagnoses used saved data only.

The microwave family is `a[g cos(phase)+β g' sin(phase)] n/n01`, with
`a=scale*θ/(2π*area)` and seed `β0=−1/(2π*α_GHz)`. Numerical details and exact
carrier/frame conventions are preserved in the source snapshots.
[`best_isolated_pulses.csv`](best_isolated_pulses.csv) and
[`executed_sequence_pulses.csv`](executed_sequence_pulses.csv) distinguish the
best isolated controls from those actually used. The full machine-readable
[`selected_controls.json`](selected_controls.json) and
[`actual_schedule.csv`](actual_schedule.csv) specify controls, timing and frames.

## Numerical outcome and stationary acceleration

| Full-map check | Full arm | No-parasitic arm | Outcome |
|---|---:|---:|---|
| dt=0.025→0.0125 ns, aligned operator norm | 0.0002101612433 | 0.0002102945399 | **FAIL** 0.0002 allocation |
| Same comparison, average leakage difference | 1.43927e-8 | 8.58920e-9 | PASS leakage allocation |
| Finest propagated isometry defect | 1.93623817e-9 | 1.93422139e-9 | **FAIL** 1e-9 guard |
| Whole-sequence L9→L11 | Not run | Not run | **NOT RUN** |

Coarser full-map isometry defects were 9.85044e-10 and 9.86656e-10. Finer
stepping did not fix this guard. No diagnosis of its cause is certified here.
Isolated and pair-level passes do not supply a full-map retained-basis pass.

Constant-H segments use a separately registered acceleration:
[`full_confirmation_registration.json`](full_confirmation_registration.json).
The full retained sparse Hamiltonian's eigenprefix grows through
128/256/384/512 vectors. The orthogonal residual is **retained and evolved with
unit modulus**, not discarded or renormalized. A computed segment estimate
`2||tail||₂ + 2πT||HQ−QE||F + 4||Q†Q−I||F` must be ≤1e-5; otherwise the
original split method is used. Driven and ramp segments retain the tested split
method. Dense/exact, residual, fallback and frame-continuity tests passed, and
actual full-model warmups compared with idle-eigenstate oracles before production.
These are floating-point estimates, not interval-certified error bounds, and
they do not override the observed full-map failures.

The common-frame-invariant full/control map contrast is **0.1792035624** in
aligned operator norm. This is not a correlated-fault probability. The
[`spectator_diagnostics.csv`](spectator_diagnostics.csv) contains spectator-input
rows. [`basis_diagnosis.json`](basis_diagnosis.json) additionally measures saved
states in the control Hamiltonian's static computational subspace and isolated
idle level populations. This helps investigate embedding/preparation mismatch;
it does not replace the primary shared-embedding metric, repropagate in a new
basis, establish a physical fidelity floor or yield a validated noise channel.

## Parallelism, resources and failures

Hardware and BLAS/backend/limit observations are in [`hardware.json`](hardware.json):
Ryzen 5 PRO 7535U, 6 physical / 12 logical CPUs. Spawned workers have isolated
attempts/results, deterministic job keys, sealed completed results and process-local
operator/model caches. OMP/OpenBLAS/MKL/NumExpr threads were explicitly bounded.
No GPU backend was introduced.

| Same 12 isolated jobs, optimized scheduler | End-to-end seconds | Speedup vs serial |
|---|---:|---:|
| 1 worker × 1 BLAS thread | 33.037 | 1.000× |
| 2 × 1 | 24.838 | 1.330× |
| 4 × 1 | 21.760 | 1.518× |
| **6 × 1** | **21.360** | **1.547×** |
| 2 × 2 | 28.414 | 1.163× |

The selected isolated layout delivered **292.14 newly simulated scalar
evaluations/minute**, with identical numerical metrics across layouts. These
are single observations per layout, including process startup, scheduling and
I/O; they are not uncertainty-qualified throughput forecasts. Initial recursive
disk monitoring on the Windows mount was expensive. The optimized scheduler
tracks active-job deltas and reconciles the complete tree once per batch;
original and optimized benchmarks are both retained. A separate original-split
40 ns four-mode workload measured 56.423 s serial versus 34.445 s with two
workers (**1.638×**); it does not isolate the later stationary acceleration's
speedup or guarantee long-sequence scaling.

- **240 job definitions:** 124 benchmark executions, 116 calibration/confirmation;
  130 distinct deterministic job IDs across directories.
- **2826 cached scalar evaluation files**; per-job history lengths and cache hits
  are in [`worker_jobs.csv`](worker_jobs.csv). Benchmark repeats are included,
  not reported as 2826 unique scientific candidates.
- Active phases: **6379.848 s** (106.33 min); saved-map analysis: **17.911 s**.
  Post-campaign export and verification are separate administrative work.
- Largest sampled parent-plus-worker RSS: **746.145 MiB**; largest process
  lifetime high-water RSS: **365.660 MiB**. Sampling can miss peaks and summed
  RSS can count shared pages repeatedly. Limits were 8 GiB/worker and aggregate.
- Raw output at closure: **30.869 MiB** against 500 MiB. The subsequent export
  inventory/resource records add metadata. The four-hour active-phase limit
  and memory limit were not exhausted.
- A controller `ModuleNotFoundError: No module named 'qldpc_study'` is retained
  with its failed phase (24.847 s). The import path was fixed and completed
  exact evaluations reused. Execution PASS is separate from scientific PASS.

See [`parallel_benchmarks.csv`](parallel_benchmarks.csv),
[`resource_review.json`](resource_review.json), all phase snapshots in
`phase_events/`, and every candidate in
[`calibration_history.csv`](calibration_history.csv). The job ceiling, not a
demonstrated optimization plateau or impossibility of further improvement,
ended the campaign.

## Reproducibility and delivery checks

The initial registration seals accepted physics and numerical kernels. Workflow
controllers changed during the campaign; phase-specific controller/scheduler
snapshots and the later acceleration registration preserve that distinction.
Current workflow sources are also archived under `final_workflow_sources/`.
This record does not claim every current source matches the initial controller.

[`EXPORT_MANIFEST.json`](EXPORT_MANIFEST.json) seals 1363 exported files,
including completed jobs, iteration decisions, failure records, source snapshots,
summary tables and figure. [`raw_inventory.json`](raw_inventory.json) anchors
4176 raw files. Bulk NPZ evolution arrays and individual scalar cache files remain
under ignored `results/pulse_calibration/`; their hashes and exported trial
tables are retained. The authored note and delivery verification are outside
the export manifest, as explicitly documented in that manifest.

Delivery checks:

- Full repository test suite: **68 passed**.
- All 1363 campaign export hashes, 42 first-E5 export hashes and 292 completed-E5
  export hashes verified; 4176 campaign raw hashes and 240 completed-job seals
  verified.
- All four full saved maps/targets/isometries read back; metrics exactly
  recomputed. Same-arm controls, embedding and target verified; time-step
  comparisons and common-phase leakage/contrast invariance independently checked.
- Accepted EM linked hashes, 33 baseline provenance files and historical E4
  evaluation hash verified unchanged.

Read-only verification, using the existing interpreter and thread limits:

```bash
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 \
  /home/aguilw/quantum-metal/.venv/bin/python scripts/verify_pulse_calibration.py \
  --run-id PC_2026-11-08_autonomous-calibration
```

## Scientific conclusion and next experiment

Pulse calibration rescued much of the original coherent gate failure with the
accepted physics held fixed. All four isolated rotations and both isolated CZs
attain their working aspirations with selected numerical confirmations. One pair
CNOT narrowly misses worst leakage, and the full four-mode sequence misses all
three final aspirations while its time/isometry checks fail and basis check is
absent. This supports substantial practical progress, not validated hardware
gates or a completed G5.

The next separately bounded experiment should freeze these selected controls
and diagnose full-map retained-level/time/isometry behavior, then examine
composition, spectator and embedding effects. No additional propagation is
admitted under this registration. EM domain convergence, omitted physics,
decoherence/loading/package validation, channel reduction, independent
matched-marginal control and physical-to-logical/QEC conclusions remain open.
No new EM or QEC run, commit or push was performed in this campaign.
