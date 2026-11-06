# Part 1 — Reuse and Reproduce the Corrected BB8 Baseline

**Branch:** `research/part-1-bb8-baseline`

**Code scope:** BB [[8,2,2]] only.

**Review date:** November 6, 2026.

**Current status: COMPLETE — local software-baseline gate G1 passed.**
The initial discovery/audit below was followed by snapshot adoption, two fresh
local builds and six fresh 20,000-shot repeats. See
[the completed reproduction record](experiments/P1_2026-11-06_bb8-baseline-reproduction/note.md).

## 1. Purpose and completion boundary

Part 1 means **E1, the BB8 QEC baseline**, in this project's hierarchy. It does
not mean the earlier repository's “Phase 1” embedding-generation study.

The goal is to preserve and reuse the earlier corrected baseline, qualify its
local environment, and reproduce it here. The owner's BB8-only scope removes the
larger-code benchmark requirement from the original progress-check PDF. No
other code instance is required to complete this part or the project.

## 2. Exact reference and provenance

Source repository on Windows:

```text
C:\Users\aguilw\Documents\GitHub\Physical_Root_Cause_Mapping_and_Malignancy_Aware_Repair_of_Superconducting_qLDPC_Layouts
```

Its WSL path starts with `/mnt/c/Users/aguilw/Documents/GitHub/` and the same
directory name. All paths below are relative to that repository unless stated
otherwise.

| Field | Value |
|---|---|
| Canonical corrected run | `results/00_2026-09-30-bb8-toric-baseline-correction/` |
| Registered historical source commit | `1542b999eb47203f1b10141d7a94e0c83e3c7793` |
| Repository HEAD at inspection | `c13586ce9883da7ec9b77519c01a2099c606264d` |
| Source worktree at inspection | Modified/untracked files present; source repository left unchanged. |
| Qualification manifest SHA-256 | `f34a29a245f0443d6e660e12a584384cde728925900ad7f43f7be857305847ec` |
| Historical record status | `COMPLETE`, 12 PASS / 0 FAIL / 0 NOT RUN. |

The historical source record itself reports a dirty worktree, so the commit ID
alone is insufficient provenance. Preserve its recorded source hashes.

### Records to use

- `docs/experiments/06_2026-09-29_bb8-toric-schedule.md` identifies the corrected
  successor and explicitly supersedes its predecessor's completeness claim.
- Corrected run: `note.md`, `metadata.json`, `analysis_plan.json`, `checks.csv`,
  `metrics.csv`, `sampling-metrics.csv`, `confirmation.json`, `commands.log`,
  `environment.txt`, validation logs and retained exit codes.
- Corrected run: `qualification/` and `independent-rebuild/qualification/`.
- Source: `scripts/qualify_bb8_toric_schedule.py`,
  `scripts/run_phase0_confirmation.py`, `scripts/audit_phase0_schedule.py`.

### Records not to adopt as the baseline

`00_2026-09-29-bb8-toric-schedule-final` was superseded after audit found
incomplete SI1000 location coverage and missing retained provenance/rebuild
evidence. Older edge-coloring experiments are not the corrected four-layer
baseline. The historical September 27 audit describes an earlier larger-code
state and does not override the September 30 BB8 correction.

## 3. What is reusable

### 3.1. Code, shared IDs and logical operators

The reference has `A=1+x`, `B=1+y`, orders `(2,2)` and checks identical to this
project's `bb8()`. No data-column permutation is needed for matrix adoption.

- Data: q0–q7 = h00, h01, h10, h11, v00, v01, v10, v11.
- Checks: four X and four Z rows; 32 check–data incidences.
- Physical circuit count: eight data plus eight ancillas, not eight total qubits.
- `qualification/code.json` retains four length-16 symplectic logical operators.
- `qualification/toric-certificate.json` records stabilizer rank six, two encoded
  qubits, exact Pauli distance two and eight minimum-weight logical Paulis.

The local read-only audit checks the saved logicals against stabilizers and
their canonical symplectic pairing. Adoption must also fix how these operators
are represented by measured memory observables and shared physical IDs.

### 3.2. Schedule and circuits

`qualification/schedule.json` defines the transferred Tomita–Svore ordering:

- X checks: top, left, right, bottom.
- Z checks: top, right, left, bottom.
- Four layers, eight disjoint check–data pairs per layer.
- X-check CNOTs: check → data. Z-check CNOTs: data → check.

Reusable circuit/DEM pairs:

| Role | Circuit | Detector model |
|---|---|---|
| Primary X memory | `primary_circuit.stim` | `primary_dem.stim` |
| Z-memory validation | `z_basis_circuit.stim` | `z_basis_dem.stim` |
| Descriptive depolarizing control | `control_circuit.stim` | `control_dem.stim` |

All three have 16 circuit qubits, 16 detectors and two logical observables.
The historical protocol uses three syndrome rounds. Its validation record reports
24 direct single-data Pauli syndrome checks and graphlike error length two for
both memory bases. Distance two implies detection capability, not guaranteed
correction of every single-qubit error.

### 3.3. Timing, noise and decoder settings

| Setting | Historical reference |
|---|---|
| Syndrome-round timing | 40 + 5 + 4×20 + 5 + 35 = 165 ns. |
| Three rounds plus final data readout | 530 ns, under the declared timing convention. |
| Timing source | Tomita–Svore SC_H simulation setting, not measured BB8 hardware. |
| Baseline noise | SI1000, p=0.001; independent of the timing assumptions. |
| SI1000 inventory per memory basis | 2,272 retained mechanisms covering reset, readout, 1Q, 2Q, idle and waiting. |
| Primary decoder | BP+OSD, product-sum, max_iter=80, parallel, one OpenMP thread, OSD_0/order 0. |
| Secondary decoder | BP+LSD; resolved settings retained in `qualification/decoders.json`. |
| Descriptive noise control | Generic depolarizing, p=0.001. |

Do not substitute the starter's p=0.01 Z-only noise, perfect syndrome or
minimum-sum/30-iteration decoder for this reference. The local `sweep` remains
a separate development tool until an explicit baseline interface is implemented.

### 3.4. Historical sampling results

These are **historical X-memory, any-observable failure rates per three-round
experiment**, not new runs in this project. Each row has 20,000 shots.

| Arm | Seed | Failures | pL | 95% Wilson interval |
|---|---:|---:|---:|---|
| SI1000 + BP+OSD | 71101 | 1,601 | 0.08005 | [0.07637, 0.08389] |
| SI1000 + BP+OSD | 71102 | 1,548 | 0.07740 | [0.07378, 0.08119] |
| SI1000 + BP+LSD | 72101 | 1,507 | 0.07535 | [0.07177, 0.07909] |
| SI1000 + BP+LSD | 72102 | 1,577 | 0.07885 | [0.07520, 0.08267] |
| Depolarizing + BP+OSD | 73101 | 488 | 0.02440 | [0.02235, 0.02663] |
| Depolarizing + BP+OSD | 73102 | 479 | 0.02395 | [0.02192, 0.02616] |

The historical repeat criterion was absolute difference ≤0.01, which passed
for all three arms. It is a reproducibility rule, not evidence of decoder
equivalence or sufficient power for a physical crossover claim.

## 4. Read-only audit executed in this project

Tool: `scripts/audit_reference_baseline.py`, run with the requested venv.
Output: `results/reference-audit/audit.json` (generated and ignored by Git).

**Scoped result: 13/13 checks PASS.**

- Registered qualification-manifest hash matches.
- All 17 manifest-listed artifact hashes match.
- All 17 retained independent-rebuild artifacts match, as does its manifest.
- BB8 parameters and exact local matrix identity match.
- Saved logical shape, stabilizer commutation and canonical pairing pass.
- Schedule covers all 32 expected interactions in four disjoint layers.
- Recomputed Stim DEMs match all three saved DEMs.
- Historical `checks.csv` contains exactly 12 PASS entries.

This audit did not rerun the source builder, enumerate all historical fault
mechanisms or resample the historical Monte Carlo results. Reading their passing
records is not a fresh execution of those tests.

### Source-version discrepancy to resolve during adoption

Seven of the eight current source/input files checked against historical hashes
match. **`scripts/validate_experiment_record.py` does not match its registered
historical hash.** This does not alter the verified qualification artifacts, but
the current validator must not be presented as the original frozen source.

Before exact source replay, retrieve and verify the historical validator version
or register a versioned adaptation with an explicit diff and justification.
Do not overwrite either source version. Builder, confirmation and schedule-audit
scripts currently match their recorded hashes.

**Adoption resolution:** the mismatched historical validator was not imported.
The three matching baseline scripts were preserved unchanged. A separate local
runner implements registered explicit validation; it does not claim an exact
replay of the historical record validator. All 17 qualification artifacts
nevertheless rebuild byte-identically in both local builds.

## 5. Part 1 work packages and acceptance gates

| ID | Work package | Required result | State |
|---|---|---|---|
| P1.1 | Identify corrected reference | Canonical run, provenance and superseded records documented. | DONE |
| P1.2 | Read-only audit | Integrity, matrix/logical algebra, schedule and saved DEM checks pass. | DONE |
| P1.3 | Preserve minimal snapshot | Byte-preserved inputs/circuits, historical metadata, checksums and source attribution. | DONE: 33 files |
| P1.4 | Qualify environment | Check historical builder and decoder dependencies in the requested venv; document any adaptation. | DONE: no package changes |
| P1.5 | Integrate baseline interface | Shared IDs, memory-observable mapping, schedule/noise/settings remain consistent. | DONE: baseline CLI and observable map |
| P1.6 | Rebuild and validate locally | Retained local output, manifest comparison, syndrome/noise-location checks. | DONE: both builds match all 17 artifacts |
| P1.7 | Reproduce sampling | Registered seeds/shots, actual observed logical outcomes, counts and 95% intervals. | DONE: 120000 shots; exact historical counts |
| P1.8 | Review G1 | All applicable local checks pass; historical/imported/local results clearly separated. | PASS: 13/13 local checks |

### Snapshot and environment rules

The preserved reference is a versioned input directory,
`reference/bb8-baseline/`, outside ignored `results/`. It contains only the
necessary artifacts and attribution, not the earlier repository's output tree.
Keep fresh execution outputs under uniquely named `results/<run-id>/` directories.
The snapshot is now preserved under `reference/bb8-baseline/`, with all hashes
and the exact imported-file allowlist in `PROVENANCE.json`. No geometry, EM,
dynamics, embedding, repair or other study artifacts were imported. The owner
has restricted reuse to this software baseline only.

Historical tool versions: Python 3.11.16, qLDPC 0.3.3, Stim/Sinter 1.16.0,
ldpc 2.4.1, NumPy 2.3.3 and SymPy 1.14.0. The requested venv uses NumPy 1.26.4;
both builders and decoders were successfully qualified without installing or
upgrading dependencies. Exact artifact and count agreement was observed despite
this recorded environment difference.

### Local reproduction record

Before a new confirmatory run, record source/input hashes, environment, commands,
effective decoder settings, seeds, shot count or stopping rule and acceptance
criterion. Retain checks and metrics, including failures. A lightweight ideal
circuit check can precede sampling, but does not replace the noisy baseline.

For direct historical replication, retain the registered settings and show
results against the reference intervals and its repeat rule. Any additional
statistical compatibility criterion must be declared before sampling. Do not
expect identical Monte Carlo counts after dependency or implementation changes.

## 6. Boundaries and next action

Reusing this baseline can avoid rebuilding the BB8 schedule and noise inventory
from scratch. It does not validate a native gate, a fabricated device, a reduced
Pauli model or geometry-induced logical damage. The earlier physical studies
are outside the authorized reuse scope.

**Next action:** Part 1 is closed. The next research stage is the current
project's physical realization contract (Part 2), with no additional imports
from the earlier project.
