# BB8 final report and presentation

- [Final report PDF](Final_Report_Template.pdf) · [LaTeX source](Final_Report_Template.tex) · [plain text with figure data](Final_Report_Template.txt)
- [PowerPoint](docs/presentations/BB8_RESEARCH_LECTURE/final-report-update/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pptx) · [presentation PDF](docs/presentations/BB8_RESEARCH_LECTURE/final-report-update/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pdf) · [notes, sources and rebuild instructions](docs/presentations/BB8_RESEARCH_LECTURE/README.md)
- [Companion Q2 data](Final_Report_Q2_rates.csv) · [saved diagnostic grids and 160 µm producer-branch check](docs/experiments/E9S_2026-11-29_q2-intake/lecture-data/README.md)

Numerical results through November 29, 2026; the November 30 check found no primary 160 µm Maxwell extraction on the published spacing branch. The report draft is nine content pages plus references.

To rebuild the report and its small companions from the repository root:

```sh
tectonic Final_Report_Template.tex
uv run --no-project --with pypandoc-binary python scripts/export_final_report_text.py Final_Report_Template.tex Final_Report_Template.txt
python3 scripts/export_final_report_q2_rates.py . Final_Report_Q2_rates.csv
```

The CSV contains modeled probabilities, not percentages. Filtering to `role=reference` leaves 72 rows; the maximum of `p_full / p_off` is 1.0194300161. Checking these rates from the saved grids does not require rerunning the dynamics. Independent rescoring of physical wavefunctions requires the additional endpoint and decoder-effect archives described in the report.
