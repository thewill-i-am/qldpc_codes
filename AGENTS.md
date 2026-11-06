# Project Working Instructions

## Language and scope

- Write documentation, experiment notes, plot labels and project-facing text in English.
- The only code in scope is **BB [[8,2,2]]**, in its equivalent 2×2 toric realization.
- Do not add larger-code reproduction or cross-code generalization as a requirement.
- The larger-code benchmark requirement of the original progress-check PDF was
  explicitly removed by the owner on November 6, 2026.
- Follow `PROJECT_PLAN.md`; Part 1 is detailed in `docs/PART_1_BB8_BASELINE.md`.

## Evidence and reuse

- Distinguish proposals, imported artifacts, read-only audits, local rebuilds,
  new sampling runs and validated scientific conclusions.
- Use the corrected historical BB8 baseline, not its superseded predecessor.
- Preserve historical bytes and hashes if importing evidence. Record source
  repository, run ID, source commit, source modifications and tool versions.
- Treat the earlier repository as read-only unless the owner requests changes there.
- Reuse from that repository is limited to the corrected BB8 software baseline
  already preserved under `reference/bb8-baseline/`. Do not import further
  geometry, EM, dynamics, embedding, repair or other project material unless the
  owner explicitly expands this scope.
- Historical physics checks do not automatically validate a new hardware model,
  channel or logical-risk claim.

## Research controls

- Hold code, schedule, baseline noise and primary BP+OSD settings fixed within a comparison.
- Validate physics-derived channel reductions before scientific QEC injection.
- Compare correlated faults with an independent matched-marginal control.
- Record failure counts, sample sizes, seeds, stopping rules and 95% uncertainty.
- Convert coupling to spacing only after validating the geometry–coupling mapping.
- Retain failed checks and unresolved crossovers; do not describe numerical
  consistency as hardware calibration or full physical-to-logical validation.

## Environment and Git

- Use `/home/aguilw/quantum-metal/.venv/` and verify compatibility before changing
  shared dependencies. The historical builder used a different NumPy version.
- Keep reproducible configurations and provenance records versioned; keep large
  generated outputs under ignored `results/` directories.
- Commit or push only when requested. Do not infer author identity or change Git
  configuration without explicit instructions.
