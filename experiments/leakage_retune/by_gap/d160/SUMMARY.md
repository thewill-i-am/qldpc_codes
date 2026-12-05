# 160 µm — fixed-clock sin²/quintic endpoint search

**Handoff:** [`candidate.json`](candidate.json), SHA-256 `0c7badde217d267b96735c0c1bc5ba7d40bc724b49b3e1c98ab83dc9a78ffb51`. Both CZ edges are quintic: amplitude/flank `0.2163300717535935 / 61.814395087758115 ns` and `0.2105002979003298 / 5.047619126154555 ns`. Both slot ends and the full 2031.735662024877 ns clock are fixed. The eight IQ pulses, timed frame events and four output angles are in the file; no further phase fit is required.

| Same refined screen (fractions) | Overlap | Mean leakage | Coherent worst leakage |
|---|---:|---:|---:|
| Short 160 µm pilot | 0.990491337 | 0.000378354 | 0.001520866 |
| Frozen waveform | **0.990701859** | **0.000396757** | **0.001488850** |

Worst leakage decreased by **2.11% relative**; it still exceeds the 0.001 target by 0.00048885. Mean leakage rose slightly but meets the target. The frozen-control isometry defect was 2.08e-13. The commissioning screen (128/.5 ns) and refined screen differ by 5.49e-7 in worst leakage on the last fit. Independent full-H validation remains with the coordinator.

**Local sensitivity:** All eleven in-domain one-at-a-time perturbations retained overlap ≥0.99021361; largest mean and worst leakage were 0.00040372 and 0.00156350. Tested either CZ amplitude ±2e-6 Φ₀, either flank ±0.02 ns (hold adjusted to preserve the clock), common IQ scale ×(1±0.001), and a common −0.01 MHz detuning. The +0.01 MHz detuning was outside the allowed IQ domain. Frames and output angles stayed frozen. These are deterministic spot checks, not a joint-error tolerance or uncertainty estimate.

**Possible remaining limit:** The three largest leakage-Gram eigenvalues were 0.00148462, 0.00148819 and 0.00148885. The final worst-input eigenvector has 98.38% weight on strings with X0 and X1 both excited. Propagating that same input gave 0.00041714 leakage after CZ1, 0.00046331 before CZ2, 0.00152320 after CZ2 and 0.00148885 at the endpoint. The dressed outputs dominated by `0020`, `0121` and `0021` account for about 70% of its leaked population. This suggests spectator-dependent return at CZ2 is limiting this basin; the search establishes no global lower bound.

## Trace inventory

All paths in this table are relative to `results/leakage_retune/screen/`. Absolute-time pulses, both CZs, the intervening idle, and all 16 input columns are included in every endpoint ranking. Single-CZ costs are proposal filters only. A joint-grid point is one deterministically scored waveform, not an independent observation.

| Run(s) | What to inspect |
|---|---|
| `d160_start` | 706 commissioned all-coordinate trust evaluations from `screen/pilots/gap160_short_screen.json`. Settings and CLI in the run directory. |
| `d160_joint`, `d160_orbits`, `d160_polish` | 99×99 CZ pair screen; 330×330 coherent phase/CZ pairs (scrambled Sobol seed 16031); 1,204 chronological trials across seven near-feasible/feasible starts. |
| `d160_ridge` | Relaxed conditional-phase search around both intended crossings, both edge shapes on both CZs. Four 600×168 proxy tables (`proxy_*.npz`), local fits (`polish_*.json`), then 157×157 cap-6 endpoint pairs. |
| `d160_fringe` | 6,791 slot-coordinate probes of the two-CNOT objective, holding N>4 CZ blocks at the anchor during proposals; final grid of 112 pairs restored all blocks. Proxy trace: `proposals.npz`. |
| `d160_margin`, `d160_lines`, `d160_check1` | High-overlap IQ restart, amplitude interpolation along return lines at fixed ramp values (including short, deliberately non-optimal isolated first CZs), 576×580 endpoint pairs; independent refined readbacks of the pilot, the alternate flank start and the margin point. |
| `d160_neutral`, `d160_bank`, `d160_bankfit` | 585×585 phase pairs from canonical ML IQ controls (seed 16043). Separate bank of composite IQ pair realizations: vary individual scale, centered detuning and DRAG, match approximate 2×2 pair phases for proposals, then score 535×533 full-space midpoint combinations (seed 16072). 883 actual trust probes; time budget reached during third start. |
| `d160_soft`, `d160_branchfit`, `d160_otherreturn` | Smooth spectral-max fit around near-degenerate witnesses; ten flank/phase fits from distinct left and right return lines; separate controls-only transfer of the short opposite CZ2 detuning branch from `d80_hybrid_seed0_fit`, scored and trained at 160 µm. |
| `d160_splice`, `d160_last` | Crossed pre/post IQ pairs and CZs from the fitted starts in a common explicit frame schedule (seed 16094), then all-coordinate trust polish of the selected pair. |
| `d160_final`, `d160_frozen_audit`, `d160_resourcecheck` | Six finalists rescored without phase fitting at 256 flank steps, 0.25 ns IQ steps, 41 flux knots. `d160_final/trials.jsonl` has all finalist metrics; its `freeze.json` binds the handoff bytes. After freezing, the first sensitivity sweep stopped on the out-of-domain positive detuning. `d160_frozen_audit/readback.json` replays the saved file and records the spectrum, stage diagnostics, all admissible perturbations and the explicit skip. Resource-check replay also measures the Python process's `/proc/self/status` high-water RSS and hard address-space limit. |

Chronological runs store the configurations of FD probes, backtracks, and incumbents in `trials.jsonl`. Joint CZ libraries use `joint_library.json` with `joint_scores.npz`; phase/IQ libraries use `library.json` with `grid.npz`. Arrays index **[right, left]**; the saved output-angle deltas must be applied when reconstructing a waveform. Log `d160_lines.log` records an initial validator-import failure before simulation; `d160_lines_retry.log` is the successful invocation.

Core 8, one BLAS thread, ≤3 GiB address space; worktree HEAD `1f995bc15b77531ad9250cfa1c5143931d0c81a2`, `/home/aguilw/quantum-metal/.venv/bin/python -B`. Screen specification and matrix/anchor hashes accompany each selected waveform. The local experiment modules run from the worktree root (`python -B -m experiments.leakage_retune.by_gap.d160.<module>`); `verify` additionally checks the validation parser's waveform contract. The training model uses cap 6 and nine local levels. No full-tensor propagation or hardware measurement was used for selection.
