# Leakage-return search: results and candidate records

**Selection.** Keep the first CZ close to the archived sin² edge; make the second edge quintic and about 7.7 ns longer on each side. Shorten each plateau by exactly twice the added ramp time. This selection came from propagating both CNOTs in sequence. The much longer ~157 ns first edge found by the isolated-slot search at 80 µm gave excellent return for that CZ but did not give the best two-CNOT result. The original 2031.735662024877 ns duration, absolute times, eight microwaves and slot ends are preserved to serialization precision.

| Gap (µm) / full record | X0 plateau (Φ₀) | X0 ramp / hold (ns) | X1 plateau (Φ₀) | X1 ramp / hold (ns) |
|---|---:|---:|---:|---:|
| [80](candidates/warm_start_80.json) | .215963350 | 20.421467 / 572.287812 | .210996836 | 27.752412 / 553.100092 |
| [100](candidates/warm_start_100.json) | .215961024 | 20.369549 / 572.391648 | .210996185 | 27.707762 / 553.189391 |
| [120](candidates/warm_start_120.json) | .215960845 | 20.343376 / 572.443995 | .210994778 | 27.693259 / 553.218396 |
| [160](candidates/warm_start_160.json) | .215960350 | 20.347468 / 572.435811 | .210996462 | 27.698563 / 553.207789 |

Recorded precision is for replay, not a tolerance on hardware settings. Use the JSON, including its frame events and output calibration angles. Absolute-time phases matter at this clock.

## Source of the fixed-pulse loss

Full/reference one-cycle endpoints, L=9 per mode. All table entries are **percent**, not fractions or decoded failure rates. Wrong output means the mean probability of another *computational* bit string, relative to the two-CNOT truth table; fidelity also depends on phases.

| Gap (µm) | Target overlap | Mean leak | Worst coherent-input leak | Mean wrong computational output |
|---:|---:|---:|---:|---:|
| 80 | 98.6567 | .40538 | 1.80137 | .333 |
| 100 | 98.9775 | .29733 | 1.25405 | .265 |
| 120 | 99.2161 | .23202 | .93378 | .215 |
| 160 | 98.9897 | .16309 | .58860 | .186 |

* At 100 µm the mean loss goes from .0172% before CZ1 to .664% after its rise, then back to .0813% after its fall. Before CZ2 it is .1194%, after the plateau .6886%, after the fall .2809%, and at the endpoint .2973%. Instantaneous departure from the **idle** dressed subspace at flux includes adiabatic basis motion. The endpoint residual, not the transient maximum, is the failure to return.
* For all four archived maps, `1111` is the highest-loss basis input. At 80 µm its loss is about 1.396%; the coherent worst case is higher. More than 98% of the worst input's weight lies on strings with **both X0 and X1 excited** at each gap. At 80 µm `0120`, `0121`, `0020`, `0021` alone account for about 58% of the mean leaked population. These are all in the X1=2 manifold with X0=0, at different data occupations. The full maps establish the endpoint composition, not a unique time-resolved transition history.
* The CZ2 ramp passes an actual spectator resonance: at 80 µm, X1's 1→2 frequency starts **17.85 MHz above** X0's 0→1, crosses it near **.05294 Φ₀**, and ends **271.38 MHz below** it in the candidate. The corresponding isolated two-state splitting is about **1.81 MHz**. This permits `1010 ↔ 0020` even when the intended partner D5 is zero. The frozen second CZ alone gives a `1010 → 0020` residual probability of **1.407%** in the four-mode exchange calculation. In contrast, the **entire** residual probability for `0011` (X0 unexcited, intended pair in 11) is only **.0180%**. A spectator-ground pair calculation would miss the dominant channel here. The first CZ also encounters the D5 spectator resonances. Detailed crossing amplitudes, detunings and input/output labels per slot and gap are in `channels.json`.

## Scattering search versus chronological replay

The intended plateau is near the X 1→2 / D 0→1 avoided crossing: the outgoing amplitude is the coherent sum of plateau eigenchannels after the rise and reflected fall. Cancelling that amplitude alone does not enforce π. At 80 µm the stronger isolated CZ1 solution (δ≈2.975 MHz, r=157.3 ns) gives mean / worst isolated loss **.0133% / .0596%**, max spectator-conditioned phase error **.0061 rad**. Substituting its individually favored CZ2 as well yielded only **98.56%** fitted two-CNOT overlap in the chronological surrogate. Ranking gates separately had lost the phase and leakage memory across the rest of the circuit.

The two-state estimate at the 80 µm candidate plateaus gives δ=6.823 / 6.995 MHz, |g|=2.693 / 2.768 MHz and beat periods 115.04 / 112.10 ns for CZ1 / CZ2. The holds span 4.975 / 4.934 beat periods: near the fifth return, but displaced from an exact integer because the edges also scatter and accumulate phase. These estimates explain the interference branch; selection uses the multilevel amplitudes. In the finalized *isolated CZ surrogate*, the largest deviation from π over four spectator strings and both slots is **.065 rad or less at every gap**. No per-basis-state phases were fitted. In the end-to-end exchange/RWA selection model the frozen waveforms have:

| Gap (µm) | Overlap before / after four output-Z corrections (%) | Mean leak (%) | Worst leak (%) |
|---:|---:|---:|---:|
| 80 | 98.642 / 98.721 | .35451 | 1.44500 |
| 100 | 98.934 / 99.057 | .26684 | 1.07710 |
| 120 | 99.111 / 99.281 | .21550 | .86860 |
| 160 | 98.937 / 99.449 | .15933 | .64553 |

The four output corrections change overlap, not leakage. The CZ-end corrections also rotate subsequent microwave axes; those are already active in both overlap columns. In a direct control at 100 µm, substituting just the flux parameters and leaving all archived frames in place gives **21.475%** overlap. Compensating the changed one-excitation phases at the two CZ ends restores **98.934%**, then the four output angles give **99.057%**. The archived fixed pulse with an output-only Z refit gives **98.965%**, with its leakage unchanged. `frame_ablation.json` contains these comparisons and all angle deltas for every gap. The pulse parameters without their frame record are not a usable warm start.

## Independent pruned lab-frame replay

These checks propagate all eight IQ pulses, both CZs, and all computational inputs, retaining leakage between segments. They restore number-changing charge terms, use the real microwave carrier and include basis motion during the edges. The **total excitation cutoff** and numerical discretization make these surrogate results. Only the archived fixed-pulse column above is a full 9⁴ computation. See `handoff.json` and `audit_*.json` in `results/leakage_retune/flux_design/` for maps, per-input loss, isometry, boundary traces and numerical comparisons.

**Matched comparison:** archived waveform → frozen warm start, *both evaluated* in the 210-state K=6 surrogate (0.04 ns IQ steps, ≤0.2 ns edge steps). All entries except the gap are percentages.

| Gap (µm) | Two-CNOT overlap, fixed → new | Mean leakage, fixed → new | Worst leakage, fixed → new | Relative drop in worst |
|---:|---:|---:|---:|---:|
| 80 | 98.6571 → 98.7429 | .40538 → .33894 | 1.80100 → 1.30385 | 27.60 |
| 100 | 98.9778 → 99.0765 | .29729 → .24963 | 1.25371 → .90901 | 27.49 |
| 120 | 99.2163 → 99.3005 | .23196 → .19757 | .93340 → .68668 | 26.43 |
| 160 | 98.9895 → 99.4671 | .16302 → .14087 | .58831 → .45211 | 23.15 |

Mean leakage drops by 13.6–16.4% relative. Even the 160 µm candidate misses the 0.1% mean and worst leakage targets. The 80 µm candidate also misses 99% overlap. These are warm starts for a full-tensor replay, not qualified gates.

**Numerical checks.** Against the *full archived fixed maps*, the K=6 fixed readback differs by 0.000190–0.000212 in global-phase-aligned operator norm over all four gaps; the largest worst-leakage discrepancy is <0.0004 percentage points. Retaining just K=5 does not have that accuracy (e.g., fixed 100 µm worst leakage 1.39358% vs archived 1.25405%). As a separate test on a **changed** waveform, the 80 µm warm start at K=7 (330 states, .035 ns IQ / ≤.12 ns flux) gives 98.74245% overlap, .338944% mean leakage and 1.30401% worst leakage. The K=6→7 operator-norm difference there is .000203; this is an empirical refinement check, not an error bound across the other gaps. Maximum isometry defect across the accepted pruned-model runs is 2.8×10⁻⁹. Missing higher levels, additional leakage paths in a full driven tensor, and coherent cancellation over long holds can still change a candidate ranking.

The search, composition and polish took 1:40, 2:34 and 3:12 respectively. The complete K=5 and K=6 control/candidate comparisons took 6:44 and 14:23; the K=7 check took 4:59. At most two single-BLAS-thread numerical jobs ran concurrently. The largest individual peak RSS was 524,000 KiB; even the sum of the two largest peaks was below 1 GiB. These are deterministic propagations: no sample counts or statistical confidence intervals apply.

See [README.md](README.md) for the reproducible search, phase convention, source reference and readback commands. No hardware, open-system, or decoded BB8 risk has been inferred from these gate overlaps.
