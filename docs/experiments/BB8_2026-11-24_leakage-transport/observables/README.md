# BB8 isolated-level occupation at the archived endpoint

**Status: diagnostic measurement hypothesis.** The same six saved nominal cycle-one
state arrays give different occupation and decoder risks under an ideal local
`{0,1}` versus `≥2` readout. At the finest reference this changes full correlated
risk by **−7.18e−4 to −3.97e−4 in X**, and **+5.21e−4 to +1.01e−3 in Z** across
the frozen contexts and decoders. The original dressed codec remains the nominal
reference. These deltas are conditional on a different measurement and its
bridge to the same downstream model; they are not uncertainty on, or a repair
of, the archived nominal values.

## Instrument and bound

The four sites use the idle isolated eigenlevel product basis in physical order
`(X0, D4, X1, D5)`; `W` is the saved `L^4 × 16` endpoint isometry in those
coordinates with the same dressed input preparation as the archive. The local
projectors are `P0 = |0><0| + |1><1|` and `P1 = I − P0`. Across sites they
commute. For a flag word `s`, project by their tensor product, then trace over
the flagged sites. For every orthogonal tuple `h` of flagged levels, take the
corresponding row slice `K[s,h]` of `W` with the live indices in physical order.
The output block is `sum_h K[s,h] ρ K[s,h]†`. This preserves live `0/1`
coherence within each sector; it does not coherently sum different leaked
levels, nor does it measure which of `0` and `1` is occupied. Completeness gives
`sum_(s,h) K[s,h]† K[s,h] = W†W ≈ I`. Each sector is CP; the direct-sum
output is trace preserving. The estimator contracts all 16 subnormalized
blocks (no postselection); its standard division by the total mass only
accounts for numerical drift in that complete sum.

Here all-live means survival under `P_B = P0⊗P0⊗P0⊗P0`. The dressed
computational survival effect instead uses `P_D = V V†` for the rank-16 idle
dressed embedding `V`, and its individual flag sectors depend on the archived
completion. Our alternative does not use `V` to assign flags. Even `W = V`
can give nonzero bare flags. The ambient projector gap equals the largest
principal-angle sine, `||P_B − P_D||₂ = ||(I − P_B)V||₂`. The eigenvalue interval
of `W†(P_B − P_D)W` gives the tight signed range of the survival difference
over logical inputs of this endpoint. Its operator norm is bounded by
`||W||₂² ||P_B − P_D||₂`. The same compression idea applies to a given sector:
the norm of its two input effects' difference bounds the change in probability
of that flag. These are probability bounds for specified effects, not bounds on
the output live quantum state or decoded risk.

### Explicit live frame and matched control

The archive computes `M = diag_b exp(i Σ_j b_j θ_j) · V† W`, with
`θ_j = 2π f01_nominal,j T − offsets_j` in radians. See
[`ContinuousPropagator.cycle`](../../../../src/qldpc_study/memory_dynamics.py#L57-L64)
and the independent [`FixedFrame` readback](../../../../src/qldpc_study/geometry_risk_physics.py#L107-L139).
The duration is `2031.735662024877 ns`; `offsets` sums the frozen virtual-Z
events and final calibration. The primary comparison explicitly adopts the
same formula on bare **live** qubits, `diag(1, exp(iθ_j))` at each live site.
It is an output convention. It commutes with the flag projectors, and leaves
all flag effects unchanged. The identity-phase probe holds the frozen suffix
effects fixed while changing the live frame; a joint change of the live frame
and suffix coordinates would not change risk.

For each of the two pairs and each actual frozen preparation, place the other
pair in its frozen density, run the flagged channel, and trace the other pair's
full output including its flags. The two reduced maps are CPTP, and their
product matches the two complete flagged pair marginals on that preparation.
Rebuild this control independently for each instrument and physical arm; it is
preparation-dependent.

### Agent 8 API

Use the raw checkpoint `states` field (not archived dressed `port_states`),
with the declared retained level count and existing pair preparations:

```python
from qldpc_study.leakage_observables import (
    archived_live_phases, bare_instrument, matched_pair_reduction,
    survival_comparison, track_local_modes,
)

theta = archived_live_phases(
    duration_ns=frame.duration_ns,
    offsets_rad=frame.offsets_rad,
    nominal_f01_GHz=frame.nominal_f01_GHz,
)
readout_states, choi, checks = bare_instrument(W, levels, output_phases_rad=theta)
(correlated, matched), pair_checks = matched_pair_reduction(choi, (sigma1, sigma2))
```

Omit `output_phases_rad` for the identity convention. The Choi and state
blocks have unchanged `window_interface.FLAGS` ordering and live dimensions;
feed `correlated` and `matched` to `geometry_risk_exact.rate` with the existing
context effects. `survival_comparison(W,V,levels)` and `flag_effects(choi)`
give the comparison bounds above. For prospective tracked local modes, pass
four ordered `mode.charge_vectors` from each model to `track_local_modes`; the
caller declares the same charge grids. The audit rejects ambiguous common
labels (diagonal overlap weight ≤½), reports live gauge offsets and binary
projector gaps, and does not reindex or rephase the arrays. Keep a documented
local gauge for live states and a fixed nominal clock/frequency convention if
trying to preserve detuning and phase errors rather than retuning them away.
In the nominal L9/L11 check the minimum common-label weight was
`0.9999999999999984`; the largest local binary projector gap was `1.08e−15`.

This readout is idealized. Its hardware interpretation would require a
calibrated local discriminator at the declared endpoint that separates
`{0,1}` from higher levels **and** preserves coherent live states with known
phase and backaction. Resolving `0` from `1` and discarding that result would
dephase the live block. Mode tracking and projector gaps do not calibrate
measurement crosstalk, outcome errors, the leaked-mode bridge, or out-of-model
levels.

## Nominal replay and results

All three archived time/basis roles of both physical arms replayed. The frozen
E7R/E8V estimator used X and Z, BP+OSD and BP+LSD, both flag bridges and all
three leaked-bit probabilities: 72 role/context/decoder rows for each
convention. The original raw/framed maps and dressed Choi blocks agreed at
stored precision; the maximum archived dressed-rate replay error was
`2.78e−17`. Across instruments and preparations the largest flagged TP defect
was `9.86e−11`, pair TP defect `9.42e−11`, complete pair-marginal difference
`7.57e−11`, and direct-state versus Choi block error `5.22e−16`. The minimum
flagged Choi eigenvalue was `−1.49e−14` (roundoff); the matched pair Choi
eigenvalues were nonnegative. Changing live phases changed flag effects by at
most `3.34e−16` in operator norm.

At the finest reference (`L9`, `dt=.00625 ns`):

| Arm | Dressed leakage, avg / worst | Bare leakage, avg / worst | Tight signed range of bare − dressed survival |
|---|---:|---:|---:|
| Full | .002973330 / .012540503 | .003485999 / .017511915 | [−.006034977, +.004411880] |
| No parasitic | .002058701 / .008604660 | .001554085 / .004888614 | [−.001866182, +.004931004] |

Both arms share the reference embedding. Its ambient projector gap is
`.05216149`, with bare leakage `.000681453` average / `.002720821` worst
on the idle dressed inputs alone. The biggest **nonzero flag word** effect
change is `0010` in both arms (gap `.00815048` full, `.00487676` no parasitic).
Thus bare leakage is neither an additive background nor necessarily greater
than dressed leakage after the block.

Finest-reference exact rates for each context are in
[`nominal_reference_rates.csv`](nominal_reference_rates.csv). The table below
reports ranges across bridge and leaked-bit response cases, in units of
`10⁻³` probability. Δ denotes bare with archived live phase minus dressed;
contrast denotes `full − independent_full`.

| Basis / decoder | Δ full | Δ independent full | Dressed contrast | Bare contrast |
|---|---:|---:|---:|---:|
| X / BP+OSD | [−.7183, −.3974] | [−.6415, −.0886] | [+.0703, +.7445] | [+.1148, +.2006] |
| X / BP+LSD | [−.7112, −.3979] | [−.6401, −.0883] | [+.0753, +.7300] | [+.1138, +.2033] |
| Z / BP+OSD | [+.5221, +1.0115] | [+1.4723, +1.9674] | [−1.1319, −1.0962] | [−2.0877, −2.0465] |
| Z / BP+LSD | [+.5207, +1.0114] | [+1.4765, +1.9673] | [−1.1316, −1.0840] | [−2.0875, −2.0399] |

For the no-parasitic arm the correlated rate changed by `[−7.7792e−4,
−3.2609e−4]`, and its separately matched rate by `[−8.0022e−4, +2.4440e−5]`.
The full contrast change ranged from `−9.5587e−4` to `+1.3033e−4`; there was
no finest-reference sign reversal between these two hypotheses. In Z the
matched risk rises more than the correlated risk, making the contrast more
negative. In X the positive bare contrast is smaller than the peak positive
dressed contrast. Across all framed bare rates and contrasts the maximum
absolute time and basis shifts were `3.37e−7` and `1.18e−7` respectively, far
smaller than the measured hypothesis differences.

With identity live phase and frozen effects the X rate change reached
`+0.20063` (full arm `+0.19836`), and the X full contrast shifted by up to
`+1.198e−3`. Z was invariant to reported precision. These shifts isolate
suffix sensitivity to the live-state phase convention, not sensitivity to
the occupation probabilities. The data provide no spacing admission or
hardware-calibrated comparison.

### Reproduce

From the repository root, with the same sealed ignored `results/` inputs as
the [predecessor archive](../../BB8_2026-11-24_pre-em-campaign/pipeline/README.md):

```bash
PY=/home/aguilw/quantum-metal/.venv/bin/python
timeout 180s "$PY" -B scripts/bb8_bare_leakage_replay.py \
  > /tmp/opencode/bb8_bare_leakage_nominal.json
```

The script enforces one numerical thread and a 3 GiB address-space cap.
Recorded replay: 92.88 s, 211980 KiB peak RSS; Python 3.11.16, NumPy 1.26.4,
SciPy 1.17.1, Stim 1.16.0, qldpc 0.3.3. The report hashes its 80 resolved
inputs and lists every role, phase and rate delta. Waveform signature:
`55908634bd0ac3c22e47d4714a0ae0dadcaebf5714700cdb23f544ca445fe322`.
Full report SHA-256 for this run (includes timings):
`b6a791056f587a704835ffffe435957aa728932fa805de17d0e34d45457cc7be`.
Canonical `rates` JSON (sorted keys, no whitespace) SHA-256:
`749d82a2d4f23e734babdee6e26a6a4b4c2551ae7ed425743f532b14177ca9b`.
The execution used the [registered inputs and caps](registration.json) and
reused data only: zero EM jobs, propagation jobs or new shots.
