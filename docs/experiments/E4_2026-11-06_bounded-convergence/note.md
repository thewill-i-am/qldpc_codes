# E4 — Bounded Electrostatic Convergence Investigation

**Investigation finished; G4 NOT PASSED.** The numerical-admission outcome is
**BLOCKED**, not a solver/runtime failure and not a completed physical model.

## 1. Registered question and provenance

Investigate the E2 charge-versus-energy discrepancy on the unchanged E3 nominal
100 µm motif, then measure mesh/order, linear-solver and enclosure sensitivity.
The registered protocol is `configs/e4_convergence.json` with methodological
details in `docs/PART_4_EM_CONVERGENCE.md`. Registration preceded all new E4 solves.

Source HEAD: `57395b5`; the E4 implementation was uncommitted during execution.
`registration.json` records exact local source/input hashes, physical dependency
versions, Palace 0.16.0 binary hash, source revision and relevant implementation
files. The recorded commit alone does not identify the new implementation.
The E3 handoff geometry/mesh hashes were checked before use. The E2 hardware
contract and all earlier baseline/geometry evidence remain unchanged.

No previous-private-project files, parameters or results were imported. No
dependencies were installed or upgraded. The isolated physical venv and the
existing Palace binary were used throughout.

## 2. Executed design

**13 cases completed successfully, with four terminal excitations per case.**

- Nominal mesh lengths 12, 8 and 5 µm, each at FEM orders p=1 and p=2: six cases.
- Same 12 µm p=1 mesh with linear tolerance tightened from 1e-8 to 1e-10: one case.
- At 8 µm, p=2, independently vary symmetric xy padding, top padding and bottom
  padding by 1.5 and 2.0: six cases. Signal shapes, chip, ground, materials and
  intended gaps remain unchanged; only the named numerical enclosure padding varies.
- Independently assemble and solve the nominal P1 problem in physical SI units.
- Propagate each computed C through the declared conditional static four-node
  model at retained levels 3, 4 and 5, with charge cutoff 18 and EJ held fixed.

The two-spacing contrast was conditional on passing nominal numerical gates.
Those gates failed, so the contrast remains **NOT RUN**. No geometry fitting,
EJ adjustment, pulse optimization, new noise model or QEC sampling was performed.

## 3. What explains the charge/energy discrepancy?

The independent P1 implementation uses the serialized E3 mesh and its material
and boundary assignments, assembles ε0 εr ∇Ni·∇Nj in metres, and applies exactly
one physical volt to each signal terminal. It does not use Palace's capacitance
matrix or any fitted scale factor as an input.

| Comparison | Maximum relative discrepancy | Result |
|---|---:|---|
| Independent P1 energy C versus Palace energy C | 1.508e-12 | PASS |
| Independent direct two-sided εE·n flux versus Palace normalized flux | 6.848e-9 | PASS |
| Independent variational reaction C versus independent energy C | 6.853e-16 | PASS |

The independent implementation reproduces **both** the large energy-based
capacitance and the lower direct-flux capacitance. Reaction charges, obtained
by summing K·V over Dirichlet terminal nodes, agree with energy and satisfy
global discrete charge balance. Palace's actual excitation voltage is read from
`terminal-V.csv`; it is not assumed to be 1 V.

This localizes the discrepancy to the distinction between discrete variational
charges and direct integration of local normal derivatives on this mesh. It is
not repaired by a voltage-unit conversion, swapping terminal indices or multiplying
the matrix by an empirical factor. Normal-field traces at thin-sheet edges are
discretization-sensitive and are not constrained to equal weak reactions at
finite resolution. This demonstrates implementation consistency, **not accuracy
of the finite-resolution physical capacitance**.

The Palace source trace is retained in the registration: `electrostaticsolver.cpp`
forms VᵀKV, `coefficient.hpp` evaluates the normal field, `surfacepostoperator.cpp`
integrates it, and `postoperatorcsv.cpp` applies capacitance×voltage units.

## 4. Mesh and FEM-order results

All meshes passed independent physical-geometry identity, material, terminal,
positive-volume and boundary audits. These are reconstruction checks, not field
accuracy checks.

| Local mesh length | Serialized nodes | Tetrahedra | X0 self C, p=1 (fF) | X0 self C, p=2 (fF) |
|---:|---:|---:|---:|---:|
| 12 µm | 17,613 | 95,066 | 147.3431 | 118.1448 |
| 8 µm | 29,916 | 169,446 | 133.9808 | 115.2164 |
| 5 µm | 72,192 | 427,818 | 125.5595 | 113.2611 |

The p=2 self-capacitances still move about 1.70–1.77% from 8 to 5 µm. Direct
charge-based self-capacitances are approximately 30.0–31.3% below energy values
at 12 µm/p=2, 25.6–26.3% below at 8 µm/p=2, and 19.8–21.1% below at 5 µm/p=2.
The discrepancy decreases but has not disappeared. No Richardson extrapolation
or assumed asymptotic error law was used to declare convergence.

The leading product-basis useful exchange estimates are about 61.23/61.41 MHz
for 12 µm/p=1 and 59.12/60.28 MHz for 5 µm/p=2. The E2 5–40 MHz target miss
therefore remains visible. These are saved-matrix diagnostic estimates, not
measured couplings, validated dressed gate rates or permission to retune geometry.

All entries of C, inverse C, absolute/relative changes and isolated-frequency
changes are retained in `matrix_metrics.csv`, `cases.json` and
`matrix_changes.json`; useful/unintended leading exchange is additionally in
`exchange_diagnostic.json`. Near-zero entries retain absolute differences.

## 5. Registered numerical gates

The 60 ns diagnostic-window phase budget is the original 0.01 rad allocation:
mesh/order 0.005, domain 0.003, linear solver 0.001 and static basis 0.001 rad.
The corresponding mesh allowance is 13.263 kHz in λ/(2π), not an inherited
1 MHz or universal percentage criterion.

| Gate | Observation | Budget / interpretation | Status |
|---|---|---|---|
| Independent P1 implementation | Both energy and direct flux reproduced; reactions consistent | Registered relative tolerances pass | PASS |
| Linear-solver tolerance | Maximum λ/(2π) movement 5.39e-5 Hz; phase 2.03e-11 rad | 0.001 rad | PASS |
| Last p=2 mesh step | Maximum λ/(2π) movement **49.364 kHz**; phase **0.018610 rad** | 0.005 rad | FAIL |
| Finest-mesh p=1→p=2 | Maximum movement **630.079 kHz**; phase **0.237534 rad** | Mesh/order envelope ≤0.005 rad | FAIL |
| Domain envelope | Sum of maximum per-padding-group movements **0.144377 rad** | 0.003 rad | FAIL |
| Static retained-basis 4→5 | Worst phase movement **3.188e-5 rad** | 0.001 rad | PASS |
| Spacing contrast | Not admitted after failed prerequisites | ≤20% combined empirical numerical envelope required | NOT RUN |

The p=2 mesh changes decrease from 341.856 kHz for 12→8 µm to 49.364 kHz for
8→5 µm. Decreasing changes alone do not meet the declared accuracy requirement.
Even omitting the conservative p=1/p=2 envelope would not rescue the last-step gate.

Static λ comes from dressed computational energies in the **declared conditional
idle Hamiltonian**, with maximum-overlap assignment weight ≥0.5. It is a
sensitivity diagnostic only; no gate sequence or reduced error channel was
validated. Basis convergence in this diagnostic is not E5 completion.

### Domain interpretation and supplementary diagnostic

The six enclosure cases use the same local mesh-size policy but regenerate an
unstructured mesh. Their observed differences therefore include residual
remeshing error as well as true boundary influence. The failed envelope does
**not** establish that enclosure size alone causes the observed λ movements.

A separately labeled post-run reflection diagnostic checks C against the x/y
reflection symmetries of the unloaded electrostatic geometry. At 5 µm/p=2, the
largest reflection defect is about 0.0995 fF (0.0878% of the largest C entry).
The domain cases also show finite reflection defects. This supports investigating
discretization asymmetry and its amplification in the static spectrum. The raw
matrix was never symmetrized, rescaled or fitted to remove those defects.

## 6. Resources, failures and records

Every solver execution exited successfully. The largest solve was 5 µm/p=2:
about **209 s** and **4.57 GiB measured solver RSS**, within the 600 s and 8 GiB
address-space limits. The summed active case time, including local analysis,
was **974.15 s** (16.24 min), within the 45-minute active budget. Raw artifacts
use approximately **85 MiB**, below the 2 GiB campaign limit. No mesh exceeded
150k nodes/500k tetrahedra. No resource limit or runtime error caused the G4 failure.
Some independent cases were run concurrently; summed case time is not elapsed
wall-clock duration of the whole session.

The automated suite passed **21 tests**, including analytic parallel-plate FEM,
absolute SI scaling, the Hz/rad/s phase convention and an uncoupled-model limit.
The existing software-baseline and E3 geometry tests remain intact.

Evidence files:
- `registration.json` and `evaluation.json`: byte-preserved registered protocol
  and final gate evaluation.
- `summary.json`, `checks.csv`: execution success versus scientific-admission failure.
- `cases.json`, `matrix_metrics.csv`, `matrix_changes.json`: compact numerical data.
- `resources.json`, `raw_inventory.json`: resource logs and all original output hashes.
- `reflection_diagnostic.json`: post-run saved-data diagnostic, not a new acceptance gate.
- `exchange_diagnostic.json`: additional saved-data product-basis matrix elements,
  with source-script and input-result hashes; created after the initial export manifest.
- `EXPORT_MANIFEST.json`: hashes of the initial compact evidence export. This
  interpretation note and the later exchange diagnostic are separately identified.

## 7. Reproduction and next permitted action

Use a new run ID; completed cases are immutable. Example entry commands:

```bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
.venv-physics/bin/python scripts/run_e4_convergence.py register --run-id E4_new_reproduction
.venv-physics/bin/python scripts/run_e4_convergence.py case --run-id E4_new_reproduction --case h12_p1
```

The registered case set is 12/8/5 µm × p=1/2, `h12_p1_tight`, and
`domain_{xy,top,bottom}_{1p5,2p0}`. Execute each p=1 mesh case before its p=2
reuse, and nominal `h8_p2` before domains. Run `evaluate` once after the planned
cases; the evaluation file is immutable. The four contrast cases are gated and
must remain unrun when nominal numerical admission fails.

**E4 remains open; do not advance to E5 or geometry optimization.** The smallest
recommended successor is a prospectively registered p=3 pilot on the existing
12 µm nominal mesh, isolating order effects without changing geometry or mesh
bytes, under the same resource limits. Measure its actual cost before any broader
order/refinement extension. Subsequent work should emphasize local thin-edge
resolution and better-controlled interior meshing for domain comparisons.
No such successor was launched automatically and no acceptance threshold changed.
