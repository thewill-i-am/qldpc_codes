# BB8 final report and presentation

## Course submission

- **Oral defense:** [PowerPoint](docs/submission/ECSE6969_2026/lecture22/BB8_Defense_Q1_Q2_Bloch.pptx) · [PDF](docs/submission/ECSE6969_2026/lecture22/BB8_Defense_Q1_Q2_Bloch.pdf) · [timed speaker notes](docs/submission/ECSE6969_2026/lecture22/BB8_Defense_Q1_Q2_Bloch.md). Slides 2–4 introduce the four islands, the fixed-layout coupling sweep (Q1) and the physical spacing sweep (Q2). Slide 6 illustrates memory preparation with Bloch spheres. Slides 1–26 are timed; slide 27 opens Q&A, followed by five backup slides.
- **Final report — citation-reviewed Fig6 edition:** [PDF](docs/submission/ECSE6969_2026/report/Final_Report.pdf) · [LaTeX](docs/submission/ECSE6969_2026/report/Final_Report.tex) · [source assets, evidence and build instructions](docs/submission/ECSE6969_2026/report/README.md). Nine pages, 20 references and five repository footnotes. Rebuilt from the editable reconstruction; the [owner-supplied PDF](docs/submission/ECSE6969_2026/report/before_citation_review/Final_Report.pdf) is preserved byte for byte. The `lecture22` report entry points also use this version.

## Supporting editions

- **Current teaching defense (65 slides):** [PowerPoint](docs/presentations/BB8_RESEARCH_LECTURE/teaching-defense/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pptx) · [PDF](docs/presentations/BB8_RESEARCH_LECTURE/teaching-defense/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pdf) · [speaker notes](docs/presentations/BB8_RESEARCH_LECTURE/teaching-defense/SPEAKER_NOTES.md). [Previous 59-slide edition](docs/presentations/BB8_RESEARCH_LECTURE/final-retuned-defense/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pptx).

- **Previous full-results report:** [preserved 11-page PDF](docs/submission/ECSE6969_2026/report/before_fig6_final/Final_Report.pdf) · [preserved source](docs/submission/ECSE6969_2026/report/before_fig6_final/Final_Report.tex) · [historical methodology diagram](docs/submission/ECSE6969_2026/report/BB8_Method_Pipeline.pdf).
- **Earlier 10-slide rehearsal edition:** [PowerPoint](docs/submission/ECSE6969_2026/talk/BB8_ECSE6969_Dec08_Oral.pptx) · [PDF](docs/submission/ECSE6969_2026/talk/BB8_ECSE6969_Dec08_Oral.pdf) · [speaker notes](docs/submission/ECSE6969_2026/talk/SPEAKER_NOTES.md) · [handoff for Dan](docs/submission/ECSE6969_2026/HANDOFF_DAN.md)

## Extended report and defense backup

- [Extended report PDF](Final_Report_Template.pdf) · [LaTeX source](Final_Report_Template.tex) · [plain text with figure data](Final_Report_Template.txt)
- [PowerPoint](docs/presentations/BB8_RESEARCH_LECTURE/final-four-gaps/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pptx) · [presentation PDF](docs/presentations/BB8_RESEARCH_LECTURE/final-four-gaps/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pdf) · [notes, sources and rebuild instructions](docs/presentations/BB8_RESEARCH_LECTURE/README.md)
- [Four-gap Q2 data](Final_Report_Q2_four_gap_rates.csv) · [160 µm grid, readout and leakage checks](docs/experiments/E9S_2026-11-30_d160/README.md) · [archived three-gap CSV](Final_Report_Q2_rates.csv)
- [Endpoint leakage and selective reset (Table 2)](docs/experiments/E9L_2026-11-30_leakage-reset/README.md) · [sector and reset results](docs/experiments/E9L_2026-11-30_leakage-reset/summary.csv)

The report and presentation include the [fourth-gap intake and fixed-pulse workflow](docs/experiments/E9S_2026-11-30_d160/README.md) using Dan's 160 µm Maxwell matrix at `31894aa`, together with endpoint leakage and selective-reset results.

To rebuild the extended report and its small companions from the repository root:

```sh
tectonic Final_Report_Template.tex
uv run --no-project --with pypandoc-binary python scripts/export_final_report_text.py Final_Report_Template.tex Final_Report_Template.txt
python3 scripts/export_final_report_q2_rates.py . Final_Report_Q2_rates.csv
python3 scripts/export_final_report_q2_rates.py . Final_Report_Q2_four_gap_rates.csv --four-gaps
```

The four-gap CSV contains 288 rows of modeled probabilities, not percentages. Filtering to `role=reference` leaves 96 rows; the maximum of `p_full / p_off` is 1.0194300161. Checking the rates from the saved grids does not require rerunning the dynamics. Independent rescoring of physical wavefunctions requires the additional endpoint and decoder-effect archives described in the report.
