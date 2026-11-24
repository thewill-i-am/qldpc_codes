# E9S — Prospective geometry-to-coupling-to-risk study

**Branch:** `research/part-9-spacing-study`. **Code:** BB [[8,2,2]] only.
**Registration:** [e9_spacing_study.json](../configs/e9_spacing_study.json).
**Current executable scope:** S0 registration and analytic polygon/conditioning
preflight. No new mesh, PDE solve, physical propagation or sampling is launched
by S0. Subsequent stages are designed here but require executable resource
registration and pointwise admission.

## 1. Question, estimand and geometric distance

For one fixed unloaded silicon/glass/top-ground model, how does the physical
separation of two intended transmon pairs affect complete C(d), intended-gate
functionality and conditional BB8 decoded risk relative to an operationally
matched-independent process?

The finite distance grid is **80, 100, 120, 160 µm**. Distance means minimum
signal-metal edge gap between rows. The row-center distance is 420+d µm; it is
not d. The accepted reference is d=100 µm, with a **2 µm numerical near-edge
mesh**, not a 2 µm device separation. The prior E8 coefficient grid has no
assigned distance and is not used as C(d).

Each row is translated rigidly by ±(d−100)/2 µm from its archived nominal
position. The four crosses, orientations and symbolic junction gaps are
unchanged. Intended within-row tip gap is 20 µm and transverse tip overlap is
30 µm. The minimum ground strip between row clearances is d−60 µm, at least
20 µm over this grid. Signal ownership/order remains [X0,D4,X1,D5], Stim [8,4,9,5].

### Fixed physical footprint and numerical boundaries

Keep silicon, glass and top-ground footprint **2920×3000 µm**, centered at zero,
for every primary geometry. Keep the same physical materials, thicknesses,
grounds and computational exterior. The clearance-to-chip margin changes with
d; do **not** resize the chip to restore a 1 mm margin at each point. That would
vary the physical ground/dielectric footprint alongside spacing.

Nominal x clearance margins remain 1000 µm; y margins are 1010/1000/990/970 µm
for d=80/100/120/160. Primary numerical padding is 1000 µm from the fixed chip
laterally, from the silicon underside downward and from the top ground upward.
Artificial outer faces remain V=0, distinguished from the two physical ground
sheets. Silicon underside/sides and glass sides remain dielectric-vacuum
interfaces. Numerical padding comparisons vary those artificial faces only.

The archived `glass_geometry.py` assumes the frozen nominal source geometry;
its hash checks must not be disabled to feed a spacing overlay. S1 needs a new,
explicit spacing-aware adapter plus its independent terminal/material/mesh audit.

## 2. Physical invariants and genuine C(d)

Use 280 µm silicon (epsilon_r=11.45), 2.2 µm generic glass (epsilon_r=4), sheet
PEC signals/grounds, bare silicon underside, zero readout/control capacitive
load and CJ_total=0. These are model assumptions, not measured fabrication.
Keep EJmax/h=[24,18,25,19] GHz and the same charge/flux Hamiltonian family.

Extract the **complete energy-derived signed Maxwell matrix** at each geometry,
with actual-voltage normalization and all four terminals. Validate symmetry,
positive energy, terminal mapping and solver completion; retain direct-flux
disagreement as a diagnostic, not a replacement/rescaling of C.

Unlike E8's counterfactual inverse-coefficient interpolation, actual C(d) can
change self-capacitances, local spectra and intended couplings. Recompute the
entire inverse, local charge/cosine operators, all six interactions and the
geometry-specific full-arm dressed input. Use that same input within the full
and no-parasitic comparison at each d; do not separately dress the control.
Track mode labeling/continuation and coordinate completion, and reproduce the
nominal endpoint. The preparation/codec remains a declared hypothesis, with
explicit pointwise guards against ambiguities or ill-conditioned completion.

The no-parasitic arm removes only the four cross-pair charge interactions at
that d. The **matched-independent** arm is different: rederive linear CPTP pair
channels by fixing the spectator input and tracing outputs. Require complete
flagged insertion-site pair marginals to match. No state replacement or
universal marginal-matching claim is permitted.

## 3. Fixed and recalibrated controls

The primary curve keeps nominal physical waveforms, amplitudes, durations,
carrier frequencies/phases and virtual-Z angles fixed. The ML finest-reference
result and selected-reference record identify the control anchor; S1 must
resolve the complete executable waveform dependencies and reproduce it before
the physical series is admitted. Changing a local eigenbasis must not silently
retune a drive frequency or redefine away a physical phase error.

The code, three-round schedule, one first-layer local insertion, SI1000 p=.001
and frozen flag-unaware BP+OSD settings remain unchanged. Keep all twelve X/Z ×
dark/randomize × leaked-bit 0/.5/1 contexts, including every leakage sector.
Revalidate the corrected semantic record-index interface for new processes.
E7 closure operators may be reused only after their input/coordinate and
insertion assumptions are checked for each new process.

A recalibrated curve is **deferred to a separate prospective registration**.
Consistent with the base contract, its initial allowed family is bounded flux
amplitude and virtual-Z phases at fixed nominal duration. It needs parameter
bounds, optimizer/stopping rules and resource accounting before execution.
It cannot replace failed primary points. No duration-dependent T1/Tphi or
unconditional hardware improvement is inferred from the fixed SI1000 comparator.

## 4. Numerical precision tied to the actual contrast

The engineering quantity is the full-minus-matched decoded-risk difference
Delta(d,context). Adopt the existing **4e-4 contrast floor** and **20% working
relative criterion**; at that floor the total allowed observed contrast
variation is 8e-5, allocated 4e-5 to EM and 4e-5 to dynamics. These are prospective
working allocations, not certified continuum or hardware uncertainty bounds.

Initial extraction is h=2 µm, p=3, linear residual target 1e-10. At fixed physical
geometry compare h=4/p3 and h=2/p2, with actual cost forecasts before admission.
One nominal tighter-linear comparison (1e-11) and independent exterior checks
are separately registered numerical diagnostics. At the 80/160 µm extrema,
change lateral, below-substrate and above-top-ground padding separately to
1500 µm, without changing the chip. Endpoint padding agreement alone does not
prove uniform interior/domain convergence; restrict any conclusion if that
transfer is unresolved. A difference above budget stops admission; the family
does not automatically refine the owner-selected nominal mesh.

Pass observed EM matrix differences through the **same full Hamiltonian,
controls, interface and decoded-risk functional**. Check gate metrics as well.
For conservative working comparison, sum observed separate numerical contrast
variations; do not exploit cancellation between time/basis/EM settings. Report
each contribution. The charge-cutoff22 and L9 dt=.0125/.00625 ns, L11 dt=.0125 ns
references initialize dynamics; retain the 2e-4 absolute rate check and 1e-9
isometry/channel/marginal guards. Failure stops the point rather than relaxing a
tolerance or assuming an additional, unbudgeted reference will pass.

S0 computes all ten symmetric derivatives **d(C^-1)=-C^-1(dC)C^-1** and matrix
conditioning. This is not d(pL)/dC. The absolute capacitance tolerance remains
**null** until downstream response tests and actual EM comparisons support it.
Do not impose a universal percentage of C or transplant the old 60 ns pilot
phase allocation to the roughly 2031.7 ns physical motif. Response screening
cannot certify unseen matrix directions or convert estimator output into an
error bar. Numerical/model sensitivity, exact finite-model expectations and
Monte Carlo confidence statements remain distinct.

## 5. Intended-function and spacing admission

For each geometry, use the same unpostselected one-block target metric:

- Average target overlap >=0.99.
- Average final leakage <=0.001.
- Worst computational-input final leakage <=0.001.
- Fixed-control duration equals the nominal reference duration, with no hidden
  postselection, physical undressing, reset or phase recalibration.

The nominal reference currently **fails all three aspirations**. A numerically
stable matrix or small logical-risk contrast cannot override that failure.
Failed points may still support explicitly diagnostic conditional curves.
Changing architecture, EJ, loading or control duration is a separate study.

Prospective *conditional tested-point admission* additionally requires, in all
twelve contexts, interface/numerical admission and

```text
Delta(d,context) + summed observed EM/dynamics contrast margin <= 4e-4.
```

This 4e-4 design rule matches the declared resolution floor; it is not a
measured fabrication specification. Negative correlation contrasts are retained,
not absolute-valued. Gate functionality supplies a separate minimum intended
function requirement. Report ideal-baseline and same-d no-parasitic ratios, plus
each process's ratio to its own d=100 reference, without conflating these controls.
Search for factor-two points only in the finite admitted grid. The d=100
reference is not zero coupling or infinite separation.

Return the finite admissible set, potentially disconnected. Its minimum, if any,
is named `smallest_admissible_tested_spacing_um`, never a continuous safe
distance or proof that every larger spacing works. `safe_spacing_um` and the
spatial threshold remain null under unvalidated hardware/preparation/readout
assumptions. No interpolation, extrapolation or monotonically fitted inverse is
registered. No new Monte Carlo cohort is needed for the initial exact
finite-process comparisons; any future sampling must separately specify seeds,
counts, pairedness, stopping and simultaneous95 inference.

## 6. Staged budget and stopping

1. **S0, executable now:** source hashes, four analytic candidates, inverse-C
   conditioning/Jacobian and nominal gate/readiness screen. Zero mesh/PDE/
   propagation/sampling jobs, 120 s cap.
2. **S1:** spacing-aware layered mesh adapter and independent audit; resolve
   waveform dependencies, downstream response/cost pilot and actual host/binary
   availability. Start prospective nominal and widest geometry pilots only after
   measured wall/RSS/disk forecasts and per-job/cumulative caps are registered.
3. **S2:** complete/qualify the finite C(d) family only if S1 admits its costs and
   precision. Reuse the accepted nominal as the reference; same-host nominal
   reproduction is a comparison, not a replacement or retrospective G4 pass.
4. **S3:** pointwise full-H physical arms, matched controls, gate/interface
   validation and decoded-risk analysis, within the same staged cumulative ledger.

The prospective ceiling is **19 four-terminal extractions**: four primary
distances, four h comparisons, four p comparisons, one linear comparison and
six exterior comparisons. This is up to 76 primary terminal solves, not nineteen
single-terminal solves. All failures, pilots and retries consume the same
nineteen-attempt ceiling. At most 118 dynamics attempts cover nineteen matrices
× two physical arms × three numerical references plus four response/cost pilots.
These are maximum design counts, **not an instruction to exhaust them**.

Host-dependent cumulative time, memory and disk limits are intentionally null
until S1's executable resource registration. Count ceilings alone do not admit
execution. The prior h2/p3 reference has 44,450,560 H1 DOF on rs02; the old local
8 GiB geometry allowance and hard-coded remote runner are unsuitable defaults.
Stop at an unaffordable forecast, failed comparability, unresolved precision,
functionality limitation or any registered resource cap. Do not add distances,
reset budget ledgers, retune controls or launch automatic refinement.

## 7. Reproduce the S0 preflight

From the repository root, using the existing project venv (NumPy, Shapely and
PyYAML already present):

```bash
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python scripts/preflight_spacing_study.py
```

The default output is `docs/experiments/E9S_2026-11-10_spacing-preflight/`.
Existing sealed output is checked and reused. Changed inputs require a new
`--output` directory; prior evidence is not overwritten. The readiness result
keeps physical admission false and preserves all null-valued distance claims.
The final E9 report remains a frozen earlier evidence cutoff, not a report of
this proposed campaign.
