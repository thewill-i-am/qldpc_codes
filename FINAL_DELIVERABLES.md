# BB8 final report and presentation

- **Current teaching defense (65 slides):** [PowerPoint](docs/presentations/BB8_RESEARCH_LECTURE/teaching-defense/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pptx) · [PDF](docs/presentations/BB8_RESEARCH_LECTURE/teaching-defense/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pdf) · [speaker notes](docs/presentations/BB8_RESEARCH_LECTURE/teaching-defense/SPEAKER_NOTES.md). [Previous 59-slide edition](docs/presentations/BB8_RESEARCH_LECTURE/final-retuned-defense/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pptx).

- **Current full-results report:** [PDF — four spacings, original and recalibrated pulses, ten content pages plus references](docs/submission/ECSE6969_2026/report/Final_Report.pdf) · [methodology diagram](docs/submission/ECSE6969_2026/report/BB8_Method_Pipeline.pdf) · [editable source and evidence](docs/submission/ECSE6969_2026/report/README.md)
- **Present on December 8:** [10-slide PowerPoint](docs/submission/ECSE6969_2026/talk/BB8_ECSE6969_Dec08_Oral.pptx) · [slides in PDF](docs/submission/ECSE6969_2026/talk/BB8_ECSE6969_Dec08_Oral.pdf) · [timed speaker notes](docs/submission/ECSE6969_2026/talk/SPEAKER_NOTES.md) · [handoff for Dan](docs/submission/ECSE6969_2026/HANDOFF_DAN.md)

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
