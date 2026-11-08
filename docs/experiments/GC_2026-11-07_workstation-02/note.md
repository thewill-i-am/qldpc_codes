# Glass-stack workstation p2/p3 convergence study

**Campaign completed. New p3 mesh/order diagnostic: FAIL; static basis: PASS; domain: NOT RUN: registered prerequisite failed. Overall G4 remains NOT ESTABLISHED.**

The owner authorized a new workstation campaign on November 7, 2026, superseding the old resource ceilings. The historical GC mesh/order FAIL and GP3 resource-admission block remain preserved. This record contains fresh local PDE solves and deterministic static-model comparisons; no new stochastic sampling was performed.

All common h20/h16/h12/vertical mesh SHA-256 hashes matched their historical counterparts after local regeneration and independent geometry/material audits. Every p2/p3 pair used identical mesh bytes. Physical dimensions, materials, boundaries, terminal ordering, EJ, Hamiltonian, primary tolerance 1e-10, MaxIts=200, Jacobi estimator and disabled AMR were fixed. Every new extraction used six MPI ranks with one thread per rank.

The local h12/p2 versus historical serial bridge moved C by at most 1.00037e-13 fF and the conditional diagnostic by 1.81198e-05 Hz. The Palace source revision matches (869ee5c); the workstation binary/dependency build and MPI decomposition differ and are recorded in registration.json.

On the exact h12 mesh, p2 to p3 changed C by at most **14.0732 fF**, self entries by **2.324%** and mutual entries by **7.30061%** (p2 denominators). The maximum conditional-frequency movement was **96.2556 Hz**, or **3.62875e-05 rad** over 60 ns. The largest isolated-f01 movement was **29.1363 MHz**; it is a separate observable.

| Case | H1 DoF | Solver seconds | Peak summed RSS (GiB) |
|---|---:|---:|---:|
| h12_p2 | 678,539 | 351.55 | Unavailable (recovered) |
| h12_p3 | 2,269,540 | 1071.32 | 13.485 |
| h20_p2 | 370,219 | 206.30 | 3.673 |
| h20_p3 | 1,236,340 | 565.79 | 7.485 |
| h16_p2 | 434,327 | 221.81 | 4.258 |
| h16_p3 | 1,451,170 | 673.69 | 8.739 |
| vertical_h16_p2 | 508,255 | 430.40 | 4.940 |
| vertical_h16_p3 | 1,699,942 | 1249.88 | 10.194 |

The campaign controller was interrupted after h12/p2 Palace completed. Its four converged solves, final matrices and final timing report were recovered and independently checked without rerunning the PDE. For that case only, seconds are the final maximum-rank Palace Total, rather than the full launcher interval; the exit code and sampled peak memory were lost and are explicitly unavailable. The recovery source and evidence hashes are retained.

RSS is sampled every 0.5 s over the complete MPI launcher process tree. Shared pages can be counted in multiple ranks; this is not unique physical memory or a certified peak. Setup failures and an intentionally interrupted initial memory-monitor attempt remain in the adjacent initial workstation record.

| Comparison | Max C movement (fF) | Conditional change (Hz) | 60 ns phase (rad) | Max isolated-f01 change (MHz) |
|---|---:|---:|---:|---:|
| h20_p2__h20_p3 | 21.9393 | 125.973 | 4.74906e-05 | 44.3138 |
| h16_p2__h16_p3 | 20.1021 | 150.528 | 5.67478e-05 | 40.8842 |
| h12_p2__h12_p3 | 14.0732 | 96.2556 | 3.62875e-05 | 29.1363 |
| vertical_h16_p2__vertical_h16_p3 | 20.0989 | 151.758 | 5.72113e-05 | 40.9101 |
| h20_p2__h16_p2 | 3.00957 | 38.7356 | 1.4603e-05 | 5.80772 |
| h16_p2__h12_p2 | 9.92941 | 88.2251 | 3.32601e-05 | 19.8742 |
| h16_p2__vertical_h16_p2 | 0.22942 | 0.640645 | 2.41517e-07 | 0.437131 |
| h20_p3__h16_p3 | 1.17105 | 14.5517 | 5.48585e-06 | 2.37816 |
| h16_p3__h12_p3 | 3.89008 | 33.9525 | 1.27998e-05 | 8.12624 |
| h16_p3__vertical_h16_p3 | 0.226359 | 1.41652 | 5.34017e-07 | 0.462987 |

The prospectively registered p3 non-increasing h-change criterion is **False**. The new p3 mesh/order envelope is **3.68215e-05 rad**, compared with the retained 0.005 rad allowance. It is max(last p3 h step, exact h12 p2/p3 change) plus the h16 p3 vertical change. The static criterion retains the 0.001 rad combined basis/cutoff allowance and 0.5 assignment-weight minimum. Domain admission is **False**; its status is **NOT RUN: registered prerequisite failed**. No failed historical criterion or threshold was retrospectively changed.

The original 0.005 rad allocation corresponds to about 13.263 kHz over 60 ns, larger than the historical largest conditional interaction (~12.2 kHz). Meeting that allocation alone cannot establish useful relative scientific precision or resolve a spacing contrast. Direct-flux versus energy differences remain separately reported estimator disagreements, not certified capacitance errors. P3 is another approximation, not ground truth.

Full signed matrix and inverse changes, conditional pair movements, isolated transitions, basis/cutoff checks and domain comparisons (if admitted) are in evaluation.json. Every energy-C, inverse-C and direct-flux entry appears in matrix_entries.csv; no matrix was corrected, fitted or retuned. Numerical observations do not establish hardware calibration, scheduled-channel validity, a spacing rule or physical QEC risk. Deterministic differences carry no sampling 95% confidence interval and are not rigorous true-error bounds.

![Convergence diagnostics](convergence.png)

Raw meshes, grid functions, solver logs and per-case hashes remain under `results/glass_convergence/GC_2026-11-07_workstation-02/`. Compact case results and logs are preserved here. Reproduction uses `.venv/bin/python -u scripts/run_glass_workstation.py` with a new registered run ID; existing attempts cannot be overwritten. The source snapshots and environment/binary hashes are in registration.json. The old-machine prescribed venv is absent; the local repository venv uses Python 3.13, NumPy 1.26.4, SciPy 1.17.1, Gmsh 4.15.2, PyYAML 6.0.3 and Shapely 2.2.0. Only missing packages were installed locally; shared dependencies were not modified.

Validation: 42 repository tests passed, including an integration regression for MPI-style descendant memory accounting. Case artifact hashes were rechecked before export. No commit or push was requested or performed.
