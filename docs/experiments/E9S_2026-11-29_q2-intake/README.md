# Q2 follow-up — intake of the 80 and 120 µm EM extractions

**Disposition:** primary extraction and static-model checks passed for the delivered 80 and 120 µm cases. All four fixed-control gate screens completed; every case failed the leakage criteria. Exact diagnostic decoded probabilities are available for 80/100/120 µm at one numerical role. The primary 160 µm extraction is not present in the producer branch. No new spacing has an admitted decoded-risk result or a gate qualification.

## Producer evidence and matrix checks

Source: [`research/part-9-spacing-em`, commit `395d8875af788b21dd62a5460502598e08326f50`](https://github.com/thewill-i-am/qldpc_codes/commit/395d8875af788b21dd62a5460502598e08326f50), based on `616e7e38d1b5382f9bb693b249ec30e62d9abe57`. Imported only [Dan's compact evidence packet](../E9S_2026-11-27_spacing-em/README.md), without merging the producer branch or replacing archived inputs. All 23 files were compared byte for byte with their Git blobs. The mesh and solver binary are remote archival digests; their bulk bytes were not recovered here. Both primary solver receipts report exit 0 and no stop reason. The producer records Palace 0.16.0 (`869ee5c`), h2/p3 and the same glass/top-ground stack, chip footprint and terminal order `[X0,D4,X1,D5]` as the nominal extraction.

| Row edge gap | Source | SHA-256 of handoff | Matrix/solver status | Required numerical comparisons still missing |
|---:|---|---|---|---|
| 80 µm | [Handoff](../E9S_2026-11-27_spacing-em/d80/dan_80.json), [solver receipt](../E9S_2026-11-27_spacing-em/d80/solve.execution.json) | `8c7cdc59066bb0074a5563faea9d9c0932d7b06882c59bf9e811fd2a44f49a40` | `EXTRACTED`; audited primary, wall 83,365 s | `h4_p3`, `h2_p2`, and separate lateral, bottom and top padding comparisons |
| 100 µm | [Nominal input](../../../data/em/bb8_glass_h2_p3_final.json) | `40a152806b611634137862c09c4e21d9e0204ccfd174432eb530edb8ed5c7235` | Owner-accepted nominal matrix; archived gate veto remains | `h4_p3`, `h2_p2`, `tight_linear` |
| 120 µm | [Handoff](../E9S_2026-11-27_spacing-em/d120/dan_120.json), [solver receipt](../E9S_2026-11-27_spacing-em/d120/solve.execution.json) | `7998e241dc32446345df6516b4d4707222665f55cf515c8e25bd76acbd5e2a5b` | `EXTRACTED`; audited primary, wall 80,262 s | `h4_p3`, `h2_p2` |
| 160 µm | No published return at the inspected tip | — | Producer packet says running on rs02. Current runtime status is not independently known. | Primary first, then `h4_p3`, `h2_p2` and the three padding comparisons |

The [joint intake](../../../scripts/bb8_joint_spacing_intake.py) checked the compact mesh audit, solver and extraction provenance, voltage normalization, signed positive-definite Maxwell matrix and inverse. The inverse residuals were `1.59e-13` (80 µm) and `2.48e-13` (120 µm). The Git-blob digests above pin the inspected transfer; any later authorization should use the custodian's independently supplied release digests. Intake receipts are local under `results/bb8_joint_spacing_intake/e9s-395d887-d{80,120}.json`.

## What the static results show

| Gap | D4–D5 mutual branch capacitance | D4–D5 charge coefficient in H/h |
|---:|---:|---:|
| 80 µm | 299.798 aF | 0.136544 MHz |
| 100 µm | 241.452 aF | 0.109982 MHz |
| 120 µm | 200.406 aF | 0.091295 MHz |
| 160 µm | — | — |

These are `−C[D4,D5]` and `4e²(C⁻¹)[D4,D5]/h`, from each full matrix. All four cross-pair mutual entries decrease over the three available primary geometries; the decreases are not identical across links. These finite extraction differences are not mesh/domain error bounds or decoded-rate trends. At `L=9` and `L=11`, `N=22`, the new full-H idle embeddings passed the nominal mode-tracking check (minimum squared dressed overlap about `0.9998604` at 80 µm and `0.9999308` at 120 µm). The recomputed no-parasitic masks removed only the four cross-pair terms. These are static model checks, not pulse or leakage-interface validation.

## Downstream pipeline readiness

- **Fixed waveform:** the existing Family A pipeline [dry-run](../../../scripts/run_bb8_geometry_risk.py) passed both matrices. Case IDs from this checkout and environment are `e50349daf0016965c8b6f0eb45164db2f3618655d78eab08eb494bf1d7060c03` (80 µm) and `5071aaf2cab7214ba562f62aced7a58fcb9496b29ddec66e434167dd8c9d2150` (120 µm). Its 100 µm replay reproduced archived rates to `2.78e-17` and direct joint scores to `4.03e-16`; the disposition is still `DIAGNOSTIC_ONLY`. The local nominal 0.25 ns L9/L11 kernel samples took 0.45/0.62 s. Those samples omit complete pulse intervals, stationary fallback and endpoint I/O and cannot substantiate a nonnominal full-job allocation.
- **Separate recalibration option:** two matrix-bound, one-thread Family B V2 training **timing probes** on BASUK-LAB02 completed, each under its 120 s timing-only cap. The measured plans forecast `887 s` for 80 µm and `1078 s` for 120 µm on that same host; observed timing-only wall times were 15.08 and 14.39 s. Neither probe trains a candidate or computes a gate endpoint. Local readbacks are `results/bb8_production_calibration/q2-395d887-d80-training-timing/completion.json` (`f5325139a3d46fda62ff03d63b7de19dd1f5ae7429eec370d39507b5b5895f53`) and `results/bb8_production_calibration/q2-395d887-d120-training-timing/completion.json` (`252da92d792c5d12b26861c57b8e048e092900590908983c2fa4d4254a182818`). The plans are `cc16eafb9d0f831d91c783a7bd67ea00bfd8932fd49feea98636caeccaa363bb` and `f024f32bc09844e2cafa21031f80290deba7095d33ea62ca033765fa8a06844d`, respectively. The V2 timing plan and receipts cannot be reused to authorize the fixed-waveform run or substituted for independent freeze approval.
- **Next execution:** benchmark and allocate complete fixed-waveform jobs for the 80/120 µm points under the [Family A grant contract](../BB8_2026-11-24_pre-em-campaign/pipeline/README.md#registered-compute-boundary-and-restart). Carry forward the same frozen nominal waveform, shared within-geometry input, original BB8 noise and decoder, and both physical arms. Record failed gates as diagnostic. Only after valid endpoints should the pointwise leakage interface, each arm's own matched marginals, exact logical risk and EM uncertainty be evaluated. If recalibrating, follow the [separate frozen-replay sequence](../BB8_2026-11-24_production-closure/DAN_RUNBOOK.md). On receipt of the 160 µm packet, repeat this same intake before any dynamics.

At the close of this intake step, no new full-motif run, EM extraction or Monte Carlo cohort had been launched. The extraction data establish the first part of Q2, `d → C(d)`, at three tested primary geometries. They do not establish the `C(d) → p_L(d)` comparison.

## Follow-up execution — fixed-control one-role gate screens

On November 29, the two first-arm timing probes for the default Family A method each reached the 240 s probe cap in the cold sparse eigensolver before returning a full-cycle forecast. We then measured a bounded **split-only gate diagnostic** using the repository's existing fourth-order fallback on short samples of all 17 actual intervals. The one-cycle jobs keep the full retained Hamiltonian, the archived 100 µm waveform and frame, and the `time` role (`L=9`, `N=22`, `dt=0.0125 ns`). They use the same full-derived embedding for the two arms at each gap. The only algorithm change is that every constant interval takes the existing split fallback rather than attempting optional stationary acceleration. This remains an early-screen role; it does not substitute for the three-role Family A admission grid.

| Gap | Arm | Operational forecast | Hard wall cap | Pinned timing receipt SHA-256 |
|---:|---|---:|---:|---|
| 80 µm | Full | 2,826 s | 3,533 s | `ecd79742dbaf0590b6369543ec675e168a16e60f0a9366a91da3798a9f51e924` |
| 80 µm | No-parasitic | 2,636 s | 3,295 s | `7c2ee1d4e432c165e83e0cbfdfb741a007b30c49bb93c6f0d081f6f972fe8282` |
| 120 µm | Full | 2,702 s | 3,378 s | `a2275a00847b91b81597919de112f829076d80817689832c7a475478ebd9937a` |
| 120 µm | No-parasitic | 2,647 s | 3,309 s | `94d1d1625224352ea0179de90756785e8a68897e96683a063c6da5bf909b8583` |

The [timing probe](../../../scripts/benchmark_bb8_q2_fixed_controls.py) used 24 steps per interval and charges the fallback for the entire interval, with scheduling headroom. The [screen runner](../../../scripts/run_bb8_q2_split_diagnostic.py) binds each timing receipt, exact matrix, executable source and waveform, and writes a verified map/gate checkpoint only on success. The local `results/bb8_q2_fixed_395d887/dispatch.sh` starts one independent queue per distance on `BASUK-LAB02`. At most two workers run at once (one numeric thread, 4 GiB address-space cap and 64 MiB file-size cap each). Each queue runs full first, then no-parasitic if full completes without an execution error. A failed physical gate check alone is a measured diagnostic, not an execution error. There is no automatic retry.

At the 17:13:42 local dispatch readback, the two full-arm workers had both reached **180 ns of 2,031.735662 ns** of physical evolution. The no-parasitic jobs were still queued. The producer branch still pointed to `395d887`, with no 160 µm return. The focused fused-integrator, archived-pipeline and spacing-intake checks passed (36 tests). Follow local `d{80,120}-dispatch.log` and each attempt's `progress.jsonl`. Only the immutable `checkpoint.json` and its verified endpoint artifact support final gate metrics. No exact fault rate, threshold or spacing admission is inferred from an in-progress trajectory or the timing probes.

### Completed checkpoint readback (17:57 local, November 29)

All four local checkpoints and their endpoint digests verified. Each took about 23 minutes; the two queues finished in about 46 minutes of elapsed time. The two arms at each spacing had byte-identical embedding arrays, and all four used the same waveform digest `55908634bd0ac3c22e47d4714a0ae0dadcaebf5714700cdb23f544ca445fe322`. The maximum propagated isometry defect was `6.36e-11`, and all four passed the local codec checks. These checks do not admit the off-anchor BB8 continuation.

| Gap | Arm | Target overlap (≥99%) | Mean leakage (≤0.10%) | Worst leakage (≤0.10%) | Checkpoint SHA-256 |
|---:|---|---:|---:|---:|---|
| 80 µm | Full | 98.6567% | 0.4054% | 1.8014% | `ade715bb5a7d48b0edc23275368291085a81ba71d4ccfcb6d191a0b68070ac85` |
| 80 µm | No-parasitic | 98.6614% | 0.2743% | 1.2253% | `4b2394de4b74c4eae06ee22e193035e6d1978b926e37f7efb48ce071cfd78892` |
| 120 µm | Full | 99.2162% | 0.2320% | 0.9338% | `12c61ca75cb2b9c6794f639c1cac2f139bacaa70fa32fd25e68c8a9a5fdd58d8` |
| 120 µm | No-parasitic | 99.0950% | 0.1657% | 0.6457% | `c92b8e04419a288499cc13da8fe8c3857770723ff610907b8487a3e51f2307bd` |

Both 120 µm arms pass overlap only. Removing parasitic terms reduces mean and worst leakage at both gaps, but the recorded split-only role misses both leakage ceilings in all cases. These are gate-level comparisons under transferred 100 µm controls. No decoded risk was computed. Further fixed-control refinements, EM comparison runs and any separately registered recalibration remain distinct follow-ups. The producer branch did not contain a 160 µm handoff at readback.

## Exact single-role logical failure at fixed controls

The [Q2 diagnostic scorer](../../../scripts/score_bb8_q2_split_diagnostic.py) inserts each verified four-mode endpoint at the specified two CX slots of the same BB8 three-round circuit used at 100 µm. It uses the frozen SI1000 configuration, E7R record-index correction, E8V effects, both frozen decoders and the six declared leakage responses per basis. It evaluates the physical arms, the prepared matched-independent product for **each** physical arm and the ideal-window baseline. It replays the archived 100 µm `time` role (`L9/N22/0.0125 ns`) at the same nominal time step and basis. The archived 100 µm propagation may use certified stationary acceleration; the new 80/120 µm screens use the original split fallback for every interval. The study has one numerical role here, not convergence across methods.

| Gap | Full X-memory failure, BP+OSD | Full Z-memory failure, BP+OSD |
|---:|---:|---:|
| 80 µm | 8.1541–8.2653% | 8.1370–8.1396% |
| 100 µm | 8.1749–8.2513% | 8.0541–8.0562% |
| 120 µm | 8.0584–8.1119% | 7.9922–7.9961% |

Ranges are over six leakage-response hypotheses per basis, not sampling intervals. They describe one entire memory shot. The 120 µm full rate was lower at each of the six matched contexts in each basis. The 80/100 µm ordering depends on response in X, so a general monotonic logical-risk trend does not follow from the monotonic mutual-capacitance entries. At the same geometry, the largest dressed full/no-parasitic risk ratio was `1.01942865` (both decoders over all checked rows). The largest full/full-at-100 ratio was `1.01062214`; these are distinct denominators. No selected case reaches `2×` in this diagnostic.

The local exact artifact `results/bb8_q2_fixed_395d887/single-role-exact-risk-80-100-120.json` (SHA-256 `241cb16b559d5ebc1f974929a2d8a06352777e661b61e3e5b1f0d676a515dbb3`) has 24 complete rate rows per spacing. It replays archived 100 µm rates to `1.39e-17` absolute and independently reproduces sixty rate contractions by constructing joint distributions (max absolute difference `4.03e-16`). Maximum prepared pair-marginal defect was `3.99e-11`. These are finite-model consistency checks, not a bound on hardware, EM or representation errors.

### Readout sensitivity

The [readout diagnostic](../../../scripts/check_bb8_q2_readout_diagnostic.py) rescores the same endpoints under the dressed convention and the isolated occupation instrument with archived live phases; it also applies the Campaign VII active `+π/2` probe on live X0. It rematches pair marginals independently for every variant. The finite benchmark passes passive co-rotation (`1.81e-16` maximum probability movement). The dressed and framed-occupation versions preserve the **full-minus-own-matched** contrast sign in the checked cells, but changing instrument flips the full-vs-no-parasitic sign in 6/12 X cells at 80 µm. The separate active probe flips some X full-minus-matched signs (2/12 at 80 µm, 4/12 each at 100 and 120 µm). The largest full/no-parasitic ratio under the occupation variants was `1.04639349`. BP+OSD full risk at 120 µm remained below 80/100 µm at each matched context in the three tested variants; none of this covers untested readout models or qualifies an off-anchor leakage instrument. Local artifact `results/bb8_q2_fixed_395d887/single-role-readout-sensitivity-80-100-120.json`, SHA-256 `76f02f9f33d4b4b15b59b12e4ffb4fccfd6bfbc85c7d97f4becafe42097d4dfd`.

### Gate retuning and numerical follow-up

- **Family B:** both finite V2 training runs completed and exported `WITHHELD_ENGINEERING` (`TRAINING_FREEZE_GATES_FAILED`). The highest selected motif-trial overlaps were 69.6371% (80 µm, mean/worst leakage 0.3225/1.5827%) and 82.3933% (120 µm, 0.4510/1.9409%). This finite search yielded no freeze candidate; no recalibrated risk follows. Supervisor completion digests: `f0b448bec4f6b824673fe2304585f901abb898f37aa63377075ff2271255383f` and `53f253974bfa86febf60c6ef2424f87ce0fa51aaf5cd1cfcebd23511cb5dd2e6`. The registry serialized the two V2 training allocations; the first attempted 120 µm dispatch was refused before its claim while the 80 µm worker held the registry, then queued and executed normally once the lock cleared.
- **Time refinement:** the [reference-role runner](../../../scripts/run_bb8_q2_reference_diagnostic.py) started two parallel full-arm jobs at `L9/N22/0.00625 ns`; each distance queues the corresponding no-parasitic run behind it. All pins come from measured split-only probes, one thread and 4 GiB cap per worker. Forecasts were 5,251–5,897 s per job; the jobs have hard caps of 6,564–7,372 s. The [remaining grid queue](../../../scripts/finish_bb8_q2_split_grid.py) waits for both L9 queues and verified checkpoints before starting the `L11/N22/0.0125 ns` basis tests. Those basis jobs run serially within the protocol's 8 GiB aggregate dynamics ceiling, with hard caps of 8,667–10,635 s each; the per-point exact diagnostic runs after both basis endpoints verify. One failed point cannot consume another point's allocation. No phase or leakage rule was adjusted to pass a gate.
- **Remaining for Q2 admission:** 160 µm extraction; registered EM comparisons, finer time/basis variation, a qualified control and leakage/readout interface. The current conservative disposition is `DIAGNOSTIC_ONLY`; safe spacing and spatial factor-two threshold remain unset.

## Figures for the available geometries

The [diagnostic figure bundle](../../../results/bb8_q2_fixed_395d887/q2-figures-single-role/Q2_Diagnostic_Figures.pdf) shows D4–D5 capacitance and its charge coefficient, fixed-pulse overlap and leakage, and the decoded X/Z block failure with BP+OSD. It includes editable SVGs and a source/output hash manifest. The plots use discrete points for 80/100/120 µm, with 160 µm marked pending. In the risk figure the markers are `dark`/fair-bit and the vertical bars span all six leakage-response hypotheses.

Rebuild with `python -B scripts/render_bb8_q2_diagnostics.py` in the project environment. The local watcher writes separate refined bundles as verified three-role artifacts arrive. When both nonnominal grids are available, the updated logical-risk panel uses the finer reference role at all three distances, with the matching archived 100 µm rates, and a separate panel shows the observed time/basis movements. The gate figure continues to document the already-verified fixed-waveform screen at the original time role. None of these plots grants spacing admission.
