# December 8 oral · ECSE 6969

[Present the editable PowerPoint](BB8_ECSE6969_Dec08_Oral.pptx) · [Present the matching PDF](BB8_ECSE6969_Dec08_Oral.pdf) · [Timed script and outline](SPEAKER_NOTES.md)

**10 slides · 11:00 rehearsal target, excluding questions.** The central figure is slide **5**: read across one curve to change coupling, then compare the two markers at the same coupling to isolate pair dependence. The Q1 and spacing graphs are native PowerPoint charts with embedded data; use **Chart Design → Edit Data**. The circuit symbols, island layout, labels and numerical comparisons are editable objects.

## Backup jump card

Open the [full 56-slide PowerPoint](../../../presentations/BB8_RESEARCH_LECTURE/final-four-gaps/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pptx) or its [PDF](../../../presentations/BB8_RESEARCH_LECTURE/final-four-gaps/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pdf) separately. The numbers at right are **full-deck** slide numbers. During a PowerPoint slide show, type the number and press **Enter**. The [timed notes](SPEAKER_NOTES.md) also contain direct PDF page links after each slide.

| Short | Rehearsal | If asked about… | Jump to |
|---:|---:|---|---|
| 1 | 0:55 | What Di Bella already showed; what matching adds | **47**, then 48 |
| 2 | 0:55 | Metal-tip gaps, electrostatic extraction, Hamiltonian | **19**, 21–26 |
| 3 | 1:10 | Which slots changed; marginal matching; scoring | **27**, 38–40; 13–18 for the memory baseline |
| 4 | 0:55 | Why Pauli plus erasure failed; what flags retain | **35**, 36–37 |
| 5 | 1:45 | Full Q1 curves with all six leakage-response ranges | **42**; 44–45 for decoder and readout probes |
| 6 | 1:15 | Fixed-cohort Monte Carlo interval vs. own-zero ratios | **41**, 43 |
| 7 | 1:15 | Four physical gaps, full/matched/off controls, refinement | **51**, 49 and 52 |
| 8 | 1:00 | Why the best modeled gap still misses gate qualification | **50**, 55 |
| 9 | 1:05 | Leakage conditioned on failure vs. ideal reset | **53**, then 54 |
| 10 | 0:45 | Conclusion and authors’ contributions | **56** |
| Q&A only | — | Bravyi **BB72**, separate released-protocol benchmark; per-cycle metric | **46**; one of three markers consistent |

## Evidence behind the short figures

The [submission report](../report/Final_Report.pdf), [extended report](../../../../Final_Report_Template.pdf) and [full-deck slide-to-source manifest](../../../presentations/BB8_RESEARCH_LECTURE/final-four-gaps/EVIDENCE_MANIFEST.md) provide the methods and source chain. This build reads archived results; it does not rerun electrostatics, dynamics, decoding or sampling.

- **Layout and Pauli check (2–4):** the lecture's native four-island scene, [local candidate screen](../../../experiments/VC_2026-11-08_frozen-controls/candidate_e6_review.json) and [BB8 context screen](../../../experiments/ML_2026-11-09_coherent-memory-loop/bb8_context_review.json).
- **Coupling curves (5–6):** [120-row BP+OSD grid](../../../final/BB8_FINAL_2026-11-10/coupling_grid.csv). Plot `100 × exact_finite_model_rate`, selecting `bridge=dark`, `leaked_one=0.5` for each basis and arm. For doubling, use **each arm's own** `scale=0` in the same context. The [nominal sampled differences](../../../experiments/BB8_2026-11-24_scientific-closure/power/archived_differences.csv) supply the simultaneous intervals; these are distinct from the exact model curves.
- **Spacing and gates (7–8):** [four-gap rates](../../../../Final_Report_Q2_four_gap_rates.csv) and [160 µm gate and refinement checks](../../../experiments/E9S_2026-11-30_d160/README.md). Plot `100 × p_full` from the eight reference, BP+OSD, dark/fair rows. Take the maximum of `p_full / p_off` over **all 96 reference rows**, always within the same gap and context. The curves are per complete three-round shot; connecting points does not establish an intermediate gap.
- **Leakage and reset (9):** [160 µm sector and reset readback](../../../experiments/E9S_2026-11-30_d160/leakage_reset.csv). `100 × p_L_given_F` is a percentage of failed shots; `delta_pp` is already in percentage points and equals `100 × (p_F − p_F_reset)` over all shots.

## Rebuild and verify

Source: [build_talk.py](build_talk.py) and [SPEAKER_NOTES.md](SPEAKER_NOTES.md). From the repository root in WSL with desktop Microsoft PowerPoint accessible:

```bash
talk=docs/submission/ECSE6969_2026/talk
envdir=$(mktemp -d /tmp/opencode/ecse6969-env-XXXXXXXX)
uv venv --python 3.14 "$envdir/venv"
uv pip sync --python "$envdir/venv/bin/python" docs/presentations/BB8_RESEARCH_WALKTHROUGH/requirements.lock
"$envdir/venv/bin/python" -B "$talk/build_talk.py" --keep-proofs
```

An existing environment with the same presentation lock can run the last command directly. The builder uses the lecture scene library and the validated `qa_deck.export_pdf(..., 'powerpoint')` helper. The helper opens a private copy of the exact generated PPTX in desktop PowerPoint and saves that presentation as PDF. `--keep-proofs` prints the unique scratch path containing rendered previews, a contact sheet and PowerPoint's measured text bounds; omit it to discard intermediates.

[Build QA and SHA-256 digests](BUILD_QA.json) records the release renderer and per-slide inventory. The build reopened the PPTX, checked embedded narration and native chart series, checked the exported pages for visible text, axis labels, bounds and collisions, and verified the published files against the staged bytes. The contact sheet and the Q1/Q2 plots were visually reviewed from the PowerPoint export. Rebuilds reproduce content; export timestamps can change file hashes.
