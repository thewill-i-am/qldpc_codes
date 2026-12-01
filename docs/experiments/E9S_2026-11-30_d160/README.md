# Fourth Q2 spacing: 160 µm

Dan's `research/part-9-spacing-em` branch published the primary at [`31894aa6840c3fc069505c02da16c7021654267f`](https://github.com/thewill-i-am/qldpc_codes/commit/31894aa6840c3fc069505c02da16c7021654267f). All 11 files in the [d160 packet](../E9S_2026-11-27_spacing-em/d160/) were compared to the Git blobs. Matrix SHA-256: `30034ccea674d535c8e70dd009f300e1377bcf95092f66a6b076d21fe66c1c43`; run `E9S_h2_d160`, h2/p3, four solver excitations, return code 0. The D4–D5 indices `[1,3]` in `[X0,D4,X1,D5]` give **144.8395311645 aF** and **0.06599228585 MHz**. These values are computed from the numeric handoff rather than the rounded narrative table.

## Fixed-pulse diagnostic

The full and cross-terms-off arms use the archived 100 µm physical pulses and the full-derived input embedding at 160 µm. Each runs at nine levels / 0.0125 ns, nine / 0.00625 ns and eleven / 0.0125 ns, charge cutoff 22. The propagation wrapper and split kernel are the same as the 80/120 µm diagnostic. Each arm/role gets a measured split-only timing receipt before dispatch, then a 1.25× wall-time cap (maximum 3600/7500/10800 s by role). A maximum of two single-thread 4 GiB workers run concurrently; the 8 GiB basis workers run serially. The coordinator verifies all six checkpoints and equal embeddings per role before calling the original exact scorer. Gate failure is retained; no new Monte Carlo sampling is required.

The [coordinator](../../../scripts/run_bb8_q2_d160.py) records progress under `results/bb8_q2_fixed_31894aa/`, with separate per-job `progress.jsonl`, gate readbacks, endpoint NPZs and checksums. It stops on errors; an interrupted, incomplete attempt is not silently retried. The [postprocessor](../../../scripts/publish_bb8_q2_d160.py) verifies the same-gap ratios and recomputes ranking across four gaps, the original-step readout sensitivity, reference-sector failure and selective reset. It builds and checks the PDF and text before replacing them. The original 216-row three-gap CSV is retained for checking old snapshots; the complete CSV has 288 rows (96 reference rows). EM mesh/order and exterior perturbations are still required for a qualified spatial uncertainty bound.

Both initial-step endpoints completed. The first pair of *parallel* reference timing probes forecast 6,615/6,533 s; with 25% headroom neither fit the 7,500 s per-job ceiling, so neither reference propagation was launched under those receipts. Reference jobs are instead profiled and dispatched **serially** using fresh `*-reference-serial.json` receipts. Their pulse, grid and per-job limits are unchanged. The separate V2 training-only screen runs after all fixed-pulse jobs; it uses a one-use 120 s timing allocation and a measured training allocation capped at 2,400 s. Training alone does not qualify a replayed waveform.

From the repository root, in the physical-model environment:

```sh
py=/home/aguilw/quantum-metal/.venv/bin/python
"$py" -B scripts/bb8_joint_spacing_intake.py --compact \
  --matrix docs/experiments/E9S_2026-11-27_spacing-em/d160/dan_160.json \
  --matrix-sha256 30034ccea674d535c8e70dd009f300e1377bcf95092f66a6b076d21fe66c1c43
"$py" -B scripts/run_bb8_q2_d160.py --queue
```

The intake, timing and numerical comparisons establish a conditional diagnostic. Fixed-pulse outcomes are separate from any retuning or hardware qualification.

## Completed readback

All six fixed-pulse endpoints finished and passed the finite isometry, codec, shared-embedding and numerical-refinement checks. The [three-role result](d160-three-role-exact-diagnostic.json) is `DIAGNOSTIC_ONLY`. BP+OSD full-process failure at the reference setting spans **8.012149–8.044964% (X)** and **7.948056–7.952523% (Z)** over the six leakage responses. The dark/fair markers are 8.014433% and 7.948059%. The 160 µm full process ranks lowest across four spacings in all 12 matched contexts at each of the three resolutions. Its smallest lead is 0.041730 percentage points; the largest observed same-context numerical shift over all four gaps is 0.00003007 percentage points. Across 96 finer-step comparisons (both decoders) the maximum same-gap full/off ratio is 1.0194300161.

At the reference step the full gate has 98.989739% overlap, 0.163093% mean leakage and 0.588604% worst leakage; worst leakage is 0.439857% with cross terms off. The fixed pulse misses all three gate targets at 160 µm. The [separate bounded training screen](separate-training-status.json) also finished with `TRAINING_FREEZE_GATES_FAILED`. No recalibrated risk follows.

At the initial step the 160 µm ranking persists in all 36 matched BP+OSD readout checks ([readout comparison](d160-time-readout.json)). The [reference leakage/reset analysis](leakage_reset.csv) reproduces the two reference dark/fair totals to within 3e−17. The selective reset reduces full-shot failure by 0.005029 pp in X and 0.008508 pp in Z. [Per-sector rows](sectors.csv) · [state/effect pack](reference-sector-states-effects.npz) · [four-gap summary and source digests](four-gap-summary.json) · [288 rates](../../../Final_Report_Q2_four_gap_rates.csv).
