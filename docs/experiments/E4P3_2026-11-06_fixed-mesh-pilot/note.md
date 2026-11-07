# E4P3 — One Fixed-Mesh Higher-Order Pilot

**Execution: PASS. Method assessment: promising candidate, not convergence.**
**Exactly one new PDE solve was attempted. G4 remains NOT PASSED.**

Here one solve means one Palace execution for the complete capacitance matrix,
including its four terminal excitations.

## Registration and fixed inputs

The owner authorized one bounded p=3 test after the earlier E4 numerical gates
failed. `configs/e4_p3_pilot.json` was written before execution and preserved
in `registration.json`. The same 95,066-tetrahedron, 12 µm nominal E3 mesh was
used; its SHA-256 is:

```text
2468429e0e363c254d8782ffe77b52453c219f95041e470b5957a63097924e80
```

Only `Solver.Order` (2→3) and the new output directory differ from the saved
12 µm/p=2 configuration. Restoring those two fields reproduces the complete
source configuration exactly. Geometry, mesh bytes, materials, terminal order,
boundaries, solver tolerance, EJ and static-model assumptions remain fixed.
The registration pins input/script hashes, comparator result hashes and the
installed Palace binary. Source HEAD remains `57395b5` with recorded uncommitted
E4 additions; the commit alone does not identify this experiment's implementation.

Limits: one thread, 8 GiB address space, 600 s solve time and 500 MiB output.
No remeshing, retry, budget increase or automatic successor was permitted.

## Result and measured cost

Palace accepted the configuration, all four terminal solves converged, and the
matrix sign, symmetry, positive-energy, inverse and voltage-energy consistency
checks passed. The mesh and all registered local inputs remained unchanged.

| Method | X0 self C (fF) | Solver wall time | Peak solver RSS |
|---|---:|---:|---:|
| Existing 12 µm, p=2 | 118.1448 | 43.47 s | 1.07 GiB |
| Existing 8 µm, p=2 | 115.2164 | 79.27 s | 1.86 GiB |
| Existing 5 µm, p=2 | 113.2611 | 208.87 s | 4.57 GiB |
| **New 12 µm, p=3** | **113.8779** | **140.49 s** | **2.56 GiB** |

The new diagonal capacitances are 113.8779, 113.8733, 113.7469 and 113.8505 fF
in [X0,D4,X1,D5] order. The full matrix, its inverse, surface flux and actual
voltages are preserved in `postpro/`. The direct-flux self-capacitance deficit
is still approximately 21%; it was retained as a diagnostic rather than used
to rescale the energy matrix.

Relative to the finest existing p=2 solve, p=3 on the coarse mesh used about
**33% less time and 44% less peak memory**. It is more expensive than the coarse
and medium p=2 cases; the cost benefit is specifically against the finest p=2 case.

## Predeclared method-selection comparison

The finest existing p=2 result is a comparator, **not ground truth**. Before
execution, material improvement was defined as at least a 50% reduction in both
maximum absolute C disagreement and maximum unintended-λ disagreement with that
comparator, relative to the coarse p=2 disagreement.

- Maximum C disagreement is now **0.680 fF**, or **13.92%** of the previous
  coarse-p=2 disagreement: approximately **86% smaller**.
- Maximum λ/(2π) disagreement is now **93.393 kHz**, or **31.93%** of the previous
  coarse-p=2 disagreement: approximately **68% smaller**.
- Solver time and memory are both lower than the finest p=2 comparator.

Thus the registered method-selection criteria pass. The result supports p=3
as a cost-effective candidate for further methodological consideration; it does
not prove that its matrix is more accurate than every existing result.

## Numerical limitation and stopping decision

The remaining 93.393 kHz disagreement corresponds to **0.035208 rad** over the
declared 60 ns diagnostic window, above the unchanged **0.005 rad** mesh/order
allocation. The p=2→p=3 change on the same coarse mesh is itself 199.098 kHz
(0.075058 rad). There is no p=3 mesh ladder or p=3 domain qualification.

For context, the previous 8→5 µm p=2 interaction difference was **49.364 kHz**,
smaller than the new cross-method difference. This prevents a blanket claim that
p=3 is already the best interaction estimator. Neither finite-resolution result
is an accepted ground-truth reference.

**Stop after this one diagnostic, as agreed.** Preserve p=3 as a provisional
method candidate; do not replace the failed G4 evaluation or promote this matrix
to validated physical input. No additional mesh/order solves, spacing sweep,
geometry optimization or downstream QEC work were launched. Choosing any further
validation scope is a separate explicit decision rather than an automatic loop.

## Reproducibility and evidence

Execution command, with a new run ID required for another authorized attempt:

```bash
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  .venv-physics/bin/python scripts/run_e4_p3_pilot.py \
  --run-id E4P3_2026-11-06_fixed-mesh-pilot
```

`registration.json`, `config.json`, `result.json`, command/exit records,
resource logs and CSV outputs are byte-preserved here. `EXPORT_MANIFEST.json`
hashes those 17 files; this interpretation note was added afterwards. Raw outputs
remain under `results/e4/E4P3_2026-11-06_fixed-mesh-pilot/`. The earlier E4 study,
E3 geometry, physical contract and software baseline were not modified.
