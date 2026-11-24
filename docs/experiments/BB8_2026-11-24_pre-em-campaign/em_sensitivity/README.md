# BB8 archived glass EM sensitivity

This is a read-only audit of completed electrostatic extractions, a new deterministic static calculation, and a separate bounded driven preflight. The owner-selected nominal input is still h2/p3. All comparisons use the saved four-terminal energy-derived Maxwell matrices in order `[X0, D4, X1, D5]` (Stim `[8, 4, 9, 5]`).

## Inputs and admission

| Case | Actual matrix file and field | Mesh SHA-256 | Palace binary SHA-256 |
|---|---|---|---|
| h12/p3, workstation, 2,269,540 H1 DoF | [`GC_2026-11-07_workstation-02/cases/h12_p3/result.json`](../../GC_2026-11-07_workstation-02/cases/h12_p3/result.json), `matrix.C_F`; file SHA-256 `9c08a573445f2355bbf7d79bcb682a2694f4db8595b7b83b5d16863972e30792` | `2597360b5e225e0a21c23401032c0ee074a9b97a98b5b7a71395a0325465560f` | `44a20a8dc04438fd1ff66c4a3f3b24305e8fcf08bc00659f513f06ad7accd264` |
| h2/p3, rs02, 44,450,560 H1 DoF | [`GF_2026-11-07_h2-p3-rs02/raw_result.json`](../../GF_2026-11-07_h2-p3-rs02/raw_result.json), `matrix.C_F`; file SHA-256 `f897f89a70b5c16f05754a85fdcaf1f5554cc52a7945f6a415b27df5300a7248`. Identical array in the [canonical input](../../../../data/em/bb8_glass_h2_p3_final.json), `C_F`; file SHA-256 `40a152806b611634137862c09c4e21d9e0204ccfd174432eb530edb8ed5c7235`. | `74df7c0d017539bac9bb02883e6a0f477801806f4b13552a7c9aa6275cf941e8` | `443542b32613aabcced357c6a57d455c341bb373d561b432283b487f5fc591dd` |

Both p3 runs report changeset `869ee5c`, six MPI ranks and one thread per rank. The archived solver configurations match after removing only mesh/output paths: order 3, primary CG/BoomerAMG `Tol=1e-10`, `MaxIts=200`, Jacobi estimator, AMR off. The four signal polygons, 100 µm row-edge separation, 2.92 × 3.00 mm chip, 280 µm silicon, 2.2 µm glass with assumed εr=4, physical ground sheets, numerical exterior and vertical layer grid are held fixed. The near-edge in-plane mesh length changes from 12 to 2 µm. The executable, dependencies and host architecture also change (workstation Zen 5 vs. rs02 Skylake AVX-512 builds). There is **no exact-mesh workstation↔rs02 bridge**. The observed difference cannot be attributed to mesh alone.

The audit verifies compact evidence hashes, canonical/raw/acceptance linkage, saved mesh identity and solver configurations, terminal mapping and the stack/polygon/circuit contracts. It independently checks the finite, symmetric, positive-definite Maxwell matrix, nonpositive off-diagonals, positive row sums, actual-voltage energy closure, inverse agreement and the recorded four-terminal completion. It uses recorded mesh digests; it does not regenerate or independently reread bulk mesh bytes. The recovered workstation h12/p2 record has four completed terminals and a recovery record; the original launcher exit code was unavailable.

The 16 admitted cases cover all eight [workstation matrices](../../GC_2026-11-07_workstation-02/cases), six [earlier serial controls](../../GC_2026-11-06_glass-convergence/cases), the original [h20/p2 extraction](../../GEM_2026-11-06_glass-1h/result.json), and h2/p3. The workstation p2/p3 pairs at h20, h16, h12 and vertically refined h16 isolate order on identical mesh bytes. Same-build h steps and h16 vertical changes are separate. Historical serial↔workstation exact-mesh p2 bridges test a different build **and** MPI layout; the h20/tight arrays agree exactly at archive precision and h12 differs by about `1e-13 fF`. Neither bridge calibrates the rs02 contrast. The original h20→tight pair changes tolerance and adds an explicit `EstimatorMG=false` (the original implicit Jacobi default); the JSON preserves that config-key difference.

The earlier [GP3 admission](../../GP3_2026-11-06_exact-h12-admission/note.md) produced no p3 matrix; the later workstation run did. h4/h5 attempts, h0.5 preflight, and the incomplete glass pilot supply no comparable completed matrix. The older vacuum/crop E2–E4P3 campaign is excluded. The original non-increasing mesh/order screen remains failed, domain convergence was not run, and G4 is unestablished. See the [h2 acceptance](../../GF_2026-11-07_h2-p3-rs02/owner_acceptance.json) for the scope of nominal selection.

## Static findings (h2 minus h12, fixed circuit assumptions)

Recompute the full inverse and build the repo's `TransmonSystem` with EJ/h `[24,18,25,19]` GHz, zero flux, junction capacitance and added load zero. Use all six `n_i n_j` interactions, five retained levels per island and charge cutoff 18. For all admitted cases, the largest 4→5-level and cutoff 18→22 movements in the parasitic 60 ns diagnostic were `1.15e-8` and `4.0e-11` rad; minimum idle assignment weight exceeded `0.9966`.

| Observable | Result |
|---|---:|
| Max absolute signed C movement | 7.932 fF; 1.341% self / 4.450% mutual maxima relative to h12 |
| Max relative full-inverse movement | 1.359% diagonal / 1.837% off-diagonal |
| Isolated `f01` movement, node order as above | +16.512 / +14.252 / +16.876 / +14.640 MHz |
| Max absolute change in isolated anharmonicity | 0.470 MHz |
| Max absolute leading exchange change | 53.85 kHz intended; 4.26 kHz parasitic |
| Max absolute parasitic `λ/2π` change | 81.96 Hz (X0–X1), equivalent to a `3.09e-5` rad change in the historical 60 ns **λ-phase diagnostic** |

At nominal h2/p3, isolated `f01` is 2.153–2.543 GHz and α is −34.412 to −34.216 MHz. The intended leading exchanges are 2.045 and 2.095 MHz. Parasitic leading exchanges are 0.139–0.521 MHz; `λ/2π` spans −11.958 kHz to −9.50 Hz. Here `λ/2π = (E11−E10−E01+E00)/(2h)` with other dressed computational labels zero. It is a static contrast for those labels; applying `2π·60 ns` to it does not give a driven-gate error or the full two-state conditional phase. In particular, a small λ shift coexists with MHz-scale detuning at a fixed carrier. Direct-flux diagonal disagreement remains approximately 10.50–10.51% at h12 and 5.10–5.11% at h2. That disagreement was not used to rescale energy C. The signed finite differences are observed configuration changes; they give neither a continuum-error bound nor a spacing or fabrication tolerance.

## Driven result and scope

The single bounded preflight reused the first 80 ns D4 `Ry(π/2)` IQ pulse from the [VC finalist](../../VC_2026-11-08_frozen-controls/finalist_confirmation_review.json). It evolved all 16 dressed basis inputs under each full four-mode H. Both arms use the same carrier, waveform, drive coefficient of `n_D4`, and nominal output frame. The IQ API divides the drive by the current `n01`, so the script compensates the pulse's rotation-unit `scale` to implement the same physical charge drive. Each arm uses its own idle dressed states with common bit labels and phase convention. The projection keeps leakage loss; no postselection, fitted phase correction or retuning.

| 80 ns pulse, L5/N22, dt=0.0125 ns | Average four-mode target overlap | Average leakage | Worst leakage |
|---|---:|---:|---:|
| h12/p3 | 6.60934% | 4.403e-5 | 1.720e-4 |
| h2/p3 | 99.99206% | 1.609e-5 | 3.085e-5 |

Peak RSS was 112,400 KiB, elapsed in-process time 84.34 s, one BLAS thread and 4 GiB address-space cap. At fixed L5, dt halving moved the maps by at most `2.94e-5` in the archive's global-phase-aligned operator norm. L5→L7 at dt=0.025 ns moved them by at most `1.23e-8`. The large overlap contrast persists across all three settings. The h12/p3 D4 isolated frequency is about 14.25 MHz below the h2/p3 nominal carrier before the small recorded DRAG detuning; spectator precession relative to the common frame also contributes to the four-mode overlap. These results characterize one fixed-control rotation and its spectators. They do not compare calibrated performance at the two matrices, or measure full CZ/CNOT, scheduled-window or logical sensitivity.

## Full-H handoff (coordinator)

Archived VC/ML and E6/E7 nominal artifacts describe h2/p3. E8A scales only four cross-pair charge coefficients on that matrix's fixed diagonals, modes and embedding; neither the E8A grid nor its decoder rates are a substitute for matrix sensitivity. No matching h12/p3 full-context process or decoded experiment was found. Existing saved matrices and pipeline are sufficient inputs for the following staged test without any new Palace extraction:

1. **Register one fixed-control full-motif comparison.** Use h2/p3 canonical and the admitted `matrix.C_F` from the h12/p3 result. If using `pulse_calibration_worker.model`, supply a new hashed wrapper exposing the h12 array at top-level `C_F` (including terminal order and source digest); preserve the canonical artifact. Rebuild each `TransmonSystem` from the full C, including the inverse, local charge/cosine matrices, six interactions and its own idle embedding. Key caches by complete matrix digest and basis. For the scheduled comparison use the exact [nominal ML one-cycle result](../../ML_2026-11-09_coherent-memory-loop/jobs/dadcac0f6d5e022a63da58c91185fb1dd9e9ab02534009f00b7b253d6948c60a/result.json) referenced by E9S: freeze its carrier phase origins, flux, timing and virtual Zs. Freeze the drive's charge coefficient and the endpoint output frame to nominal as in the preflight; the stock workers can use arm-local `n01` and isolated-frame energies, so audit/override those defaults in the new registration. Use the selected nominal unprojected state/map as a reproduction check in its stated frame, never as an h12 input. For a within-matrix no-parasitic diagnostic, zero only the four declared cross-pair interactions and share that matrix's original full-arm embedding. An independent operational matched-marginal channel is a separate control.
2. **Gate stage, bounded.** First run only the two full-H arms, one selected first-layer motif. Use the VC `FusedChargeSplit`/stationary propagator with its residual and fallback checks; keep the full retained isometries and compare target overlap, average/worst leakage, aligned maps and prefix checkpoints. Suggested cap: six sequential jobs total (two matrices × L9/N22/dt 0.0125, L9/dt 0.00625, L11/dt 0.0125 ns), at most 1800 s and 8 GiB AS per job with one thread, at most three active hours. Profile/admit before the expensive jobs. The archived nominal VC L9/dt=0.00625 ns full job took 1044 s and 884,408 KiB RSS on its host; this is planning evidence only. Use the historical `2e-4` absolute map/leakage and `1e-9` isometry guards and require observed numerical movement small relative to the effect being reported. Stop with diagnostics on excess runtime, failed reference reproduction, embedding or numerical checks. The 80 ns preflight is not that reproduction check. Register any recalibrated arm separately.
3. **Conditional logical stage, only after gate and process admission.** From the complete isometries rebuild each E6W leakage-aware coordinate completion and true scheduled-boundary instrument. Validate local flag/bridge behavior and the reached domain against the retained process for each matrix. Rebuild the linear CPTP matched pair product for each matrix/preparation and verify insertion marginals. The existing E7R small-core exact record path can then test the two full and two matched processes, both X/Z bases and the same six external leakage hypotheses per basis (48 exact process/context evaluations maximum plus frozen baselines, proposed 3600 s / 8 GiB sequential cap). Hold SI1000 channels, true measurement/reset positions, and the original BP+OSD decision tables fixed. Report each `pL` and both differences `pL(h2)−pL(h12)` and `[pL(full)−pL(matched)](h2)−[...](h12)`, with numerical and hypothesis variations separately. Use E9S's existing scoped budgets for any decision claim; keep failures or unresolved contrasts visible. If domain/closure fails, stop before interpreting decoded risk. Do not insert λ-derived Pauli probabilities or scale an existing logical curve. Exact finite-model results need no sampling CI; any independently registered sampler must report counts, seeds, stopping and intervals.

## Artifacts and reproduction

- [`static_sensitivity.json`](static_sensitivity.json): 16 complete signed C/inverse matrices, stored-inverse comparisons, complete isolated spectra, dressed transitions, all pair coefficients and signed differences, and audit provenance. Numeric pair keys index the declared terminal order.
- [`matrix_entries.csv`](matrix_entries.csv): all 16 entries per case with computed and archived inverse values. [`comparisons.csv`](comparisons.csv): 21 contrast summaries, with signed entrywise deltas in the JSON.
- [`driven_preflight.json`](driven_preflight.json): recorded pulse, full-H numerical settings, runtime/memory, metrics and spot checks. The paired overlap is a deterministic finite-model observation; no shot intervals apply.
- Runner [`scripts/bb8_archived_em_sensitivity.py`](../../../../scripts/bb8_archived_em_sensitivity.py) and tests [`tests/test_bb8_archived_em_sensitivity.py`](../../../../tests/test_bb8_archived_em_sensitivity.py).

From the repo root, `--output <fresh-directory>` publishes static results (omit it to write JSON only to stdout). Reproduction commands (the second command is the already-completed bounded preflight, shown for provenance):

```bash
env PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  /home/aguilw/quantum-metal/.venv/bin/python scripts/bb8_archived_em_sensitivity.py --output /tmp/opencode/bb8-em-static-replay

timeout --kill-after=2s 116s prlimit --as=4294967296:4294967296 -- \
  env PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  /home/aguilw/quantum-metal/.venv/bin/python scripts/bb8_archived_em_sensitivity.py \
  --drive-preflight /tmp/opencode/bb8-em-drive-replay.json
```
