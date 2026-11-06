# E2 Research Notes — Bounded Evidence Review

**Date:** November 6, 2026. **Scope:** BB [[8,2,2]], local physical motif.
No files, parameters or results were imported from the earlier private project.
Part 1 was read only through this repository's frozen baseline and local record.

## 1. Sources and scope amendment

- **Project document:** `Progress_Check_William_Dan (1).pdf`, p.1 §2 and Fig.1:
  geometry→EM→Hamiltonian→scheduled dynamics→validated reduction→QEC; fixed
  primary decoder/noise, matched marginals, 95% intervals and conditional spacing.
- **Repository evidence:** Part 1's 13 passing checks, two exact rebuilds and
  120,000-shot reproduction. These validate software, not hardware.
- **Current scope decision:** the owner previously restricted the project to BB8
  and removed larger-code reproduction. The PDF's original Bravyi benchmark
  requirement is therefore a recorded scope amendment, not a completed result.
- **External evidence:** public source revisions, original dataset rows, articles
  and supplements below. Neither database branding nor a published fidelity
  validates this new device.
- **New hypotheses:** silicon crop/PEC representation, direct pair geometry,
  unloaded ports, EJ inputs, flux family, serial physical timing and numerical budgets.
- **Unknown:** converged C, complete-device loading/routing, calibrated pulses,
  decoherence, leakage behavior and validity of a reduced channel.

## 2. Public repositories actually cloned and inspected

All checkouts are under ignored `external/`, separate from project source/tests.
Exact URLs, full commits, dates, license hashes and consulted-file hashes are in
[`data/reference_revisions.json`](../data/reference_revisions.json).

| Repository | Commit prefix | License | Contribution to E2 |
|---|---|---|---|
| [SQDMetal](https://github.com/sqdlab/SQDMetal) | `75a7d021eeba` | Apache-2.0 | Real Quantum Metal→Gmsh→Palace examples and export implementation. |
| [SQuADDS](https://github.com/LFL-Lab/SQuADDS) | `185f4e6cb013` | MIT | Dataset/configuration semantics, original geometry/options and Palace tutorial. |
| [HAL](https://github.com/EQuS/HAL) | `6fa604d0e2d5` | MIT | Graph placement/routing constraints and explicit limits of geometric cost metrics. |
| [QDesignOptimizer](https://github.com/202Q-lab/QDesignOptimizer) | `a020863069ab` | Apache-2.0 | Physical proportional models, bounded parameter sensitivity/optimization strategy. |
| [Palace v0.16.0](https://github.com/awslabs/palace/tree/v0.16.0) | `869ee5ced485` | Apache-2.0 | Version-matched schema, electrostatic benchmark, units and sheet-flux conventions. |

Palace was located with `spack find -p palace`, not rebuilt. Its executable
reports changeset `869ee5c`, matching the checked-out v0.16.0 tag. The local
Spack build-source staging directory no longer existed; version-matched public
source was therefore cloned after inspecting the installed wrapper/schema.

### SQDMetal examples and actual implementation

Paths below are relative to `external/SQDMetal/`:

| Example | Exact file / relevant cells | Verified scope |
|---|---|---|
| Xmon capacitance | `doc-sphinx/source/examples/Palace_Capacitance_Xmon_Gmsh.ipynb`, cells 2,5 | Silicon, 4.6×2.4 mm chip, 280 µm thick; qubit, resonator and transmission line; Gmsh, p=2, 12 µm local mesh, 1e-8 residual. Reproduced headlessly and solved. |
| Coupled transmons | `.../two_transmon.ipynb`, cells 2,4 | Two floating pockets, 1 mm pitch, direct connecting structure, eigenmode p=2, JJ inductances 13/9 nH, CJ=0. Source reviewed, not executed. |
| Transmon + resonator | `.../Palace_Eigenmode_Transmon_Res.ipynb`, cells 2,4,10 | 6 mm resonator, JJ L=11 nH/CJ=0, eigenmode then EPR Hamiltonian; source reviewed, not executed. |
| Floating transmon | `.../Palace_Eigenmode_FloatingTransmon.ipynb`, cells 4,6,9 onward | Floating tapered pads, half-wave readout, 50 Ω feedline terminations and EPR; not adopted as the grounded device. |
| Two floating qubits + bus | `.../2_transmons_wRes_comp.ipynb`, cells 3,4,7,9 | Capacitance extraction plus resonator model and floating-node reduction; not proof that a distributed bus is just a capacitor. |

`SQDMetal/PALACE/Capacitance_Simulation.py` lines 93–239 constructs terminals,
materials, ground, L0=1e-3 and solver options; lines 241–310 select Gmsh versus
COMSOL. `PALACE/Utilities/GMSH_Geometry_Builder.py` lines 642–698 establishes
substrate z∈[−|thickness|,0] and the vacuum enclosure. `GMSH_Mesh_Builder.py`
defines localized distance fields and HXT tetrahedra. `GeomQiskitMetal.py`
constructs the ground and contiguous conductors. `Utilities/Materials.py`
defines the silicon εr=11.45 model. JJ lines are separate from conductive polygons.

The Gmsh paths run without an HFSS/COMSOL solver or license. Some modules import
the open-source `mph` Python wrapper; no COMSOL server was invoked. Eigenmode
examples require declared lumped ports/JJ values, and their floating-transmon
postprocessing cannot be blindly applied to grounded-node matrices.

### SQuADDS access and tutorial caveats

`tutorials/Tutorial-1_Getting_Started_with_SQuADDS.ipynb`, cells 7–24, explains
configuration discovery and dataset access. This review selected the named
`qubit-TransmonCross-cap_matrix` configuration explicitly rather than `configs[0]`.
`squadds/core/db.py` lines 804–858 constructs configuration names and calls
`load_dataset`; `db_catalog.py` distinguishes the measured-device catalog.

`Tutorial-7_Simulate_designs_with_palace.ipynb`, cells 12–25, builds a qubit/claw
and exports to SQDMetal. Its fine-mesh example uses `10e-3` despite an API in
metres; we did not silently treat that as 10 µm. The tested adapter uses the
reviewed SQDMetal example's explicit SI lengths. The tutorial's fixed conductor
column labels are replaced by geometry-based ownership mapping in our motif.

### HAL and QDesignOptimizer limits

HAL `hal/routing/routing_algo.py`, especially `route_base_tier`, `hal/settings.py`
and the article supplement S1 pp.2–4 describe occupancy-grid routing, face
switches, path length and tier promotion. These are **not extracted couplings**.
The multilayer architecture is the paper's framework, not a mandatory three-tier
stack for this project. HAL's Python ≥3.12 and older QEC dependency pins were
not installed into the QEC venv. No full layout was run in E2.

QDesignOptimizer's README and `src/qdesignoptimizer/sim_capacitance_matrix.py`
lines 115–124 explicitly use Qiskit Metal `LOManalysis(...,"q3d")`; its general
workflow uses HFSS. `anmod_optimizer.py` lines 76–122 constructs proportional
parameter predictions and bounded minimization. The methodology is useful only
after numerical errors are below sensitivity increments. No Palace backend or
complete port of this optimizer is assumed or required.

## 3. Actual database query and candidates

Public dataset: [SQuADDS/SQuADDS_DB](https://huggingface.co/datasets/SQuADDS/SQuADDS_DB),
MIT, revision **`0e25705f54c343fb96571ff15b6fd8375ca899aa`**. Six configurations
were inspected through the public metadata API; the selected qubit subset has
1,934 rows. Five bounded candidates (train rows 0–4) were read through the rows
API and cross-checked with the first 65,536 bytes of the **revision-pinned raw JSON**.
No full database or ML model was downloaded, and no credentials/MCP integration
were needed. Original records, options, units, schemas and hashes are retained in
[`data/reference_devices.json`](../data/reference_devices.json).

| Row | Cross arm length (µm) | Readout claw length (µm) | Reported cross diagonal (fF) | Reported cross–claw magnitude (fF) |
|---:|---:|---:|---:|---:|
| 0 | 310 | 160 | 158.40783 | 3.73363 |
| 1 | 350 | 120 | 188.15089 | 2.93820 |
| **2** | **210** | **130** | **104.35340** | **3.16131** |
| 3 | 330 | 180 | 174.13928 | 5.77590 |
| 4 | 230 | 90 | 120.03923 | 2.87375 |

All use 30 µm cross width/gap. Their stored simulator label is `Ansys HFSS`,
with capacitance-style sweep settings, 5 GHz, high solution order, iterative
solver, 0.1% requested error and 30 maximum passes. This is retained verbatim,
not reinterpreted as evidence that the measured output converged at 0.1%.
Renderer LJ is 10 nH and CJ=0; per-component HFSS LJ is **9.686 nH** in the
raw records. The rows API rounds that value to 9.7 nH. Exact differences are
recorded and the pinned raw data is authoritative.

The returned entries are processed positive values, not a complete signed Maxwell
matrix. The rows omit substrate material/thickness, conductor material/thickness,
full enclosure/boundary specification, and row-specific measurement links. Those
fields cannot be recovered by assuming library defaults were measured hardware.

The small `measured_device_database.json` was actually read. Its WM1 entry lists
six qubits, measured frequencies/anharmonicities, silicon/Al/Dolan/Al–AlOx–Al,
and a confidential process. For example WM1 qubit 1 has 4.216 GHz and −153 MHz.
It references dataset configurations but does **not identify any one of rows
0–4 as that measured qubit**. Its qubit–resonator observations do not establish
an interqubit CZ or a tunable-coupler gate. No measured values were transplanted
as calibration data for the new motif.

Row 2 was selected as a compact cross geometry with explicit dimensions, not the
highest-fidelity or an interpolated design. Removing its readout claw and adding
neighbor islands creates a **new geometry**; its C=104.3534 fF is not reused as
our qubit capacitance. New capacitances come only from our own solver outputs.

## 4. Architecture comparison — three options only

| Option | Evidence and benefits | Main burden | Decision |
|---|---|---|---|
| Directly coupled tunable Xmons | Original cross records; functioning open-source electrostatic path; established flux-CZ mechanism; four-node spectator motif manageable. | Residual interactions, frequency collisions, neighboring-gate constraints, full-graph routing and loaded-device transfer. | **Primary**, as an explicitly new conditional local model. |
| Floating single-transmon tunable coupler | Field et al. provide a real multichip design, extracted parameters and coupling-zero behavior. | Extra dynamical mode, floating-node quantization, packaging/bump/vacuum-gap parameters and full-wave length checks. | **One fallback**, requires its own contract; no hybridization of parameters. |
| Double-transmon coupler | Li et al. provide circuit parameters, fabrication details and a 48 ns high-fidelity experimental CZ. | Four local nonlinear modes per edge, three-junction coupler loop, pulse calibration and device-specific parasitic design. | Rejected for the initial scope/cost, despite the high published fidelity. |

### Primary papers and methods actually read

1. **Barends et al., Nature 508, 500 (2014), DOI 10.1038/nature13171.** Public
   arXiv:1402.4848v1, 15 pages including supplement. Main pp.1–3/Figs.1,3:
   direct capacitive Xmons and flux CZ; supplement p.6/Table S1: frequencies,
   anharmonicities/coupling; p.8: neighboring-CZ concurrency restriction;
   p.9/Tables S3–S5: 10–20 ns rotations, 24–40 ns H, 38–45 ns CZ and error budgets.
   Fabrication is Al on sapphire with ground crossovers, **not our silicon crop**.
   Added because a primary source for the simpler direct-CZ mechanism was needed.
2. **Field et al., Phys. Rev. Applied 21, 054063 (2024).** Public author version
   arXiv:2308.09240v2, 9 pages, matching DOI. §II A–C/pp.2–3 describe the floating
   coupler equations, multichip alternatives and fabrication: Nb on high-resistivity
   Si, Al junctions, indium bumps; Fig.2 and caption address bump-height sensitivity.
   §III/Table I and the gate section report fitted circuit parameters and a 56 ns
   parametric-resonance CZ. These are one architecture, not ingredients for a DTC.
   APS harvest returned 401; the accessible arXiv methods were used. No separate
   supplement was identified in the consulted record; none is claimed read.
3. **Li et al., Phys. Rev. X 14, 041050 (2024).** APS full PDF, corrected version,
   30 pages including appendices. Main Fig.1/§II, Fig.4: four transmons with a
   third JJ in the coupler loop, 48 ns pulse and virtual-Z corrections. Appendix A
   p.9: 135 nm Ta on high-resistivity (100) Si, Al Dolan junctions and TSVs.
   Appendix C pp.10–11/Tables I–II: C11…C44=91.86/91.79/110.27/106.36 fF,
   five critical currents, qubit frequencies 4.314/4.778 GHz and −212/−199 MHz.
   No parameters from this device were assigned to the primary model.
4. **Mathews et al., npj Quantum Information 12, 114 (2026), DOI
   10.1038/s41534-026-01243-w.** Main Methods and Fig.1 plus 15-page supplement,
   especially S1 and S3. Provides routing abstractions and cost assumptions,
   not native gates or EM-characterized routes. No mandatory tier count follows.

PDF URLs, hashes and page counts are retained in the revision record; full
documents/text extracts remain under ignored `external/evidence/`.

## 5. Executed scope and consequential findings

The physical venv is separate at `.venv-physics/`; the QEC venv was not modified.
Quantum Metal 0.8.1, Gmsh 4.15.2 and the cloned SQDMetal source load successfully.
Only the necessary API path was exercised; installing every optional package in
SQuADDS/HAL/QDO was neither required nor attempted. The exact installed physical
packages are frozen in `environment/requirements-physics.txt`. SQDMetal was loaded
from its pinned source checkout rather than installed with all documentation extras.

Official Palace spheres: analytic-relative errors 0.563%, 1.928%, 3.532%,
consistent with its documented finite-domain/discretization example. This checks
one pipeline, not complex-device accuracy. SQDMetal's source Xmon example was
reproduced with unchanged geometry/materials/FEM/mesh controls, removing GUI
use and replacing machine-specific paths only, and solved successfully.

The first notebook attempt failed because importing `MetalGUI` required optional
PySide6. The successor removed the unused GUI import; no GUI/proprietary dependency
was added. The failure record remains. A real database row was instantiated and
exported using an explicitly new crop/stack; it was not claimed as a faithful
reproduction of its missing-boundary HFSS result.

Final local manifest/plot review also exposed pandas' `Series.subtract` method
being confused with the boolean column in our adapter. E2-09 corrects the keyed
access and independently verifies four signal islands; the SQDMetal mesh path
already used the correct column. Earlier metadata-level checks are superseded,
and a regression test prevents an empty signal list from passing vacuously.

The new four-node motif solves in ~6.3 s with ~370 MiB RSS. Its energy-derived
matrix is finite, symmetric, sign-consistent and positive definite; actual-voltage
energy closure is 6.14e-13 relative. The coarse charge-integral discrepancy remains
large, and the ~61 MHz useful-exchange estimate misses the declared 5–40 MHz
target. These are retained diagnostic risks, not reasons to tune geometry before
convergence. No matrix rescaling, pulse optimization or global BB8 simulation ran.

**Decision:** the local motif is geometry-ready because its structural fields,
mapping and tested simulation path are complete. Numerical convergence, electrical
target satisfaction, gate quality, realistic loading and whole-network transfer
remain separate, visibly pending requirements.
