# Experiment Registry

| Run | Scope | Status | Checks | Evidence |
|---|---|---|---|---|
| `P1_2026-11-06_bb8-baseline-reproduction` | Local BB8 software baseline reproduction | COMPLETE / G1 PASS | 13 PASS, 0 FAIL, 0 NOT RUN | [Report](P1_2026-11-06_bb8-baseline-reproduction/note.md), [checks](P1_2026-11-06_bb8-baseline-reproduction/checks.csv), [metrics](P1_2026-11-06_bb8-baseline-reproduction/metrics.csv). |
| E2 public-source/data investigation and bounded pilots | Local physical realization and solver compatibility | READY_FOR_GEOMETRY only | Original GUI-import failure retained; corrected exports/solves PASS; exchange target FAIL; EM/gate/channel validation NOT RUN | [Report](E2_physical_realization/note.md), [smoke records](E2_physical_realization/smoke_tests.json), [diagnostics](E2_physical_realization/electrical_diagnostics.json). |
| `E3_2026-11-06_deterministic-motif` | Deterministic local geometry at 100/80/120/160 µm, two fresh builds each | COMPLETE / local G3 PASS | 552 PASS / 0 FAIL / 0 NOT RUN for E3; EM and gate validation NOT RUN | [Report](E3_2026-11-06_deterministic-motif/note.md), [checks](E3_2026-11-06_deterministic-motif/checks.csv), [metrics](E3_2026-11-06_deterministic-motif/metrics.csv), [E4 handoff](E3_2026-11-06_deterministic-motif/e4_handoff.json). |
| `E4_2026-11-06_bounded-convergence` | Independent P1 diagnosis, 3 mesh resolutions, 2 FEM orders and 6 padding cases | Investigation finished; G4 NOT PASSED | 13 solver cases PASS; independent P1 / linear solver / static basis PASS; mesh/order and domain FAIL; spacing contrast NOT RUN | [Report](E4_2026-11-06_bounded-convergence/note.md), [evaluation](E4_2026-11-06_bounded-convergence/evaluation.json), [matrices](E4_2026-11-06_bounded-convergence/matrix_metrics.csv). |
| `E4P3_2026-11-06_fixed-mesh-pilot` | One p=3 solve on the fixed 12 µm mesh | Pilot PASS; method candidate only; G4 NOT PASSED | Frozen inputs and basic matrix checks PASS; lower cost/better agreement versus finest p=2 comparator; phase disagreement remains above allocation; stopped after one solve | [Report](E4P3_2026-11-06_fixed-mesh-pilot/note.md), [result](E4P3_2026-11-06_fixed-mesh-pilot/result.json). |
| `E4A_2026-11-06_adaptive-investigation` | Three source-guided cycles: spatial capture, one local AMR step, reserved p=2 confirmation | METHOD_OR_MODEL_REVIEW; numerical progress but G4 NOT PASSED | All 3 solver configurations complete; attribute/geometry conservation PASS; interaction stability still fails; cumulative budget preserved | [Integrated report](E4A_2026-11-06_adaptive-investigation/note.md), [cases](E4A_2026-11-06_adaptive-investigation/cases.csv), [closure](E4A_2026-11-06_adaptive-investigation/closure.json). |
| `GG_2026-11-06_layered-geometry` | Implement owner-selected silicon/glass/top-ground geometry with bare substrate in vacuum | GEOMETRY_AUDITED_CONFIG_ACCEPTED; EM NOT RUN | 74 mesh checks PASS; corrected configuration accepted; first schema failure retained; both generated meshes byte-identical | [Report](GG_2026-11-06_layered-geometry/note.md), [geometry view](GG_2026-11-06_layered-geometry/geometry.png), [closure](GG_2026-11-06_layered-geometry/closure.json). |
| `GEM_2026-11-06_glass-pilot` | One p2 four-terminal extraction on the accepted layered mesh | RESOURCE_LIMIT; full matrix NOT PRODUCED | Mesh/setup succeeded; 3 primary solves converged in 31 iterations each; 600 s timeout during third error-estimation cycle; fourth terminal NOT RUN | [Report](GEM_2026-11-06_glass-pilot/note.md), [progress](GEM_2026-11-06_glass-pilot/terminal_progress.csv), [result](GEM_2026-11-06_glass-pilot/result.json). |
| `GEM_2026-11-06_glass-1h` | Owner-authorized 3600 s retry, same mesh/physics/numerics | Extraction and algebraic checks PASS; G4 NOT ESTABLISHED | Completed in 1066.224 s; four solves at 31 iterations each; full C exported; 10 checks PASS; direct-flux self discrepancy about 18.7% | [Report](GEM_2026-11-06_glass-1h/note.md), [matrix](GEM_2026-11-06_glass-1h/postpro/terminal-C.csv), [result](GEM_2026-11-06_glass-1h/result.json). |
| `GC_2026-11-06_glass-convergence` | Estimator control, tighter tolerance, three h levels, vertical refinement and finest-mesh p1/p2 | PROGRESS_BUT_BLOCKED; G4 NOT ESTABLISHED | Six new solver configurations complete; linear/static basis PASS; phase allocation met but h-trend FAIL; domain cases deferred; no certified error claim | [Report](GC_2026-11-06_glass-convergence/note.md), [comparisons](GC_2026-11-06_glass-convergence/comparisons.csv), [evaluation](GC_2026-11-06_glass-convergence/evaluation-01.json). |

The historical imported record under `reference/bb8-baseline/record/` is source
evidence, not a newly executed local run. This registry lists local executions.
Software-baseline completion does not advance physical-model or channel-validation gates.

## Part 5 Hamiltonian and dynamics

| Run | Scope | Status | Evidence |
|---|---|---|---|
| `E5_2026-11-08_nominal-dynamics` | First registered implementation attempt | File-handling FAIL after static/control selection; preserved source/logs | [Failure note](E5_2026-11-08_nominal-dynamics/note.md). |
| `E5_2026-11-08_nominal-dynamics-02` | Full charge Hamiltonian, finite pulses, dynamic spectators, two-CNOT schedule, numerical comparisons | 36 cases completed; G5 numerical checks partly FAIL; tested gate functionality FAIL; no E6/QEC | [Report](E5_2026-11-08_nominal-dynamics-02/note.md), [cases](E5_2026-11-08_nominal-dynamics-02/cases.csv), [summary](E5_2026-11-08_nominal-dynamics-02/summary.json). |
| `PC_2026-11-08_autonomous-calibration` | Autonomous microwave/CZ/CNOT calibration, composition feedback, two shared-control four-mode arms and measured process parallelism | Substantial improvement; stopped at 240 jobs; isolated aspirations/selected numerics PASS; full aspirations/time/isometry FAIL; full basis NOT RUN | [Report](PC_2026-11-08_autonomous-calibration/note.md), [trial history](PC_2026-11-08_autonomous-calibration/calibration_history.csv), [selected controls](PC_2026-11-08_autonomous-calibration/selected_controls.json), [benchmarks](PC_2026-11-08_autonomous-calibration/parallel_benchmarks.csv). |

## Historical saved-evidence reviews

Latest Part 5 review: [Navnil calibration follow-up](../reviews/NAVNIL_PC_2026-11-08/README.md),
covering the autonomous 240-job campaign, selected controls, full-map improvements,
composition regressions, numerical failures and questions for the next experiment.
Prepared for review; reviewer response pending.

Initial Part 5 review: [Navnil packet](../reviews/NAVNIL_E5_2026-11-08/README.md),
including complete assumptions, all 36 case results, 30 numerical comparisons,
control-selection trials and the proposed practical next experiment. Prepared
for review only; no new simulation, criterion change or reviewer endorsement.

The separate [exact-h12 glass p3 admission check](GP3_2026-11-06_exact-h12-admission/note.md)
is **BLOCKED_RESOURCE_ADMISSION**: 2,269,540 H1 DoF versus the existing 800,000
ceiling. Zero p3 field extractions were launched; p2/p3 comparisons remain NOT RUN.

| Review | Scope | Status | Evidence |
|---|---|---|---|
| `E4R_2026-11-06_precision-and-sensitivity` | G4 budget provenance, signed capacitance-entry attribution and compact boundary/method brief | File review complete; expert response pending; G4 NOT PASSED; zero new EM/spectrum executions | [Review packet](../reviews/E4R_2026-11-06_precision-and-sensitivity/README.md), [contribution tables](../reviews/E4R_2026-11-06_precision-and-sensitivity/evidence/attribution.md). |
