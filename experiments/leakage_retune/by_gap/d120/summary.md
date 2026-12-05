# 120 µm leakage retune — serialized two-CNOT screen

## Selection and readback

**Target not reached.** On the finest screen, mean leakage and overlap pass, but worst coherent-input leakage is **2.8402 ×** the .001 limit. Use this as a best-found screen candidate for independent replay, not as a passing calibration. Candidate SHA-256: `84ed6aeb75ff7847347680a4670900450f65895d18261ec4d6a278d6610f3e53` (byte-identical to `d120_final/candidate.json`).

| Waveform / screen (flank slices, IQ dt ns, knots, local levels) | Worst leakage | Mean leakage | Target overlap |
|---|---:|---:|---:|
| Selected, training (128, .5, 25, 9) | .002839698337 | .000686948858 | .990237706088 |
| Selected, refined (256, .25, 41, 9) | .002840211944 | .000687057677 | .990233857792 |
| **Selected, finest (256, .125, 61, 11)** | **.002840205213** | **.000687025138** | **.990232966828** |
| Short starting seed, same finest grid | .002853796896 | .000686278680 | .990500766072 |

The worst reduction versus the seed is 0.476% relative on the matched grid; the seed has slightly lower mean leakage and slightly higher overlap. The higher-overlap trial (`d120_compare/trials.jsonl`, trial 3) scored .004175637011 worst, .000838826731 mean, .991383599778 overlap on the refined grid. It was not selected. The selected trajectory is `d120_margin` trial 30 → `d120_compare` trial 1 → `d120_final` trial 1. There was no fitting during readback.

| CZ / edge | Amplitude (Φ₀) | Each flank (ns) | Hold (ns) |
|---|---:|---:|---:|
| X0 / sin² | 0.21631542888387637 | 59.82788363712541 | 493.47497966060405 |
| X1 / quintic | 0.21050081508408103 | 4.860979212684091 | 598.882956664654 |

The finest readback had isometry defect 1.52e-13 and the leakage Gram from out-of-subspace amplitudes agreed with `I − M†M` to 1.52e-13 in operator norm. The largest basis loss was .00259558. About 98.54% of the worst eigenvector's weight was on inputs with both X0 and X1 excited. The two separate halves at the long idle had worst losses .00133901 and .00346778; their coherent composition reduced the latter to .00284021. `d120_final/summary.json` records all 16 basis losses and the witness weights. The validator's fixed-clock waveform parser accepted the record.

See `candidate.json` for the complete machine-replayable waveform. `waveform` includes the two CZs, all eight IQ controls with absolute origins, four timed frame vectors, four output angles, events and outer clock. The clock is 540 to 2571.735662024877 ns (2031.735662024877 ns elapsed). The comparator uses the recorded angles without fitting any phase.

## Search record

All paths in this table are relative to `results/leakage_retune/screen/`. Worst, mean and overlap are fractions. All candidate rankings used the coherent, four-mode, two-CNOT logical map on all 16 inputs. Worst is the largest eigenvalue of `I − M†M`, not the loss on the worst bit string. Cartesian searches contract over all 210 intermediate states. All retained spectator and leakage amplitudes continue through the long idle and subsequent drives. Single-CZ returns were used **only to propose** parameters. This was a deterministic screen; there is no sampling confidence interval.

| Run | Search or check | Result / negative result |
|---|---|---|
| `d120_shortall` | `train train --family all`, 22 iterations, 971 endpoint evaluations, from `screen/pilots/gap120_short_screen.json` | Short seed worst .00285422 → .00284037 at .990449 overlap; small improvement; mean did not improve. |
| `d120_joint1` | Commissioned `train joint`, 99 × 99 paired CZs, 128 flank slices | Same feasible basin won; no other pair lowered worst even without the overlap cut on this grid. |
| `d120_specjoint`, `d120_finejoint` | `search.py`: sin² and quintic, isolated four-mode logical return/transfer and spectator-conditioned π errors, local simplex proposals, then 6,888 **full** pairs per library | The first varied amplitudes .19–.259 Φ₀ and flanks up to .493 of the CZ slot. The second densely sampled 0.85–55 ns CZ2 flanks in the .207–.2195 and .229–.2415 Φ₀ bands. Neither improved on the feasible incumbent. |
| `d120_rst_spec` | 8 distinct near-feasible restarts × 9 core trust iterations, 1,316 evaluations | Worst .00284023. Both-sin² and long (~157 ns) CZ1 feasible alternatives had worst .00290207 and .00342534, respectively. Several other amplitude branches missed .99. |
| `d120_iqprod` | 257 × 257 paired IQ phase orbits (Sobol seed 120); explicit output angles; 8 chronological checks | Feasible best .00284037. Unconstrained best .00282321 had overlap only .943519. |
| `d120_cloud` | 450 × 450 CZ pairs, including imperfect single-slot returns to allow coherent cancellation; independently evaluated with the **120 µm** long-pilot IQ/frames | Best feasible worst .00549155; allowing overlap below .99 changed the ranking, not the qualification. |
| `d120_framegrid`, `d120_rst_frames`, `d120_iq_rescue` | New spectator-aware CZ-end angles and two right-drive parity choices: 451 × 902 full maps. Three chronological parity/midpoint checks. Ten 8-iteration core fits; separate 12-iteration fixed-CZ fit of all IQ and free phase controls | Raw .00255426 worst / .973733 overlap on a sub-ns second ramp. Fixed-CZ IQ rescue only reached .974216. With movable CZs the best feasible restart remained near .00284022. |
| `d120_rst_left` | 24 distinct CZ1 starts selected with the short CZ2, both CZs then free, seven core trust iterations and 3,084 evaluations | Best .00283972 at overlap .990250. Other left branches did not yield a better feasible minimum. |
| `d120_scalar`, `d120_margin` | Direct constrained scalar SLSQP finite differences, then another 513 full all-control trust evaluations with overlap goal .9914 | Stopped scalar search for negligible progress after 199 simulations (39 centers, ~285 s on trace). Strict overlap-margin fit succeeded at a cost: trial 476 predicted overlap .991384 and worst .00417532. Trial 30 was the lower-worst incumbent, not the best high-margin trial. |
| `d120_fineleft`, `d120_rst_fineleft` | Denser CZ1 resonance-band scan with both edge shapes and 1–175 ns flanks; 7,140 full pairs. Six more core fits (774 evaluations). | The short basin again won; even after moving both CZs, other left starts had worst ≥.003425. |

`cli.json` or `origin.json`, `settings.json`, candidate snapshots, all local FD/accepted/rejected trials, and joint libraries/grids are in the named raw directories. `search.py`, `orbit.py`, `frames.py`, `restarts.py`, and `scalar.py` in this directory are 120 µm search helpers. The commissioned screen and train CLI were used unmodified. In `frames.py` a change to the D5 frame after CZ1 acts on both subsequent right-side Hadamards: the number-dependent rotation is carried across the split and the final demodulator before ranking. Midpoint winners are checked against chronological propagation.

## Reproduction

Worktree `qldpc-bb8-leakage-retune`, branch `research/bb8-leakage-retune-by-gap`, repository base `1f995bc15b77531ad9250cfa1c5143931d0c81a2`. Screen model SHA-256 `dc1cb8251a68e7ae27239866267f980e4572bfa696404a0d240621db1b64331a`; trainer SHA-256 `421eed12bad6c827d8013ebfdd68ec74ec2187f9dc7b3b7a8980231dda8e43f4`. The candidate pins the 120 µm Maxwell matrix and reference anchor. All numerical stages ran serially on `taskset -c 6`, one BLAS thread, with an address-space ceiling of 3 GiB. No direct full-tensor run was made. These results are screen estimates, not hardware or QEC error rates.

From the specified worktree root (use a fresh output directory):

```bash
ulimit -v 3145728
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
PY=/home/aguilw/quantum-metal/.venv/bin/python
D=results/leakage_retune/screen
C=experiments/leakage_retune/by_gap/d120/candidate.json
taskset -c 6 "$PY" -B -m experiments.leakage_retune.screen.train score --gap 120 \
  --candidate "$C" --ramp-steps 256 --iq-dt .25 --knots 41 --out "$D/d120_reproduce256"
taskset -c 6 "$PY" -B -c 'from experiments.leakage_retune.screen.model import Screen,load; import sys; print(Screen(120,cap=6,ramp_steps=256,iq_dt=.125,knots=61,local_levels=11).evaluate(load(sys.argv[1])["waveform"]))' "$C"
```

Elapsed from first numerical start to final freeze: approximately 58 min (04:51:29–05:49:47 UTC, 2026-12-01); largest reported peak RSS ~736 MiB. All high-resolution checks remained reduced screens at excitation cap 6. The first validator-import attempt lacked `validation/` on `PYTHONPATH`; `d120_readback2.log` is the successful corrected readback (no waveform changes).
