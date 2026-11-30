# From Physical Layout to Logical Errors

**Research lecture and oral defense** · William Aguilar Calvo and Dan Fiumara

Rensselaer Polytechnic Institute · ECSE 6969 · December 8, 2026

Numerical evidence through November 29, 2026. The [November 30 producer check](../../experiments/E9S_2026-11-29_q2-intake/lecture-data/README.md) found no 160 µm primary extraction in the published branch.

## Presentation package

| Resource | Contents |
|---|---|
| [Presentation PDF](final-report-update/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pdf) | 54 widescreen slides exported by PowerPoint. |
| [Editable PowerPoint](final-report-update/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pptx) | Native shapes, vectors and text, with full English narration in each slide's Notes pane. |
| [Speaker notes](final-report-update/SPEAKER_NOTES.md) | Spoken explanation, transitions, caveats and an oral-defense question and answer for each slide. |
| [Evidence manifest](final-report-update/EVIDENCE_MANIFEST.md) · [Source audit](SOURCE_AUDIT.md) | Slide-to-source links and visual provenance. The [JSON manifest](final-report-update/EVIDENCE_MANIFEST.json) records byte hashes for evidence, SVGs and outputs. |
| [Editable scientific figures](final-report-update/EDITABLE_FIGURES.zip) | 54 standalone SVGs; the Q2 plots are vector-based. The archived mesh illustration on slide 22 is raster. |
| [Final report](../../../Final_Report_Template.pdf) · [Q2 rates](../../../Final_Report_Q2_rates.csv) | Methods, citations, and 216 fixed-pulse diagnostic rows covering the three numerical settings. |
| [Oral defense guide](ORAL_DEFENSE.md) | A short introduction and questions about the code, hardware model, controls, uncertainties and comparative claims. |

Slide 19 identifies the SQuADDS cross dimensions. Slide 42 keys the full and matched-independent curves by line and marker. Slides 49–54 cover EM, reference-step leakage and decoded risk, numerical sensitivity, the producer check, the same-gap ratio and the authors’ contributions. See the [release checks](final-report-update/RELEASE_QA.md).

## Lecture arc

1. **1–6 · Research question:** a fixed-geometry coupling sweep and a prospective physical-spacing test answer different questions. The 8%-to-16% demonstration is pedagogical.
2. **7–18 · The BB8 memory:** from sparse checks and parity measurement to X versus Z memory, the frozen schedule, a BP+OSD teaching graph and all 96 CNOT slots.
3. **19–24 · Geometry and electrostatics:** from the four Xmon islands to the signed, owner-accepted nominal Maxwell matrix, with mesh/domain limitations visible.
4. **25–33 · Multilevel control:** the six Hamiltonian links, the placement of the physical block in the full circuit, transmon anharmonicity, a flux-driven CZ, and the overlap/leakage qualification results.
5. **34–37 · Gate to noise:** ideal removal, the rejected Pauli reduction, coherent return, and the state retained inside a flag sector.
6. **38–45 · Comparisons and results:** matched marginals, a worked example of exact scoring, the sampled results, the coefficient sweep, and separate decoder/readout checks.
7. **46–48 · Research contribution:** separate BB72 and Di Bella comparisons and opposite signs for the two BB8 interventions.
8. **49–54 · Q2 results and next tests:** primary EM data, fixed-pulse gate screens, finer-step BB8 failure, time/basis sensitivity, remaining qualification work and report conclusions.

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

The visual sources are `qec.py`, `hardware.py`, `noise.py`, `results.py`, `q2_update.py` and the shared `visual.py`. The default output is `final-report-update/`; its ignored `results/qa/` contains PowerPoint text bounds, per-slide PNG proofs and contact sheets.
