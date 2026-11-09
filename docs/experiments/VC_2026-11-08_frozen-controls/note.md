# Validated dynamics, joint composition improvement and a failed Pauli reduction

**Run:** `VC_2026-11-08_frozen-controls`

**Outcome:** frozen-reference numerical checks PASS; joint-control finalist
CONFIRMED_IMPROVEMENT; local E6 PAULI_REDUCTION_REJECTED; full G6 NOT PASSED.

The owner authorized this new loop after the preceding calibration campaign was
pushed at `2011420`. We completed **24 jobs in 13,559.228 active seconds** within
the original 32-job / four-hour allowance. The stopping reason is a demonstrated
failure of the selected Pauli reduction, not resource exhaustion or a physical
gate-fidelity floor. Registrations and phase events contain UTC timestamps.

## 1. Main results

The accepted nominal circuit/EM physics remains fixed. The complete local
four-transmon two-CNOT sequence now has working numerical confirmation and an
additional joint-control improvement:

| Sequence and arm | Duration (ns) | Average target overlap | Average leakage | Worst leakage |
|---|---:|---:|---:|---:|
| Frozen parent controls, newly refined / full | 2350.735662 | 98.570112% | 0.347956% | 1.484085% |
| **Selected smooth-D4 finalist / full** | **2030.735662** | **98.984064%** | **0.293157%** | **1.479764%** |
| Frozen parent controls, newly refined / no parasitic | 2350.735662 | 98.590975% | 0.190337% | 0.839309% |
| Selected finalist / no parasitic | 2030.735662 | 98.994217% | 0.196796% | 0.724790% |

The new full-arm overlap gains about **0.414 percentage points**, with lower
average leakage and a **320 ns shorter** schedule. Worst full-arm leakage barely
improves; control-arm average leakage slightly regresses. The aspirations of
overlap ≥0.99 and average/worst leakage ≤0.001 remain **unattained in both arms**.
These are deterministic nominal coherent-model results, not hardware fidelity.

The original uncalibrated E5 full sequence had 2.70192% overlap and 64.47290%
average leakage over 450 ns. That historical result and all its failed checks
remain preserved. It is a different duration/control-frame variant, not a
single-variable comparator for the new controls.

![Numerical, composition and E6 findings](followup_overview.png)

## 2. Fixed physical model and comparison

The input remains the owner-accepted
[`bb8_glass_h2_p3_final.json`](../../../data/em/bb8_glass_h2_p3_final.json), from
`GF_2026-11-07_h2-p3-rs02`. C/inverse C, EJmax/h `[24,18,25,19]` GHz, geometry,
materials, CJ_total=0 approximation and the symmetric SQUID law are unchanged.
No new EM extraction was run.

Nodes `[X0,D4,X1,D5]` map to Stim IDs `[8,4,9,5]`. Full calculations retain all
six charge-charge interactions and complete projected charge/cosine operators;
there is no Duffing, RWA or ZZ-only substitution. Numerical units remain GHz/ns
with the 2π factor. The accepted model has approximately 34 MHz anharmonicity
magnitude and 2 MHz intended exchange.

The no-parasitic arm removes only four cross-pair interaction coefficients.
Within every paired numerical configuration it has the same physical pulses,
carriers, schedule, frames, target and **full-arm idle dressed embedding**.
This is a Hamiltonian control, not an independent matched-marginal noise model.
Preparation/readout mismatch relative to its natural eigenbasis remains part
of this explicitly declared comparison.

For computational map M and target U, overlap is
`(Tr(M†M)+|Tr(U†M)|²)/(d(d+1))`, average leakage is `1−Tr(M†M)/d`, and worst
leakage is `1−λmin(M†M)`. Only isolated idle precession is removed. No projection
renormalization or propagated-state norm repair is used.

## 3. Numerical diagnosis and confirmation

The parent finest isometry defects were about 1.94e-9, above its unchanged
1e-9 guard. A new divide-and-conquer eigensolver variant reduced coarse full-map
defects to about 2.2e-10. A separately registered implementation then persisted
the complete retained state in charge coordinates, fused adjacent fourth-order
Yoshida factors and used small skew-Hermitian matrix exponentials. It neither
drops residual states nor repairs their norms.

Independent dense-exponential, time-dependent factor-equivalence, frame and
nonisometric-input tests passed. On the complete original controls, the new and
old endpoint maps differ by only **5.02e-10** at matching dt=0.025 ns. The same
two-arm workload took about 636 s versus 1373 s maximum worker time with the
unfused EVD variant: an observed approximately **2.2×** ratio, one observation
per variant, not a universal scaling claim. Constant-H eigenprefix/residual
acceleration is unchanged and retains its computed-estimate qualification.

### Frozen original controls

| Check | Full arm | No-parasitic arm | Working outcome |
|---|---:|---:|---|
| dt=0.025→0.0125 ns map difference | 2.101612e-4 | 2.102945e-4 | **FAIL**, preserved |
| dt=0.0125→0.00625 ns map difference | 1.317254e-5 | 1.318069e-5 | PASS |
| L9→L11 at dt=0.0125 ns | 1.547253e-6 | 6.089941e-7 | PASS |
| Finest isometry defect | 1.506257e-10 | 1.469303e-10 | PASS |

The kernel change did not hide the coarse time-step failure. Additional
refinement resolved it under the original working comparison rule.

### Selected smooth-D4 finalist

| Check | Full arm | No-parasitic arm | Working outcome |
|---|---:|---:|---|
| dt=0.0125→0.00625 ns map difference | 1.287457e-5 | 1.287715e-5 | PASS |
| L9→L11 at dt=0.0125 ns | 9.670179e-7 | 5.951648e-7 | PASS |
| Same basis check, worst-leakage difference | 1.039981e-6 | 6.502849e-7 | PASS |
| Finest isometry defect | 9.851654e-11 | 9.602146e-11 | PASS |

All comparisons retain the 2e-4 map/leakage and 1e-9 isometry thresholds.
Selected maps use L9/N22/dt=0.00625 ns; the retained-level comparison is at
dt=0.0125 ns, not an unrun L11/dt=0.00625 calculation. These are finite-model
pairwise numerical checks, not rigorous continuum error bounds, an
observable-derived precision theorem or hardware validation. Historical G5
records remain unchanged; this supplies a scoped reference for local E6 work.

## 4. Joint composition loop and selected controls

Eight exploratory full-model jobs at L7/dt=0.025 ns covered a baseline plus
seven candidates. A common four-angle output-reference fit was trained only on
each coarse **full-arm** map. Selected angles were then frozen for both
confirmation arms, with no arm-specific fitting or leakage removal.

| Exploratory variant | Overlap after phase fit | Average leakage | Worst leakage |
|---|---:|---:|---:|
| Baseline | 0.98577830 | 0.00342270 | 0.01470669 |
| X0–D4 hold −4 ns | 0.98454662 | 0.00435696 | 0.02217333 |
| X0–D4 hold +4 ns | 0.98459983 | 0.00436128 | 0.01983095 |
| X1–D5 hold −4 ns | 0.98476601 | 0.00400182 | 0.02000621 |
| X1–D5 hold +4 ns | 0.98464839 | 0.00480601 | 0.02240875 |
| X0–D4 ramp 40 ns, total CZ duration preserved | 0.93585856 | 0.04923343 | 0.19577278 |
| X1–D5 ramp 40 ns, total CZ duration preserved | 0.93723712 | 0.05084200 | 0.20967221 |
| Smooth 80 ns D4 rotations | **0.98989134** | **0.00289762** | **0.01430812** |

All regressions and phase-fit trials are preserved. Coarse values did not become
the final claim: the finalist's confirmed full-arm worst leakage is 0.01479764,
not the more optimistic L7 value 0.01430812.

The finalist uses the already calibrated **80 ns sin² pulses on both D4 and D5**,
with their original DRAG/detuning/amplitude values. Both CZs retain 20 ns ramps,
peak fluxes 0.21595771067088135 and 0.21106675804137393 Phi0, and holds
572.1307469348549 and 568.6049150900221 ns. The local window is now
540–2570.735662 ns. The explicit distant-slot idle remains 150 ns; no full-device
round duration is inferred.

Additional output angles relative to the parent's common correction are
`[-0.01797542315489631, 0.008276873087421973, 0.00454362868910274,
0.005428469464415988]` rad. They change the reference only, not physical states
or leakage. Exact physical pulse/frame lists, selected maps and metrics are in
[`finalist_confirmation_review.json`](finalist_confirmation_review.json).
The fit is not held-out hardware validation or proof of global optimality.

An important composition finding is that D4's smooth pulses had slightly worse
pair-only CNOT worst leakage in the parent study, yet improve the complete
four-mode sequence here. Pair-only pulse ranking need not optimize the coupled
scheduled system. Duration and several waveform parameters changed together;
no one-variable causal attribution is claimed.

### Resource admission and preserved initial deferral

The original conservative finalist estimate was 6793.49 s against 5145.21 s
remaining, so the first decision deferred confirmation. We preserved that record.
A supplemental, prospective assessment used the larger of measured exploratory
runtime ratio **0.57281** and driven/ramp-duration ratio **720/1040=0.69231**,
retained the original 5% margin and added 120 s startup allowance. The revised
estimate was **4823.18 s**, plus 60 s reserved analysis, against 5143.67 s
remaining. Actual finalist confirmation took **4301.73 s**. Only the same one
finalist was admitted; no job/time/memory limit or scientific threshold changed.

## 5. E6: useful leakage-aware reference, rejected Pauli approximation

We advanced to a **local, nominal, single-pass E6 screen** after numerical
confirmation. With `N=Uideal† M`, the declared computational-return/erasure
instrument is

```text
rho → (N rho N†) ⊕ Tr[(I−N†N) rho].
```

It retains coherent computational evolution and input-dependent leakage. Its
output has 16 computational states plus one joint erasure flag. The flag is an
analysis measurement, not an established hardware leakage detector; leaked-node
identity and computational/leakage coherences are not retained. `M=Uideal N`
sets a **pre-ideal error-frame** insertion convention.

For the selected controls, Choi minimum eigenvalues are approximately −1.5e-14
(rank-deficient round-off), while Q=`I−N†N` is positive with minimum eigenvalues
above 2e-5. Trace-preservation defects are ≤3.34e-16. Q differs from leakage
measured directly from the saved physical isometry by less than **9.86e-11**.
These support the declared single-pass instrument, not memoryless reuse.

The candidate Pauli reduction uses all 256 weights `|Tr(P N)/16|²`, retaining
unconditional computational survival and adding uniform erasure `Tr(Q)/16`.
We tested all **6^4 product inputs** from `0,1,+,−,+i,−i` in local X and Z output
bases: 2592 input/basis contexts per arm, each with 16 output patterns plus the
flag. These are deterministic probabilities, not Monte Carlo estimates or
actual BB8 detector/logical events.

| Selected-control Pauli screen | Full arm | No-parasitic arm |
|---|---:|---:|
| Maximum absolute outcome discrepancy | **0.08635703** | **0.07447806** |
| Required absolute tolerance | 0.001 | 0.001 |
| Maximum total-variation discrepancy | 0.09256635 | 0.08693150 |
| Worst-leakage witness discrepancy lower bound | 0.01186607 | 0.00527994 |
| Events failing the exploratory 20%-of-resolved-contrast rule | 19787 / 22523 | 19442 / 22523 |
| Outcome | **FAIL** | **FAIL** |

For example, the full-arm product input `+|-|-|-i` measured in the local X
error frame gives an outcome discrepancy of **8.64 percentage points**. Even
uniformizing leakage alone fails: maximum loss minus average loss is 1.1866
percentage points in the full arm, already beyond the 0.1-point tolerance.

The earlier frozen reference also failed this screen (9.62% / 8.30% maximum
outcome differences). The improved controls reduce the discrepancy, but do not
validate this approximation. Both screens and counterexamples are retained.

**G6 remains NOT PASSED.** The simple Pauli reduction is rejected for this test
set. The coherent, state-dependent leakage reference is retained for its declared
single-pass scope. Repeated physical operations, leakage return/reset, actual
BB8 X/Z detector singles/pairs and selected logical events, a declared parameter
range and independent matched-marginal comparison remain unvalidated. A narrower
context-specific approximation would need separate evidence. No QEC injection
or physical logical-risk conclusion follows from this result.

## 6. Resources, evidence and reproduction

- **24/32 jobs**, all completed: 2 initial EVD probes, 8 frozen-reference
  confirmations, 8 exploratory composition jobs and 6 finalist confirmations.
- **13,559.228/14,400 active seconds** (225.99 min), including both local E6
  screens; post-campaign export/reporting is administrative work.
- Largest sampled parent-plus-workers RSS **2072.953 MiB**; maximum worker
  lifetime high-water RSS **1031.551 MiB**. RSS sampling can miss peaks and shared
  pages can be counted repeatedly. Limits were 8 GiB/worker and aggregate.
- Raw output at closure **73.795 MiB**, below 500 MiB. Subsequent inventory and
  delivery metadata add small files. The compact record is about 6.1 MiB.
- **80 tests passed**, no failures/errors/skips. All 24 saved evolution archives
  and maps were checked, with shared controls/embedding/target verified for
  eight paired configurations and frozen physical carriers across numerical bases.
- **514 exported-file hashes** and **522 raw-file hashes** anchor this record.
  Bulk NPZ arrays remain under ignored `results/`; compact maps, all candidate
  results, source snapshots and complete E6 input tables are exported.
- Parent verification rechecked 1363 PC export files, 4176 raw files, 240 job
  seals, the old E5 exports, accepted EM linked hashes, 33 baseline provenance
  files and the historical E4 evaluation. Historical FAILs were not overwritten.

Key evidence:

- [Registration](registration.json), [protocol](../../PART_5_VALIDATION_FOLLOWUP.md), [closure](closure.json)
- [Frozen-reference numerical review](numerical_review.json), [all numerical checks](numerical_checks.csv)
- [Worker ledger](worker_jobs.csv), [coarse candidates](composition_candidates.csv), [segment diagnostics](segment_leakage.csv)
- [Finalist admission](finalist_registration.json), [confirmed controls/maps](finalist_confirmation_review.json), [selected metrics](selected_metrics.csv)
- [Selected E6 channels](candidate_e6_channels.json), [selected E6 review](candidate_e6_review.json)
- [Full-arm IC input results](candidate_e6_local_inputs_full.csv), [control IC results](candidate_e6_local_inputs_no_parasitic.csv)
- [Original E6 screen](e6_screen_review.json), [delivery verification](delivery_verification.json), [export manifest](EXPORT_MANIFEST.json)

Official entry points are `scripts/run_validation_followup.py` (`register`,
`all`), the conditional `scripts/confirm_validation_finalist.py`, and
`scripts/export_validation_followup.py`, using the existing shared interpreter
and one-thread environment in the protocol. Historical administrative transition
scripts are source evidence, not the reproduction entry points. Controllers
changed between phases; numerical/composition/E6 source registrations and exact
snapshots preserve that distinction. No propagated job was cancelled during
those workflow transitions. The authored note is outside the generated export
manifest, as declared there.

## 7. Next scientific step

Keep the numerically confirmed smooth controls as the nominal reference. Continue
E6 with a coherent, leakage-aware model and test its reuse against physical
one/three-operation evolution with explicitly defined preparation, readout and
leakage/reset treatment in representative BB8 contexts. A Pauli/Stim injection
is not supported by the current counterexamples. This completed bounded loop
does not prove that further pulse improvement or another reduced model is
impossible. New work needs its own explicit registration and resource allowance.
