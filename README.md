# From Physical Layout to Logical Errors: Modeling Correlated Noise in Superconducting qLDPC Codes

**William Aguilar Calvo and Dan Fiumara · ECSE 6969 · Updated December 10, 2026**

How much does a quantum memory care if two neighboring gates fail together?
This project connects superconducting-device geometry, four-transmon dynamics
and decoded failure in a three-round **BB [[8,2,2]]** memory. Its central
comparison preserves each gate pair's output while removing dependence between
the pairs.

**Public repository:** [github.com/thewill-i-am/qldpc_codes](https://github.com/thewill-i-am/qldpc_codes).

[Study design](#study-design) · [Findings](#findings) · [Limitations](#remaining-scientific-work) · [Evidence and files](#repository-map-and-evidence) · [Reproduction](#environment-and-commands) · [History](#development-history-and-milestone-records)

## Final report and presentations

| Start here | Files | Contents |
|---|---|---|
| **Final report** | [PDF](docs/submission/ECSE6969_2026/report/Final_Report.pdf) · [LaTeX](docs/submission/ECSE6969_2026/report/Final_Report.tex) · [plain text and figure data](docs/submission/ECSE6969_2026/report/Final_Report.txt) | Current nine-page, citation-reviewed Fig6 edition: six figures, 20 references and five footnotes linking nine repositories. |
| **Oral defense** | [PowerPoint](docs/submission/ECSE6969_2026/lecture22/BB8_Defense_Q1_Q2_Bloch.pptx) · [PDF](docs/submission/ECSE6969_2026/lecture22/BB8_Defense_Q1_Q2_Bloch.pdf) · [speaker notes](docs/submission/ECSE6969_2026/lecture22/BB8_Defense_Q1_Q2_Bloch.md) | 32 slides: 26 timed slides, a Q&A slide and five backups. The script allocates eight minutes per presenter. |
| **Teaching companion** | [PowerPoint](docs/presentations/BB8_RESEARCH_LECTURE/teaching-defense/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pptx) · [PDF](docs/presentations/BB8_RESEARCH_LECTURE/teaching-defense/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pdf) · [notes](docs/presentations/BB8_RESEARCH_LECTURE/teaching-defense/SPEAKER_NOTES.md) | 65 slides with worked examples of memory preparation, leakage, controls and decoding. |

The [report guide](docs/submission/ECSE6969_2026/report/README.md) maps each
figure and table to its evidence and gives the build instructions.
The [citation review](docs/submission/ECSE6969_2026/report/CITATION_REVIEW.md)
records source checks and public repository access.
[All deliverables and earlier editions](FINAL_DELIVERABLES.md) are indexed separately.
The `lecture22/Course_Report` and `lecture22/Visual_Report` entry points both use
the current canonical report.

## Study design

BB8 uses the equivalent **2×2 periodic toric construction**: eight data qubits,
eight check ancillas and two logical qubits at distance two. X and Z are separate
memory experiments. A shot fails if **either logical prediction is wrong**
after three rounds; two wrong predictions still count as one failed shot.

| Fixed element | Setting |
|---|---|
| Syndrome circuit | Four layers of eight disjoint CNOTs per round; 96 CNOT slots over three rounds. |
| Physical insertion | One joint four-transmon block replaces two CNOTs in round 1, layer 1. The other 94 retain circuit-level noise. |
| Baseline noise | SI1000 with `p = 0.001`, at the registered circuit locations. |
| Primary decoder | Frozen BP+OSD: parallel product-sum BP, at most 80 iterations, order-zero OSD. |
| Secondary decoder | BP+LSD scores the same records. Leakage flags are hidden from both decoders. |
| Pulse policies | Original 100 µm pulses reused at every gap, compared with separately recalibrated and frozen pulses for each gap. |

**Q1 — coupling:** hold the layout at 100 µm and scale four cross-pair
Hamiltonian coefficients by `a = 0, 0.25, 0.50, 0.75, 1`. Each policy's waveform
stays fixed throughout its sweep. Compare the full process with its own matched
independent control at each strength.

**Q2 — spacing:** use separate Maxwell matrices at **80, 100, 120 and 160 µm**
metal-edge gaps. Compare the full process with cross-pair terms switched off
at the **same gap and waveform**. A coupling multiplier is not a distance.

| Arm | What it means |
|---|---|
| **Full** | Joint four-transmon evolution, including the four cross-pair charge couplings. |
| **Matched independent** | Product of that full output's two pair marginals. It preserves within-pair coherence and leakage for the prepared input. |
| **Cross terms off** | A separate evolution with four coefficients removed after matrix inversion. Its pair outputs need not equal those of the full process. |

The doubling denominators differ: Q1 uses **each curve's own zero-coupling
rate**; Q2 uses the **same-gap cross-terms-off rate**.

### From chip layout to logical failure

![Quantum Metal layout → Gmsh/Palace capacitance matrix → driven four-transmon dynamics → BB8 measurements and decoding.](docs/submission/ECSE6969_2026/lecture22/Pipeline.png)

The full inverse capacitance matrix enters the charging Hamiltonian. The tested
Pauli-plus-average-loss reduction failed its agreement checks, so the circuit
calculation retains coherent states within all 16 leakage sectors, with their
probability weights. No shots are discarded.

## Findings

**Lower gate leakage alone did not predict better logical memory.**
Recalibration reduced worst-input endpoint leakage by approximately **96–97%**
and met the three gate targets at all four gaps and all three validation
resolutions. Yet full-process failure **decreased in X and increased in Z**
at every gap.

| Gap (µm) | X: original (%) | X: retuned (%) | Z: original (%) | Z: retuned (%) |
|---:|---:|---:|---:|---:|
| 80 | 8.16649 | 7.83060 | 8.13963 | 8.33796 |
| 100 | 8.18218 | 7.80994 | 8.05412 | 8.41634 |
| 120 | 8.06250 | 7.79216 | 7.99224 | 8.45836 |
| 160 | 8.01443 | 7.77298 | 7.94806 | 8.33827 |

Rates are failure probabilities per complete three-round shot, expressed as
percent. These rows use BP+OSD, dark continuation, fair leaked readout, nine
levels per transmon, charge cutoff 22 and a maximum time step of 0.00625 ns.
[Complete logical results](experiments/leakage_retune/logical/RESULTS.md) ·
[gate targets and metrics](experiments/leakage_retune/README.md).

- **Dependence at nominal coupling:** with retuned pulses, full minus matched
  was **+0.00142 percentage points in X** and **−0.03242 percentage points in Z**
  under the reference response.
- **No observed doubling:** no tested Q1 curve doubled relative to its own zero.
  The largest retuned Q2 same-gap full/off ratio was **1.00235**.
- **Spacing ranking:** retuned X was lowest at 160 µm; Z was lowest at 80 µm.
  The reference Z advantage over 160 µm was only **0.000315 percentage points**.
  Each gap has its own pulse, so this ranks layout–pulse combinations.

These are exact probabilities **within the finite model**. Separate sampling
checks used 2.6 million records for the original nominal cohort and 1.6 million
for the retuned dark/fair cohort. All 48 original simultaneous contrast intervals
included zero. Counts, seeds, stopping rules and 95% intervals are linked in the
[report evidence guide](docs/submission/ECSE6969_2026/report/README.md#evidence-by-page).
Six-response plot ranges represent modeling assumptions, not confidence intervals.

## Remaining scientific work

- **Electromagnetic uncertainty:** the extracted matrices support the reported
  calculations, but current-stack mesh/order and exterior-domain convergence
  remain unestablished. The report proposes separate finer-than-2 µm and
  enlarged-domain solves, followed by propagation through the frozen pulses
  and decoders.
- **Control delivery:** the recalibrated gate targets pass at nominal simulated
  delivery. A deterministic flux-offset stress test fails; these pulses are
  not hardware-qualified.
- **Limited physical scope:** only one two-CNOT insertion receives multilevel
  dynamics. Later coherent gates could return population treated as leaked.
  Three rounds at distance two cannot establish a fault-tolerance threshold.
- **Spacing inference:** exact scoring removes sampling variation of the model
  expectation, not electromagnetic or model uncertainty. The small Z ranking
  margin does not establish a preferred device spacing or a continuous safe gap.

The geometry-aware study remains **BB [[8,2,2]] only**. A separate
[archived BB72 software comparison](docs/experiments/BB8_2026-11-24_bravyi_benchmark_reproduction/README.md)
met its registered comparison criterion at one of three published graph points;
the other two were inconclusive. It neither validates the BB8 hardware model nor adds a larger-code
requirement to the [amended project scope](PROJECT_PLAN.md#1-study-scope-and-governing-sources).

## Repository map and evidence

| Location | What to use it for |
|---|---|
| [`docs/submission/ECSE6969_2026/report/`](docs/submission/ECSE6969_2026/report/) | Canonical report, editable source, vector figures, citation review and verification receipt. |
| [`experiments/leakage_retune/`](experiments/leakage_retune/README.md) | Frozen per-gap pulses, gate validation, delivery sensitivity and decoded results. |
| [`src/qldpc_study/`](src/qldpc_study/) · [`scripts/`](scripts/) · [`tests/`](tests/) | Models, circuit integration, campaign runners and software tests. |
| [`configs/`](configs/) · [`data/`](data/) | Reproducible settings, physical inputs and provenance. |
| [`reference/bb8-baseline/`](reference/bb8-baseline/) | Byte-preserved corrected BB8 software baseline and source records. |
| [`docs/experiments/`](docs/experiments/) · [`docs/reviews/`](docs/reviews/) | Dated run records, audits, failed checks and intermediate conclusions. |
| [`environment/`](environment/) · [`pyproject.toml`](pyproject.toml) | Recorded dependency sets and package requirements. |

Useful numerical entry points:

- [Retuned four-gap rates](experiments/leakage_retune/logical/four-gap-v1/rates.csv)
  and [five-strength coupling sweep](experiments/leakage_retune/logical/q1-v1/rates.csv).
- [Original four-gap rates](Final_Report_Q2_four_gap_rates.csv).
- [Nominal Maxwell matrix](data/em/bb8_glass_h2_p3_final.json) and
  [80/120/160 µm EM handoffs](docs/experiments/E9S_2026-11-27_spacing-em/README.md).

The rate CSVs store probabilities as **fractions**, while the table above uses
percent. Compare rows with matching basis, decoder, numerical role and leakage
response. Large meshes, physical endpoints and working outputs live in ignored
`results/` directories; a public clone contains the compact evidence, not every
raw simulation artifact.

## Environment and commands

Run commands from the repository root.

### Check the displayed report evidence

This read-only check uses **Python 3.11+ and its standard library**:

```sh
python3 -B docs/submission/ECSE6969_2026/report/check_evidence.py
```

It checks current tables and numerical statements against compact archives,
preserved plotting data and the six vector-figure hashes.

### Rebuild the current PDF and text

Requires pdfLaTeX/`latexmk`; the text export also requires Pandoc.

```sh
report=docs/submission/ECSE6969_2026/report
work=results/submission-report-build
mkdir -p "$work"
latexmk -pdf -interaction=nonstopmode -halt-on-error \
  -outdir="$work" "$report/Final_Report.tex"
python3 -B "$report/export_text.py" --output "$work/Final_Report.txt"
```

The rebuilt files go to `results/submission-report-build/`.
Keep the report's `figures/` directory with its source.
[Build provenance and detailed checks](docs/submission/ECSE6969_2026/report/README.md#build-and-check).

### Research environment and compact replay

The recorded Linux research environment is
`/home/aguilw/quantum-metal/.venv/`. On that configured host:

```sh
source /home/aguilw/quantum-metal/.venv/bin/activate
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -m qldpc_study doctor
python -I -B experiments/leakage_retune/report/summarize.py --verify
```

The last command verifies the compact gate package without new propagation.
The [logical replay instructions](experiments/leakage_retune/logical/README.md#reproduction)
describe rebuilding logical tables from the compact state/effect packs and the
additional inputs required for full physical replay.

For another host, use the [package requirements](pyproject.toml), the
[compact-report environment](environment/requirements-report.txt) and the
[physical-tool inventory](environment/requirements-physics.txt), together with
the relevant run's recorded versions. Verify compatibility before changing
shared dependencies. The BB8 baseline was locally qualified with NumPy 1.26.4;
the imported historical run used 2.3.3.

### Baseline reproduction and development tools

To register a **new** corrected-baseline reproduction in the qualified environment:

```sh
RUN=results/P1_my_bb8_reproduction
python -m qldpc_study baseline register "$RUN"
python -m qldpc_study baseline build "$RUN"
python -m qldpc_study baseline sample "$RUN"
```

Use a fresh run directory. Registration freezes inputs, versions, seeds and
criteria; build makes two independent reconstructions; sample executes six
20,000-shot repeats. The [completed baseline record](docs/experiments/P1_2026-11-06_bb8-baseline-reproduction/note.md)
documents the original local reproduction. The earlier source repository is
not needed.

| Development command | Scope |
|---|---|
| `python -m qldpc_study code` | Export and verify the BB8 matrices and exact CSS distance. |
| `python -m qldpc_study geometry --spacing-um 150` | Early two-pocket-transmon prototype; its pocket-edge gap differs from the final four-Xmon metal-tip gap. |
| `python -m qldpc_study sweep --shots 1000 --p 0.01 --q 0 0.001 0.005 0.01` | Synthetic Z-only, perfect-syndrome code-capacity experiment with starter decoder settings. It does not reproduce the physical Q1/Q2 results. |
| `python -m pytest -q` | Run the repository's software tests in a compatible test environment. |

Use distinct output directories for new runs. Git versions source, configurations,
compact evidence and released deliverables; large generated outputs and local
environments are ignored.

## Development history and milestone records

The [project plan](PROJECT_PLAN.md) and dated records preserve the study's
sequence, including failed checks and superseded models. Their status statements
describe their own cutoffs; the current synthesis is the final report above.
Reuse from the earlier repository is limited to the corrected BB8 software baseline.

<details>
<summary>Selected milestones and earlier editions</summary>

| Stage | Record |
|---|---|
| Corrected software baseline | [Part 1 and provenance](docs/PART_1_BB8_BASELINE.md) · [completed local reproduction](docs/experiments/P1_2026-11-06_bb8-baseline-reproduction/note.md). |
| Hardware and geometry | [Hardware contract](docs/HARDWARE_CONTRACT.md) · [deterministic four-node geometry](docs/experiments/E3_2026-11-06_deterministic-motif/note.md). |
| Electrostatic investigation | [Original bounded study](docs/experiments/E4_2026-11-06_bounded-convergence/note.md) · [glass-stack checks](docs/experiments/GC_2026-11-06_glass-convergence/note.md) · [nominal h2/p3 extraction](docs/experiments/GF_2026-11-07_h2-p3-rs02/note.md). |
| Coherent insertion and rejected reductions | [Pauli-screen evidence](docs/experiments/VC_2026-11-08_frozen-controls/note.md) · [coherent memory loop](docs/experiments/ML_2026-11-09_coherent-memory-loop/note.md). |
| Corrected records, sampling and decoders | [Record-alignment correction](docs/E7_RECORD_ALIGNMENT_RECOVERY.md) · [E7 results](docs/reviews/NAVNIL_E7_2026-11-10/README.md) · [decoder comparison](docs/reviews/NAVNIL_E8_DECODERS_2026-11-10/README.md). |
| Fixed-control coupling and spacing | [Original coupling sweep](docs/reviews/NAVNIL_E8_2026-11-10/README.md) · [EM handoffs](docs/experiments/E9S_2026-11-27_spacing-em/README.md) · [160 µm completion](docs/experiments/E9S_2026-11-30_d160/README.md). |
| Recalibrated controls | [Frozen pulse selection](experiments/leakage_retune/FREEZE.md) · [gate validation](experiments/leakage_retune/README.md) · [decoded outcomes](experiments/leakage_retune/logical/RESULTS.md). |
| Report preservation | [Owner-supplied Fig6 PDF](docs/submission/ECSE6969_2026/report/before_citation_review/Final_Report.pdf) · [previous 11-page edition](docs/submission/ECSE6969_2026/report/before_fig6_final/Final_Report.pdf) · [earlier untouched report](docs/submission/ECSE6969_2026/report/original_2026-12-10/Final_Report.pdf). |

The [deliverables index](FINAL_DELIVERABLES.md) also links the earlier ten-slide
rehearsal and extended fixed-pulse report. A
[Spanish study guide](docs/GUIA_EN_ESPANOL_DE_LOS_9_PASOS.md) is retained as a
historical learning aid; current project-facing documentation is in English.

</details>

## Responsibilities

- **Dan Fiumara:** spacing electrostatics and four-island capacitance matrices
  at 80, 120 and 160 µm.
- **William Aguilar Calvo:** driven gate modeling, integration into the BB8
  circuit and comparisons of decoded logical failure.
