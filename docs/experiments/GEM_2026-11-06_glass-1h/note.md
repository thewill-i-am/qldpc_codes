# Glass-Stack EM Extraction — Authorized One-Hour Retry

**Status: completed; execution and all 10 algebraic checks PASS.**
**G4 numerical convergence: NOT ESTABLISHED.**

The owner explicitly increased the solver wall-time cap from 600 to **3600 s**.
The same four-terminal electrostatic calculation then completed in **1066.224 s
(17 min 46 s)**. The original time-limited attempt is preserved separately. No
mesh, material, boundary, polynomial-order, preconditioner, tolerance, iteration
limit or field-output setting was changed; only the run's output directory differs.

## 1. Time-budget amendment and provenance

The 10-minute limit came from the earlier bounded-investigation protocol, not a
physical requirement or solver limitation. The explicit amendment is recorded in
`configs/glass_em_one_hour.json`. It supersedes the earlier per-case and cumulative
time restrictions **for this retry**, while retaining their historical records.

The new registration allows a full 3600 s for Palace, plus a separately accounted
60 s preflight allowance and 30 s finalization reserve. The old approximately
202 s remaining allowance is recorded as history and cannot silently shorten the
authorized hour. A regression check verifies that behavior.

This was a **restart**, because the interrupted run did not leave a complete
four-terminal continuation checkpoint. Both executions and their costs remain
visible. The original 8 GiB address-space, one-thread and 500 MiB output limits
were retained.

- Parent: `GEM_2026-11-06_glass-pilot`, RESOURCE_LIMIT after three primary solves.
- Accepted geometry: `GG_2026-11-06_layered-02`, 47,760 nodes / 268,962 tetrahedra.
- Mesh SHA-256:
  `f6aa91ebfc0e7072c4f2734e5fcf05b2bb82c7f630e653f8d5440233bac83d85`.
- Palace v0.16.0 / changeset `869ee5c`; H1 p2, 370,219 global unknowns.
- Main solver: CG/BoomerAMG, tolerance 1e-8, maximum 200 iterations.
- Error estimator: unchanged defaults, tolerance 1e-6, maximum 10000 iterations,
  Jacobi preconditioning (`EstimatorMG=false`).

The physical model remains 2.92 x 3.00 mm silicon, 280 um thick, with bare sides
and underside in vacuum; 2.2 um glass at epsilon_r=4.0; and grounded coplanar/top
sheets. The finite numerical V=0 boundary remains 1 mm outside the stack.

## 2. Complete capacitance matrix

All four primary potential solves converged in **31 iterations each**. All four
error-estimation cycles returned, and Palace wrote C, its inverse, branch-form
capacitances, actual excitation voltages and the final aggregate indicator.

The energy-derived **Maxwell C in fF**, ordered **[X0, D4, X1, D5]**, is:

```text
 618.384061   -1.252397   -0.271488   -0.076181
  -1.252397  618.484252   -0.076195   -0.271720
  -0.271488   -0.076195  618.384159   -1.252384
  -0.076181   -0.271720   -1.252384  618.410057
```

Full precision in SI units is retained in `postpro/terminal-C.csv` and `result.json`.
The off-diagonals are signed Maxwell entries; positive branch mutual capacitances
are their negatives. Cii includes mutual loading; capacitance to the reference
ground is the corresponding row sum, approximately **616.78–616.88 fF**.

These are results for the **new physical stack**, not differences against the
SQuADDS dataset or convergence corrections to the earlier vacuum-box results.
No static spectrum, conditional-interaction frequency, gate dynamics or QEC model
was evaluated in this run.

## 3. Checks and unresolved accuracy

All ten registered execution/algebraic checks passed:

| Check | Observed |
|---|---|
| Four-terminal finite matrix | 4 x 4, all entries finite |
| Primary solves / H1 dimension | Four converged solves; 370,219 DoF as forecast |
| Positive energy | Minimum C eigenvalue 616.814497 fF |
| Row sums and signs | Positive row sums; no positive off-diagonals |
| Symmetry | Zero discrepancy at saved precision |
| Inverse consistency | 2.37e-13 relative |
| Actual-voltage energy closure | 5.82e-13 relative |

Actual excitation voltage was **19.40954181355 V**, explicitly read from
`terminal-V.csv`; no 1 V assumption was substituted. The energy matrix is symmetric
by construction, and energy closure is a discrete algebraic check. Neither is an
independent continuum-accuracy certificate.

Direct surface-flux self-capacitances are approximately **502.82–502.89 fF**, about
**18.68–18.70% below** the corresponding energy-derived entries. Both estimators
are preserved without scaling or correction. Their disagreement is not a certified
error bound on energy C. The final all-terminal recovery-indicator norm is
**0.475581119246**; that is also not an assigned capacitance or interaction error bar.

This one mesh/order/exterior configuration supplies no convergence comparison.
It therefore does not establish the earlier **13.263 kHz / 0.005 rad** stability
criterion, and does not resolve its downstream scientific justification. Original
G4 failures remain intact. A later accuracy assessment must compare the same fixed
physical stack, distinguishing numerical exterior changes from changes to the
physical top-ground height or glass thickness.

## 4. Completed timing and memory evidence

| Quantity | Value |
|---|---:|
| Guarded Palace wall interval | **1066.224 s** |
| Whole registered attempt | 1066.519 s |
| Sampled peak process-group RSS | **2.886 GiB** |
| GNU time user / system CPU | 1061.97 / 3.91 s |
| Exit code | 0 |

The complete Palace timing table now resolves the earlier interruption's main
runtime question. It reports **866.591 s in error-estimation solves**, approximately
**81.3%** of its 1066.028 s total, and **62.607 s in estimator construction**.
These measurements support targeting the auxiliary recovered-flux system if later
performance work is justified. The current result was obtained without changing
that solver or relaxing its tolerance.

The printed primary `Linear Solve` row (11.178 s) excludes separately reported
preconditioner (98.886 s), setup (12.393 s) and coarse-solve (0.612 s) categories;
it should not be quoted alone as the whole primary-solver cost. Full timing counts
and durations are in `postpro/palace.json`, with the human-readable table in
`solve.stdout.log`. Unlike the interrupted attempt, this run has completed GNU
time resource accounting.

## 5. Evidence and reproduction

Raw run: `results/glass_em/GEM_2026-11-06_glass-1h/`.

The compact export contains the exact configuration/registration, complete matrix
CSVs, logs, resource accounting, terminal progress and source snapshots. Native
fields/mesh/indicator remain in the ignored raw directory with recorded hashes.
`EXPORT_MANIFEST.json` covers the compact export. This later report and any
explicit delivery-verification addendum are outside that sealed manifest.

The test suite passed **35 tests in 1.27 s**, including the new explicit-hour
budget regression. No dependency, solver installation or physical parameter was
changed to obtain completion.

[`delivery_verification.json`](delivery_verification.json) verifies 36 compact and
38 raw files for this run, plus the preserved parent export/raw files and all 33
baseline inputs. The parent's three saved energy/flux rows are reproduced exactly,
and its terminal-1 native fields are byte-identical. These are replay/integrity
checks, not independent mesh-convergence evidence. Only the output directory
differs between the two Palace configurations. The complete raw run occupies
about 36.6 MiB; no Palace process remained active after completion.

Use a new identifier to reproduce the authorized policy:

```bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
.venv-physics/bin/python scripts/run_glass_em_hour.py register --run-id GEM_hour_new_unique_id
.venv-physics/bin/python scripts/run_glass_em_hour.py solve --run-id GEM_hour_new_unique_id
```

The runner preserves immutable attempts and uses the existing guarded solve and
matrix checks. Completion of this extraction does not automatically launch a mesh
study or another solve. **The result is a successful EM pilot, not G4 PASS.**
