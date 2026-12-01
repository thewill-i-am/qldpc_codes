# ECSE 6969 · BB8 final report

[Submission PDF](Final_Report.pdf) · [editable LaTeX](Final_Report.tex) · [plain text with figure data](Final_Report.txt)

**Seven content pages; references on page 8.** The source is self-contained: the plots, tables, bibliography and circuit drawing compile without the evidence files. The text edition describes the drawing and gives a numeric counterpart to each plot. The [extended source](../../../../Final_Report_Template.tex) and [extended PDF](../../../../Final_Report_Template.pdf) are the starting edition. This submission uses the same four-gap evidence; it adds no propagation, sampling or calibration runs.

## Evidence by page

| Page | Report item | Archived input or replay record |
|---|---|---|
| 1–2 | BB8 baseline; Fig. 1, layout and two CNOT slots | [Corrected baseline provenance](../../../../reference/bb8-baseline/PROVENANCE.json), [circuits, schedule, noise and decoder settings](../../../../reference/bb8-baseline/qualification/), [nominal polygons](../../../experiments/E9S_2026-11-10_spacing-preflight/preflight.json). SQuADDS supplies the cross dimensions, not a measured chip layout. |
| 2–3 | Matrix, gate and circuit interface | [Nominal matrix](../../../../data/em/bb8_glass_h2_p3_final.json), [Dan's nonnominal handoffs](../../../experiments/E9S_2026-11-27_spacing-em/), [nominal pulse selection](../../../experiments/ML_2026-11-09_coherent-memory-loop/selected_reference.json), [local Pauli screen](../../../experiments/VC_2026-11-08_frozen-controls/candidate_e6_review.json), [BB8 context screen](../../../experiments/ML_2026-11-09_coherent-memory-loop/bb8_context_review.json), [relative rule and witnesses, §5](../../../experiments/BB8_2026-11-24_pre-em-campaign/audit/README.md#5-pauli-criteria-and-preserved-failures). |
| 4 | Fig. 2, coupling and the two own-zero curves | [120 BP+OSD rates](../../../final/BB8_FINAL_2026-11-10/coupling_grid.csv). Filter `bridge=dark`, `leaked_one=0.5`; plot `100 × exact_finite_model_rate` by `scale`, `basis` and `arm`. Each matched output is constructed anew at that strength. |
| 4 | Exact vs. sampled; decoder comparison | [Counts, seeds, stopping totals and rate intervals](../../../final/BB8_FINAL_2026-11-10/nominal_rates.csv), [simultaneous contrasts](../../../experiments/E7R_2026-11-10_record-aligned-pilot/comparisons.csv), [paired decoder counts](../../../final/BB8_FINAL_2026-11-10/paired_counts.csv), [both decoders' exact grid](../../../experiments/E8V_2026-11-10_reachable-decoder-comparison/exact_decoder_grid.csv). |
| 5 | Table 1, gate qualification; Fig. 3, four-gap risk | [80/120 µm results](../../../experiments/E9S_2026-11-29_q2-intake/lecture-data/), [completed 160 µm workstream](../../../experiments/E9S_2026-11-30_d160/README.md), [288-row four-gap CSV](../../../../Final_Report_Q2_four_gap_rates.csv). The `reference` role is L9, charge cutoff 22, 0.00625 ns. Plot `BP_OSD` centers at dark/fair and min/max over all six responses. The doubling test instead divides `p_full` by `p_off` on **all 96 reference rows**, including both decoders. |
| 6 | Table 2, leakage coincidence and selective reset | [80/100/120 µm analysis and compact replay](../../../experiments/E9L_2026-11-30_leakage-reset/README.md), [120 µm reset rows](../../../experiments/E9L_2026-11-30_leakage-reset/summary.csv), [160 µm reset rows](../../../experiments/E9S_2026-11-30_d160/leakage_reset.csv), [160 µm state/effect arrays](../../../experiments/E9S_2026-11-30_d160/reference-sector-states-effects.npz). `delta_pp` is reference minus reset, in percentage points; archived probabilities are fractions. |
| 6 | Table 3, BB72 graph comparison | [Bravyi et al., Fig. 3a](https://doi.org/10.1038/s41586-024-07107-7), [released simulator and local fixed-shot protocol](../../../experiments/BB8_2026-11-24_bravyi_benchmark_reproduction/README.md), [digitized bounds, counts, per-cycle rates and conditional ratios](../../../experiments/BB8_2026-11-24_bravyi_benchmark_reproduction/statistics/production/summary.csv). |
| 7 | Interpretation and credits | [Di Bella v2 comparison](../../../experiments/BB8_2026-11-24_scientific-closure/contribution/README.md), [four-gap ranking, readout and source digests](../../../experiments/E9S_2026-11-30_d160/four-gap-summary.json). |

## Build and check

From the repository root in Bash, using Python 3.11+, Tectonic (built with 0.17.0) and Pandoc (text export tested with 3.9):

```sh
report=docs/submission/ECSE6969_2026/report
work=$(mktemp -d /tmp/opencode/ecse6969-report.XXXXXXXX)
"$HOME/.local/bin/tectonic" --keep-logs --outdir "$work" "$report/Final_Report.tex"
python3 -B "$report/export_text.py" --output "$work/Final_Report.txt"
python3 -B "$report/check_evidence.py"
```

Pandoc need not be installed system-wide: pass `--pandoc /absolute/path/to/pandoc` (or set `PANDOC`). After reviewing the scratch outputs, copy `Final_Report.pdf` and `Final_Report.txt` to the report directory. Do not run a repository publishing script to build this edition.

For the underlying compact data, from the same directory and shell:

```sh
# Q1: verify the sealed archive, including 52 nominal arms and their paired counts.
OPENBLAS_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python -B scripts/verify_final_report.py
# Q2: re-export from the four pinned exact grids and compare byte for byte.
python3 -B scripts/export_final_report_q2_rates.py . "$work/four_gaps.csv" --four-gaps
cmp Final_Report_Q2_four_gap_rates.csv "$work/four_gaps.csv"
```

The Q1 verifier's spacing status belongs to the November 10 archive and predates the four-gap diagnostic. Rebuilding a table is distinct from rescoring the physical wavefunctions: the latter needs the full/off endpoint arrays, fixed-pulse checkpoints and archived decoder effects with matching hashes, some only in the local working archives. See the [Q1 replay tiers](../../../final/BB8_FINAL_2026-11-10/REPRODUCIBILITY.md), [Q2 split-grid scorer](../../../../scripts/finish_bb8_q2_split_grid.py) and [fourth-gap run record](../../../experiments/E9S_2026-11-30_d160/README.md).
