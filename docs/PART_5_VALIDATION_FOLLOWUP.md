# Bounded dynamics validation, composition and conditional E6 follow-up

The owner authorized this loop after the autonomous calibration campaign was
pushed at `2011420`. This is a **new registration**,
`VC_2026-11-08_frozen-controls`; the previous 240-job campaign remains closed.
The machine-readable protocol is
[`configs/e5_validation_followup.json`](../configs/e5_validation_followup.json).

## Scope and stopping rules

1. Validate the selected four-mode controls with the physical pulse carriers,
   envelopes, durations, flux waveforms, software frames and common final phase
   correction frozen independently of numerical retained levels.
2. Diagnose isometry drift using separate numerical implementations of the same
   Hamiltonian; retain original kernels, failed checks and archived results.
3. Use full-model composition/spectator evidence for a small control iteration.
4. Admit a local E6 reduction screen only with a numerically confirmed reference;
   reject inadequate reductions rather than relabeling them as validated channels.

Limits are **32 jobs, 5400 s/job, 14400 s active campaign, 8 GiB/worker and
aggregate, 500 MiB output**, at most two one-thread workers. Work already done
in this registration remains charged across controller transitions and restarts.
The campaign ends at scoped success, three nonimproving families, a concrete
numerical/reduction limitation or a resource cap. Confirmation admission uses
observed batch costs to avoid launching work predicted to exceed the remaining
allowance. No automatic budget extension is permitted.

Accepted C/inverse C, EJ, geometry/materials and baseline/decoder remain fixed.
No new EM or QEC Monte Carlo is included. Hardware validation and all historical
G4/G5 decisions retain their existing qualifications.

## Numerical loop

The working thresholds remain aligned endpoint map/leakage differences ≤2e-4
and propagated-isometry defect ≤1e-9. These are exploratory comparison budgets,
not rigorous continuum error bars or hardware specifications.

- Compare full/no-parasitic L9/N22 at dt=0.025 and 0.0125 ns.
- Compare L9/L11 at dt=0.0125 ns with **the same physical carriers and pulses**.
- If needed, compare L9 dt=0.0125 and 0.00625 ns. Keep the failed coarser
  comparison alongside the finer result.
- Do not transfer an isolated/pair retained-level PASS into a full-map PASS.
- Verify identical embeddings/targets and shared controls between each pair of
  arms. The computational embedding is always the full-arm idle dressed one at
  the selected retained level.

The first numerical variant uses divide-and-conquer Hermitian eigensolvers in
local/charge factors. The separately registered fused variant persists the
**entire retained state** in charge coordinates during driven/ramp segments,
fuses adjacent local fourth-order Yoshida factors, and uses small skew-Hermitian
matrix exponentials. Both preserve the Hamiltonian and factor sequence up to
floating-point arithmetic. Neither projects, repairs or renormalizes a state.
Independent dense-exponential and time-dependent factor-equivalence tests
precede production use. Constant-H acceleration retains the separately
registered full-H eigenprefix/residual/fallback method from the parent study.

## Composition loop

Explore full four-mode maps at L7/dt=0.025 ns; use L9/L11/finer steps for
selected confirmation. Coarse ranking is not a convergence claim. The families
are individually shifted CZ holds (±4 ns), 40 ns ramps with total CZ duration
preserved, and the already available 80 ns smooth D4 rotations. There are at
most eight exploratory baseline/candidate jobs and one full finalist.

Each exploratory full-arm map may receive a classical four-angle local output
reference fit. This prevents expected local dynamical-phase changes from being
mistaken for waveform failure. Record raw metrics and every fit. Freeze the
selected angles and apply them identically to both fine/basis arms; no arm-specific
optimization or physical state change is introduced. These are training-map
fits, not held-out hardware validation. Leakage is unchanged by them.

Selection uses `1-overlap + .25*max(0,worst_leakage-.001)`, with an improvement
margin 1e-4. The aspirations remain overlap ≥0.99 and average/worst leakage
≤0.001. If an exploratory improvement cannot be confirmed within the remaining
allowance, retain the confirmed frozen reference and explicitly mark the new
candidate unconfirmed. Do not silently transfer its numerical qualification.

The executed study first deferred the finalist under a baseline-cost forecast.
A separately recorded prospective assessment then used the larger of the measured
candidate/base runtime ratio and exact driven/ramp-duration ratio, retained the
existing margin and added startup allowance. The same one finalist fit within the
remaining original budget and was confirmed. Both admission decisions remain in
the record; no resource or scientific threshold was extended. The supplemental
entry point is `scripts/confirm_validation_finalist.py` for this specific deferred
smooth-D4 candidate, after the main controller has completed.

Segment endpoint departures from the fixed idle dressed subspace include
intentional CZ excursions; they are diagnostics, not gate-final leakage
certificates except at the actual final endpoint.

## Conditional E6 local screen

An imperfect gate need not be excluded from a local channel study. Its numerical
reference and leakage representation must instead be explicit. This campaign
does **not** declare the whole G5 or G6 closed merely by constructing a channel.

Let `N=Uideal† M` be the complete four-qubit ideal-relative computational map.
Define `Q=I−N†N`. For one nominal application, consider the measured
computational-return/erasure instrument

```text
rho → (N rho N†) ⊕ Tr(Q rho).
```

It retains state-dependent loss and computational coherences. When Q is PSD it
is CP and trace-preserving on the extended 17-dimensional output. Verify the
Choi matrix, trace preservation, and agreement of Q with leakage measured from
the saved physical isometry. Tiny numerical PSD discrepancies are reported, not
hidden by state/map renormalization. The flag represents an analysis measurement,
not an established hardware leakage-detection capability.

This instrument discards coherence between the computational and leaked sectors.
It does not establish how leaked population returns in later operations, how a
leaked ancilla resets, or whether a memoryless model is valid across rounds.

The candidate Pauli reduction uses weights `|Tr(P N)/16|²` for all 256 Pauli
strings, plus a state-independent erasure probability `Tr(Q)/16`. The reference
keeps Q's input dependence. Before any repeated-cycle use:

- Evaluate all **6^4 product inputs** from `0,1,+,−,+i,−i` in both local X and Z
  output bases, including all 16 bit-pattern probabilities and the erasure event.
- Include a spectral worst-leakage witness; `λmax(Q)−Tr(Q)/16` is already a
  lower bound on an outcome discrepancy of the uniform-erasure approximation.
- Require absolute outcome discrepancy ≤1e-3. Separately inspect the 20% rule
  for full/control contrasts above the exploratory numerical-resolution budget;
  unresolved smaller contrasts do not become positive evidence.
- Reject a candidate on a single-pass counterexample before spending resources
  on repeated-cycle validation. All probabilities retain leakage.

These are local ideal-relative output observables, **not BB8 detector or logical
events**. Full G6 still requires the hardware contract's representative X/Z
memory contexts, detector singles/pairs, selected logical events, repeated
operations and declared coupling/duration range. The present no-parasitic
Hamiltonian arm is not the future independent matched-marginal QEC control.

## Reproduction and provenance

Use the existing interpreter and explicitly bounded threads:

```bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
/home/aguilw/quantum-metal/.venv/bin/python scripts/run_validation_followup.py register
/home/aguilw/quantum-metal/.venv/bin/python scripts/run_validation_followup.py all
```

Completed jobs resume only with matching definitions/source signatures and sealed
result hashes. Source snapshots, supplemental numerical/composition/E6 registrations,
controller phase events and raw NPZ hashes distinguish the numerical variants and
workflow updates. Existing registrations are not overwritten. A fresh campaign
identifier/configuration is needed for a materially different scientific study.
