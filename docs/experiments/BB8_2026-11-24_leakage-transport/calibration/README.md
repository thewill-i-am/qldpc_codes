# Archived BB8 h12/p3 warm-start recalibration

All four microwave pulse classes passed the held-out checks after carrier
retuning. The first CZ remained too leaky to justify a timing or virtual-phase
edit under the registered policy, so the sequence stopped there.

## Results

Primary L5/N22/0.025 ns full-H calculations (fractions, not percentages):

| Selected pulse | Carrier shift (MHz) | Native overlap | Mean leakage | Worst leakage | Spectator phase spread (rad) | Largest held-out map movement |
|---|---:|---:|---:|---:|---:|---:|
| D4 Ry(π/2) | −14.270072 | 0.99993084 | 2.1545e-5 | 4.2199e-5 | 0.015016 | 2.8843e-5 |
| D4 Rx(π) | −14.270072 | 0.99980927 | 1.3168e-4 | 2.7034e-4 | 0.015012 | 5.3597e-5 |
| D5 Ry(π/2) | −14.651532 | 0.99993083 | 2.1429e-5 | 4.8723e-5 | 0.014743 | 3.1701e-5 |
| D5 Rx(π) | −14.651532 | 0.99983708 | 1.0367e-4 | 2.4790e-4 | 0.014736 | 5.9329e-5 |

The mean and worst leakage movements were at most `4.35e-8` in all twelve
held-out propagations. For every pulse the idle-seeded carrier beat both
neighbors, and no amplitude or DRAG alternative met the required improvement.
For the selected first D4 pulse, overlap is `0.09164275` in the archived h2
reference versus `0.06609360` for the archived fixed pulse in that same
reference (a gain of **2.55 percentage points**). The **same recalibrated
solution** has overlap `0.99993084` in the prospective h12 reference, with a
global-phase-aligned cross-reference map distance of `1.99925`. Its worst
leakage fell from `1.7196e-4` (fixed) to `4.2199e-5` (selected), independent
of readout reference. Thus the high native overlap cannot be read as the
matched-frame overlap gain. The largest absolute spectator flip phase for
that selected pulse is `0.0150 rad` in the native reference and `2.2053 rad`
in the archived reference; this one-body reference change leaves its
conditional spread invariant.

The **first CZ (X0–D4)** had `0.016471` mean and `0.067043` worst leakage
at L7/N22/0.025 ns, with `0.983267` phase-free basis return and maximum
conditional CZ phase error `0.07650 rad`. At L9/N22/0.0125 ns the same flux
pulse gave `0.016398` mean and `0.066751` worst leakage, `0.983340` basis
return and `0.07609 rad` conditional error. At the finer setting, mean
leakage was 0.6520% after the rise, 1.5732% after the hold and 1.6398% after
the fall (all relative to the original idle dressed computational space).
The two settings agree on the leakage veto, but **fail** the numerical
comparison tolerance: `8.0830e-4` aligned map movement and `2.9190e-4`
maximum leakage movement. The observed spectator-conditional spread was
`0.08034 rad`. Neither CZ timing nor phase was changed. CZ2, the motif and
the no-parasitic replay were withheld. The fixed-control prefix therefore
remains separate from these segment results.

The single attempt completed **42 propagations in 562.08 s** (including
registration), with one numerical thread, a hard 4 GiB address-space cap,
and **232,652 KiB** peak RSS in the worker. Maximum boundary isometry defect
was `4.98e-12`. Although the local CZ veto decided the stop, plugging the
measured L9 short-ramp cost into the registered motif formula gives about
1,445 s with guard, also above the roughly 928 s remaining then. This is a
conditional forecast, not whole-motif timing. No Palace runs or sampling.
See the [sealed results and receipt index](result.json) and the [audited
trial table](trials.csv). Six focused tests passed.

## Acquisition and comparison

The [prospective registration](registration.json) defines a single, finite
attempt in the `h12_p3_recalibrated_full_selected_v1` family. It pins the
archived signed Maxwell h12/p3 matrix, the four-mode Hamiltonian, and the
archived h2/p3 two-CNOT waveform by SHA-256. Terminal order is `X0,D4,X1,D5`;
the h12 full arm retains all six interactions and all sixteen positive-pivot
idle-dressed inputs. The [fixed 80 ns D4 result](../../BB8_2026-11-24_pre-em-campaign/em_sensitivity/driven_preflight.json)
supplies the L5/N22/0.025 ns comparator. That fixed control is not propagated
again. The fixed-control prefix is a distinct [archived experiment](../../BB8_2026-11-24_pre-em-campaign/em_sensitivity/h12_full_h_followup/README.md).

- **Microwaves:** at most seven driven, full-H propagations per pulse class.
  Start with the idle dressed `f01` shift and its ±1 MHz neighbors within
  ±25 MHz of the archived carrier. Compare amplitude factors 0.97 and 1.03,
  then DRAG offsets ±0.75 ns, each keeping the previous accepted coordinates
  fixed. Favor increased leakage-inclusive overlap, with average and worst
  endpoint leakage each ≤0.001; require improvement >`2e-5` for amplitude or
  DRAG to displace an incumbent. The physical drive coefficient remains in GHz
  per charge operator, independent of retained basis or comparison arm. Carrier
  phase is anchored at the pulse midpoint to the fixed native reference as a
  deterministic part of the carrier knob. A later pulse is evaluated from the
  same absolute origin with input and output reference transformations.
- **Microwave validation:** freeze the selected physical pulse before testing
  finer time (L5/0.0125 ns), more levels (L7/0.025 ns), and both (L7/0.0125 ns),
  all at charge cutoff 22. Require `≥0.99` native overlap, `≤0.001` mean and
  worst leakage, qualified spectator-conditional phase spread `≤0.10 rad`,
  a global-phase-aligned map difference `≤2e-4` in operator norm, and leakage
  movement `≤2e-5` from the primary calculation. A failed held-out check stops
  escalation; it never feeds back into selection. Search preserves at least
  180 s (or more if measured validation forecasts require it) for these checks.
- **CZ:** first diagnose the archived rise/hold/fall from the idle dressed
  isometry with the full four-mode H. Hold-only offsets ±8 ns are permitted
  only if worst leakage is `≤0.003`, phase-free mean basis return is `≥0.995`,
  and active conditional-phase defect exceeds `0.10 rad`. A phase-only
  correction requires leakage `≤0.001`, the same return threshold, and
  conditional-phase defect `≤0.10 rad`; only the two active local phases may
  be corrected. L7/0.025 ns is the diagnostic setting; L9/0.0125 ns is the
  held-out check. Plateau acceleration is accepted only under the archived
  full-retained-H residual test; the tail is carried and each segment checks
  state isometry. An unqualified CZ blocks the motif.
- **Motif:** finite ceiling of 28 microwave trials, 12 microwave holdouts,
  eight CZ propagations, and two motif propagations. After local admission, a
  motif job requires measured L9 driven/ramp throughput and remaining wall
  time for `1.5 × (720 ns × steps/ns × seconds/step + 150 s)` plus a 12 s
  guard. If a no-parasitic replay is admitted, it receives the **same**
  full-arm-selected physical charge/flux coefficients, carrier origins,
  timestamps, virtual-Z events and reference frequencies; only the four
  cross-pair Hamiltonian coefficients are zeroed. It is not refit.

Leakage is evaluated on the unrenormalized computational map: average is one
minus its mean survival, and worst is one minus its minimum squared singular
value (over all coherent computational inputs, not just basis states). The
native reference removes only the four pre-frozen dressed one-body frequencies
with other labels zero. Spectator phases are flip increments of the
ideal-relative map diagonal, indexed by other input labels; we report
absolute increments, their circular conditional spread, and pair differences.
They are qualified only when the minimum relevant diagonal magnitude is at
least 0.5. The same solution is also read out in the archived h2 reference.
The native-versus-archived map norm intentionally compares different output
references; it is not a propagation or truncation error. The old 80 ns archive
has metrics but no raw isolated endpoint map, so only the common-frame
metrics can be directly subtracted from the fixed comparator.

## Prerequisites for meaningful joint calibration

1. **Resolve leakage and phase at the local CZs first.** For each pair,
   locate which dressed channels gain occupation across each ramp and hold,
   including spectator-conditioned inputs and coherent superpositions. If a
   CZ falls outside the leakage/basis-return gate, authorize and preregister
   a separate bounded flux-amplitude/ramp-shape or ramp-rate diagnostic before
   re-opening hold time or virtual phase. Use independent L and timestep
   changes across those flux edges; a joint L/time check alone cannot apportion
   a discrepancy. Freeze a passing schedule for both pairs, with the actual
   local virtual phases and accumulated phase origin, before testing it through
   both consecutive CNOTs and the scheduled idle. Standalone pulse maps cannot
   establish performance on a state carrying coherent leakage from a preceding
   segment. Include boundary states, unpostselected average and worst leakage,
   local and conditional spectator phases, and the native/common reference
   difference throughout this joint test.
2. **Reserve a complete validation block before fitting the motif.** Profile
   actual L9 and higher-L full-H driven/ramp cost and stationary tail
   admission on the target host. Budget the selected full motif plus held-out
   checks with the *same* waveform: from L9/N22/0.0125 ns, a same-L half-step
   run, a larger-L same-step run, and a joint larger-L/half-step run. Include
   an independent larger charge-cutoff check if local spectra or drives move
   at the target precision. Set a maximum count, thresholds on map/leakage
   movements, and one-worker wall/AS forecasts for each; a single measured
   L9 point is insufficient. Require the `0.99` overlap and `0.001`
   mean/worst leakage aspirations both at the primary and held-out endpoints.
   Budget replay at all admitted settings in a no-parasitic arm using that
   exact full-arm-selected waveform, identical stamps and reference, and
   identically labeled embeddings. Keep fixed-control contrast and recalibrated
   contrast separate.
3. **Additional requirements before physical or logical inference:** the
   h12/p3 extract is a finite mesh/build/MPI configuration. EM mesh/order
   and domain margins are unresolved. Establish those margins for any
   physical estimate; for decoded risk, also validate the off-anchor leakage
   interface and scheduled leakage/retention/return channel against the
   full-H outputs, including multi-window behavior and matched-marginal
   controls. Gate recovery alone would not validate a channel, decoder
   comparison, or spacing.

## Reproduction receipts

- Runner: [`bb8_recalibrate_h12.py`](../../../../scripts/bb8_recalibrate_h12.py)
  (`register`, `launch`, `publish`; registration and attempt are write-once).
- Calibration: [`bb8_recalibration.py`](../../../../src/qldpc_study/bb8_recalibration.py).
- Raw attempt: `results/bb8_recalibration_h12/attempt-01/`, ignored. Each trial
  has an analytic physical control, per-boundary diagnostics and hashed NPZ
  with the raw and projected maps. `*-frozen.npz` holds sampled finalist
  waveforms: absolute `time_ns`, four `charge_coefficient_GHz` and `flux_Phi0`
  columns, and accumulated `frame_offsets_rad`; the ≤0.025 ns sample grid also
  includes exact control knots. The analytic controls, not the sampled array,
  define the propagation.
- Readback: [`bb8_recalibrate_audit.py`](../../../../scripts/bb8_recalibrate_audit.py)
  verifies the receipts, recreates the reference transformations and
  unpostselected metrics, and checks that the selected controls and holdouts
  reproduce the hashed waveforms. Use `--publish-trials` to write the CSV once;
  omit it for read-only audit. The test module is
  [`test_bb8_recalibration_h12.py`](../../../../tests/test_bb8_recalibration_h12.py).
