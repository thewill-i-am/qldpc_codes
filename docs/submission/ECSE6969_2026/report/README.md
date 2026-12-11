# ECSE 6969 · BB8 final report

[Final report PDF](Final_Report.pdf) · [editable LaTeX](Final_Report.tex) · [figure assets](figures/) · [plain text with figure data](Final_Report.txt)

**Public project repository:** [github.com/thewill-i-am/qldpc_codes](https://github.com/thewill-i-am/qldpc_codes).
Unauthenticated access was confirmed on December 10, 2026, after the owner made it public.

**Current version: citation-reviewed Fig6 edition, nine pages including references.**
`Final_Report.pdf` is rebuilt from the editable source, with 20 references and five
repository footnotes. See the [citation review](CITATION_REVIEW.md).
The owner's supplied `ECSE6969_Final_Report_Fig6.pdf` is preserved byte for byte in
[`before_citation_review/Final_Report.pdf`](before_citation_review/Final_Report.pdf)
(SHA-256 `cef22f77b915b54ac53134136762719c116ae4c6c054630a13ad3aecd5a93f44`).
The current edition also supplies the `lecture22` report paths.

The supplied file contained no LaTeX source, and no matching `.tex` was found in Downloads.
`Final_Report.tex` is an **editable reconstruction**: prose, equations, captions and tables
are LaTeX; the six figures retain the supplied PDF's vector graphics and fonts.
Keep `figures/` alongside the source. [Figure provenance](figures/provenance.json)
records the source pages, crop rectangles and hashes. The citation review retains the
nine-page structure, six figures and scientific values, while adding attribution and
clarifying the statistical methods. [Verification receipt](build_receipt.json).
The [intake receipt](before_citation_review/build_receipt.json) records the earlier
content-matching reconstruction before these citation changes.

The previous working report, including the abstract correction, is preserved in
[`before_fig6_final/`](before_fig6_final/); the earlier untouched original remains in
[`original_2026-12-10/`](original_2026-12-10/). The `lecture22` source names now include the
canonical source, and their PDFs are copies of the current rebuilt PDF; their previous
versions are preserved in [`../lecture22/before_fig6_final/`](../lecture22/before_fig6_final/).
The [historical methodology diagram](BB8_Method_Pipeline.pdf) and
[extended fixed-pulse report](../../../../Final_Report_Template.pdf) remain supporting artifacts.

**Historical numerical audit:** [claim paths and remaining gaps](REVISION_NOTES.md) ·
[arithmetic/provenance readback](revision_evidence.json). Importing the final report and
rebuilding its source do not constitute new sampling or physics validation.

## October 30 progress check: commitments and outcomes

| Commitment or instructor request | Outcome in the final report |
|---|---|
| Center decoded risk versus coupling and its matched independent control. | **Delivered.** Figure 3 opens the results. Each strength has its own matched control; both bases and pulse policies appear (p. 4). |
| Judge Pauli agreement before injecting faults. | **Test performed; candidate rejected.** Absolute tolerance 0.001 and a 20% relative test; maxima 0.086357 locally and 0.009784 in BB8. The circuit retains a coherent, leakage-flagged insertion (p. 3). |
| Explain what remains open after Di Bella. | **Delivered.** The fixed site and prepared pair marginals isolate dependence (pp. 1, 8). |
| Reproduce a published BB benchmark before adding correlations. | **Partial.** One of three archived BB72 graph comparisons meets the recorded band. Counts, intervals and block normalization are explicit; raw shards/seeds and prerequisite chronology remain unsupported (p. 7). |
| Derive dynamics from geometry, vary geometry and check EM convergence. | **Partial.** The full inverse enters dynamics. Table 3 separates h2/h12 mesh-and-build sensitivity from h16→h12 mesh-only sensitivity. Finer-than-h2 and enlarged-domain solves remain open (pp. 2, 5, 7–8). |
| Fix the circuit, schedule, noise and primary BP+OSD; compare BP+LSD separately. | **Delivered.** Both decoders score the same records; none of 52 original paired tests established a difference after multiplicity adjustment (pp. 2–4). |
| Report own-zero ratios, predeclared sampling, counts and 95% intervals. | **Delivered with two evidence sources.** Exact finite-model curves and separate fixed-cohort sampling checks (p. 4). |
| Report a twofold crossover and convert coupling to spacing only if supported. | **Conditional outcome.** Neither Q1 own-zero nor Q2 same-gap full/off ratios reached two. No continuous crossover or hardware spacing recommendation is established (pp. 4, 6, 8). |
| Deliver reproducible results, report, presentation and member contributions. | **Delivered; roles changed.** Dan performed spacing electrostatics; William modeled gates and decoded outcomes (p. 8). See the [oral presentation](../talk/README.md). |

## Evidence by page

Figure 1 marks the nominal metal-to-metal gap; Figure 2 distinguishes the controls.
Figures 3–6 retain the Q1, coupling/leakage, pulse-policy and arm-by-arm comparisons.
Table 1 contains gate metrics, Table 2 the BB72 comparison and Table 3 EM sensitivity.

| Page | Report item | Archived input or replay record |
|---|---|---|
| 1–2 | BB8 baseline; Fig. 1, layout and insertion | [Corrected baseline provenance](../../../../reference/bb8-baseline/PROVENANCE.json), [circuits and settings](../../../../reference/bb8-baseline/qualification/), [nominal polygons](../../../experiments/E9S_2026-11-10_spacing-preflight/preflight.json). |
| 2–3 | Matrix, gate, Pauli screen and Fig. 2 controls | [Nominal matrix](../../../../data/em/bb8_glass_h2_p3_final.json), [spacing handoffs](../../../experiments/E9S_2026-11-27_spacing-em/), [pulse selection](../../../experiments/ML_2026-11-09_coherent-memory-loop/selected_reference.json), [local Pauli screen](../../../experiments/VC_2026-11-08_frozen-controls/candidate_e6_review.json), [BB8 screen](../../../experiments/ML_2026-11-09_coherent-memory-loop/bb8_context_review.json), [relative rule and witnesses](../../../experiments/BB8_2026-11-24_pre-em-campaign/audit/README.md#5-pauli-criteria-and-preserved-failures). |
| 4 | Fig. 3 and sampling | [Retuned sweep](../../../../experiments/leakage_retune/logical/q1-v1/rates.csv), [original coupling grid](../../../final/BB8_FINAL_2026-11-10/coupling_grid.csv), [original counts](../../../final/BB8_FINAL_2026-11-10/nominal_rates.csv), [retuned counts](../../../../experiments/leakage_retune/logical/four-gap-v1/mc.csv). |
| 5 | Fig. 4 and Table 1 | [EM handoffs](../../../experiments/E9S_2026-11-27_spacing-em/), [gate metrics](../../../../experiments/leakage_retune/report/frozen-grid-v1/summary.json), [off-endpoint hashes](../../../../experiments/leakage_retune/logical/four-gap-v1/receipt.json). |
| 6 | Figs. 5–6 | [Original four-gap CSV](../../../../Final_Report_Q2_four_gap_rates.csv), [recalibrated four-gap CSV](../../../../experiments/leakage_retune/logical/four-gap-v1/rates.csv). Dark/fair markers use L9/N22/0.00625 ns; ranges span six responses at fixed arm/gap/basis. |
| 7 | Tables 2–3 | [BB72 aggregate comparison](../../../experiments/BB8_2026-11-24_bravyi_benchmark_reproduction/statistics/production/summary.csv), [EM sensitivity readback](revision_evidence.json), [historical claim map](REVISION_NOTES.md). |
| 8 | Discussion, selective reset, conclusion and credits | [120 µm reset](../../../experiments/E9L_2026-11-30_leakage-reset/summary.csv), [Di Bella comparison](../../../experiments/BB8_2026-11-24_scientific-closure/contribution/README.md), [recalibrated logical results](../../../../experiments/leakage_retune/logical/RESULTS.md). |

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

The current canonical PDF is a copy of the citation-reviewed build.
`export_text.py` supplies a reflowable reading edition
with the preserved plotting data, and `check_evidence.py` checks those data, the current
tables/prose and the extracted figures' hashes. The numeric figure supplements come from
`before_fig6_final/Final_Report.tex`; they are not reverse-engineered from chart pixels.
Pandoc can be selected with `--pandoc /absolute/path/to/pandoc` (or `PANDOC`).
`export_pipeline.py` exports the historical methodology diagram from the preserved source.

For the underlying compact data, from the same directory and shell:

```sh
# Q1: verify the sealed archive, including 52 nominal arms and their paired counts.
OPENBLAS_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python -B scripts/verify_final_report.py
# Q2: re-export from the four pinned exact grids and compare byte for byte.
python3 -B scripts/export_final_report_q2_rates.py . "$work/four_gaps.csv" --four-gaps
cmp Final_Report_Q2_four_gap_rates.csv "$work/four_gaps.csv"
```

The Q1 verifier's spacing status belongs to the November 10 archive and predates the four-gap diagnostic. Rebuilding a table is distinct from rescoring the physical wavefunctions: the latter needs the full/off endpoint arrays, fixed-pulse checkpoints and archived decoder effects with matching hashes, some only in the local working archives. See the [Q1 replay tiers](../../../final/BB8_FINAL_2026-11-10/REPRODUCIBILITY.md), [Q2 split-grid scorer](../../../../scripts/finish_bb8_q2_split_grid.py) and [fourth-gap run record](../../../experiments/E9S_2026-11-30_d160/README.md).
