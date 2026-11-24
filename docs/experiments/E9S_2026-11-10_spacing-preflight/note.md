# E9S S0 — Spacing-study analytic preflight

Status: **PASS_REGISTRATION_AND_ANALYTIC_GEOMETRY_ONLY**.

[Prospective protocol](../../PART_9_PHYSICAL_SPACING_STUDY.md); [registered configuration](registration.json); [source/geometry/readiness results](preflight.json); [environment and worktree](environment.json).

| Signal row-edge spacing (um) | Interrow ground strip (um) | Y clearance-to-chip margin (um) | Analytic geometry |
|---|---|---|---|
| 80 | 20 | 1010 | PASS |
| 100 | 40 | 1000 | PASS |
| 120 | 60 | 990 | PASS |
| 160 | 100 | 970 | PASS |

The chip remains 2920 x 3000 um, intended gaps 20 um and tip overlaps 30 um. All ten inverse-C derivatives are conditioning diagnostics, not decoded-risk sensitivities.

The existing nominal gate fails the overlap and average/worst leakage aspirations. A spacing-aware layered mesh adapter, downstream EM-precision response and measured host/resource registration remain open. PDE admission is false.

No mesh, PDE, dynamics or sampling jobs were run. No C(distance) series or acceptable spacing is established; all distance decisions remain null.
