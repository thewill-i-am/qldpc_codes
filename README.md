# From Physical Layout to Logical Errors — BB8

**William Aguilar Calvo and Dan Fiumara · ECSE 6969**

## Scope

This project is restricted to **BB [[8,2,2]] only**, using the equivalent 2×2
toric construction. The research question is how geometry-induced correlated
coupling changes logical memory failure relative to a fixed baseline and a
matched-marginal independent control.

The methodological source is `Progress_Check_William_Dan (1).pdf` in
`C:\Users\aguilw\Downloads\`. Following the owner's November 6, 2026 direction,
the PDF's larger-code benchmark reproduction is **outside this project's scope**.
Literature citations do not imply reproduction of those benchmarks.

All active documentation, experiment notes and plot labels are in **English**.

## Plan and current milestone

- [Hierarchical project plan and dependencies](PROJECT_PLAN.md).
- [Part 1: corrected BB8 baseline reuse and acceptance plan](docs/PART_1_BB8_BASELINE.md).
- Working branch: **`research/part-1-bb8-baseline`**.

The local starter verifies BB8 matrices and distance, generates a two-transmon
geometry prototype, and runs a Z-only code-capacity development experiment.

The earlier repository contains a more complete corrected BB8 baseline. A
read-only audit verified its artifact hashes, retained independent rebuild,
matrix identity, logical algebra, schedule coverage and three circuit DEMs.
**The baseline has not yet been imported, rebuilt or resampled in this project.**
The next milestone is to adopt and reproduce it rather than recreate it from scratch.

## Environment and commands

Use the existing environment at `/home/aguilw/quantum-metal/.venv/`.
From the project directory:

```bash
source /home/aguilw/quantum-metal/.venv/bin/activate
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"

python -m qldpc_study doctor
python -m qldpc_study code
python -m qldpc_study geometry --spacing-um 150
python -m qldpc_study sweep --shots 1000 --p 0.01 --q 0 0.001 0.005 0.01
python -m pytest -q
```

No package installation is required for these commands. An optional editable
installation, `python -m pip install -e . --no-deps`, registers `qldpc-study`
in the shared environment.

To repeat the read-only reference audit:

```bash
python scripts/audit_reference_baseline.py \
  "/mnt/c/Users/aguilw/Documents/GitHub/Physical_Root_Cause_Mapping_and_Malignancy_Aware_Repair_of_Superconducting_qLDPC_Layouts"
```

Its report is written to `results/reference-audit/audit.json`. It does not
modify the source repository or run historical builders or Monte Carlo sampling.
The current source-record validator differs from its registered historical hash;
that discrepancy is documented in Part 1 and is separate from artifact integrity.

## Implemented development tools

- **Code:** `l=m=2`, `x=S₂⊗I₂`, `y=I₂⊗S₂`, `A=I+x`, `B=I+y`,
  `Hx=[A|B]`, `Hz=[Bᵀ|Aᵀ]`. Checks have weight four. CSS commutation, k=2 and
  exact CSS distance d=2 are verified. The reference uses the same matrix ordering.
- **Geometry:** two headless Quantum Metal `TransmonPocket` components, exported
  as `geometry.json` with WKT shapes and `geometry.png`. Spacing means
  pocket-edge-to-pocket-edge distance. This is not the complete BB8 device.
- **Development sweep:** perfect-syndrome, Z-only code capacity using Stim and
  BP+OSD. Synthetic disjoint ZZ pairs are compared with independent errors of
  equal marginal probability `p+q−2pq`. Pairing is not geometry-derived.
- **Development decoder:** minimum-sum BP, 30 iterations, OSD_0 and fixed assumed
  error probability p. These are starter settings, not the historical baseline's
  product-sum/80-iteration settings.
- **Failure definition:** residual Z outside the Z-stabilizer rowspace. Reports
  include counts, seeds, Wilson intervals and point-estimate baseline ratios.
  A zero-failure baseline yields a null ratio; ratio intervals are not implemented.
- **Reference audit:** read-only SHA-256, algebra, schedule and saved-DEM checks.
  Its PASS status means these scoped checks passed, not that baseline migration
  or the physical-to-logical experiment is complete.

BB8 starter outputs are under `results/bb8/`; geometry outputs are under
`results/geometry/`. Older files under `results/code/` and `results/sweep/`
belong to the initially mistaken 144-qubit construction and are not study inputs.
Use distinct `--output` directories to retain previous runs.

## Remaining scientific work

Adopt the BB8 circuit baseline, define the physical realization, extract converged
Palace capacitances, construct the scheduled Hamiltonian, validate a reduced
channel, inject traceable circuit faults, and estimate logical-rate ratios with
controls and uncertainty. Compare BP+LSD separately. Translate coupling to spacing
only after validating the geometry–coupling relation.

No EM extraction, validated physical channel, spacing crossover or complete
physical-to-logical result is established by this repository's starter runs.
The earlier repository's physics results require independent scope-specific
assessment before reuse.

`doctor` finds Palace through PATH or `PALACE_BIN`. Palace was not on PATH in
the initial session. Qiskit Dynamics was not installed in this venv; QuTiP was.
The historical BB8 builder environment also requires a compatibility review.

## Responsibilities

**William:** geometry, EM extraction and physical modeling.
**Dan:** QEC circuits, fault injection, sampling and decoders.
**Both:** interfaces, channel validation, uncertainty analysis, report and presentation.

## Version control

Git tracks source, tests, documentation and reproducible configuration.
Generated results, environments, caches, `.env` files and local editor settings
are excluded. Keep input configurations outside `results/`.

```bash
git status
git diff
git add <specific-files>
git diff --cached
git commit -m "Describe the change"
git log --oneline
```

Remote repository: https://github.com/thewill-i-am/qldpc_codes

`main` holds the initial project baseline. Part 1 work continues on
`research/part-1-bb8-baseline`. Commit author: William Aguilar-Calvo
(`wil-20-01@live.com`). VS Code's Source Control view (`Ctrl+Shift+G`) can
review and record changes.
