# BB8 Q2: failures coincident with endpoint leakage and an ideal selective reset

**Scope.** Exact finite-model readback of the full four-transmon process in the three-round memory. Fixed 100 µm waveforms, reference step 0.00625 ns, nine local levels, charge cutoff 22, dressed flag convention, dark gate continuation, fair leaked measurement, frozen detector-only BP+OSD. The reset comparison is new and is computed only at 120 µm. No new physical propagation or Monte Carlo shots were used; there are no sampling intervals on these expectations. The results remain conditional on this model and its leakage/readout convention.

`L` denotes any nonzero flag immediately after the physical two-CNOT block, before its circuit continuation. It is determined for the actual noisy BB8 prefix; the gate's worst-input leakage and its leakage averaged over arbitrary inputs are different quantities. `F` denotes one or both decoded logical bits wrong at the end of the shot. A trajectory may leave and re-enter the computational subspace during the pulse without contributing to `L`.

| Gap (µm) | Memory | P(L) % | P(F given L) % | P(F given no L) % | P(F and L) % | P(F and no L) % | P(F) % | P(L given F) % |
|---:|:---:|---:|---:|---:|---:|---:|---:|---:|
| 120 | X | 0.230390 | 52.12391 | 7.96075 | 0.120088 | 7.942407 | 8.062495 | 1.48947 |
| 120 | Z | 0.213921 | 48.82240 | 7.90471 | 0.104441 | 7.887795 | 7.992236 | 1.30678 |
| 80 | X | 0.439039 | 52.12664 | 7.97264 | 0.228856 | 7.937638 | 8.166494 | 2.80238 |
| 80 | Z | 0.369317 | 51.98411 | 7.97710 | 0.191986 | 7.947642 | 8.139629 | 2.35866 |
| 100 | X | 0.313950 | 52.45305 | 8.04275 | 0.164676 | 8.017504 | 8.182180 | 2.01262 |
| 100 | Z | 0.273575 | 50.13426 | 7.93868 | 0.137155 | 7.916961 | 8.054116 | 1.70292 |

For each flag `u`, its subnormalized live-qubit density matrix `rho_u` carries sector mass `w_u = Tr(rho_u)`; its contribution to failure is `j_u = Re Tr(E_u rho_u)`, where `E_u` is the archived BP+OSD failure effect of the corresponding circuit suffix. Only a common normalization by the total trace is used. Summing `j_u` over the 15 nonzero flags gives `P(F and L)`; `j_0000` gives `P(F and no L)`. Their sum matches the six full-process entries of [the report CSV](../../../Final_Report_Q2_rates.csv) to within 4.2e-17 in probability before rounding. `P(L given F)` is the ratio of the nonzero-flag contribution to that sum: it measures coincidence.

| 120 µm | Reference P(F) % | Reset P(F) % | Reference minus reset (percentage points) |
|:---:|---:|---:|---:|
| X | 8.062495 | 8.056826 | +0.005669 |
| Z | 7.992236 | 7.990467 | +0.001769 |

The intervention sets just the flagged axes to computational zero in the declared interface coordinates, clears their flags, and leaves the unflagged branch unchanged. The corresponding isometry `V_u` inserts zeros at the flagged positions in `[X0,D4,X1,D5]` and preserves the remaining qubits' joint state. The post-reset risk is `sum_u Re Tr(E_0000 V_u rho_u V_u†)`: all four transmons now follow the ordinary suffix, with the same baseline noise and decoder. Each term preserves its original trace; the survivor marginal is checked, including its off-diagonal entries. There is no reset error, added delay, postselection, decoder flag or restoration of lost quantum information. Independent validation compiles the zero-flag suffix, builds the joint detector/logical distribution for the post-reset mixture and scores it against the archived BP+OSD table. This agrees with effect contraction within 2e-16 in probability. Differences are net changes in failure probability, not a count of individually rescued shots.

## Artifacts and replay

- [summary.csv](summary.csv): exact values as probabilities on [0,1], except `delta_pp` in percentage points. Empty reset fields mean not evaluated.
- [sector_breakdown.csv](sector_breakdown.csv): all 16 original flags for each of six cases, including `0000`. Read the flag column as text to retain leading zeros.
- [sector_states_effects.npz](sector_states_effects.npz): compact numeric arrays `rho_{gap}_{basis}_{i}` and `E_{basis}_{i}`; flag order, waveform digest, all immediate endpoint/kernel/effect paths and hashes, and the independent reset check are in [inputs.json](inputs.json).
- [Analysis code](../../../scripts/analyze_bb8_q2_leakage_reset.py). Source-level reference: `src/qldpc_study/{geometry_risk_archive,geometry_risk_physics,geometry_risk_exact,window_interface,window_context,e7_sampler}.py` in base revision `bf2d6510d02c89a5d124d7bc72e7604271c3a766`. Environment: Python 3.11.16, NumPy 1.26.4, Stim 1.16.0.

From the project root, the compact replay requires Python and NumPy:

```sh
OPENBLAS_NUM_THREADS=1 python3 scripts/analyze_bb8_q2_leakage_reset.py
```

To rederive the compact matrices and independently score the reset distribution from the original local wavefunction and circuit archives, use the project environment and a scratch directory:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python -B \
  scripts/analyze_bb8_q2_leakage_reset.py --rebuild-from-endpoints --directory /tmp/opencode/bb8-leakage-reset-replay
```
