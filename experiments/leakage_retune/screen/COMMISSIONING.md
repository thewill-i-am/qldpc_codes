# Four-gap commissioning record

**Result:** Four new waveform seeds improve the simulated mean and coherent worst-input leakage with overlap above .99. None meets the .001 worst-input aspiration. Scope is cycle 1 of the 2,031.735662024877 ns two-CNOT motif. These are control-training results; there was no hardware or logical-risk run.

## Frozen-waveform accuracy

Independent benchmark on the original ML waveform, before training. The reference is the Q2 full-arm `basis` endpoint for 80/120/160 µm and ML `finest_results.full` cycle 1 for nominal. For the nonnominal points, `compare.py` read the archived same-project full-space arrays read-only, checked `V†W` against the raw map, then compared the entire leakage Gram operator `I-M†M` and its maximum-eigenvalue input. The screen used cap 6 (210 states), 9 isolated levels, 25 flux knots, 32 flank slices and 0.5 ns IQ steps. Values are fractions, not percentages.

| µm | full overlap / mean / worst leakage | screen overlap / mean / worst leakage | `‖ΔGram‖₂` | full vs screen worst-input squared overlap |
|---:|---|---|---:|---:|
| 80 | .986567 / .00405401 / .01801530 | .986553 / .00405640 / .01802572 | .00004633 | .999958 |
| 100 | .989775 / .00297333 / .01254050 | .989762 / .00297551 / .01255189 | .00003633 | .999963 |
| 120 | .992162 / .00232031 / .00933877 | .992150 / .00232235 / .00934878 | .00003060 | .999964 |
| 160 | .989898 / .00163099 / .00588645 | .989887 / .00163226 / .00589549 | .00002373 | .999965 |

The largest absolute baseline worst-leakage error was 0.00001139. The global-phase-aligned computational-map operator errors were 0.00070–0.00072. This is **not** a universal error bound for modified controls. At 100 µm, reducing the cap to 5 instead gave worst .0139622 (error .00142); do not rank sub-per-mille results with that truncation. The retained 210-state simulation is isometric to ~1e-12, but that alone does not establish physical accuracy.

## Optimization and costs

Started from the tracked ML `selected_reference.json -> finest_results.full -> best`. Also screened the per-gap `flux_design/candidate_G.json` suggested flank pair, then retuned the entire endpoint. The pilot basin has a ~157–158 ns sin² ramp on CZ1 and ~28 ns quintic ramp on CZ2. The raw search archives are `results/leakage_retune/screen/{coreG,scG,orbitG,allG}`; at nominal there are also `wide100`, `widecore100`, `joint100`, `pilot100`, `frozen100`. Run metadata records waveform, objective, model settings, matrix/anchor digests, evaluations and wall time; the pilot copies in `pilots/` include the complete final frame and IQ values. Repository base `1f995bc15b77531ad9250cfa1c5143931d0c81a2`, new worktree, Python `/home/aguilw/quantum-metal/.venv/bin/python`, one BLAS thread per worker.

- Fresh default baseline with map readback: 5.1–5.6 s/gap (~160 MiB RSS). First build is much more expensive than rescoring phases. Each instance caches plateau spectra, CZ operators, and phase-independent IQ propagators.
- Sobol phase-orbit screen, 1,025 actual two-CNOT simulations: 20.6–26.1 s/gap including setup (earlier IQ implementation). Seed 51. Four-island charge products kept in every simulation.
- Local trust-box fit with all 40 control coordinates, 7–9 iterations, ~300–380 endpoint evaluations: 74–108 s/gap, ~640 MiB RSS. Retained rejected steps and FD probes. Worst-leakage ranking subject to .99 overlap. `--goal` is an overlap buffer in the optimizer merit function, not a hidden phase correction.
- At 100 µm the additional joint search tried 9,801 left/right combinations (+ center and replay) in 103 s. The archived `joint_library.json` and `joint_scores.npz` include failed combinations. That grid did **not** beat the existing feasible seed; the final local polish did. The 256-flank/.25 ns/41-knot rescore changed nominal worst leakage by only 0.00000064. These observations favor testing different starting basins over spending indefinitely on small local steps.
- Environment: Python 3.11.16, NumPy 1.26.4, SciPy 1.17.1. The three regression tests passed. The independent validator's waveform parser accepted every exported `gap*.json` file, including the optional quintic edges.

## Pilot comparisons

We also replayed **all four** `gapG.json` files on the full L9 tensor-product Hamiltonian (6,561 amplitudes per input column), using the stock lab-frame `ContinuousPropagator`/`FusedChargeSplit`, nominal n01, and bounded-error stationary acceleration on constants when admitted. Actual coarse-grid readbacks:

| µm | dt ns | overlap | mean leakage | coherent worst | seconds |
|---:|---:|---:|---:|---:|---:|
| 80 | .05 | .99056646 | .00323712 | .01261258 | 474 |
| 100 | .0375 | .99090980 | .00212655 | .00817752 | 435 |
| 120 | .05 | .99067210 | .00152506 | .00569996 | 304 |
| 160 | .05 | .99052682 | .00086383 | .00305274 | 342 |

Each improvement is relative to the archived full-H baseline above. Single-grid pilot replays are coarser in time than the frozen Q2 references; they are engineering checks. All four independent Gram readback errors were below 5e-11. `pilots/full_tensor_metrics.json` binds the replays to the exact pilot files. On 80/120/160 a *second* check with the sibling K6 lab-IQ DOP853/moving-basis solver (no excitation-conserving drive approximation) agreed in worst leakage to <0.000003 with these tensor runs.

**Stronger nominal pilot:** Restarting the *near*-feasible joint basins and then fitting all IQ controls moved CZ1/CZ2 to **59.8731/4.9128 ns** flanks (sin²/quintic) at **.2163179982/.2105112684 Phi0**. The explicit `pilots/gap100_short.json` scores **.99007327 overlap, .00109268 mean, .00462139 worst** on a separate full-tensor L9/.05 ns replay. The screen predicted .99007800/.00109225/.00461847. Worst leakage fell **63.1%** relative to the frozen full nominal reference. The overlap margin is only .000073 on this grid. A finer time grid and higher basis are important before interpreting the margin. The long-flank nominal seed has more overlap margin.

Controls-only transfers of this short basin gave promising **reduced-screen only** points at 120 µm (overlap .990500, mean .00068629, worst .00285422) and 160 µm (.990497, .00037828, .00152041), in `pilots/gapG_short_screen.json`. The 80 µm transfer missed .99 overlap (.987814) and should not replace its long-flank pilot. Use `--transfer-from experiments/leakage_retune/screen/pilots/gap100_short.json` to re-evaluate another gap from scratch, or `--candidate` with the gap-specific seed. `--penalty 30 --goal .9908` can be useful for recovering overlap from an infeasible seed; return to the smaller penalty for leakage minimization. No transfer reuses a metric from the source gap.

The independently replayed waveforms are available as `pilots/gapG.json`. See `pilots/comparisons.json` for numeric values and method per gap; `results/leakage_retune/screen/benchG/benchmark.json` contains all baseline spectra and source hashes. Per-gap explicit controls and their replay settings can be fed directly to independent validation. For continued training use `--ramp-steps 128` on the long CZ1 flank, and re-score with 256 before selection. A .99 overlap constraint on *all trial seeds* is too restrictive: `restarts` can return a low-leakage, initially imperfect pair to local IQ/phase fitting. Avoid fitting phases again in a holdout comparison.
