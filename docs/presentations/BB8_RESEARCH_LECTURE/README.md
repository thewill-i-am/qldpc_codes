# From Physical Layout to Logical Errors

**Research lecture and oral defense** · William Aguilar Calvo and Dan Fiumara

Rensselaer Polytechnic Institute · ECSE 6969 · December 8, 2026

**Current teaching defense: 65 slides.** [Editable PowerPoint](teaching-defense/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pptx) · [PDF](teaching-defense/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pdf) · [speaker notes](teaching-defense/SPEAKER_NOTES.md). The worked examples follow one shot (3, 17), distinguish leakage from phase error (32), illustrate matched marginals (42), and walk through the controls and the 160 µm result (60, 62). The complete spacing chart follows on slide 63. The builder defaults to `teaching-defense`.

[Previous 59-slide defense](final-retuned-defense/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pptx).

## Archived 56-slide fixed-pulse package

| Resource | Contents |
|---|---|
| [Presentation PDF](final-four-gaps/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pdf) | 56 widescreen slides exported by PowerPoint. |
| [Editable PowerPoint](final-four-gaps/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pptx) | Native shapes and text with English narration in the Notes pane. |
| [Speaker notes](final-four-gaps/SPEAKER_NOTES.md) | Narration and a defense question and answer for every slide. |
| [Evidence manifest](final-four-gaps/EVIDENCE_MANIFEST.md) · [Source audit](SOURCE_AUDIT.md) | Slide-to-source links. The [JSON manifest](final-four-gaps/EVIDENCE_MANIFEST.json) records hashes for evidence, SVGs and outputs. |
| [Editable scientific figures](final-four-gaps/EDITABLE_FIGURES.zip) | 56 standalone SVGs; the archived mesh illustration on slide 22 is raster. |
| [Final report](../../../Final_Report_Template.pdf) · [Four-gap Q2 rates](../../../Final_Report_Q2_four_gap_rates.csv) | Methods, citations and 288 fixed-pulse diagnostic rows. |
| [Oral defense guide](ORAL_DEFENSE.md) | A short introduction and questions about the code, hardware model, controls, uncertainties and comparative claims. |

Slide 19 credits SQuADDS; slide 42 keys the Q1 curves by line and marker. Slide 46 gives the BB72 ratio-band excursions. Slides 49–52 compare all four gaps; slides 53–54 distinguish leakage coincidence from selective-reset effects; slides 55–56 give the outstanding qualification tests, the same-gap ratio and author contributions. See the [release checks](final-four-gaps/RELEASE_QA.md).

## Lecture arc

1. **1–6 · Research question:** a fixed-geometry coupling sweep and a prospective physical-spacing test answer different questions. The 8%-to-16% demonstration is pedagogical.
2. **7–18 · The BB8 memory:** from sparse checks and parity measurement to X versus Z memory, the frozen schedule, a BP+OSD teaching graph and all 96 CNOT slots.
3. **19–24 · Geometry and electrostatics:** from the four Xmon islands to the signed, owner-accepted nominal Maxwell matrix, with mesh/domain limitations visible.
4. **25–33 · Multilevel control:** the six Hamiltonian links, the placement of the physical block in the full circuit, transmon anharmonicity, a flux-driven CZ, and the overlap/leakage qualification results.
5. **34–37 · Gate to noise:** ideal removal, the rejected Pauli reduction, coherent return, and the state retained inside a flag sector.
6. **38–45 · Comparisons and results:** matched marginals, a worked example of exact scoring, the sampled results, the coefficient sweep, and separate decoder/readout checks.
7. **46–48 · Research contribution:** separate BB72 and Di Bella comparisons and opposite signs for the two BB8 interventions.
8. **49–56 · Q2 results and next tests:** four primary extractions, gate and logical outcomes, numerical sensitivity, sector decomposition, selective reset and conclusions.

The lecture reads the recorded experiment data directly, including [hash-pinned Q2 inputs](../../experiments/E9S_2026-11-29_q2-intake/lecture-data/). The build does not execute physics, noise sampling or decoder campaigns.

## Rebuild

From the repository root in WSL with Microsoft PowerPoint available:

```bash
deck=docs/presentations/BB8_RESEARCH_LECTURE
env=/tmp/opencode/bb8-walkthrough-venv
python3 -m venv --without-pip "$env"
uv pip sync --python "$env/bin/python" docs/presentations/BB8_RESEARCH_WALKTHROUGH/requirements.lock
"$env/bin/python" -B "$deck/build_lecture.py" --validate-only
"$env/bin/python" -B "$deck/build_lecture.py" --renderer powerpoint
```

The visual sources are `qec.py`, `hardware.py`, `noise.py`, `results.py`, `q2_update.py` and the shared `visual.py`. The default output is `final-four-gaps/`; its ignored `results/qa/` contains PowerPoint text bounds, per-slide PNG proofs and contact sheets. The older [three-gap release](final-report-update/RELEASE_QA.md) is preserved.
