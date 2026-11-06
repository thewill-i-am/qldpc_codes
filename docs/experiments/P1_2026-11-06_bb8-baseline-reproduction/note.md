# Local BB8 Software Baseline Reproduction

## 1. Identity, question and registration

| Field | Value |
|---|---|
| Run ID | `P1_2026-11-06_bb8-baseline-reproduction` |
| Part / gate | Part 1 / E1 / G1 |
| Status | **COMPLETE — G1 PASS** |
| Registration | November 6, 2026, 09:19:27 UTC; before builds and baseline sampling. |
| Sampling start / completion | 09:20:04 / 09:20:13 UTC. |
| Question | Can the corrected BB8 software baseline be adopted, rebuilt and resampled in the requested venv without importing other studies? |
| Source HEAD | `bb8116ab6073a08c1d19ddcc145e044a36aeed24`, with new implementation present as recorded worktree changes. |
| Executed-source provenance | Per-file hashes in `metadata.json`; HEAD alone does not identify this uncommitted implementation. |
| Historical baseline run | `00_2026-09-30-bb8-toric-baseline-correction`. |

The pre-run protocol is retained in `analysis_plan.json` and originates from
`configs/bb8_baseline.json`. The software contract is `docs/STUDY_CONTRACT.md`.
No sampling-based tuning, tolerance change or outcome-dependent stopping occurred.

## 2. Authorized reuse and provenance

Only the corrected **BB [[8,2,2]] software baseline** was imported: 17 qualification
artifacts plus their manifest, 12 historical run records and three matching
baseline source scripts (33 files total). Their original bytes are preserved
under `reference/bb8-baseline/` with `PROVENANCE.json` and SHA-256 values.

No geometry, EM, quantum dynamics, placement/embedding, repair study or paper
files were imported. The historical hardware-scope disclaimer is present solely
to preserve the qualification manifest; it is not a physical model adopted by
this project. The earlier repository was left unchanged and is not required
for any local reproduction command.

The historical validator's current source did not match its recorded hash, so
that validator was excluded. This run uses explicit local validation in
`src/qldpc_study/baseline.py`, registered by source hash. It does not claim an
exact execution of the old record validator. The builder and sampling driver
were reused without source changes.

## 3. Design and environment

- Code: BB orders (2,2), A=1+x, B=1+y, parameters [[8,2,2]].
- Network: eight data qubits, eight check ancillas, 32 Tanner incidences.
- Schedule: four disjoint eight-pair CNOT layers in the transferred Tomita–Svore order.
- Primary experiment: X-basis memory, three rounds, two measured logical observables.
- Outcome: any mismatch between decoded prediction and sampled logical observables
  per complete memory experiment; no postselection or per-round conversion.
- Primary noise: SI1000 p=0.001, no layout-derived channel.
- Primary decoder: product-sum BP, max_iter=80, parallel, OSD_0/order 0.
- Secondary arm: BP+LSD on the same primary circuit/noise, separately labeled.
- Descriptive control: generic depolarizing p=0.001 and BP+OSD.
- Sampling: six fixed seeded repeats of 20,000 shots; 120,000 total shots.
- Uncertainty: pointwise two-sided 95% Wilson binomial intervals.
- Predeclared compatibility gates: within-arm seeded difference ≤0.01 and
  same-arm/same-seed difference from historical estimate ≤0.01.

Environment: `/home/aguilw/quantum-metal/.venv/bin/python`, Python 3.11.16,
qLDPC 0.3.3, ldpc 2.4.1, Stim/Sinter 1.16.0, SymPy 1.14.0, NumPy 1.26.4,
SciPy 1.17.1. **No dependency installation or upgrade was needed.** The historical
record used NumPy 2.3.3; despite that difference, exact output agreement was observed.

## 4. Commands and runtime

From the project directory with the requested venv active and `PYTHONPATH=src`:

```bash
RUN=results/P1_2026-11-06_bb8-baseline-reproduction
python -m qldpc_study baseline register "$RUN"
python -m qldpc_study baseline build "$RUN"
python -m qldpc_study baseline sample "$RUN"
```

Use a different run directory for a new execution; original outputs are retained.
The command log and exact child commands/exit codes are preserved with this record.
First build: 7.619 s; independent build: 7.483 s; sampling: 8.895 s.
All three child processes exited zero and emitted no stderr diagnostics.

## 5. Validation results

**13 PASS / 0 FAIL / 0 NOT RUN.** Full canonical checks are in `checks.csv`.

- All 33 preserved-file hashes match the import provenance.
- Both independently generated local trees match all 17 historical artifact hashes.
- Independent GF(2)/logical quotient certificate and exhaustive Pauli search
  reproduce [[8,2,2]]; the four-layer schedule covers all 32 intended interactions.
- All 24 deterministic single-data Pauli syndrome cases pass.
- Both bases retain 2,272 SI1000 mechanisms with exact reference location/provenance
  hashes, including idle and reset/readout waiting. No retained single-fault
  mechanism or DEM mechanism produces an undetected logical flip. The shortest
  graphlike error length is two; this is not labeled the full circuit distance.
- 100 ideal shots per X/Z memory circuit produce zero detector and logical flips.
- Effective BP+OSD/BP+LSD settings match the frozen decoder artifact. The
  circuit instruction positions/record supports of both observables are retained
  in `observable-map.json`, linked to the preserved logical-operator basis.
- All six repeats complete, Wilson intervals and raw counts validate, both
  compatibility gates pass, and registered input/source hashes remain unchanged.

## 6. Fresh local results

Each row is a newly executed 20,000-shot run, not a copied historical estimate.

| Arm | Seed | Failures / shots | pL | 95% Wilson interval |
|---|---:|---:|---:|---|
| Primary SI1000 + BP+OSD | 71101 | 1601 / 20000 | 0.08005 | [0.07636921, 0.08389208] |
| Primary SI1000 + BP+OSD | 71102 | 1548 / 20000 | 0.07740 | [0.07377714, 0.08118517] |
| Secondary SI1000 + BP+LSD | 72101 | 1507 / 20000 | 0.07535 | [0.07177282, 0.07909027] |
| Secondary SI1000 + BP+LSD | 72102 | 1577 / 20000 | 0.07885 | [0.07519529, 0.08266647] |
| Descriptive depolarizing + BP+OSD | 73101 | 488 / 20000 | 0.02440 | [0.02235131, 0.02663135] |
| Descriptive depolarizing + BP+OSD | 73102 | 479 / 20000 | 0.02395 | [0.02192070, 0.02616214] |

Within-arm seeded differences: 0.00265, 0.00350 and 0.00045, all below 0.01.
Same-arm/same-seed historical differences: **zero for all six runs**. This is
exact seeded software reproduction, not an additional independent historical
data set to pool with the originals, decoder-equivalence evidence or a physical effect.

## 7. Records and interpretation

- `metrics.csv` / `confirmation.json`: canonical local counts, rates and intervals.
- `checks.csv` / `checks.json`: explicit local exit-gate decisions.
- `metadata.json`, `analysis_plan.json`, `environment.*`, `commands.log`:
  registration, settings, source hashes, dependencies and execution provenance.
- Build/historical comparison files, `ideal-checks.json`, `observable-map.json`
  and execution records: supporting local evidence.
- `outputs.sha256.json`: generated-output inventory; large raw qualification
  trees remain under `results/<run-id>/` and can be rebuilt from the preserved source.
- `EXPORT_MANIFEST.json`: confirms that the 22 compact records copied here are
  byte-identical to their completed local-run originals. This report is an
  interpretation document, not one of those raw exported files.

**Conclusion:** Part 1 / G1 is complete for the BB8 software baseline. The initial
reuse/audit plan has now been executed. No native physical gate, EM accuracy,
physical channel, correlated-noise crossover or spacing guidance is established
by this run. Subsequent work starts with the current project's physical contract;
no additional material from the earlier repository is authorized for reuse.
