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
| `VC_2026-11-08_frozen-controls` | Frozen-control numerical diagnosis, joint full-model composition loop and conditional local E6 reduction screen | 24 jobs; working full-map numerics PASS; confirmed control improvement; aspirations unmet; selected Pauli reduction FAIL; G6 NOT PASSED | [Report](VC_2026-11-08_frozen-controls/note.md), [checks](VC_2026-11-08_frozen-controls/numerical_checks.csv), [selected metrics](VC_2026-11-08_frozen-controls/selected_metrics.csv), [E6 counterexamples](VC_2026-11-08_frozen-controls/candidate_e6_review.json). |
| `ML_2026-11-09_coherent-memory-loop` | CP error decomposition, leakage checkpoints, targeted second-CZ trials, continuous repetitions and snapshot-memory models | Repeated numerics PASS; controls retained; absorbing models contradicted by return witnesses; snapshot ranks 64/128/256 FAIL; Pauli/polar BB8 context reductions FAIL | [Report](ML_2026-11-09_coherent-memory-loop/note.md), [numerics](ML_2026-11-09_coherent-memory-loop/repeated_numerical_checks.csv), [model failures](ML_2026-11-09_coherent-memory-loop/memory_model_review.json), [contexts](ML_2026-11-09_coherent-memory-loop/bb8_context_review.json). |
| `SC_2026-11-09_spectral-closure` | One spectral/operator-enriched successor per arm, using only unused ML-series resources | Full-state reconstruction FAIL; restricted BB8 endpoint predictions PASS, max 2.92e-5 and zero relative failures; broader local relative tests retain five failures; full G6 not declared passed | [Report](SC_2026-11-09_spectral-closure/note.md), [state failures](SC_2026-11-09_spectral-closure/model_checks.csv), [endpoint checks](SC_2026-11-09_spectral-closure/diagnostic_bb8_context_review.json), [restricted operators](SC_2026-11-09_spectral-closure/endpoint_surrogates.json). |
| `E6B_2026-11-09_readout-reset` | Four saved-state boundary cases; 48 readout and eight reset comparisons | Two absolute readout failures, 344 relative-contrast failures and four control-arm post-reset failures retained; reference checks and geometric reset-span closure pass | [Report](E6B_2026-11-09_readout-reset/note.md), [checks](E6B_2026-11-09_readout-reset/review.json). |
| `E6I_2026-11-09_reset-instruments` | Four reference-derived terminal quantum-data/readout/loss instruments | L4 absolute budget PASS; L5 smallest contrast-qualified cutoff; input-domain nonclosure blocks round reuse; full G6 open | [Report](E6I_2026-11-09_reset-instruments/note.md), [library](E6I_2026-11-09_reset-instruments/instrument_library.json), [precision](E6I_2026-11-09_reset-instruments/contrast_precision_review.json). |
| `E6R_2026-11-09_reset-transfer` | Shared reachable input domain and one new 40 ns driven reset/preparation pilot | Rank25 reference input bound PASS; pilot isometry PASS; corrected forecast 5.86 h exceeds 4 h allowance, so full two-block transfer NOT TESTED; operational controller failure retained | [Report](E6R_2026-11-09_reset-transfer/note.md), [cost closure](E6R_2026-11-09_reset-transfer/review.json), [domain checks](E6R_2026-11-09_reset-transfer/input_domain_checks.csv). |
| `E6R2_2026-11-09_reset-transfer-8h` | Owner-authorized eight-hour attempt with corrected admission | Two full-arm L9 references complete; L11 reaches 9000 s/job limit; partial execution retained | [Report](E6R2_2026-11-09_reset-transfer-8h/note.md), [closure](E6R2_2026-11-09_reset-transfer-8h/closure.json). |
| `E6R3_2026-11-09_exact-control-recovery` | Exact no-parasitic pair factorization and full-arm retry within the same owner total | Two-motif transfer PASS; recommended rank20/L5 working contrast bound 3.07e-5 versus 8e-5, zero relative failures; cumulative 6.19 h/8 h; full G6 open | [Report](E6R3_2026-11-09_exact-control-recovery/note.md), [stricter input audit](E6R3_2026-11-09_exact-control-recovery/domain_budget_note.md), [recommended library](E6R3_2026-11-09_exact-control-recovery/domain_budget_instrument_library.json). |
| `E6W_2026-11-10_scheduled-window` | First registered scheduled-window attempt | Numerical cancellation in unitary coordinate-codec construction trips guard before any process admission; failure retained | [Report](E6W_2026-11-10_scheduled-window/note.md), [closure](E6W_2026-11-10_scheduled-window/closure.json). |
| `E6W2_2026-11-10_stable-window` | Stable same-convention codec; six saved processes and twelve real-schedule contexts | Conditional local-flag algebra PASS, zero numerical/relative failures; matched pair controls pass; population/full-state failures and leakage-hypothesis sensitivity up to 1.978e-3 retained | [Report](E6W2_2026-11-10_stable-window/note.md), [follow-up](E6W2_2026-11-10_stable-window/window_followup_review.json), [conditional library](E6W2_2026-11-10_stable-window/window_process_library.json). |
| `E7P_2026-11-10_coherent-flag-pilot` | Frozen exhaustive decoder tables and independent full-record integration gate | Baseline/decoder gates PASS; physical gate detects a cross-sector record-identity error in E6W reference; large cohort not admitted; failure preserved | [Report](E7P_2026-11-10_coherent-flag-pilot/note.md), [review](E7P_2026-11-10_coherent-flag-pilot/review.json). |
| `E7R_2026-11-10_record-aligned-pilot` | Independent corrected Heisenberg references, all twelve pilots and fixed 5000/50000-shot stages | Scoped G7 PASS; 52 arms and 2.6M decoded shots, no discarded flags; exact finite-model rates certified; Monte Carlo correlation contrasts unresolved; 167.78 s cumulative | [Report](E7R_2026-11-10_record-aligned-pilot/note.md), [logical rates](E7R_2026-11-10_record-aligned-pilot/logical_rates.csv), [corrected window](E7R_2026-11-10_record-aligned-pilot/corrected_window_review.json), [recovery](E7R_2026-11-10_record-aligned-pilot/record_correction_note.md). |
| `E7C_2026-11-10_closure-audit` | All-sector coherent-state/operator stress, internal-wire renaming and convex-channel audit | PASS: 384 sector states, 192 operators, 336 mixture points, 8 complete midpoint distributions and 196608 diagnostic records; original E7R cohort unchanged; s is not physical coupling | [Report](E7C_2026-11-10_closure-audit/note.md), [sector checks](E7C_2026-11-10_closure-audit/sector_checks.csv), [mixtures](E7C_2026-11-10_closure-audit/mixture_checks.csv), [diagnostic counts](E7C_2026-11-10_closure-audit/diagnostic_sampling.csv). |
| `E8A_2026-11-10_fixed-control-coupling` | Five fixed-control Hamiltonian coefficient scales; nine new full-H references and six reused endpoint configurations | PASS: 360 conditional rates recomputed, 120 numerical checks, no registered factor-two point; ratios 0.9910--1.0216 to each curve's zero counterpart; no spacing inference | [Report](E8A_2026-11-10_fixed-control-coupling/note.md), [risk grid](E8A_2026-11-10_fixed-control-coupling/logical_risk_grid.csv), [numerics](E8A_2026-11-10_fixed-control-coupling/numerical_checks.csv), [fixed-control audit](E8A_2026-11-10_fixed-control-coupling/FOLLOWUP_REVIEW.json). |
| `E8D_2026-11-10_frozen-decoder-comparison` | First exhaustive native LSD input attempt | Invalid-input/domain limitation before any performance conclusion; converter/DEM have rank15, so odd detector words are not actual inputs; failure retained | [Report](E8D_2026-11-10_frozen-decoder-comparison/note.md), [diagnostic](E8D_2026-11-10_frozen-decoder-comparison/domain_failure_registration.json). |
| `E8V_2026-11-10_reachable-decoder-comparison` | Frozen decoder evaluation on all valid sixteen-bit inputs, paired cohorts and exact conditional grid | PASS: same 2.6M records, 52 paired arms, no resolved simultaneous-band advantage or Holm rejection; tiny exact differences; no rows/shots removed or new physics | [Report](E8V_2026-11-10_reachable-decoder-comparison/note.md), [paired counts](E8V_2026-11-10_reachable-decoder-comparison/paired_counts.csv), [domain certificate](E8V_2026-11-10_reachable-decoder-comparison/decoder_domain_note.md), [grid](E8V_2026-11-10_reachable-decoder-comparison/exact_decoder_grid.csv). |
| `E9S_2026-11-10_spacing-preflight` | Prospective physical-spacing registration and analytic-only source/geometry/conditioning audit | S0 PASS only: four fixed-chip polygon candidates; no mesh/PDE/propagation/shots; nominal gate aspirations FAIL; C(distance), numerical precision and spacing remain open; 137 software tests PASS | [Report](E9S_2026-11-10_spacing-preflight/note.md), [registration](E9S_2026-11-10_spacing-preflight/registration.json), [preflight](E9S_2026-11-10_spacing-preflight/preflight.json), [next-stage readiness](../reviews/E9S_2026-11-10_spacing-readiness/README.md). |

## Historical saved-evidence reviews

November 24 [Campaign II](BB8_2026-11-24_leakage-transport/README.md): anchored
leakage transport and independent readout hypotheses, full archived h12 tail,
bounded recalibration, and prospective pipeline diagnostics.

November 24 [pre-EM campaign](BB8_2026-11-24_pre-em-campaign/README.md): archive
replay, nominal pipeline and handoff, bounded same-geometry driven sensitivity,
independent audit and Di Bella v1 comparison. No new spatial EM matrices.

Final synthesis: [Part 9 report/presentation package](../final/BB8_FINAL_2026-11-10/README.md)
and [delivery verification](../PART_9_FINAL_REPORT.md). This is a report-only
artifact build, not another physical/sampling experiment. Source/output seals,
independent compact-count inference and a separate-directory canonical rebuild
pass. Geometry-to-coupling transfer and safe spacing remain NOT ESTABLISHED.

Latest decoder review: [Navnil paired BP+OSD/BP+LSD comparison](../reviews/NAVNIL_E8_DECODERS_2026-11-10/README.md).
The secondary analysis preserves primary data/priors and certifies the reachable
native input domain. No statistically resolved superiority is claimed.

Latest E8 review: [Navnil first coefficient-risk grid](../reviews/NAVNIL_E8_2026-11-10/README.md).
The registered finite-model grid passes with fixed controls and decoder; absent
factor-two points and sub-floor contrasts remain explicit. Geometry-to-spacing
interpretation and unconditional hardware calibration are not established.

Latest E7 review: [Navnil complete-record integration and decoded sampling](../reviews/NAVNIL_E7_2026-11-10/README.md).
The original E6W2 quantitative detector/CQ predictions are superseded by semantic
record-index alignment in E7R; physical process/Choi/marginal artifacts are unchanged.
All pilots and fixed sampling stages pass for the conditional single-window scope.

Preceding E6 review (record numbers superseded): [Navnil scheduled-window loop](../reviews/NAVNIL_E6_WINDOW_2026-11-10/README.md).
The conditional observable interface and preparation-specific linear CPTP
matched control pass. Leakage-response sensitivity exceeds the absolute budget;
full-state and population-only failures remain. No unconditional hardware G6
or decoded-QEC conclusion is made.

Preceding E6 review: [Navnil completed two-motif transfer loop](../reviews/NAVNIL_E6_TRANSFER_2026-11-09/README.md).
Time/basis comparisons and declared two-record/coherent-data transfer pass;
rank20/L5 delivery respects both aggregate and initial input-component targets.
The loop stays within one cumulative eight-hour allowance; earlier resource
and interrupted-analysis records remain preserved. Full G6 remains open.

Preceding E6 review: [Navnil boundary/instrument follow-up](../reviews/NAVNIL_E6_2026-11-09/README.md).
Five-level reference-derived terminal instruments meet the declared contrast
precision rule; original-input-domain nonclosure blocks arbitrary round reuse.
Full G6 remains open. Prepared for review; reviewer response pending.

Preceding dynamics/E6 review: [Navnil memory and endpoint-validity follow-up](../reviews/NAVNIL_ML_SC_2026-11-09/README.md).
Continuous references pass; reduced full-state models fail; spectral endpoint
predictions meet the predeclared BB8 output criteria in a restricted range.
Reviewer response pending.

Preceding dynamics/E6 review: [Navnil validation and reduction follow-up](../reviews/NAVNIL_VC_2026-11-08/README.md).
Numerical failures are resolved for the new scoped reference, joint controls
improve, and the local Pauli reduction is rejected. Reviewer response pending.

Preceding Part 5 review: [Navnil calibration follow-up](../reviews/NAVNIL_PC_2026-11-08/README.md),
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
