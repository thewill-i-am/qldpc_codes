# Navnil follow-up: Numerical Checks Resolved, Joint Controls Improved, Pauli Reduction Rejected

- **Prepared for:** Navnil; reviewer response pending.
- **Run:** `VC_2026-11-08_frozen-controls`.
- **Scope:** BB [[8,2,2]], four-transmon nominal coherent model.
- **Prior packet:** [autonomous calibration review](../NAVNIL_PC_2026-11-08/README.md).

## Main point

We completed the proposed frozen-control numerical study and a bounded joint
composition loop, then advanced to a local E6 channel-reduction screen. The
full-map numerical checks now pass under their original working tolerances.
Joint controls improve overlap and average leakage, but a straightforward Pauli
approximation fails local outcome predictions by **8.64%** in the full arm and
**7.45%** in the no-parasitic arm, against **0.1%** tolerance.

The bottleneck has shifted from unresolved numerical comparisons to how much
coherence and state-dependent leakage the reduced model must retain. This does
not establish hardware calibration or a completed G6.

## 1. What changed since the previous report?

Accepted C/inverse C, EJ, geometry/materials and the complete multilevel charge
Hamiltonian remain fixed. No new EM or physical QEC run was performed.

| Finding | Previous reference | New confirmed result |
|---|---:|---:|
| Full-arm two-CNOT overlap | 98.5701% | **98.9841%** |
| Average leakage | 0.3480% | **0.2932%** |
| Worst leakage | 1.4841% | **1.4798%** |
| Local sequence duration | 2350.736 ns | **2030.736 ns** |
| Full-map retained-level comparison | Not run | **PASS**, 9.67e-7 for the selected controls |
| Selected fine-step comparison | Failed earlier coarse test | **PASS**, 1.29e-5 |
| Finest selected isometry defect | Earlier guard failure | **PASS**, 9.85e-11 |

The selected waveform uses the calibrated 80 ns sin²/DRAG/detuning rotations on
both D4 and D5, with the same two CZs. In the earlier pair-only comparison the
smooth D4 pulses slightly worsened worst CNOT leakage, yet they improve the
complete coupled schedule. Pair-optimal controls need not optimize the full motif.
The control arm's average leakage slightly regresses; all tradeoffs remain recorded.
The 99% overlap and 0.1% average/worst-leakage aspirations are still unmet.

Common output phases were fitted only to the exploratory full-arm map and frozen
for both fine/basis arms. They do not change physical states or leakage. This
is not held-out hardware validation or proof of optimal calibration.

## 2. How the numerical issues were resolved

Repeated eigenbasis transformations contributed numerical drift. A separate
implementation uses the full retained charge coordinates, fuses adjacent
fourth-order split factors, and evaluates small skew-Hermitian exponentials.
No state projection, norm repair, Hamiltonian reduction or threshold change was
introduced. Complete old/new maps at matching dt agree within 5.02e-10.
Independent dense and time-dependent factor-equivalence tests passed.

The original dt=0.025→0.0125 comparison still fails at approximately 2.10e-4.
It is preserved. The new dt=0.0125→0.00625 comparison passes, as does the full
L9→L11 comparison at dt=0.0125. Selected maps are L9/N22/dt=0.00625; an
L11/dt=0.00625 map was not computed. These are working finite-model checks,
not certified continuum bounds or a newly derived detector-accuracy requirement.

## 3. What exactly did E6 test?

For `N=Uideal† M`, define Q=`I−N†N`. We retained a coherent computational-return
and measured-erasure instrument:

```text
rho → (N rho N†) ⊕ Tr(Q rho).
```

Its 17-dimensional output preserves input-dependent loss. Q is positive; Choi
negative eigenvalues are only about 1.5e-14 round-off, trace-preservation defects
are about 3e-16, and its leakage effect agrees with the saved physical isometry
within 1e-10. The joint flag is an analysis measurement, not a demonstrated
hardware leakage herald. Leakage coherences/node identity and later return are
not represented, so memoryless reuse is not validated.

We compared this reference with the Pauli twirl of the computational return
(`|Tr(P N)/16|²`, all 256 strings), plus uniform erasure `Tr(Q)/16`.
The test used all **6^4 product inputs** from `0,1,+,−,+i,−i`, local X/Z outputs,
all 16 output patterns and the flag. These are ideal-relative local observables,
not BB8 detector or logical events.

| Selected-control result | Full | No parasitic |
|---|---:|---:|
| Maximum absolute outcome discrepancy | **0.086357** | **0.074478** |
| Required tolerance | 0.001 | 0.001 |
| Maximum total variation | 0.092566 | 0.086932 |
| State-dependent leakage witness lower bound | 0.011866 | 0.005280 |

The full-arm input `+|-|-|-i`, measured in the local X error frame, is one
explicit counterexample. Uniform erasure alone already fails on a spectral
worst-loss input. Thus the result is not just a tiny relative error on an
unresolved correlation signal. The earlier controls also failed the screen;
improvement did not validate the approximation.

High average overlap does not by itself make Pauli twirling accurate for all
inputs: coherent amplitudes can change outcome probabilities at first order,
while infidelity can be second order. We retain the coherent/leakage-aware
reference and reject this Pauli approximation for the declared test set.

## 4. Questions for your advice

1. Should the next E6 model retain a coherent four-qubit error map and an explicit
   leakage sector, or is there a smaller context-dependent reduction worth testing?
2. Which preparation/readout/reset model would you specify before testing
   physical one/three-operation evolution and leakage return? The single joint
   flag is not sufficient evidence for repeated-round equivalence.
3. What representative BB8 X/Z detector singles/pairs and logical events would
   best test whether these large local discrepancies survive in the actual
   intended circuit contexts?
4. Is the present shared full-arm dressed embedding still the most useful
   Hamiltonian-control convention, or should a separately specified preparation
   study precede interpreting the full/no-parasitic contrast?

The full/control maps use identical physical controls, frames, target and input
embedding. This is still not the independent matched-marginal noise comparison.
Full G6, circuit-fault/QEC injection and physical-to-logical claims remain open.

## 5. Resources and evidence

The loop completed **24/32 jobs**, **225.99/240 active minutes**, with largest
sampled parent-plus-worker RSS about **2.02 GiB** and raw output **73.80 MiB**.
The initial conservative finalist deferral was preserved. A prospective
duration-aware forecast admitted the same one finalist within the unchanged
budget; actual confirmation took 4301.73 s. The scientific stop is the selected
Pauli-reduction failure, not a claim that further calibration is impossible.

**80 tests passed.** All 24 saved evolutions, eight paired configurations,
selected frames, accepted inputs and earlier sealed records were verified.

- [Complete experiment report and figure](../../experiments/VC_2026-11-08_frozen-controls/note.md)
- [All numerical comparisons](../../experiments/VC_2026-11-08_frozen-controls/numerical_checks.csv)
- [Confirmed controls, maps and phase corrections](../../experiments/VC_2026-11-08_frozen-controls/finalist_confirmation_review.json)
- [Selected final metrics](../../experiments/VC_2026-11-08_frozen-controls/selected_metrics.csv)
- [Composition candidates and retained regressions](../../experiments/VC_2026-11-08_frozen-controls/composition_candidates.csv)
- [Selected coherent/leakage-aware channel data](../../experiments/VC_2026-11-08_frozen-controls/candidate_e6_channels.json)
- [E6 results, Pauli weights and counterexamples](../../experiments/VC_2026-11-08_frozen-controls/candidate_e6_review.json)
- [Full-arm input/output comparison table](../../experiments/VC_2026-11-08_frozen-controls/candidate_e6_local_inputs_full.csv)
- [Control input/output comparison table](../../experiments/VC_2026-11-08_frozen-controls/candidate_e6_local_inputs_no_parasitic.csv)
- [Closure and resources](../../experiments/VC_2026-11-08_frozen-controls/closure.json)
- [Delivery verification](../../experiments/VC_2026-11-08_frozen-controls/delivery_verification.json)
- [Export manifest](../../experiments/VC_2026-11-08_frozen-controls/EXPORT_MANIFEST.json)

This is a follow-up prepared for discussion, not Navnil's endorsement. The next
scientific step is richer E6 validation with explicit leakage memory and actual
BB8 contexts, rather than an unvalidated Pauli/Stim injection.
