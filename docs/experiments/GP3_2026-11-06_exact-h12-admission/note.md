# Exact h12 Glass-Stack p2/p3 Diagnostic — Resource Admission

**Outcome: BLOCKED_RESOURCE_ADMISSION. P3 extractions executed: 0.**

The requested controlled comparison cannot be admitted under the existing
glass-campaign limits. On the exact h12/p2 mesh, p3 requires **2,269,540 global H1
DoF**, exceeding the registered **800,000** ceiling by **1,469,540** (2.837 times
the ceiling). No field assembly/solve, alternate mesh, tolerance change, geometry
change or resource escalation was performed.

## Reference and provenance

Reference: `GC_2026-11-06_glass-convergence/cases/h12_p2`, the completed current
silicon/glass/top-ground extraction, not the historical vacuum-stack p3 pilot.
The reference case passed its algebraic checks. The preserved reference result,
including its matrices, static spectra/basis checks and measured resources, is
copied as `reference_result.json`.

The reference configuration's exact mesh is:

```text
results/glass_convergence/GC_2026-11-06_glass-convergence/cases/h12_p2/export/layered.msh
SHA-256: 2597360b5e225e0a21c23401032c0ee074a9b97a98b5b7a71395a0325465560f
```

All original GC manifest entries, raw-inventory entries, reference-case artifacts,
registered frozen inputs, case config/mesh hashes and 33 software-baseline inputs
were verified before the admission decision and rechecked afterwards. The solver
binary hash matches GC registration. `registration.json` records these hashes,
the proposed comparison, unchanged limits and environment.

Environment: existing isolated physics Python, NumPy 1.26.4, SciPy 1.17.1,
Gmsh 4.15.2 and PyYAML 6.0.3. The installed Palace reports version changeset
**869ee5c** (v0.16.0 source match). No dependency or solver installation changed.

## Exact topology-based forecast

Independent Gmsh readback counted the unchanged mesh topology, matching the
completed p2 Palace log:

| Quantity | Count |
|---|---:|
| Vertices V | 87,120 |
| Edges E | 591,419 |
| Faces F | 999,582 |
| Tetrahedra T | 495,282 |
| H1 p2: V+E | **678,539** |
| H1 p3: V+2E+F | **2,269,540** |

These H1 dimensions follow the conforming tetrahedral Lagrange basis: one DoF per
vertex, p−1 per edge, (p−1)(p−2)/2 per triangular face, and
(p−1)(p−2)(p−3)/6 per tetrahedron. There are no p3 element-interior DoFs. Counts
are before essential-boundary elimination, exactly the convention used by the
existing prospective H1 guard; eliminating conductor/outer-boundary values is not
a basis for bypassing that guard.

The corresponding auxiliary-space topology forecasts are **9,257,595 ND p3** and
**11,940,876 RT p3** DoF. The primary-potential count alone already blocks admission.

## Resources: exact blocker versus planning estimates

| Limit | Existing limit | Exact requirement / available evidence |
|---|---:|---|
| H1 dimension | 800,000 | **2,269,540**; definitively exceeds admission |
| Mesh vertices | 150,000 | 87,120; unchanged, within limit |
| Tetrahedra | 500,000 | 495,282; unchanged, within limit |
| Address space | 8 GiB | P3 unmeasured; p2 sampled group RSS was 5.269 GiB |
| Solver wall time | 3600 s | P3 unmeasured; p2 took 1998.210 s |
| Output | 500 MiB/case | P3 unmeasured; no generated fields from this diagnostic |
| Threads | 1 | Retained |

The exact H1 size increases by a factor of **3.344745** from p2. Multiplying the
measured p2 RSS/runtime by that factor gives an **illustrative scenario** of
**17.624 GiB and 6683.5 s (111.4 min)**. It is not a fitted cost model, guaranteed
bound, measured p3 requirement, or permission to raise limits. Auxiliary spaces,
multigrid, matrix-free operations, and conditioning need not scale linearly with
H1 DoF. RSS is also distinct from the enforced per-process address-space limit.
Thus a concrete minimum admission change would be an H1 ceiling of at least
2,269,540; sufficient RAM/time cannot be certified by these estimates.

Host inspection found approximately 25.13 GiB available RAM and 927.44 GiB free
disk, but host capacity does not override the registered per-case limits. The
earlier p3 pilot used a different mesh and stack; its measured cost is not
transferred to this problem.

## Controlled configuration and acceptance plan

`configs/glass_p3_comparison.json` records the diagnostic and acceptance rules.
`proposed_config.json` is the exact reference config with only **Solver.Order=3**
and a new **Problem.Output** path. Mesh bytes/path, material and boundary maps,
terminal order, CG/BoomerAMG settings, primary tolerance **1e-10**, maximum 200
iterations, estimator defaults, output-format/save settings and AMR settings are
unchanged. The proposed configuration passes installed Palace `--dry-run`.
That checks configuration/schema and mesh-path existence, not field assembly,
available solver memory, numerical convergence or completion.

The registered comparison would report every signed C and inverse-C entry,
p3−p2 absolute changes and relative changes using p2 denominators, with undefined
ratios left undefined. It retains the existing energy/flux/sign/positive-energy
checks and fixed Hamiltonian/basis assumptions. Conditional interaction changes
would be converted as `delta_phi=2*pi*delta_f*60 ns`, with the historical 0.005 rad
allocation shown as a diagnostic, and isolated f01 changes reported separately.
P3 would remain another approximation, not truth. No universal percentage gate
or relaxation of G4 is introduced.

## Comparison outcomes and scientific interpretation

| Requested outcome | Status |
|---|---|
| All signed C entries; self/mutual differences | **NOT RUN**; no p3 matrix |
| Inverse-C differences | **NOT RUN** |
| P3 algebraic/energy/flux checks | **NOT RUN** |
| Same Hamiltonian, static basis/cutoff comparisons | **NOT RUN**; reference values preserved |
| Conditional frequency and 60 ns phase differences | **NOT RUN** |
| Isolated transition-frequency differences | **NOT RUN** |
| Measured p3 runtime / peak memory | **NOT MEASURED**; forecast only |
| P2 stability supported by this p3 diagnostic | **UNRESOLVED for every observable** |

No observed p2-to-p3 difference exists, so this diagnostic supplies neither
support nor counterevidence for p2 stability. Previously reported h/p1 differences
remain valid observations; they are not substituted for the missing p3 test.
The GC mesh/order **FAIL**, domain **NOT RUN**, and overall G4 **NOT ESTABLISHED**
remain unchanged. A single order comparison, even if later completed, cannot
establish mesh/domain convergence or hardware validation.

## Reproduction and artifacts

```bash
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  .venv-physics/bin/python scripts/forecast_glass_p3.py --run-id GP3_new_unique_id
```

This command verifies inputs, counts topology, writes an immutable proposed
configuration and registration, invokes only version/configuration checks and
preserves the admission forecast. It has no field-solve command. Existing IDs
cannot be overwritten. Raw registration/logs are under
`results/glass_p3/GP3_2026-11-06_exact-h12-admission/`; compact evidence and source
snapshots are here. `EXPORT_MANIFEST.json` seals the evidence; this later report is
outside that manifest. No commit/push or additional refinement/QEC was performed.

## Delivery checks

The full suite passed **41 tests in 2.02 s**, including new single-tetrahedron
polynomial-dimension and shared-face counting checks. Delivery verification
matched **19 compact files and 488 distinct reference/source hashes**, checked the
unchanged mesh, verified that only order/output differ in the proposed config,
and independently checked `V-E+F-T=1` for the full domain. It confirmed no solve
outputs/start record and the unchanged GC mesh/order FAIL and domain NOT RUN.
`git diff --check` passed. Earlier visualization files remain separate work and
were not overwritten or incorporated into the reference experiment.
