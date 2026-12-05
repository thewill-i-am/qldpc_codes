# Commissioning evidence: modulated CZ holds

Cycle-one **full two-CNOT endpoint**, 2,031.735662024877 ns, original IQ schedule and CZ slots. Fractions throughout. All files below refer to the retune worktree, repository base `1f995bc15b77531ad9250cfa1c5143931d0c81a2`. Venv `/home/aguilw/quantum-metal/.venv`, one BLAS thread, two physical-core workers at most. Physical freeze files include every microwave parameter, actual frames, output angles and the two absolute-Phi0 offset lists.

## How the low-leakage basin was found

- The optimizer started at zero correction on the previous short-flank screens, with 33 total anchors per pulse (31 free). Optimizing all columns through both gates improved 80 µm from ~.007 worst to .00261 in 24 iterations / 34 s. Transferring this *waveform* to 160 µm and optimizing 65 anchors + IQ/phase controls gave .000340 on the four-substep training grid (18 iterations / 217 s). These runs are `a80`, `b160` under `results/leakage_retune/modulation/`.
- A local 80 µm short/short solution stalled near .00143, while a long/long solution had worse total leakage but a better first half. The `splice80` search contracted physical **forward and adjoint 210×16 columns** from different full endpoints at the midpoint. Joining the long first half to the short second half dropped worst leakage to .000986 at .991648 overlap *before* joint retraining. The frozen `sp80fit` then trained both flux corrections, both edges, all phases and every third iteration all eight IQ shapes; 38 iterations, 92 full trials, 338 s. The winning record was an actual simulation. No logical map multiplication or subspace norm repair was used.
- This combination was more useful than another single-edge timing scan. Earlier failed branches and all sampled grid objectives are retained: e.g. `fastband80` (very long CZ2 ramp, did not restore overlap), `bank80` (Fourier starts alone didn't beat the incumbent), `orbit80`, `long80`, `splice80/grid.npz`. `--anchors` explicitly changing from 65 to 97 is *not* a no-op: a fresh cosine interpolant can initially score worse. Use the actual frozen anchor arrays for comparisons.

## Baseline and derivative readback

With explicit all-zero corrections, the dense spectral-every-slice replay reproduces the former constant-hold solver's unnormalized 16×16 maps within **9e-13** (operator norm), over the four archived ML/Q2 frozen-waveform baselines. The faster Chebyshev evaluation at four substeps agrees within **6e-11**. The largest scalar worst-leakage difference from the *archived full-H* baseline among these screens is **1.9e-5**; matching the old screen is not itself evidence of full-H convergence. See `baseline{80,100,120,160}/{baseline,full_archive}.json`.

The random-direction central finite-difference test (`grad_all80/jacobian.json`) includes **both** pulses' anchor offsets, time-locked ramps and amplitudes, all 8 sets of IQ scale/DRAG/detuning/phase, frame tracking and four output angles. At probe scale .0003 the analytical vs FD relative Frobenius errors were 6.8e-8 in the full column isometry and 8.2e-8 in the framed computational map. SLSQP solves bounded local subproblems to a fixed iteration budget; the outer optimizer ranks and accepts measured endpoints, not the linear predictions.

## Fine timing and independent pruned lab replay

| µm | substeps per anchor interval | overlap | mean leakage | worst coherent leakage |
|---:|---|---:|---:|---:|
| 80 | 4 | .99049933 | .00017554 | .00066762 |
| 80 | 8 | .99061383 | .00017752 | .00067401 |
| 80 | 16 | .99063896 | .00017941 | .00068462 |
| 80 | 32 | .99064504 | .00017996 | .00068766 |
| 80 | independent K6 lab | .99064843 | .00018047 | .00069039 |
| 160 | 4 | .99051215 | .00009244 | .00034013 |
| 160 | 8 | .99060283 | .00009512 | .00035084 |
| 160 | 16 | .99062389 | .00009627 | .00035621 |
| 160 | independent K6 lab | .99062726 | .00009959 | .00036390 |

Timing comparisons above use 256 slices on each flank, .25 ns IQ steps and 41 static flux-Hamiltonian knots. The independent pruned solver uses real lab carriers, full charge products in the moving K6 product space, its geometric connection and .04 ns IQ steps; max flux steps .18/.20 ns (80/160). Very close worst singular values can exchange witness order on a coarse grid: at 80 µm the 4 vs 32 witness squared overlap was only .00584, while 16 vs 32 was .99958. Use the leakage Gram spectrum, not a fixed witness vector, to compare waveforms.

## Four-agent handoff

All four v1 freezes have 65 numeric anchors on **each** of the two holds. Each agent can load its `pilots/gapG_v1.json` directly. The 100 and 120 µm starts transferred the full 80 µm waveform then fit 18 joint iterations on the actual target geometry at 6 substeps, overlap goal .99145 and incumbent floor .991. Those fits took 191 s and 197 s. Finest exact-slice replay:

| µm | fine overlap | mean leakage | coherent worst | CZ1 / CZ2 rise ns | peak absolute offset (CZ1 / CZ2), Phi0 |
|---:|---:|---:|---:|---|---|
| 80 | .99064504 | .00017996 | .00068766 | 158.354 / 5.864 | .015 / .015 |
| 100 | .99150885 | .00010820 | .00041469 | 158.330 / 5.726 | .015 / .015 |
| 120 | .99151440 | .00007460 | .00028389 | 158.352 / 5.654 | .015 / .015 |
| 160 | .99062389 | .00009627 | .00035621 | 59.906 / 4.936 | .005194 / .010777 |

At 80 µm the largest hold slew expressed by the cosine interpolant is .007856 Phi0/ns (CZ1); both end slopes on every interval vanish. The 80, 100 and 120 solutions use the full allowed offset range. Pulse filter bandwidth, hardware delivery and EM uncertainty have not been included in these numerical objectives.

## Independent full-tensor commissioning checks

Each **v1** freeze was separately run with the sibling validator's actual `CorrectedFlux` source, complete 9⁴ lab-frame Hamiltonian, `ContinuousPropagator/FusedChargeSplit`, no stationary approximation, no fitting, nominal-frame endpoint demodulation and the sibling singular-value/complement readback. No between-segment projection. These numbers are from `tensorG/result.json`, *not* derived from the training screen.

| gap µm | max dt ns | overlap | mean leakage | worst leakage | wall s |
|---:|---:|---:|---:|---:|---:|
| 80 | .025 | .99064665 | .00018028 | .00068935 | 1237 |
| 100 | .0375 | .99151497 | .00010865 | .00041717 | 654 |
| 120 | .0375 | .99152152 | .00007509 | .00028617 | 443 |
| 160 | .025 | .99063045 | .00009678 | .00035856 | 1434 |

All four meet .9903/.0008 at these engineering grids. This is a finite-model gate result, not a hardware qualification or completion of the registered time/basis validation suite. Compare, for example, the 80 µm fine-screen worst .00068766, independent moving-basis lab .00069039 and full-tensor .00068935. The entire chronology, unnormalized projected maps, Gram matrices and full isometries are available in the ignored endpoint archives.

## Higher-overlap continuations

The long-first / short-second solution transferred to 160 µm allowed substantially more margin than the first 160 µm basin. `margin160` used a .9931 overlap goal, .9926 incumbent floor, 20 iterations with IQ updates every third iteration and an .8 weight on the leakage-Gram-square-root residual in the local subproblem. Training took 137 s. The **recommended `pilots/gap160_margin.json`** has .99316871 overlap, .00004090 mean and .00015539 worst on the fine screen. Independent moving-basis K6 replay: .99317645 / .00004262 / .00015937. Separate L9/.0375 ns full tensor: **.99317548 / .00004126 / .00015680**.

The reverse warm start, retuned at 80 µm, gave an additional higher-overlap choice `pilots/gap80_margin.json`. Fine 32-substep screen: .99218638 / .00018008 / .00069643. Independent K6 lab: .99218811 / .00018202 / .00070039. Separate L9/.05 ns full tensor: **.99217978 / .00018028 / .00069767**. `gap80_v1.json` remains the lower-leakage choice of these two.

All six pilot files passed the independent physical waveform parser. Over the six, the fine screen vs the respective independent L9 single grid has leakage-Gram operator error ≤4.8e-6 and squared worst-input witness overlap ≥.995. Map operator-norm agreement is less tight than leakage-Gram agreement (up to .00482, at the coarsest .05 ns grid). The comparisons, expected/observed step counts and source digests are in [COMMISSIONING.json](COMMISSIONING.json).

The 80 µm v1 waveform also had a second full-H time-grid check: .04 ns gave .99064392 / .00018028 / .00068928, versus .99064665 / .00018028 / .00068935 at .025 ns. The leakage-Gram operator difference was 1.19e-7; the globally aligned map operator difference was .00167. All three kernel/contract tests passed. The independent physical source matched the recorded cosine-hold evaluation to <1.5e-15 Phi0 on the tested time samples.
