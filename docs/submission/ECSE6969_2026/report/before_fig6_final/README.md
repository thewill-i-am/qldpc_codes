# ECSE 6969 · BB8 final report

[Full report PDF](Final_Report.pdf) · [editable LaTeX](Final_Report.tex) · [plain text with figure data](Final_Report.txt)

**Full-results edition: ten content pages; references on page 11.** The [methodology diagram](BB8_Method_Pipeline.pdf) is also available as a standalone vector PDF. The text edition includes numeric counterparts to all curves and all six-response ranges. The [historical extended report](../../../../Final_Report_Template.pdf) documents the fixed-pulse study.

**December 10 revision:** [changes, numerical claim paths and remaining gaps](REVISION_NOTES.md) ·
[original PDF](original_2026-12-10/Final_Report.pdf) · [arithmetic/provenance readback](revision_evidence.json).

## October 30 progress check: commitments and outcomes

| Commitment or instructor request | Outcome in the final report |
|---|---|
| Center decoded risk versus coupling and its matched independent control. | **Delivered.** Figure 3 opens the results. Each of five strengths has its own matched control for the prepared input. Both bases and pulse policies are shown (p. 5). |
| Judge Pauli agreement before injecting faults. | **Test performed; candidate rejected.** The absolute event-probability error limit was 0.001, with an additional 20% relative test for resolved contrasts. Local and BB8 maxima were 0.086357 and 0.009784. The circuit uses a coherent, leakage-flagged insertion in two specified slots instead (pp. 3–4). |
| Explain what remains open after Di Bella. | **Delivered.** Di Bella compared routes and decoded outcomes; this study holds the site and prepared pair marginals fixed to isolate dependence (pp. 1, 10). |
| Reproduce a published BB benchmark before adding correlations. | **Partial.** The BB8 development baseline was reproduced. The archived BB72 released-protocol check agrees at one of three graph coordinates; two are inconclusive. Counts, local 95% intervals and per-cycle block normalization are explicit. Raw shards/seeds were not recovered; full historical reproduction and the intended prerequisite chronology remain unsupported (pp. 2, 3, 9). |
| Derive dynamics from geometry, vary geometry and check EM convergence. | **Partial.** Four spacings use the full inverse matrix. The nominal h2/h12 comparison changes both mesh and build; h16→h12 is mesh-only. Their D4–D5 sensitivity is reported in Table 4. Independent lateral-padding geometry was verified, but no corresponding EM solve or refinement below h2 was available. Continuum and domain uncertainty remain open (pp. 3, 6, 10). |
| Fix the circuit, schedule, noise and primary BP+OSD; compare BP+LSD separately. | **Delivered.** Both decoders score the same detector records. None of 52 original paired tests established a decoder difference after multiplicity adjustment (pp. 2, 4, 6). |
| Report own-zero ratios, predeclared sampling, counts and 95% intervals. | **Delivered with two evidence sources.** Fixed-cohort counts and intervals probe sampling uncertainty; the five-strength sweep uses exact finite-model probabilities rather than a new sampling cohort at every strength (pp. 5–6). |
| Report a twofold crossover and convert coupling to spacing only if supported. | **Conditional outcome.** No tested strength reached twice its own zero-coupling rate. The four extracted gaps also showed no twofold same-gap full/off penalty. Neither result locates a continuous crossover or validates a coupling-to-distance conversion (pp. 5–8, 10). |
| Deliver reproducible results, report, presentation and member contributions. | **Delivered; roles changed.** The source map below and [oral presentation](../talk/README.md) accompany the report. Dan performed the spacing electrostatics; William modeled the gates, integrated them into QEC and compared decoded outcomes (p. 10). |

## Evidence by page

Figure 2 marks the metal-to-metal row gap on the nominal 100 µm layout. Figure 3 displays the original and recalibrated Q1 curves. Figure 4 gives the corresponding physical coupling and worst leakage at each spacing. Figure 5 compares full-process failure before and after retuning; Figure 6 shows the original arm-by-arm plots and their retuned counterparts. Table 1 uses the [before/after gate metrics](../../../../experiments/leakage_retune/report/frozen-grid-v1/summary.json); Table 2 remains the original-pulse reset experiment.

| Page | Report item | Archived input or replay record |
|---|---|---|
| 2 | Fig. 1, end-to-end method: physical inputs, full/matched/off processes, BB8 readout, exact risk and validation | [Circuit and coupling archive](../../../final/BB8_FINAL_2026-11-10/REPORT.md), [four-gap study](../../../experiments/E9S_2026-11-30_d160/README.md). |
| 1, 3 | BB8 baseline; Fig. 2, layout and two CNOT slots | [Corrected baseline provenance](../../../../reference/bb8-baseline/PROVENANCE.json), [circuits, schedule, noise and decoder settings](../../../../reference/bb8-baseline/qualification/), [nominal polygons](../../../experiments/E9S_2026-11-10_spacing-preflight/preflight.json). SQuADDS supplies the cross dimensions, not a measured chip layout. |
| 3–4 | Matrix, gate and circuit interface | [Nominal matrix](../../../../data/em/bb8_glass_h2_p3_final.json), [Dan's nonnominal handoffs](../../../experiments/E9S_2026-11-27_spacing-em/), [nominal pulse selection](../../../experiments/ML_2026-11-09_coherent-memory-loop/selected_reference.json), [local Pauli screen](../../../experiments/VC_2026-11-08_frozen-controls/candidate_e6_review.json), [BB8 context screen](../../../experiments/ML_2026-11-09_coherent-memory-loop/bb8_context_review.json), [relative rule and witnesses, §5](../../../experiments/BB8_2026-11-24_pre-em-campaign/audit/README.md#5-pauli-criteria-and-preserved-failures). |
| 5 | Fig. 3, recalibrated full vs. matched curves; historical comparator | [Retuned sweep](../../../../experiments/leakage_retune/logical/q1-v1/rates.csv) and [original coupling grid](../../../final/BB8_FINAL_2026-11-10/coupling_grid.csv). Each matched output is constructed anew at that strength. |
| 6 | Monte Carlo readback; Fig. 4, coupling and leakage | [Original counts](../../../final/BB8_FINAL_2026-11-10/nominal_rates.csv), [retuned counts](../../../../experiments/leakage_retune/logical/four-gap-v1/mc.csv), [four-gap EM handoffs](../../../experiments/E9S_2026-11-27_spacing-em/), [retuned logical replay and off-endpoint hashes](../../../../experiments/leakage_retune/logical/four-gap-v1/receipt.json). |
| 7–8 | Table 1, gate performance; Figs. 5–6, full risk and controls | [Gate readbacks](../../../../experiments/leakage_retune/report/frozen-grid-v1/report.md), [original four-gap CSV](../../../../Final_Report_Q2_four_gap_rates.csv), [recalibrated four-gap CSV](../../../../experiments/leakage_retune/logical/four-gap-v1/rates.csv). Dark/fair markers use L9/N22/0.00625 ns; each min/max is over the six response rules at fixed arm/gap/basis. |
| 9 | Tables 2–3, original-pulse selective reset and BB72 | [120 µm reset](../../../experiments/E9L_2026-11-30_leakage-reset/summary.csv), [160 µm reset](../../../experiments/E9S_2026-11-30_d160/leakage_reset.csv), [BB72 published graph comparison](../../../experiments/BB8_2026-11-24_bravyi_benchmark_reproduction/statistics/production/summary.csv). |
| 10 | Table 4, interpretation, conclusions and credits | [EM sensitivity readback and hashes](revision_evidence.json), [claim map](REVISION_NOTES.md), [Di Bella v2 comparison](../../../experiments/BB8_2026-11-24_scientific-closure/contribution/README.md), [recalibrated logical results](../../../../experiments/leakage_retune/logical/RESULTS.md). |

## Build and check

From the repository root, using Python 3.11+, pdfLaTeX/latexmk and Pandoc:

```sh
report=docs/submission/ECSE6969_2026/report
work=results/submission-report-build
mkdir -p "$work"
latexmk -pdf -interaction=nonstopmode -halt-on-error -outdir="$work" "$report/Final_Report.tex"
python3 -B "$report/export_text.py" --output "$work/Final_Report.txt"
python3 -B "$report/check_evidence.py"
# Recompute the revision evidence in a compatible isolated analysis environment:
# requires NumPy, SciPy, PyYAML and Shapely; performs no sampling or PDE solve.
python -B "$report/audit_revision.py" > "$work/revision_evidence.json"
```

Pandoc need not be installed system-wide: pass `--pandoc /absolute/path/to/pandoc` (or set `PANDOC`). After reviewing the scratch outputs, copy `Final_Report.pdf` and `Final_Report.txt` to the report directory. Tectonic also supports this standalone source; `export_pipeline.py` uses Tectonic and PyMuPDF for the optional diagram-only export.

For the underlying compact data, from the same directory and shell:

```sh
# Q1: verify the sealed archive, including 52 nominal arms and their paired counts.
OPENBLAS_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python -B scripts/verify_final_report.py
# Q2: re-export from the four pinned exact grids and compare byte for byte.
python3 -B scripts/export_final_report_q2_rates.py . "$work/four_gaps.csv" --four-gaps
cmp Final_Report_Q2_four_gap_rates.csv "$work/four_gaps.csv"
```

The Q1 verifier's spacing status belongs to the November 10 archive and predates the four-gap diagnostic. Rebuilding a table is distinct from rescoring the physical wavefunctions: the latter needs the full/off endpoint arrays, fixed-pulse checkpoints and archived decoder effects with matching hashes, some only in the local working archives. See the [Q1 replay tiers](../../../final/BB8_FINAL_2026-11-10/REPRODUCIBILITY.md), [Q2 split-grid scorer](../../../../scripts/finish_bb8_q2_split_grid.py) and [fourth-gap run record](../../../experiments/E9S_2026-11-30_d160/README.md).
