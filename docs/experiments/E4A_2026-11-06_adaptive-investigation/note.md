# E4A — Source-Guided Adaptive Investigation after p=3

**Exit: METHOD_OR_MODEL_REVIEW. Numerical progress: PROGRESS_BUT_BLOCKED.**
**G4 remains NOT PASSED; every original FAIL and the blocked spacing contrast are preserved.**

Three cycles and three new Palace configurations were executed, below the
four-cycle/ten-configuration ceilings. A structural boundary-target ambiguity
now needs review before another domain experiment. No hardware redesign,
geometry fitting, matrix correction, CZ optimization or QEC sampling occurred.

## 1. Activation, scope and cumulative budget

The existing p=3 run was verified complete, its input/output hashes matched,
and no Palace process was active before successor work. Its full-matrix run
used the fixed 95,066-tetrahedron mesh, H1 p=3 with **464,987 DoF** and linear
geometry order 1. X0 capacitance was 113.8779 fF. It improved agreement/cost
against one finite p=2 comparator but still differed by 93.393 kHz in the
conditional interaction diagnostic; that is an observed difference, not a
certified true-error bound. The prior G4 mesh/order and domain gates still failed.

`configs/e4_adaptive.json` was registered before new solves. The original
2700-second active-work allowance was **not reset**:

- Original E4 cases and local analyses: 974.151 s.
- Completed p=3 interval, conservatively including post-registration work: 140.894 s.
- Directed source capture: 3.854 s.
- Successor registration therefore started with 1581.102 s remaining, including
  a protected 180 s finalization reserve.
- After all executed cases and analysis versions, about **992.5 s remained before
  finalization**, including that reserve. Resource exhaustion was not the exit reason.

Limits remained one heavy case at a time, one solver thread, 8 GiB address space,
600 s/configuration, 500 MiB/case, 2 GiB total, 150k mesh vertices and 500k tets.
A stricter prospective 800k H1-DoF guard was added. Source inspection established
that Palace's `MaxSize` is checked **after** a solve; it is not a hard pre-allocation
limit. A finite per-case process-group guard recorded driver/child resources and
stopped excessive reported growth. No resident supervisor or new solver was installed.

## 2. What G4 measures and what remains separate

The diagnostic reported in kHz is

```text
lambda_ij/(2*pi) = (E_11 - E_10 - E_01 + E_00)/(2*h),
with the other two dressed computational labels fixed at zero.
```

It is a **ground-spectator-conditioned diagonal-energy contrast in the declared
static four-node Hamiltonian**. It is not capacitance, exchange g, a spectator-
independent global ZZ coefficient, a measured gate interaction or a fault probability.
The whole C matrix is inverted; EJ, flux, charge convention and CJ_total=0 remain
fixed. There are no floating quantum nodes to eliminate in this grounded motif,
and no junction capacitance was added twice. Maxwell Cii includes mutual loading;
it is not generally the branch capacitance to ground, which is the row sum.

The unchanged empirical G4 allocations over 60 ns are 0.005 rad mesh/order,
0.003 rad domain, 0.001 rad algebraic solver and 0.001 rad static truncation.
The mesh/order allocation corresponds to 13.263 kHz in lambda/(2*pi).
The original three-resolution, order, domain and conditional contrast requirements
were neither deleted nor reinterpreted into PASS by these new data.

| Error/uncertainty source | Current evidence and scope |
|---|---|
| Algebraic solution | Existing tighter-tolerance check passed. Not rerun without a new reason. |
| h/p discretization | Significant observed changes remain; one local AMR step and a reserved cross-order test provide new evidence below. |
| Geometric approximation | Straight-sided CAD and linear geometric representation remain fixed; native subdivision preserved vertices, material volumes and boundary areas. Real-film/edge-model fidelity is a different uncertainty. |
| Domain/boundary | Old padding changes also remeshed. In addition, physical enclosure versus artificial truncation is not consistently distinguished in the contract/gate. |
| Postprocessing | Variational reactions and energy coincide algebraically in the discrete system. Direct normal-field integration differs and is resolution-sensitive; the estimator difference is not demonstrated error of energy C. |
| Static-model truncation | Existing 4→5-level comparison passed its conditional diagnostic budget. This does not validate scheduled dynamics or the Hamiltonian assumptions. |
| Materials/terminations | Silicon permittivity, sheet-metal approximation, absent load interfaces and declared enclosure assumptions remain model uncertainties that refinement cannot remove. |

## 3. Directed primary-source review

Existing clones were inspected without resets: Palace **869ee5ced4850384410a7aeebc7c25f4c01be161**
(v0.16.0, matching the executable) and SQDMetal
**75a7d021eeba6b83602f6c2f0cf420a1731c3f22**, both Apache-2.0 and clean.
No HAL clone or architecture reconstruction was needed. URLs, retrieval status,
hashes, file references and licenses are retained in `registration.json`.
Full downloaded public text remains in ignored `external/evidence/e4_adaptive/`.

| Source | Method/evidence actually consulted | Concrete use and limitation |
|---|---|---|
| **R1 Palace v0.16.0**: local `docs/src/config/model.md`, `reference.md`, `examples/spheres.md`; `basesolver.cpp`, `errorindicator.cpp`, `errorestimator.cpp`, `postoperator.*`, config parser/schema | Refinement controls, energy C, flux recovery, all-source indicator aggregation, output formats and termination logic. The sphere benchmark uses curved geometry as well as field order. | Used native one-step AMR and exact output/schema controls. The already-valid sphere test was not repeated and is not transmon convergence evidence. |
| **R2 Sommers et al., arXiv:2511.01220v1**, PDF pp.3–8, Fig.3/Table II, capacitance section III.B (HTML III.2) | Matched geometries/materials across Palace, COMSOL and Ansys; AMR O2 capacitance study. Palace's final case has **71,442,078 DoF**; commercial cases have 77,464,079 and 148,051,912. Palace used Bunya HPC; the commercial workstation had approximately 760 GB RAM. Per-case Palace RAM/time is not supplied in that table. | Supports examining existing AMR rather than endless manual uniform refinement. We did not reproduce those HPC benchmarks or transfer their <0.3% inter-solver agreement to our geometry/equipment. |
| **R3 D’Angella et al., J. Mechanics 38, 60–76 (2022), DOI 10.1093/jom/ufac006** | Bibliographic metadata and abstract were accessible through OpenAlex. Publisher full-text/PDF returned 403; a repository endpoint showed a bot challenge and another returned 404. Full methods/figures were **not accessible/read**. | Abstract identifies weak-equilibrium reaction recovery versus differentiated-primal flux. This is methodological context only, not a validation of this implementation or the trimmed-mesh results. No access barrier was bypassed. |
| **R4 COMSOL 6.3 capacitor fringing-fields example**, Model Definition, Figs.2–4 and meshing instructions | Open-air sphere truncation; fixed element size while varying radius; zero-charge versus floating-potential examples. | Motivates separating boundary and remeshing sensitivity. Fixed mesh size does not preserve identical interior cells. Its averaging of different BCs was not adopted; our current grounded box is a different declared problem. No COMSOL execution was performed. |
| **R5 Martinis, npj Quantum Information 8, 26 (2022), DOI 10.1038/s41534-022-00530-6**, thickness correction/Figs.5–6, Eqs.15–25 and Methods/Eqs.96–101 | Thin-edge field singularities, finite-thickness surface energy corrections, conformal/surface-charge calculations for simplified geometries. Code/data are available from the author upon request, not obtained here. | Explains why edge resolution is a plausible mechanism and why EPR/surface loss has different accuracy demands from total C. No corner rounding, taper or thickness change was applied. |
| **R6 SesQ, arXiv:2603.28524v1**, Methods II.B–H, numerical comparisons and appendices | Surface integral method with multilayer Green functions, interface/edge refinement; semi-infinite layer/open-boundary assumptions. Reported workstation: 60-core Xeon and 384 GB. | Contingency review only. A public implementation/software license and compatibility with our finite grounded enclosure were not verified. No replacement solver, installation or cross-validation claim was made. |

The original sphere benchmark and the accepted independent P1/analytic checks
were retained, not rerun as though they could certify continuum transmon accuracy.
No issue was opened, installation upgraded or numerical symptom labeled a Palace bug.

## 4. Cycles and discriminating results

Each `cycle-0N.json` was written before its test and contains at most three rival
hypotheses, fixed variables, selected changes, decision rule and resource estimate.

### Cycle 1 — Obtain missing spatial evidence and test amplification

Rivals: localized thin-edge/interface discretization; static-spectrum amplification
of small matrix perturbations; an overlooked units/terminal/postprocessing defect.

One **output-only p=3 replay**, on the identical mesh and configuration apart
from output controls, saved the all-terminal indicator. Only the first terminal's
field was written, but the **indicator aggregates all four excitations**. Source
`ErrorIndicator::AddIndicator` forms the RMS of separately energy-normalized local
indicators; no adaptation to the easiest terminal alone was used.

All reported C entries matched the previous p=3 run exactly. The scalar indicator
norm reconstructed from saved cell values was 0.348747919. Of its squared weight:

- 76.87% lies within 10 µm of signal-conductor edges.
- **91.43% lies within 20 µm**, occupying only **0.086% of total volume**.
- A theta=0.1 Dörfler threshold predicts **112/95,066 marked tets**.

This is evidence of localized **recovery-indicator** concentration, not proof
that those cells dominate a particular mutual-C or lambda true error.

A saved-matrix sensitivity audit found cond(C)=**1.05752** at h8/p2. Symmetric
entry perturbations of 1e-18 and 5e-19 F gave consistent local derivatives
(maximum relative step discrepancy 2.34e-7). Full-matrix propagation predicts
the observed h8→h5 interaction movement closely: 48.31 versus 49.36 kHz for the
largest component. Corresponding domain-case linearization residuals are about
0.5–7.4 kHz against movements up to 200.9 kHz. This weakens ill-conditioned
matrix inversion as the main cause and supports amplification in the declared
conditional energy differences. No perturbed matrix was accepted as an EM result,
no symmetrization correction was applied and no statistical CI was inferred.

**Classification:** useful discriminating evidence. A parser initially rejected
MFEM's explicit H1_P1 nodal-coordinate block; the failure/source snapshot and a
conservative five-second budget charge were retained. A narrow parser correction
and regression test fixed it; only analysis was rerun, not the EM solve.

### Cycle 2 — One native localized AMR step

Based on cycle 1, execute one conforming AMR iteration at p=3, theta=0.1, fixed
CAD/materials/BCs. Rivals: localized refinement helps at modest cost; the recovery
indicator is insufficiently targeted to the interaction; closure makes it expensive.
The initial solve and final adapted solve both included all four excitations.

Native marking selected exactly **112 cells**, accounting for 10.05% of squared
indicator. Conforming closure nevertheless added **54,614 tetrahedra**, reaching
149,680 tets and **713,476 H1 DoF**. This directly measures the closure overhead;
marked-cell count alone was not a valid resource prediction.

The indicator norm decreased from 0.34875 to **0.31966** (about 8.3%). X0 C moved
from 113.8779 to **113.3354 fF**. Agreement in C with the saved fine p2 comparator
improved, but the maximum interaction disagreement with that comparator increased
from 93.39 to **133.50 kHz**. The AMR step itself changes the diagnostic by
**88.80 kHz / 0.03348 rad**, above the unchanged 0.005 rad allocation.

Native readback found preserved material and boundary attributes, unchanged old
vertices, material-volume change below 9e-16 mm³ and boundary-area change below
1.4e-17 mm². Geometry order remains 1 while field order remains 3. No metal
thickness, corner, gap or dielectric was changed.

**Classification:** useful field-indicator improvement and a measured cost
mechanism; required interaction precision remains unresolved. Neither the smaller
indicator nor closer C_X0 certifies continuous-solution accuracy. Worse agreement
with a finite comparator is also not proof of greater true error.

### Cycle 3 — Reserved independent cross-order confirmation

The confirmation was specified before cycle 2: solve p=2 on the **same final
adapted mesh**, with no additional refinement. It was not selected from whichever
result looked best. Saved-mesh continuation explicitly disables duplicate crack
and interface preprocessing; native geometry/material/boundary conservation passed.

This case has **217,755 H1 DoF**, the same 149,680 tets and X0 C=116.9952 fF.
The p2/p3 interaction difference on that shared mesh is **145.10 kHz / 0.05470 rad**.
This weakens the hypothesis that the adapted result already has sufficient
cross-order stability. The original coarse-grid p2/p3 difference was 199.10 kHz:
agreement improved, but remains above the required allocation.

**Classification:** stable-cross-order hypothesis weakened; confirmation complete.

## 5. Case table and resource outcome

`cases.csv` includes controlled change, h/p/DoF, domain, signed Maxwell entries,
conditional interaction, estimator discrepancies, memory/time, criterion and result.
The unchanged p=3 parent is included for comparison but is not counted as a new
configuration. Each configuration includes all its terminal solves/adaptation costs.

| New case | Field order | H1 DoF | Tets | Complete case time | Peak process-group RSS |
|---|---:|---:|---:|---:|---:|
| Spatial capture | 3 | 464,987 | 95,066 | 136.1 s | 2.57 GiB |
| One AMR step, including initial solve | 3 | 464,987→713,476 | 95,066→149,680 | 370.0 s | 4.00 GiB |
| Reserved confirmation | 2 | 217,755 | 149,680 | 68.1 s | 1.65 GiB |

Driver and child CPU/RSS records and 0.2-second sampled process-group-plus-driver
memory are retained; the largest simultaneous sampled total was about 4.08 GiB.
The old 600 s, 8 GiB and disk limits held. No case was classified as a resource
or PDE implementation failure. The parser failure was analysis-only. **26 tests
pass**, including only targeted native-readback and cumulative-budget regressions.

## 6. Controlled versus unresolved error

Demonstrated: discrete energy/reaction consistency; source-correct voltage and
terminal conventions; all-terminal indicator localization; native attribute and
geometry conservation; well-conditioned C; sensitivity amplification in the
declared spectrum; and large conformity-closure overhead.

Still plausible/unresolved: local edge resolution as the dominant error of each
small mutual interaction, residual mesh asymmetry, true boundary influence versus
remeshing, the physical adequacy of sheet geometry/materials/terminations, and
the true continuous-solution error. Observed h/p differences and estimator gaps
are not certified bounds. No Richardson fit or averaging of estimators was used.

The current model contains a finite **grounded enclosure** with an ideal ground
return, while the original G4 domain rule treats moving its walls as numerical
truncation. If those walls are physical, moving them changes the device. If they
are artificial, an open-boundary target and a controlled interior-discretization
comparison must be stated. Current records do not consistently distinguish these
interpretations. R4 does not resolve the ambiguity by averaging incompatible BCs.

**Separate methodological proposal — NOT APPLIED:** retain the declared nominal
finite grounded-box problem as the explicit physical hypothesis and label wall-size
changes as model sensitivity in a new prospective protocol. Require a new independent
confirmation under that explicitly defined target before any future success claim.
The original domain FAIL stays intact, and the mesh/order requirement also still
fails; this proposal cannot turn the current data into G4 PASS. No model parameter,
threshold or original protocol was changed in this task.

The proposed confirmatory test, **not executed or admitted as a new G4 gate**, is
an independently regenerated, geometry-equivalent nominal-box discretization
with the complete C matrix and conditional diagnostic compared against a
reference declared before that run. It must retain the existing mesh/order
phase allocation, verify terminal/material identity, and quantify remeshing
sensitivity at fixed walls. If the intended target is instead an open problem,
that requires a separately versioned boundary model and a matched-interior
truncation study. Neither interpretation authorizes approving the current failed
cross-order result.

## 7. Exit, evidence and one next action

Exit **METHOD_OR_MODEL_REVIEW**, with numerical progress but G4 blocked. Stop
after three cycles because the boundary-target interpretation needs resolution,
not because the four-cycle/ten-case quota must be filled or the computer is incapable.
No further solves, physical separation contrast or downstream QEC were launched.

**One prioritized next action:** review and approve the explicit boundary-target/G4
interpretation proposed above before another domain configuration is registered.

Reproduction entry points, using new IDs/directories:

```bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
.venv-physics/bin/python scripts/run_e4_adaptive.py register --run-id E4A_new
.venv-physics/bin/python scripts/run_e4_adaptive.py capture --run-id E4A_new
.venv-physics/bin/python scripts/analyze_e4_adaptive.py results/e4/E4A_new --with-sensitivity
```

Cycle 2/3 registrations must follow the recorded evidence/admission decisions;
they are not a command to launch all branches automatically. `registration.json`,
`cycle-*.json`, `analysis-*.json`, per-case configs/results/CSVs and `cases.csv`
are preserved here. `raw_inventory.json` identifies retained large fields/meshes.
The current analysis source is copied alongside the record; cycle-specific runner
snapshots are preserved per case. Analysis v2 reprocessed the same cycle-1 data
and reproduced its results exactly, without repeating its EM solve. `closure.json`
retains the unchanged original G4 evaluation hash and gate statuses.

## 8. Final delivery verification — November 6, 2026

- Adaptive export: all **58 manifest-listed compact files** and **105 raw files**
  matched their recorded SHA-256 hashes; registered inputs also matched.
- Parent experiments: the original E4 compact evidence, **361 raw records** and
  13 saved-data diagnostics passed verification; the p=3 pilot's **17 preserved
  files**, raw outputs, fixed mesh and single-execution record also passed.
- All **33 frozen BB8 baseline inputs** matched provenance. A comparison against
  HEAD confirmed unchanged tracked configurations, hardware contract, baseline,
  scripts/tests and E2/E3 experiment records.
- The final test command below returned **26 passed in 0.74 s**. The tracked
  working-tree whitespace check (`git diff --check`) passed.

```bash
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  /home/aguilw/quantum-metal/.venv/bin/python -m pytest -q
```

`review_addendum.json` records additional consulted Palace/MFEM source hashes,
source-access limitations and positive matrix energies for four trial-voltage
vectors in each successor case. These are matrix-algebra checks, not independent
field solutions or continuum-error certificates.

This report and the review addendum were authored after the sealed export and
are not entries in `EXPORT_MANIFEST.json`. The original manifest, raw inventory,
closure and failed G4 evaluation retain their recorded bytes. Final verification
required no further EM execution; the exit remains **METHOD_OR_MODEL_REVIEW**.
