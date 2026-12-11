# From Physical Layout to Logical Errors: Modeling Correlated Noise in Superconducting qLDPC Codes

**William Aguilar Calvo and Dan Fiumara · ECSE 6969**

How much does a decoder care if two neighboring gates fail together? This study models four driven transmons at one site in a three-round BB8 quantum memory. Two of the 96 scheduled CNOTs are simulated jointly. A control preserves each gate pair’s output for the prepared input while removing dependence between the pairs. A shot fails if the decoder predicts either logical bit incorrectly.

## Final report and presentations

| Course submission | Files | Format |
|---|---|---|
| Oral defense | [PowerPoint](docs/submission/ECSE6969_2026/lecture22/BB8_Defense_Q1_Q2_Bloch.pptx) · [PDF](docs/submission/ECSE6969_2026/lecture22/BB8_Defense_Q1_Q2_Bloch.pdf) · [Speaker notes](docs/submission/ECSE6969_2026/lecture22/BB8_Defense_Q1_Q2_Bloch.md) | 26 timed slides (eight minutes per presenter), followed by Q&A and five backup slides |
| **Final report — citation-reviewed Fig6 edition** | [PDF](docs/submission/ECSE6969_2026/report/Final_Report.pdf) · [LaTeX](docs/submission/ECSE6969_2026/report/Final_Report.tex) · [source assets and build instructions](docs/submission/ECSE6969_2026/report/README.md) | Nine pages, 20 references and five footnotes linking nine repositories |

**Public repository:** [github.com/thewill-i-am/qldpc_codes](https://github.com/thewill-i-am/qldpc_codes), accessible without authentication.
The [citation review](docs/submission/ECSE6969_2026/report/CITATION_REVIEW.md) documents the seven added references, source checks and repository links.

[Workflow](#from-chip-layout-to-logical-failure) · [Findings](#findings) · [Supporting materials](#supporting-materials) · [Development history](#development-history-and-milestone-records) · [Environment and commands](#environment-and-commands)

### Presentation guide

Start with the four Xmon islands on slide 2. On slide 3 (Q1), the islands stay 100 µm apart while the four parasitic coupling terms are scaled. On slide 4 (Q2), the rows move to gaps of 80, 100, 120 and 160 µm, and each layout gets its own capacitance matrix. See the [deliverables index](FINAL_DELIVERABLES.md) for the course submission and supporting editions.

| Where to look | Question answered |
|---|---|
| 1–4 · Site and questions | Where are the four Xmon islands? What changes when coupling is scaled at fixed geometry (Q1), or when the physical gap changes (Q2)? |
| 5–6 · Workflow and memory basis | [Slide 6](docs/submission/ECSE6969_2026/lecture22/BB8_Defense_Q1_Q2_Bloch.pdf#page=6) uses Bloch spheres to show how X and Z memories are prepared and read out. Y is shown as a single-qubit reference. |
| 7–14 · Physical and circuit models | How do pulses generate a joint gate, why did the Pauli approximation fail, and what noise acts at the other 94 CNOT positions? |
| 15–20 · From measurement to failure | What does a detector tell the decoder? How is one shot scored, and what does matching preserve? |
| 21–26 · Results | How do the full and matched risk curves differ? What happens to leakage and decoded failure when pulses are retuned? |
| 27–32 · Discussion | Team Q&A and supporting evidence. |

## From chip layout to logical failure

![Four steps: Quantum Metal defines the island geometry; Gmsh and Palace extract the capacitance matrix; a multilevel solver computes the joint gate output; Stim maps measurement records to detectors and BP+OSD predicts logical flips.](docs/submission/ECSE6969_2026/lecture22/Pipeline.png)

## Supporting materials

| Resource | What it contains |
|---|---|
| [Report evidence guide](docs/submission/ECSE6969_2026/report/README.md) · [supplied Fig6 PDF](docs/submission/ECSE6969_2026/report/before_citation_review/Final_Report.pdf) · [previous 11-page edition](docs/submission/ECSE6969_2026/report/before_fig6_final/Final_Report.pdf) | Figure/data provenance and preserved prior editions. The current PDF is rebuilt from editable LaTeX with reviewed citations and the original vector figures. |
| **[65-slide teaching defense (PowerPoint)](docs/presentations/BB8_RESEARCH_LECTURE/teaching-defense/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pptx)** · [PDF](docs/presentations/BB8_RESEARCH_LECTURE/teaching-defense/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pdf) | Worked examples explain shot scoring, leakage and pair dependence. Slides 62–63 compare decoded failure before and after retuning. |
| [10-slide oral presentation](docs/submission/ECSE6969_2026/talk/BB8_ECSE6969_Dec08_Oral.pptx) · [speaker notes](docs/submission/ECSE6969_2026/talk/SPEAKER_NOTES.md) | Short presentation with an 11-minute rehearsal target. |
| [Recalibrated pulses and gate checks](experiments/leakage_retune/README.md) · [decoded results](experiments/leakage_retune/logical/RESULTS.md) | Frozen waveforms, numerical checks and comparisons against the original pulses. |

## Findings

- **Coupling:** At the nominal 100 µm site, with recalibrated pulses and the reference leakage response, dependence slightly raised modeled failure in X memory and lowered it in Z memory. None of the five tested coupling strengths doubled a curve’s failure rate relative to its own zero-coupling value.
- **Pulse recalibration:** At all four row gaps (80, 100, 120 and 160 µm), recalibration reduced worst-input endpoint leakage by about 96–97%. Yet decoded failure **fell in X and rose in Z at every gap**. At 160 µm, the reference X rate fell from 8.014% to 7.773%, while Z rose from 7.948% to 8.338%. Returning to the qubit levels does not guarantee a correct gate.
- **Spacing:** With a separate waveform at each gap, the lowest modeled failure occurred at 160 µm for X and 80 µm for Z. The reference Z advantage over 160 µm was only 0.000315 percentage points. These comparisons rank layout–pulse combinations; they do not establish a hardware spacing recommendation.

## Scope

This project is restricted to **BB [[8,2,2]] only**, using the equivalent 2×2
toric construction. The research question is how geometry-induced correlated
coupling changes logical memory failure relative to a fixed baseline and a
matched-marginal independent control.

The separate BB72 benchmark checks the software against three published graph points. Only one met the comparison criterion; the other two were inconclusive. The [report evidence guide](docs/submission/ECSE6969_2026/report/README.md) maps the progress-check commitments to the final results.

All active documentation, experiment notes and plot labels are in **English**.

Personal study guide requested in Spanish:
[all nine stages, results, open problems and glossary](docs/GUIA_EN_ESPANOL_DE_LOS_9_PASOS.md).

## Development history and milestone records

<details>
<summary>Browse campaign records, earlier results and milestone reports</summary>

The entries below describe the state of the study at each checkpoint. The final results are summarized above.

- [Campaign II: leakage transport, fixed-control h12 continuation, recalibration, and spacing readiness](docs/experiments/BB8_2026-11-24_leakage-transport/README.md).
- [November 24 pre-EM campaign: exact replay, nominal pipeline, archived sensitivity, and Dan's spacing handoff](docs/experiments/BB8_2026-11-24_pre-em-campaign/README.md).
- [Di Bella v1 literature comparison and professor response](docs/experiments/BB8_2026-11-24_pre-em-campaign/literature/README.md).
- [Hierarchical project plan and dependencies](PROJECT_PLAN.md).
- [Part 1: corrected BB8 baseline reuse and acceptance plan](docs/PART_1_BB8_BASELINE.md).
- [Completed local baseline reproduction](docs/experiments/P1_2026-11-06_bb8-baseline-reproduction/note.md).
- [Frozen software study contract](docs/STUDY_CONTRACT.md).
- [Part 2 hardware contract](docs/HARDWARE_CONTRACT.md) and [research evidence](docs/E2_RESEARCH_NOTES.md).
- [Part 2 executed smoke checks and limitations](docs/experiments/E2_physical_realization/note.md).
- [Part 3 registered geometry protocol](docs/PART_3_GEOMETRY.md).
- [Completed Part 3 geometry study and E4 handoff](docs/experiments/E3_2026-11-06_deterministic-motif/note.md).
- [Part 4 registered EM protocol](docs/PART_4_EM_CONVERGENCE.md).
- [Part 4 bounded investigation and numerical blockers](docs/experiments/E4_2026-11-06_bounded-convergence/note.md).
- [Single fixed-mesh p=3 pilot and stopping decision](docs/experiments/E4P3_2026-11-06_fixed-mesh-pilot/note.md).
- [Adaptive E4 investigation, sources and methodological review](docs/experiments/E4A_2026-11-06_adaptive-investigation/note.md).
- [Bounded G4 precision/sensitivity audit and compact EM review packet](docs/reviews/E4R_2026-11-06_precision-and-sensitivity/README.md).
- [Prospective 2.2 um glass cover and top-ground model](docs/models/GLASS_TOP_GROUND_V1.md).
- [Implemented layered geometry, mesh audit and Palace configuration](docs/experiments/GG_2026-11-06_layered-geometry/note.md).
- [First glass-stack EM pilot: time-limited, three terminal solves completed](docs/experiments/GEM_2026-11-06_glass-pilot/note.md).
- [Completed glass-stack extraction under the authorized one-hour cap](docs/experiments/GEM_2026-11-06_glass-1h/note.md).
- [Glass-stack convergence comparisons and unresolved mesh/order sensitivity](docs/experiments/GC_2026-11-06_glass-convergence/note.md).
- [Part 5 Hamiltonian/dynamics protocol](docs/PART_5_HAMILTONIAN_DYNAMICS.md).
- [Part 5 implementation, scheduled maps and validation findings](docs/experiments/E5_2026-11-08_nominal-dynamics-02/note.md).
- [Autonomous pulse calibration: substantial improvement, remaining full-map failures, selected controls and benchmarks](docs/experiments/PC_2026-11-08_autonomous-calibration/note.md).
- [Review for Navnil: complete assumptions, numbers, failed checks and practical next steps](docs/reviews/NAVNIL_E5_2026-11-08/README.md).
- [New review for Navnil: autonomous calibration experiments, composition errors and numerical questions](docs/reviews/NAVNIL_PC_2026-11-08/README.md).
- [Completed validation/composition/E6 loop: numerical checks pass, controls improve, Pauli reduction fails](docs/experiments/VC_2026-11-08_frozen-controls/note.md).
- [Navnil follow-up: confirmed dynamics and the E6 reduction counterexamples](docs/reviews/NAVNIL_VC_2026-11-08/README.md).
- [Coherent-memory loop: leakage-return witnesses and failed snapshot models](docs/experiments/ML_2026-11-09_coherent-memory-loop/note.md).
- [Spectral successor: restricted BB8 endpoint agreement with full-state failures preserved](docs/experiments/SC_2026-11-09_spectral-closure/note.md).
- [Navnil: memory effects, model failures and the endpoint predictor's validity range](docs/reviews/NAVNIL_ML_SC_2026-11-09/README.md).
- [E6 boundary transfer: readout, reset and matched-marginal limits](docs/experiments/E6B_2026-11-09_readout-reset/note.md).
- [E6 coherent reset instruments: five-level contrast-qualified terminal library](docs/experiments/E6I_2026-11-09_reset-instruments/note.md).
- [E6 review: validated terminal scope and the remaining round-input barrier](docs/reviews/NAVNIL_E6_2026-11-09/README.md).
- [E6R reset/preparation loop: domain construction and completed pilot; full transfer not admitted under the cost cap](docs/experiments/E6R_2026-11-09_reset-transfer/note.md).
- [E6R2: authorized eight-hour reset/preparation transfer loop](docs/PART_6_RESET_TRANSFER_8H.md).
- [E6R3: exact-control recovery within the same cumulative eight-hour allowance](docs/PART_6_RESET_TRANSFER_RECOVERY.md).
- [Completed transfer loop: verified two-motif instruments, rank20/L5 recommended delivery and full stopping report](docs/reviews/NAVNIL_E6_TRANSFER_2026-11-09/README.md).
- [Scheduled BB8 window: coherent local flags and operational pair-marginal control pass; leakage-response sensitivity remains](docs/reviews/NAVNIL_E6_WINDOW_2026-11-10/README.md).
- [Registered Part 7 coherent/flag-aware integration and fixed-decoder sampling loop](docs/PART_7_COHERENT_FLAG_PILOT.md).
- [Completed E7: 2.6 million decoded shots, exact conditional model rates and semantic-record correction](docs/reviews/NAVNIL_E7_2026-11-10/README.md).
- [E7 closure: exhaustive flag-sector stress, internal-wire invariance and convex-channel linearity](docs/experiments/E7C_2026-11-10_closure-audit/note.md).
- [Registered Part 8 fixed-control coupling-coefficient sweep](docs/PART_8_FIXED_CONTROL_COUPLING.md).
- [Completed first E8 grid: fixed-control full-H references, conditional logical-risk curves and absent factor-two points](docs/reviews/NAVNIL_E8_2026-11-10/README.md).
- [Frozen BP+OSD/BP+LSD comparison on identical records: paired statistics and certified native input domain](docs/reviews/NAVNIL_E8_DECODERS_2026-11-10/README.md).
- [Part 9 final report, twelve-slide presentation and reproducibility package](docs/final/BB8_FINAL_2026-11-10/README.md).
- [Part 9 delivery checks and interpretation boundary](docs/PART_9_FINAL_REPORT.md).
- [Prospective physical-spacing study: comparable geometry, precision, gate and control criteria](docs/PART_9_PHYSICAL_SPACING_STUDY.md).
- [Executed spacing preflight and next-stage readiness](docs/reviews/E9S_2026-11-10_spacing-readiness/README.md).
- Part 6 checkpoint: **`1d7565b`** on `research/part-6-channel-validation`.
- Part 7 checkpoint: **`db32b19`** on `research/part-7-circuit-fault-integration`.
- E8 coupling-grid checkpoint: **`a546bc7`** on `research/part-8-coupling-risk`.
- Pre-EM campaign branch: **`research/bb8-pre-em-campaign`**.

**Historical spacing preflight.** The E9S S0 registration and
analytic preflight pass for 80/100/120/160 µm at fixed chip/stack/boundaries,
with unchanged intended gaps/overlap. The current suite has **137 passing tests**.
Complete C(d), pointwise intended-gate validity and downstream numerical precision
remain unestablished. The nominal full and no-parasitic arms both miss the gate
aspirations. Next are the spacing-aware layered mesh adapter, nominal control
feasibility review and measured host/resource registration; no new PDE or
physical propagation was launched by this preflight.

**Part 9 report delivery is complete for the declared conditional BB8 study.**
The package contains the English report (Markdown/HTML), twelve slides
(Markdown/HTML/PDF), five figures, canonical tables, claim ledger and source/output
hash inventories. At that report cutoff, 133 software tests passed; verification reconciles
the same 2.6M records, paired confidence calculations, twelve slide pages and
75 local links. A separate-directory rebuild reproduces all seven canonical
data/ledger products exactly. This is report traceability, not hardware or
geometry-transfer certification: `safe_spacing_um=null`, with no factor-two
point in the tested coefficient grid and no statistically resolved decoder
advantage in the 52 paired arms.

The local starter verifies BB8 matrices and distance, generates a two-transmon
geometry prototype, and runs a Z-only code-capacity development experiment.

**Part 1 / G1 is complete as a software-baseline milestone.** The corrected BB8
baseline was preserved locally, rebuilt twice and resampled in the requested
venv. All 17 artifacts match the historical reference in both builds; all six
20,000-shot results match the historical counts exactly. The local run passed
**13/13 checks**, with zero failures or unrun gates.

Only the BB8 software baseline and its reproduction records were imported from
the earlier repository. No further material from that project is authorized for
reuse. Geometry, EM, dynamics, embeddings and repair studies were not imported.

**Part 2 / E2: READY_FOR_GEOMETRY for the local four-node motif.** The primary
model uses directly capacitively coupled, flux-tunable Xmon islands and an
explicit serial H–CZ–H timing variant. Public repositories and five original
SQuADDS records were inspected, the official Palace benchmark and SQDMetal example
ran, and the new motif exported and solved at pilot resolution. The contract is
in `configs/hardware.yaml`; physical tools live in an isolated `.venv-physics/`.
The coarse charge/energy discrepancy and an exchange-target miss remain documented;
EM convergence, gate fidelity and physical QEC are not validated.

**Part 3 / E3: COMPLETE / G3 PASS for the local motif.** Eight fresh-process
builds cover nominal 100 µm and spacing variants 80/120/160 µm, each repeated
independently. All 552 registered campaign/artifact checks pass; geometry,
terminal/configuration maps and raw mesh bytes match within every repeat pair.
The saved meshes contain 17,475–17,746 nodes and 94,423–95,941 tetrahedra.
No PDE solve was performed in E3. E4 starts from the exact nominal mesh/config
identified in `docs/experiments/E3_2026-11-06_deterministic-motif/e4_handoff.json`.

**Part 4 / E4: investigation executed, G4 NOT PASSED.** All 13 bounded solver
cases completed successfully. An independent SI-unit P1 implementation reproduced
both Palace's energy matrix and its lower direct-flux capacitance, while weak
reaction charges matched energy. This identifies a discretization-sensitive
normal-field estimate rather than a matrix-rescaling fix. The 12/8/5 µm, p=1/2
study and separate padding tests still fail the registered mesh/order and domain
phase budgets. Linear-solver and conditional static-basis checks pass. Spacing
contrast and downstream physical stages remain unrun; the next task stays in E4.

**One authorized p=3 pilot is now complete.** On the unchanged 12 µm mesh it
ran in 140.5 s with 2.56 GiB peak solver RSS, improving agreement with the finest
saved p=2 result at lower cost than that finest solve. Remaining interaction
disagreement is 0.0352 rad versus the 0.005 rad diagnostic allocation. It is a
provisional method candidate, not convergence. **The loop stopped after that
single new solve; G4 remains NOT PASSED.**

**Subsequently authorized adaptive investigation:** three cycles/configurations
captured the all-terminal spatial indicator, executed one native local AMR step,
and completed a reserved p=2 confirmation on the adapted mesh. Edge localization
and conformity-closure cost are quantified; cross-order interaction changes
remain above G4. Exit is **METHOD_OR_MODEL_REVIEW** because the finite grounded
enclosure and artificial-domain interpretation need explicit separation. All
original FAILs remain; no hardware or G4 criteria were changed. The next action
is the boundary-target/protocol review in the linked record, not an automatic
mesh extension. The cumulative resource clock included the earlier work.

**Saved-evidence review:** the 13.263 kHz mesh/order target traces to a pilot-signal
budget, but its required downstream precision is not yet demonstrated. Entry-wise
attribution reveals strong cancellation between self-capacitance contributions.
The compact review packet above requests scientific-precision, method and boundary
decisions before another run. G4 remains NOT PASSED; no new solve was used for this review.

**Subsequent owner-selected stack:** a 2.2 um glass layer and physical top ground,
with a 1 mm buffer around the clearance openings, giving a 2.92 x 3.00 mm footprint.
The separate variant uses an explicit generic-glass epsilon_r=4.0 assumption.
The owner confirmed bare silicon exposed to vacuum underneath. Layered geometry
is now implemented: 47,760 nodes, 268,962 tetrahedra, two cells through the glass,
74 passing mesh checks and an accepted Palace dry-run. Explicit numerical outer
boundaries are 1 mm beyond the finite stack in vacuum; their effect is untested.
The first 600 s EM attempt is retained as RESOURCE_LIMIT. The owner then raised
the cap to **one hour**; an otherwise identical restart completed in **17 min 46 s**,
with four converged primary solves and all ten algebraic checks passing. The full
matrix has diagonal entries around 618.4 fF. Direct-flux self estimates remain
about 18.7% lower, and mesh/order/domain stability has not been established. The
one-hour policy is explicit in `configs/glass_em_one_hour.json`; the older time
limits remain historical records. G4 is not established for this new stack.

**Glass-stack convergence check:** six new configurations completed under the
one-hour per-run limit. Tighter linear tolerance and static truncation checks pass;
vertical sensitivity is small. The two in-plane steps changed the conditional
interaction by 38.7 and 88.2 Hz, while the finest p1/p2 difference was 915.2 Hz.
These fit the old absolute phase allocation, but the registered non-increasing
trend fails, and the last h step changes self/mutual C entries by up to 1.61%/5.93%.
The combined mesh/order gate remains FAIL; conditional domain runs were deferred.
See the linked record for the full matrix/order differences and precision caveat.

</details>

## Environment and commands

**Part 5 implementation:** the accepted h2/p3 matrix now feeds a full four-mode
multilevel Hamiltonian, flux-spectrum scan, bounded finite-pulse selection and
actual local schedule compilation. Thirty-six dynamics cases completed with
explicit spectators, leakage and full/no-parasitic controls. Static/cutoff and
isometry checks pass, but some time-step/retained-level checks remain blocked.
The tested 60 ns CZ / 20 ns zero-DRAG rotations fail gate-functionality criteria;
no validated physical channel or QEC injection is claimed. See the linked report.

```bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
/home/aguilw/quantum-metal/.venv/bin/python scripts/run_e5_dynamics.py register --run-id E5_new_unique_id
/home/aguilw/quantum-metal/.venv/bin/python scripts/run_e5_dynamics.py run --run-id E5_new_unique_id
```

**Moved project / remote reference access:** the local project is now at
`C:\Users\aguilw\qldpc-correlated-noise`. The exact h12/p2 mesh and raw reference
are bundled for GitHub transfer; see [artifact restore and server setup](docs/GLASS_REFERENCE_TRANSFER.md)
for checksums, the minimal Python environment (including PyYAML), and the
distinction between the local Linux Palace installation and a target-host solver.

Use the existing environment at `/home/aguilw/quantum-metal/.venv/`.
From the project directory:

```bash
source /home/aguilw/quantum-metal/.venv/bin/activate
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"

python -m qldpc_study doctor
python -m qldpc_study code
python -m qldpc_study geometry --spacing-um 150
python -m qldpc_study sweep --shots 1000 --p 0.01 --q 0 0.001 0.005 0.01
python -m pytest -q
```

The circuit baseline has a separate registered interface from the development
`sweep`. To reproduce it from the local snapshot, use a new run directory:

```bash
RUN=results/P1_my_bb8_reproduction
python -m qldpc_study baseline register "$RUN"
python -m qldpc_study baseline build "$RUN"
python -m qldpc_study baseline sample "$RUN"
```

Registration freezes inputs, sources, environment, seeds, sample sizes and
acceptance criteria. Build performs two independent reconstructions and the
syndrome/noise-location checks. Sample executes 120,000 shots and validates
the record. No access to the earlier repository is needed for these commands.

No package installation is required for these commands. An optional editable
installation, `python -m pip install -e . --no-deps`, registers `qldpc-study`
in the shared environment.

To repeat the read-only reference audit:

```bash
python scripts/audit_reference_baseline.py \
  "/mnt/c/Users/aguilw/Documents/GitHub/Physical_Root_Cause_Mapping_and_Malignancy_Aware_Repair_of_Superconducting_qLDPC_Layouts"
```

Its report is written to `results/reference-audit/audit.json`. It does not
modify the source repository or run historical builders or Monte Carlo sampling.
The historical source-record validator was not imported because its current
source differs from the recorded hash. The local reproduction uses its own
explicit, registered checks and does not claim to rerun that validator.

## Implemented development tools

- **Code:** `l=m=2`, `x=S₂⊗I₂`, `y=I₂⊗S₂`, `A=I+x`, `B=I+y`,
  `Hx=[A|B]`, `Hz=[Bᵀ|Aᵀ]`. Checks have weight four. CSS commutation, k=2 and
  exact CSS distance d=2 are verified. The reference uses the same matrix ordering.
- **Geometry:** two headless Quantum Metal `TransmonPocket` components, exported
  as `geometry.json` with WKT shapes and `geometry.png`. Spacing means
  pocket-edge-to-pocket-edge distance. This is not the complete BB8 device.
- **Development sweep:** perfect-syndrome, Z-only code capacity using Stim and
  BP+OSD. Synthetic disjoint ZZ pairs are compared with independent errors of
  equal marginal probability `p+q−2pq`. Pairing is not geometry-derived.
- **Development decoder:** minimum-sum BP, 30 iterations, OSD_0 and fixed assumed
  error probability p. These are starter settings, not the historical baseline's
  product-sum/80-iteration settings.
- **Failure definition:** residual Z outside the Z-stabilizer rowspace. Reports
  include counts, seeds, Wilson intervals and point-estimate baseline ratios.
  A zero-failure baseline yields a null ratio; ratio intervals are not implemented.
- **Reference audit:** read-only SHA-256, algebra, schedule and saved-DEM checks.
  This was followed by a separate completed local reproduction.
- **Circuit baseline:** preserved BB8 four-layer schedule, three-round X memory,
  SI1000 p=0.001, product-sum BP+OSD (80 iterations), secondary BP+LSD and a
  descriptive depolarizing control. X/Z circuits have 16 qubits, 16 detectors
  and two logical observables. All 2,272 SI1000 mechanisms per memory basis are retained.

Primary local reproduction results: 1,601/20,000 and 1,548/20,000 failures,
giving pL=0.08005 and 0.07740 per three-round X-memory experiment. Full 95%
intervals and secondary/control results are in the completed experiment record.

BB8 starter outputs are under `results/bb8/`; geometry outputs are under
`results/geometry/`. Older files under `results/code/` and `results/sweep/`
belong to the initially mistaken 144-qubit construction and are not study inputs.
Use distinct `--output` directories to retain previous runs.

## Remaining scientific work

The reported risks are conditional on the extracted matrices, delivered waveforms and leakage-readout assumptions. The nominal extraction did not pass the mesh/order convergence checks, and exterior-domain convergence has not been tested. The driven-gate refinements do not resolve those electromagnetic uncertainties. Extending the result beyond one joint insertion also requires validating how later coherent gates act on leaked population.
The earlier repository's physics results are outside the authorized reuse scope.

`doctor` finds Palace through PATH or `PALACE_BIN`. E2 located the existing
Spack Palace 0.16.0 build (`869ee5c`) and used it without rebuilding. Its exact
path and binary hash are in the E2 evidence. Qiskit Dynamics was not installed
in the QEC venv; QuTiP was.
The BB8 builder and both decoders were qualified with NumPy 1.26.4 in this
environment despite the historical record using 2.3.3; no dependency upgrade was needed.

## Responsibilities

### Reproduce Part 3 in the physical environment

```bash
.venv-physics/bin/python scripts/run_e3_geometry.py --run-id E3_my_reproduction
```

This registers a new run, independently builds and audits all four spacings twice,
and runs eight Palace configuration checks. Use a new run ID each time.
Part 4's bounded investigation is recorded separately. Its numerical-admission
gates failed. The single p=3 pilot and later explicitly authorized adaptive
investigation are documented and finished; no refinement is running. The current
boundary-target review is required before defining another domain test, with
the original numerical failures preserved.
Public reference checkouts are ignored under `external/`; source revisions,
licenses, data queries and used-file hashes are versioned under `data/`.
`environment/requirements-physics.txt` freezes the isolated Python dependencies.
No dependency changes were made in the QEC venv.

### Research roles

- **Dan Fiumara:** spacing electrostatics and four-island capacitance matrices at 80, 120 and 160 µm.
- **William Aguilar Calvo:** driven gate modeling, integration into the BB8 circuit and comparisons of decoded logical failure.

## Version control

Git tracks source, tests, documentation and reproducible configuration.
Generated results, environments, caches, `.env` files and local editor settings
are excluded. Keep input configurations outside `results/`.

```bash
git status
git diff
git add <specific-files>
git diff --cached
git commit -m "Describe the change"
git log --oneline
```

Remote repository: https://github.com/thewill-i-am/qldpc_codes

`main` contains the final report, both presentations and the compact recalibration evidence. See the [deliverables index](FINAL_DELIVERABLES.md) for current and archived editions.
