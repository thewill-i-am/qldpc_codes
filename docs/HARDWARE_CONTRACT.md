# E2 Hardware Contract — BB [[8,2,2]] Local Physical Realization

**Decision:** `READY_FOR_GEOMETRY`, scoped to the specified local motif.
**Not established:** `EM_CONVERGED`, `GATE_VALIDATED`, `QEC_PHYSICALLY_VALIDATED`.
**Deadline:** paper and presentation, December 8, 2026.

The executable parameter source is [`configs/hardware.yaml`](../configs/hardware.yaml).
Numerical inputs carry value/unit, source or hypothesis, role, evidence and dependency.
This contract interprets those fields; it does not provide a competing parameter set.
See [research notes](E2_RESEARCH_NOTES.md) for source comparisons and
[executed checks](experiments/E2_physical_realization/note.md) for evidence.

## 1. Architecture and boundary of the decision

**Primary:** grounded Xmon-type, flux-tunable transmons with direct capacitive
check–data interaction. Native entangling operation: an adiabatic conditional-phase
CZ obtained by tuning the higher-frequency check toward its |11>–|20> avoided
crossing, followed by local phase corrections.

The mechanism is supported by Barends et al., Nature 508, 500 (2014), including
its supplementary gate and scheduling discussion. Geometry starts from the
explicitly consulted SQuADDS TransmonCross row 2. The local stack is an explicit
silicon-sheet-PEC simulation model supported by the SQDMetal electrostatic example.
**This combination is a new conditional model**, not the measured sapphire
processor, a measured SQuADDS row, or a transferred pulse calibration. None of
their measured fidelities are assigned to it.

**One fallback:** a floating single-transmon tunable coupler if stable extraction
and spectral/control checks show that direct coupling cannot isolate the desired
interaction. That would require a separate three-mode-cell contract and geometry;
no flip-chip parameters or floating-coupler data have been mixed into the primary.
The double-transmon coupler is not selected.

This decision covers a reproducible **local device motif**, not routing all 16
qubits onto a chip. All 32 BB8 edges remain explicit electrical interfaces. Wrap
links and other orientations have not been fabricated, routed or characterized.
The next geometry work starts with this motif; transfer to the full BB8 network
must retain that qualification boundary rather than copying a local channel to
all edges.

## 2. Frozen baseline and ideal gate mapping

Part 1 retains eight data qubits D0–D7, X ancillas 8–11 and Z ancillas 12–15,
four checks of each type, 32 check–data incidences, four disjoint eight-pair
CNOT layers, three rounds, resets, check Hadamards, final measurement, 16
detectors and two memory observables. SI1000 p=0.001 and product-sum BP+OSD
(80 iterations, OSD_0) remain the reference; BP+LSD is a separate comparison.
The baseline's 24 Pauli tests and 2,272 mechanisms/basis are software evidence.

For every X edge, control=8+row and target=data; for every Z edge,
control=data and target=12+row. With temporal order left-to-right:

```text
H(target) -> corrected CZ(control,target) -> H(target)
```

Matrix products act right-to-left: `CNOT = H_t CZ H_t`. Both directed two-qubit
identities were checked numerically; all 32 mapped incidences match the frozen
Tanner matrices. The gate check proves the **ideal identity only**.

For raw diagonal evolution diag(exp(iθ00),...,exp(iθ11)), remove the global
phase and track local relative phases θ10−θ00 and θ01−θ00. Apply their negatives
as virtual-Z/frame updates and require θ11−θ10−θ01+θ00=π modulo 2π. Spectator-
conditioned phases and off-diagonal/leakage errors cannot be removed as if they
were ordinary one-qubit calibration phases.

`scripts/validate_hardware.py` exports an edge map with directed IDs, local compass
class, periodic-wrap classification, physical serial slot and native macro.
Horizontal, vertical, rotated/JJ-facing and periodic links require separate
geometric validation; X/Z gate direction does not determine geometric equivalence.

## 3. Netlist and electrical identities

Full abstract electrical interface: 16 shared signal nodes, one common reference
GND, two parallel JJ branches per node in a symmetric negligible-inductance SQUID,
and intended capacitive interactions on all 32 Tanner edges. A signal node is
shared across its four interactions; it is never duplicated into independent
edge-specific qubits. Unintended mutual entries are retained when extracted.

First useful edge M0: X0–D4. Correlation motif M1 contains two edges from baseline
layer 1, X0–D4 and X1–D5, with four dynamical islands:

```text
Node order       [X0, D4, X1, D5] = Stim [8, 4, 9, 5]
JJ_i,a / JJ_i,b  node_i <-> GND; each EJmax_i/2, opposite flux phase offsets
C_EM            full 4x4 grounded Maxwell matrix (derived, not fitted)
CJ_i,total      added once to the node diagonal; current explicit approximation is 0
Useful pairs    X0--D4 and X1--D5
Parasitic pairs  X0--X1, D4--D5, X0--D5, X1--D4
```

No separate bus/coupler mode is present. M0 is obtained by omitting the upper
pair in a separately identified geometry, not by deleting rows from M1's matrix.
M1 represents nearby-link spectator effects; measuring M0's intended capacitance
alone would not answer the correlated-noise question.

## 4. Geometry, stack, boundaries and terminations

The cross is the union of horizontal/vertical line segments of half-length 210 µm,
buffered by 15 µm with flat end caps. Its arm-tip extent is **210 µm**, not 225 µm.
The ground clearance is the cross buffered by 30 µm. Each shape is generated
by Quantum Metal 0.8.1 `TransmonCross`, with no connection pads.

- Centers: x=±220 µm; y=±(420+s)/2 µm. Nominal s=100 µm.
- Lower row X0/D4: orientation 0°, symbolic JJ on south arm. Upper row X1/D5:
  orientation 180°, JJ on north arm. Intended facing-tip gap=20 µm.
- Fixed 2×2 mm substrate at x,y=±1 mm; z∈[−280,0] µm; εr=11.45, μr=1.
- Vacuum surrounds substrate to x,y=±1.4 mm and z=±560 µm; εr=1.
- Top metal is a connected grounded sheet outside all clearances, plus four
  isolated signal islands. Ideal electrical ground bonds the plane to the outer
  enclosure. All six outer faces are zero-potential Dirichlet.
- Physical metal assumption: 100 nm Al; electrostatic representation: zero-thickness
  PEC sheet. No resolved oxide, trench, membrane, TSV, bump or second signal tier.
  Thickness/interface sensitivity is pending; no fabrication recipe is claimed.
- Material volumes are explicit in Gmsh/Palace. The saved mesh audit reproduces
  silicon volume 1.12 mm³ and vacuum volume 7.6608 mm³ with positive tetrahedra.
- Junctions are **open gaps during electrostatic extraction**, with symbolic
  lines only. The line does not short the island, specify JJ area, or determine EJ.

All four signal conductors are independent electrostatic terminals. For each
excitation the other signal terminals are held at zero; the physical plane is
always ground, not a floating fifth dynamical node. The adapter preserves the
original SQDMetal config then explicitly maps conductor polygons to IDs, moves
the physical-plane attributes from Terminal to Ground and records the mapping.

For thin internal sheets, Palace v0.16.0 `SurfaceFlux.TwoSided=true` computes the
opposite-normal sum rather than the default average. Use `terminal-V.csv` to
normalize charge/energy: the installed solver used 19.40954 V, not 1 V.

**Readout/control boundary:** the original database readout claw is deliberately
absent from M1. There is no readout resonator or control wire in its CAD; external
capacitive loading is explicitly zero. Preparation/readout/reset and microwave/
flux control are abstract interfaces. This is an **unloaded motif**; it cannot
predict Purcell loss, hardware measurement fidelity or calibrated gate behavior.
Loading must be added as explicit geometry or an independently justified admittance
in a separately labeled future variant before making such claims.

## 5. Capacitance, energy and control parameters

Convention: Q=C_Maxwell V in SI. Cii>0, Cij≤0 for i≠j, with symmetric positive
energy matrix relative to the grounded enclosure/plane. Branch capacitances
cij=−Cij; capacitance-to-ground is the row sum, not generally Cii. Grounding a
node selects a principal submatrix. A truly floating passive node with Qf=0
requires a Schur complement; a floating quantum oscillator must not be eliminated
that way without a dynamical justification.

Use `C_node=C_EM+diag(CJ_total)` once. CJ_total=0 is a declared model approximation
consistent with the reviewed examples, **not a measured zero or an inferred
1 fF**. A future CJ model must identify whether junction capacitance is included
in EM or added explicitly, then repeat the spectrum analysis.

For dimensionless Cooper-pair charges n and phases φ:

```text
H = (2e)^2/2 n^T C_node^-1 n - Σ_i EJ_i(Φ_i) cos φ_i + H_drive(t)
EJ_i(Φ_i) = EJmax_i cos(π Φ_i/Φ0), within the declared symmetric-SQUID range
EC_i/h = e^2 (C_node^-1)_ii / (2h)
g_ij/(2π) ≈ [4e^2/h] (C_node^-1)_ij |<0|n_i|1><0|n_j|1>|
```

The last line is a leading exchange estimate in an isolated-mode basis, not ZZ.
Keep the full multilevel charge interaction for subsequent validation. EJmax/h
inputs for [X0,D4,X1,D5] are [24,18,25,19] GHz, fixed hypotheses. Each SQUID
contains two EJmax/2 branches. Frequencies/anharmonicities are **derived**, not
simultaneously fixed. Broad target bands and full-graph starting rules are in YAML.
No values were retuned after the pilot returned.

Electrostatic lumped extraction is a starting approximation only for these short
islands and facing tips. At 7 GHz, a rough CPW estimate using εeff≈(11.45+1)/2
gives a guided wavelength about 17 mm: a 1 mm feature is about 0.058 wavelengths.
This estimate is not an effective dielectric substituted into the EM domain.
An eigenmode spot check must bound omitted distributed/package modes before
quantitative gate work. Long wrap routes, buses or resonators require explicit
full-wave/eigenmode characterization; they must not be represented by an ideal
capacitance merely because a routing tool returns a path.

For dressed energies at a declared spectator state, define
`ζ_ij=(E11−E10−E01+E00)/ℏ` in rad/s. The conditional term is ℏζ ZZ/4.
To use the PDF convention ℏωZZ ZZ/2, **λ=ωZZ=ζ/2**. An isolated twirl gives
qZZ=sin²(λt/2)=sin²(ζt/4); this is not a prescription for inserting arbitrary
faults or proof of repeated-round fidelity.

Flux pulse family: Φidle+A sin²(πt/T), returning to Φidle=0, with A∈[0,0.3]Φ0
and T=60 ns initially targeted. Amplitude and local phases require calibration
after stable EM and spectral checks; no pulse optimization was performed.
Local H uses temporal Ry(π/2), Rx(π), two 20 ns target rotations. Phase corrections
are zero-duration frame updates. Pulse distortion and flux-line crosstalk are
excluded from this electrostatic motif and remain explicit later assumptions.

## 6. Physical timing variant, controls and memory

**Preserved reference:** Part 1, 165 ns/round, SI1000 unchanged.
**New hypothesis:** `BB8-CZ-serial-v1`, preserving all edges and the order of the
four baseline layers while serializing the eight interactions within each layer
in their saved list order. This addresses the neighboring-CZ restriction in
Barends supplementary p.8 rather than assuming eight parallel gates.

```text
Reset check ancillas                       500 ns
Global X-check H                           40 ns
32 slots: target H + CZ + target H + idle   32 × (40+60+40+10) = 4800 ns
Global X-check H                           40 ns
Check readout                              500 ns
Round total                               5880 ns
Three rounds + final data readout          18140 ns
```

These are targets/interfaces, not measured times. Serial execution is conservative,
not proof that spectral collisions are absent. Global single-qubit H and readout
parallelism is an explicit assumption. Disjoint far-away CZ parallelism would be
a separately validated variant, not silently introduced into these numbers.

In physical layer 1, X0–D4 occupies slot 0 with CZ window [580,640] ns; X1–D5
occupies slot 2 with CZ window [880,940] ns. The other pair is a **dynamical idle
spectator**, not traced out/reset during the first window. Repeated-round starts
are offset by 5880 ns. Slots outside the local motif remain ideal boundary operations
until their environments are modeled; no complete-device quantum propagation is claimed.

Fixed-control spacing study: calibrate only at nominal geometry, then keep EJ,
flux waveform, phases and durations fixed. A separate recalibrated study may
retune bounded amplitude and local phases at fixed duration, retaining its own
controls. Do not merge these interpretations into one curve.

Do not stretch physical time while silently retaining the same decoherence.
A future physical-duration model needs declared T1/Tφ (and leakage/reset) channels
on all gates/idles. Use the same duration/noise model in correlated, marginal-control
and λ=0 arms; retain the original SI1000 experiment as its own software reference.

## 7. Geometric experiment and numerical admission

Sweep **only s**, the vertical edge-to-edge cross-tip spacing, first over
80/120/160 µm after numerical qualification. The row pitch is 420+s µm. Both
rows move symmetrically; each intended pair remains rigid. Ground strip between
row clearances is at least 20 µm. Intended horizontal overlap is 30 µm and intended
gap 20 µm throughout. Orientations, heights, substrate, enclosure, pad shape,
terminal ownership, EJ and control policy remain fixed.

Measure all self/mutual entries, row sums, inverse C, frequencies, useful g and
unintended exchange/ZZ. Movement can alter ground/enclosure loading and useful
coupling even at fixed intended gap; retain those changes. A null or unresolved
correlation signal is a valid outcome. Never replicate one channel on all BB8
pairs or treat channels sharing an ancilla as independent without a check.

Numerical progression:
1. Keep nominal geometry/materials fixed; compare local mesh lengths 12/8/5 µm
   when admitted by resources. Inspect singular edges and local indicators.
2. Compare p=1/2 on suitable meshes; higher order is not assumed cheaper/better.
3. Separate enclosure padding 1/1.5/2 studies from mesh and solver residual tests.
4. Check terminal ownership, volumes, units, signs, reciprocity, positive energy,
   actual voltage normalization, inverse matrix and energy/charge diagnostics.
5. Resolve propagated error before finite-difference sensitivities or optimization.

For a pilot conditional phase signal of 0.2 rad over 60 ns, allocate at most
0.01 rad numerical uncertainty: δλ≤0.01/(60 ns), or 26.5 kHz for δλ/(2π).
This is a signal/error budget, not a universal 1 MHz or percentage criterion.
Also require numerical error below 20% of the reported contrast. Use derivatives
of λ versus individual C entries to derive absolute tolerances for near-zero
mutual terms; if those derivatives or contrasts are unresolved, report bounds.
Mesh stability is not absolute physical accuracy or a statistical confidence interval.

**Observed pilot issues:** charge-based self-capacitances remain 57.9–59.3% below
the energy-derived values on this coarse mesh even after TwoSided correction.
The leading useful-exchange estimates are approximately 61.2/61.4 MHz, outside
the initial 5–40 MHz design target. Neither matrix scaling nor geometry/pulse
fitting was used to hide these observations. Investigate charge integration/
edge resolution and converge EM before acting on the electrical target miss.

## 8. Future dynamics and QEC-channel validation

Converge isolated charge cutoffs 10/14/18 and retained per-node levels 3/4/5;
compare relevant dressed spectra and transition matrix elements. For dynamics,
compare time steps and the final full map, including intermediate and final leakage.
There is no bus to initialize, but spectator states and entanglement must persist.
Ancillas are reset only at the scheduled boundaries; define how leakage is reset
before transferring a model across rounds.

Extract error relative to the intended H/CZ/H operation in a declared calibrated
idle dressed basis: `U_err=U_ideal† U_implemented` (and its channel counterpart).
Desired entanglement is not parasitic error. Compare a coherent reference with
the proposed reduced channel for an informationally complete local input set,
X/Z memory contexts, detector singles/pairs, relevant joint logical events and
one/three repeated rounds. Proposed absolute event tolerance is 1e-3, numerical
dynamics budget 2e-4, and discrepancy below 20% of a resolved correlation contrast.
Retain uncertainty and report unresolved tiny contrasts rather than divide by zero.

Leakage is explicit population outside the computational space. Do not discard it
and renormalize a gate score. If Pauli reduction fails, retain coherent/leakage
models for limited contexts or limit conclusions; do not declare it valid for Stim.

The independent control is the product of the **same one-qubit reduced marginals
in the same insertion windows**, with the same baseline noise, durations and
spectator conditions. Check the composed channel when windows/supports overlap.
This isolates correlation effects and is distinct from pL(λ)/pL(0), which measures
added physical risk relative to zero added coupling. BP+OSD remains primary and
BP+LSD separate; a single distance-two code cannot establish a threshold or
universal safe spacing.

## 9. Resource and record policy; Part 3 entry

Measured WSL host: 6 cores/12 threads, approximately 27 GiB RAM with 25 GiB
available at audit, 32 GiB swap, approximately 931 GiB free project disk. E2
uses one thread, 8 GiB address-space cap, 600 s per subprocess, 500 MiB/run,
and 150k nodes/500k tetrahedra for the motif before PDE. Actual four-node mesh:
20,567 Gmsh nodes, 95,066 tetrahedra; solve about 6.3 s and 370 MiB peak RSS.
The official p=2 Xmon example used about 1.52 GiB and 109.5 s. These are measured
pilots, not estimates of the machine's ultimate capability.

Runs have unique immutable directories. A derived index can be rebuilt even
after an interrupted record. Two successive writes, overwrite rejection and
recovery were tested. Cache is disabled; future cache keys must include geometry,
materials, boundaries, terminal mapping, mesh, full config and solver binary/version.
Resource exhaustion, software failure, solver nonconvergence and physical rejection
must remain separate outcomes. Budgets are not increased automatically.

Start Part 3 with the contracted motif export under the same bounded runner:

```bash
.venv-physics/bin/python scripts/run_e2_smoke.py motif --run-id P3-01-nominal-geometry
```

This generates geometry, mappable volume mesh and a Palace dry-run. It does not
start an EM sweep. The subsequent Part 3 work is independent deterministic
geometry regeneration and resolution studies, preserving the reported diagnostics.
