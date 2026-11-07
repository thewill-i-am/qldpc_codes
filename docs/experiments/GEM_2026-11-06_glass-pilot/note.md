# Glass/Top-Ground Electrostatic Pilot

**Status: RESOURCE_LIMIT. Full capacitance matrix: NOT PRODUCED.**

One authorized Palace execution ran on the audited layered mesh and stopped at
the registered **600 s wall-time cap**. Mesh import, finite-element setup and the
first three primary terminal solves succeeded. It was updating the third terminal's
error estimate when terminated. The fourth terminal never started. This is an
incomplete extraction, not a successful four-terminal EM result or G4 PASS.

## 1. Registered inputs and execution

- Physical model: 2.92 x 3.00 mm chip, 280 um silicon with bare underside in vacuum,
  2.2 um glass with the explicit epsilon_r=4.0 assumption, coplanar ground and a
  finite physical top ground. Numerical outer V=0 faces are 1 mm beyond the stack.
- Accepted mesh: `GG_2026-11-06_layered-02`, **47,760 vertices / 268,962 tets**,
  SHA-256 `f6aa91ebfc0e7072c4f2734e5fcf05b2bb82c7f630e653f8d5440233bac83d85`.
- Palace v0.16.0 / changeset `869ee5c`; p2, primary CG/BoomerAMG, tolerance 1e-8,
  primary maximum 200 iterations, one MPI process/thread.
- The only configuration changes from the accepted geometry were a new output
  directory and native field output for terminal 1. AMR remained off. All four
  terminal excitations were requested in one execution.
- `configs/glass_em_pilot.json` and the input/source hashes were recorded before
  execution. A write-once start marker prevents accidental replay of this run.

The actual solver imported the expected mesh and configured Dirichlet attributes
101–102 (physical grounds), 111–116 (numerical outer faces), and 1–4 (signals).
No grounded boundary was applied to the bare substrate interface. Actual space
dimensions printed by Palace were:

| Space | Global unknowns |
|---|---:|
| H1 p2, primary potential | **370,219** |
| ND p2, electric-field representation | 1,732,242 |
| RT p2, recovered-flux representation | **2,437,872** |

The H1 count exactly matches the geometry-stage forecast. That forecast alone did
not predict the cost of the much larger recovered-flux problem.

## 2. What finished

| Excitation | Primary potential solve | Error-estimation cycle | Saved electric energy |
|---|---|---|---:|
| X0 / terminal 1 | Converged, 31 iterations | Returned; terminal 2 started | 1.164820104791e-10 J |
| D4 / terminal 2 | Converged, 31 iterations | Returned; terminal 3 started | 1.165008830933e-10 J |
| X1 / terminal 3 | Converged, 31 iterations | Reached; interrupted before terminal 4 | 1.164820290140e-10 J |
| D5 / terminal 4 | NOT RUN | NOT RUN | Not produced |

`terminal_progress.csv` records this distinction. Terminal-loop elapsed start
times were approximately 0, 249 and 487 s; those are relative to the terminal-loop
timer, not process-start timestamps or separately measured solve/estimator times.

The raw `domain-E.csv` and `surface-F.csv` each contain three excitation rows.
Native V/E/electric-energy fields for terminal 1 were saved. The final aggregate
indicator and native mesh output were not finalized; the audited original mesh
remains available with its hash.

None of these files was produced:

```text
terminal-C.csv
terminal-Cinv.csv
terminal-Cm.csv
terminal-V.csv
```

Consequently full-matrix sign, reciprocity, positive-energy, inverse and
actual-voltage normalization checks are **NOT RUN**. The partial raw energies and
fluxes are retained as such; no missing matrix entries or voltage normalization
are inferred, mirrored, fitted or substituted. No spectrum or phase-stability
comparison was computed for this stack.

## 3. Source-guided diagnosis of the interruption

Version-matched `palace/drivers/electrostaticsolver.cpp` shows:

- Lines 65–82: solve the primary potential, compute E, and write per-terminal
  energy/flux output.
- Lines 84–86: perform recovered-flux error estimation after each terminal.
- Lines 92–96 and 149–189: write the complete capacitance/inverse/voltage tables
  **after every terminal has completed that sequence**.

This explains the missing matrix despite three converged primary solves. The
last log message is `Updating solution error estimates` after terminal 3. The
error estimator runs in this driver even when AMR `MaxIts=0`; field-saving controls
do not disable it.

`docs/src/config/solver.md:561–568` and `palace/utils/configfile.hpp:914–921` specify
the defaults used here:

```text
EstimatorTol    = 1e-6
EstimatorMaxIts = 10000
EstimatorMG     = false
```

These are separate from the primary solver's 200-iteration limit. Source
`palace/linalg/errorestimator.cpp:65–101` configures CG with **Jacobi** when
`EstimatorMG=false`; the optional true setting uses multigrid/AMG. The driver
passes print level zero to this auxiliary solver, so its iteration count is not
in the log. The files inspected and their hashes are recorded in `closure.json`.

**Established:** the execution reached the estimator after three successful
primary potential solves and timed out before the fourth terminal. **Plausible
method issue:** expensive recovered-flux projection on the stretched mesh, using
the default Jacobi preconditioner and a 2.44-million-unknown RT space. There is no
completed per-stage timing table, so the fraction of time spent in that operation,
its iteration count and the precise cause of its cost are not established. This
does not demonstrate a Palace defect or primary-solver nonconvergence.

**One next method candidate, not executed:** review a bounded `EstimatorMG=true`
test at the same mesh, physical parameters, primary tolerance and estimator
tolerance. Its memory/setup cost must fit the remaining or explicitly revised
resource allowance. This is a preconditioning change, not permission to loosen
G4, omit a failed numerical comparison, or start a mesh scan.

## 4. Resources and stopping

| Quantity | Observed |
|---|---:|
| Guarded Palace interval | **600.066 s** |
| Whole pilot, including configuration check/recording | 600.340 s |
| Sampled peak process-group RSS | **2.879 GiB** |
| Sampled group plus Python driver peak RSS | About 2.955 GiB |
| Stop reason | Registered wall-time cap; process group terminated |
| Exit code | -15 / SIGTERM |

No memory-cap stop occurred. The 8 GiB address-space cap and 500 MiB output limit
remained active. The finite monitor sampled process-group memory every 0.2 s.
`solve.resources.txt` is empty because the timing wrapper was terminated with the
process group. Python `RUSAGE_CHILDREN` does not include complete accounting for
those terminated grandchildren; its recorded value is **not total solver CPU
time**. Wall time and sampled RSS are the usable measurements here.

The prior cumulative allowance was not reset. Registration began with 992.484 s
from the earlier E4 closure, deducted 9.927 s of measured geometry work, and
conservatively reserved the full earlier 180 s for finalization/light reviews.
That 180 s is a reservation, not a newly measured cost. This left 802.557 s before
the pilot, with 30 s reserved for its finalization. After this attempt, the ledger
shows **202.217 s before finalization**, including that reserve. No retry or
resource-limit increase was launched. Process inspection confirmed Palace stopped.

## 5. Evidence and verification

Raw run: `results/glass_em/GEM_2026-11-06_glass-pilot/`.

This compact record preserves the registration, exact configuration, result,
stdout/stderr, partial CSVs, source snapshots and derived terminal-progress review.
Large native fields remain under ignored `results/` with hashes in `result.json`.
`EXPORT_MANIFEST.json` hashes the compact evidence; this later note is outside the
sealed export. The interrupted raw result is not rewritten as successful.

The suite passed **34 tests in 1.25 s**, including focused checks that output-only
changes preserve the accepted configuration, incomplete terminal cycles are not
reported complete, and an iteration line is not mistaken for convergence. Earlier
hardware/geometry records, baseline inputs and G4 failures remain preserved.

Final delivery checks verified 28 compact-file hashes, 27 raw-file hashes and all
33 baseline inputs. The raw run occupies about 23.6 MiB. No Palace process remained
active, and the accepted mesh/physics configuration matched after removing the
three registered output-control changes.

Reproduction uses a new identifier and registration before execution:

```bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
.venv-physics/bin/python scripts/run_glass_em.py register --run-id GEM_new_unique_id
.venv-physics/bin/python scripts/run_glass_em.py solve --run-id GEM_new_unique_id
```

These commands retain the resource guard and single-execution marker. They are
not a recommendation to repeat the timed-out configuration without addressing
the documented method/resource issue. **G4 remains unestablished for the new
stack; the original model's G4 remains NOT PASSED.**
