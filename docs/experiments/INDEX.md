# Experiment Registry

| Run | Scope | Status | Checks | Evidence |
|---|---|---|---|---|
| `P1_2026-11-06_bb8-baseline-reproduction` | Local BB8 software baseline reproduction | COMPLETE / G1 PASS | 13 PASS, 0 FAIL, 0 NOT RUN | [Report](P1_2026-11-06_bb8-baseline-reproduction/note.md), [checks](P1_2026-11-06_bb8-baseline-reproduction/checks.csv), [metrics](P1_2026-11-06_bb8-baseline-reproduction/metrics.csv). |
| E2 public-source/data investigation and bounded pilots | Local physical realization and solver compatibility | READY_FOR_GEOMETRY only | Original GUI-import failure retained; corrected exports/solves PASS; exchange target FAIL; EM/gate/channel validation NOT RUN | [Report](E2_physical_realization/note.md), [smoke records](E2_physical_realization/smoke_tests.json), [diagnostics](E2_physical_realization/electrical_diagnostics.json). |

The historical imported record under `reference/bb8-baseline/record/` is source
evidence, not a newly executed local run. This registry lists local executions.
Software-baseline completion does not advance physical-model or channel-validation gates.
