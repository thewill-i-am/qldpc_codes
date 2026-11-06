# Experiment Record: `00_2026-09-30-bb8-toric-baseline-correction`

## 1. Identity and Registration

| Field | Value |
|---|---|
| Run ID | `00_2026-09-30-bb8-toric-baseline-correction` |
| Phase | 0 |
| Date | 2026-09-30 |
| Status | `COMPLETE` |
| Design registered before confirmatory run | `YES` |
| Parent run | `00_2026-09-29-bb8-toric-schedule-final` |
| Question | Does the corrected toric transfer provide a traceable and reproducible BB8 Phase 0 software baseline? |

## 2. Design and Frozen Variables

- Primary comparison: two seeded repeats of the X-basis, three-round SI1000 memory experiment decoded by BP+OSD.
- Controls: BP+LSD is a secondary robustness arm; generic depolarizing noise is descriptive only.
- Code/Tanner graph: BB orders `(2,2)`, `A=1+x`, `B=1+y`, `[[8,2,2]]`, 32 Tanner edges.
- Syndrome circuit: four concurrent CNOT layers in the transferred Tomita-Svore ordering.
- Hardware and timing: `analysis_plan.json` freezes a scoped simulation contract and forbids treating it as measured BB8 hardware.
- Sampling: fixed 20,000 shots per seed, two seeds per arm, with two-sided 95% Wilson intervals.

## 3. Inputs and Provenance

The source commit and SHA-256 values are in `metadata.json`. The retained qualification artifacts will contain the code, circuit, schedule, timing, hardware, noise, decoder, fault-mechanism, and manifest records.

## 4. Commands and Environment

`commands.log` retains the qualification, independent rebuild, schedule audit,
sampling, source-hash, compilation, whitespace, and record-validation commands.
Each substantive command has retained stdout/stderr and exit-code evidence.

## 5. Validation Checks

All twelve preregistered checks are `PASS`; there are zero `FAIL` and zero
`NOT RUN` checks. The independent GF(2) certificate derives `k=2`, exact Pauli
distance 2, and eight minimum-weight logical Paulis. The schedule contains all
32 Tanner interactions in four disjoint eight-pair layers. All 24 direct Pauli
syndrome checks pass. Each memory basis retains 2,272 SI1000 mechanisms across
reset, readout, 1Q, 2Q, idle, and measurement/reset-waiting categories, with no
detector-free logical mechanism. The retained independent artifact tree is
byte-identical to the confirmatory tree.

## 6. Results

| Arm | Seed | Failures/shots | Estimate | 95% Wilson interval |
|---|---:|---:|---:|---:|
| SI1000 BP+OSD | 71101 | 1601/20000 | 0.08005 | [0.07637, 0.08389] |
| SI1000 BP+OSD | 71102 | 1548/20000 | 0.07740 | [0.07378, 0.08119] |
| SI1000 BP+LSD | 72101 | 1507/20000 | 0.07535 | [0.07177, 0.07909] |
| SI1000 BP+LSD | 72102 | 1577/20000 | 0.07885 | [0.07520, 0.08267] |
| Depolarizing BP+OSD | 73101 | 488/20000 | 0.02440 | [0.02235, 0.02663] |
| Depolarizing BP+OSD | 73102 | 479/20000 | 0.02395 | [0.02192, 0.02616] |

The seeded-repeat absolute differences are 0.00265, 0.00350, and 0.00045,
respectively, below the preregistered 0.01 tolerance. These comparisons are
reproducibility checks, not tests that the decoders or noise models are
statistically equivalent.

## 7. Deviations and Failures

This corrective run supersedes the completeness claim of its parent without
altering or deleting the parent's artifacts. No deviation from the registered
seeds, sample counts, stopping rule, source hashes, or gates occurred.

## 8. Interpretation

The result qualifies only the Phase 0 software workflow baseline. The 165 ns
round timing is a Tomita-Svore simulation setting, not a BB8 measurement.
SI1000 probabilities are not derived from that timing. HAL tiers remain abstract
and are not converted to Song dimensions. Therefore this result cannot establish
a physical BB8 implementation, physical-to-logical causality, layout malignancy,
or repair benefit. Phase 1 may be rerun under this schedule; Phase 2 remains
blocked on the physical translation fields listed in `hardware-stack.json`.

## 9. Artifact Links

- `analysis_plan.json`
- `metadata.json`
- `checks.csv`
- `metrics.csv`
- `commands.log`
- `environment.txt`
- `qualification/`
- `independent-rebuild/qualification/`
- `rebuild-comparison.txt`
- `schedule-audit.json`
- `confirmation.json`
- `sampling-metrics.csv`
- `validation.log`
