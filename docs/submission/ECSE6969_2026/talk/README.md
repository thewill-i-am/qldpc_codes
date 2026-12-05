# ECSE 6969 oral presentation

[Editable PowerPoint](BB8_ECSE6969_Dec08_Oral.pptx) · [PDF](BB8_ECSE6969_Dec08_Oral.pdf) · [Timed speaker notes](SPEAKER_NOTES.md) · [Current report](../report/Final_Report.pdf)

Ten slides; eleven-minute rehearsal target before questions. Slides 1–4 introduce the two pairs, the matched control and coherent continuation. Slides 5–6 distinguish exact nominal coupling contrasts from the original sampled cohort. Slide 7 compares the original and recalibrated logical curves on identical axes. Slides 8–9 show the gate targets and the split of Z failures by endpoint leakage. Slide 10 answers both research questions. Report page cues appear in the notes. The 56-slide lecture is a historical fixed-pulse backup.

## Editable charts and sources

Use **Chart Design → Edit Data** for the coupling and spacing curves. Slide 5 uses the [original coupling sweep](../../../final/BB8_FINAL_2026-11-10/coupling_grid.csv). See also the [retuned coupling sweep](../../../../experiments/leakage_retune/logical/q1-v1/rates.csv). The spacing charts read the [fixed and retuned logical rates](../../../../experiments/leakage_retune/logical/four-gap-v1/rates.csv); the gate table reads the [frozen waveform checks](../../../../experiments/leakage_retune/report/frozen-grid-v1/roles.csv). The failure decomposition comes from [reference_decomposition.csv](../../../../experiments/leakage_retune/logical/four-gap-v1/reference_decomposition.csv).

## Build

In WSL with desktop PowerPoint available, use the environment from `docs/presentations/BB8_RESEARCH_WALKTHROUGH/requirements.lock` and run `python -B docs/submission/ECSE6969_2026/talk/build_talk.py --keep-proofs` from the repository root. The builder verifies native data, text bounds, embedded notes and PDF rendering before publishing. [Build QA](BUILD_QA.json) records the slide inventory and digests.
