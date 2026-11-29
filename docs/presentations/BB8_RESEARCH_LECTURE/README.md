# From Physical Layout to Logical Errors

**Research lecture and oral defense** · William Aguilar Calvo and Dan Fiumara

Rensselaer Polytechnic Institute · ECSE 6969 · December 8, 2026

Evidence cutoff: November 24, 2026

## Presentation package

| Resource | Contents |
|---|---|
| [Presentation PDF](memory-readout-visual/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pdf) | 49 figure-first widescreen slides exported by PowerPoint. |
| [Editable PowerPoint](memory-readout-visual/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pptx) | Native shapes, vectors and text, with full English narration in each slide's Notes pane. |
| [Speaker notes](memory-readout-visual/SPEAKER_NOTES.md) | Spoken explanation, transitions, caveats and an oral-defense question and answer for each slide. |
| [Evidence manifest](memory-readout-visual/EVIDENCE_MANIFEST.md) · [Source audit](SOURCE_AUDIT.md) | Slide-to-source links and visual provenance. The [JSON manifest](memory-readout-visual/EVIDENCE_MANIFEST.json) records byte hashes for the local evidence, SVGs and package outputs. |
| [Editable scientific figures](memory-readout-visual/EDITABLE_FIGURES.zip) | 49 standalone SVGs. The archived mesh illustration on slide 22 is raster; its surrounding vector annotations remain editable. |
| [Oral defense guide](ORAL_DEFENSE.md) | A short introduction and questions about the code, hardware model, controls, uncertainties and comparative claims. |

Slides 4–5 compare the Q1 coefficient sweep and the Q2 physical gaps. Slide 13 follows the X and Z memories from preparation through their one-qubit readout examples. Slides 26–27 connect the Hamiltonian to the replacement block and locate it in the full memory shot. See the [release checks](memory-readout-visual/RELEASE_QA.md).

## Lecture arc

1. **1–6 · Research question:** a fixed-geometry coupling sweep and a prospective physical-spacing test answer different questions. The 8%-to-16% demonstration is pedagogical.
2. **7–18 · The BB8 memory:** from sparse checks and parity measurement to X versus Z memory, the frozen schedule, a BP+OSD teaching graph and all 96 CNOT slots.
3. **19–24 · Geometry and electrostatics:** from the four Xmon islands to the signed, owner-accepted nominal Maxwell matrix, with mesh/domain limitations visible.
4. **25–33 · Multilevel control:** the six Hamiltonian links, the placement of the physical block in the full circuit, transmon anharmonicity, a flux-driven CZ, and the overlap/leakage qualification results.
5. **34–37 · Gate to noise:** ideal removal, the rejected Pauli reduction, coherent return, and the state retained inside a flag sector.
6. **38–45 · Comparisons and results:** matched marginals, a worked example of exact scoring, the sampled results, the coefficient sweep, and separate decoder/readout checks.
7. **46–49 · Contribution and next tests:** separate BB72 and Di Bella comparisons, opposite signs for the two BB8 interventions, and what the four proposed spacings still need.

The [earlier walkthrough notes](../BB8_RESEARCH_WALKTHROUGH/SPEAKER_NOTES.md) are a teaching reference. This lecture reads the original compact experiment data directly; the build does not execute physics, noise sampling or decoder campaigns. The repository includes the cited compact sources needed for the lecture, not a complete archive of the later campaigns and their linked diagnostics.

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

The visual sources are `qec.py`, `hardware.py`, `noise.py`, `results.py` and the shared `visual.py`. The default output is `memory-readout-visual/`; its ignored `results/qa/` contains PowerPoint text bounds, per-slide PNG proofs and contact sheets.
