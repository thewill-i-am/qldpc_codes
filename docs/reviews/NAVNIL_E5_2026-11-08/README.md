# Review for Navnil: From the Accepted Glass-Stack EM Model to Gate Dynamics

**Prepared for:** Navnil  
**Date:** November 8, 2026  
**Project:** BB [[8,2,2]] correlated-noise study; four-transmon local motif  
**Working branch:** `research/part-5-hamiltonian-dynamics`  
**Purpose:** assess whether the modeling and initial experiment are sensible, and
identify the smallest useful next experiment. **Reviewer response is pending.**

## Executive summary — what we need your advice on

We have an owner-accepted, high-resolution electrostatic solution for a simplified
four-transmon structure with a **2.2 µm glass cover and grounded top plane**. We
implemented a multilevel four-mode charge Hamiltonian and simulated candidate
microwave/flux controls, keeping the extracted capacitance matrix and junction
parameters fixed. The immediate question is whether this is a sound starting
point for investigating spectator/correlated errors, and how to make practical
progress without over-investing in numerical perfection.

**The main result is a poorly functioning initial pulse strategy, not a logical
QEC result.** The finest saved calculation gives approximately **64.47% average
final leakage** for the local two-CNOT sequence, versus **64.56%** when the four
cross-pair interactions are removed. The original 60 ns CZ and 20 ns single-qubit
pulses were hypotheses, not calibrated controls. The same accepted circuit has
only about **34 MHz anharmonicity magnitude** and **2 MHz intended exchange**.
These scales make the assumed short-pulse operation worth questioning.

Some numerical comparisons also fail our registered working tolerance: the
complete-sequence map changes by approximately **0.0012** on halving the time
step, versus a chosen **0.0002** limit. That map-level limit was an implementation
choice, **not a requirement derived from the eventual scientific observable**.
The large control problem is much more apparent than the last numerical digits;
observed refinement differences are nevertheless not certified true-error bounds.

**Our proposed practical direction:** freeze the accepted EM matrix, treat the
current maps as exploratory, review the pulse/frame model, and run a small
isolated-operation pulse study before repeating expensive whole-sequence numerical
checks. Confirm only promising candidates more strictly before quantitative
channel/QEC claims. Preserve every original failed check; do not change it into PASS.

### Requested short response

1. Is our **C → Hamiltonian → drive/frame → computational-map** formulation
   appropriate for this simplified model? Which implementation assumption should
   we check first?
2. Are **20 ns Gaussian, zero-DRAG rotations** and a **60 ns sin-squared CZ** a
   sensible starting point at these frequencies, anharmonicities and couplings?
   Would you prioritize duration, envelope/DRAG, carrier calibration or another issue?
3. Is it reasonable to use the present resolution to **rank exploratory control
   improvements**, and what observable-specific accuracy would you require for
   the next scientific conclusion?
4. What **one small experiment** would you do next? In particular, should we fix
   single-qubit rotations before interpreting any spectator/correlation contrast?

**Reading guide:** sections 1–5 give the physical/model assumptions; sections 6–10
give the actual experiment and numbers; sections 11–13 explain the tolerance issue,
practical proposal and reproduction. Full-precision tables are attached in
[`tables/`](tables/), including all 36 cases and all 30 numerical comparisons.

---

## 1. Scientific question and qualification boundary

The eventual project asks how geometry-derived unintended interactions affect
logical behavior in **BB [[8,2,2]]**, using the chain:

```text
geometry → EM capacitances → circuit Hamiltonian → scheduled dynamics
         → validated reduced channel → circuit faults → logical statistics
```

The current experiment is **the Hamiltonian/scheduled-dynamics stage**, not the
last three stages. We intend eventually to distinguish correlated noise from an
independent control with matched one-qubit marginals. That matched-marginal
comparison has **not** been implemented or validated in this experiment.

The physical model is a **local four-island motif**, not the complete 16-qubit
device. It contains two intended edges, X0–D4 and X1–D5, plus four unintended
cross-pair interactions. The labels map to Stim IDs **[8,4,9,5]**. X0 and X1 are
check ancillas; D4 and D5 are data qubits. We do not transfer one local channel to
all 32 BB8 incidences or claim a chip-wide routing solution.

The preserved software baseline uses SI1000 p=0.001 and primary BP+OSD. Its
120,000-shot reproduction and **165 ns/round** timing are software evidence.
They have not been combined with the new coherent model. The separate physical
schedule hypothesis has **5880 ns/round**, not 165 ns; no physical decoherence
model has been calibrated for those longer durations.

## 2. How we reached the current input

The chronology matters because earlier convergence failures and later project
acceptance are different kinds of evidence:

| Stage | What was actually done | Outcome/qualification |
|---|---|---|
| E1 | Preserved/rebuilt the corrected BB8 baseline; 13 research checks and 120,000 shots | Software baseline reproduced; no hardware validation |
| E2 | Reviewed public geometry/solver sources; constructed an explicit local hardware contract and bounded pilots | Geometry-ready model; early charge/energy and exchange-target issues retained |
| E3 | Eight independent geometry builds at 100/80/120/160 µm; 552 checks | Deterministic local geometry, not EM convergence |
| Original E4 vacuum-box study | 13 solver configurations, 12/8/5 µm and p1/p2, tolerance and padding checks, independent SI P1 audit | Mesh/order and domain criteria failed; linear/static checks passed |
| Old-stack p3 pilot and adaptive study | One fixed-mesh p3 pilot; three later spatial/AMR/order configurations | Useful edge/sensitivity evidence; old G4 failures preserved; different physical stack from current glass model |
| Physical-stack decision | Owner selected 1 mm buffer, glass at 2.2 µm and top ground; bare silicon underside in vacuum | New explicit simplified model, not a numerical correction of old results |
| Glass geometry | Explicit silicon/glass/vacuum mesh; 74 geometry/material/boundary checks | Geometry/configuration accepted |
| First glass EM pilot | Serial p2 attempt, capped at 600 s | Three primary solves finished; timeout before full matrix export |
| Authorized one-hour retry | Same calculation, unchanged physics/numerics | Completed in 1066.224 s; full matrix/algebraic checks passed |
| Serial glass convergence study | Six new configurations; h20/h16/h12, vertical, p1/p2 and residual/estimator controls | Small conditional changes but non-increasing h-trend failed; domain tests deferred |
| Workstation campaign | Eight fresh p2/p3 extractions; exact mesh for each order pair | h12 p2→p3 maximum C change 14.073 fF, conditional change 96.256 Hz; registered p3 h-trend failed |
| Finer-resource investigations | 0.5 µm planar forecast, h4/h5 p3 attempts | No 0.5 µm extraction; h4 global OOM and h5 setup/cgroup failures retained; no successful intermediate fine result |
| Final h2/p3 server extraction | One complete four-terminal solve on rs02 | Successful, high-resolution nominal C; not a new domain/order-convergence proof |
| Owner acceptance, Nov. 8 | Explicitly selected h2/p3 as final nominal EM input | Further EM refinement/domain tests are not prerequisites for using this selected input; historical FAIL/NOT RUN records remain |
| Part 5 attempt 1 | Static/controls ran, first dynamics output hit a missing-directory error | Failure/source/logs preserved; file handling fixed with regression test |
| Part 5 attempt 2 | Complete registered static/control workflow and 36 propagation cases | Implemented workflow; some numerical checks FAIL and initial gate-functionality checks FAIL |

The old p3 pilot used a different stack and is **methodological context only**.
SQuADDS supplied starting cross dimensions, not the reference for our frequency
deltas or a measured calibration of this new four-island stack. All reported h/p
differences compare identified **local simulations**, not simulation minus SQuADDS.

The detailed EM records are linked in section 13. The important present decision
is to use the accepted final matrix rather than reopening an EM campaign by default.

## 3. Physical structure, materials and boundaries

### Geometry and stack

| Parameter | Value | Evidence/assumption |
|---|---|---|
| Each cross | 420 × 420 µm tip-to-tip, 30 µm arm width | Starting cross dimensions from consulted SQuADDS row; geometry independently audited |
| Island-to-coplanar-ground clearance | Nominal 30 µm; neighboring openings can merge | Explicit geometric construction |
| Intended facing-tip gap within each pair | 20 µm | Local-model hypothesis |
| Vertical tip spacing between rows | 100 µm nominal | Selected nominal geometry, not an accepted spacing sweep |
| Centers [X0,D4,X1,D5], µm | [(-220,-260),(220,-260),(-220,260),(220,260)] | Explicit placement |
| All metal islands, bounding box | 860 × 940 µm | Polygon bounds |
| Islands plus clearance openings | 920 × 1000 µm | Polygon bounds |
| Lateral buffer from clearance bounds | 1000 µm on all four sides | Owner-selected simplification |
| Chip/ground/glass/top-ground footprint | **2.92 × 3.00 mm** | Derived from footprint plus buffer |
| Silicon | 280 µm thick, εr=11.45; z=-280 to 0 µm | Inherited material/stack hypothesis; no backside metal |
| Glass | **2.2 µm**, z=0 to +2.2 µm; **εr=4.0** | Thickness/material selected by owner; εr=4 is an explicit generic-glass approximation, not measured cryogenic data |
| Metal representation | Zero-thickness ideal PEC sheets | Physical 100 nm Al was an earlier assumption; not resolved in this electrostatic mesh |
| Top ground | Full finite sheet at z=+2.2 µm | Physical hypothesis, same ideal reference as coplanar ground |
| Glass coverage | Continuous planarized cover, including clearance openings; no air gap | Implementation assumption |

```text
vacuum above a finite grounded sheet
---------------- top ground, V=0, z=+2.2 µm ----------------
glass, homogeneous εr=4.0, thickness 2.2 µm
-------- signal islands + patterned coplanar ground, z=0 ---
silicon, εr=11.45, thickness 280 µm
---------------- bare underside, z=-280 µm -----------------
vacuum below; no backside conductor
```

### Numerical exterior versus physical conductors

The finite chip is surrounded by vacuum. The numerical outer faces impose V=0
**1 mm beyond the chip edges, 1 mm below the substrate and 1 mm above the top
ground**. Bounds are x=±2.46 mm, y=±2.50 mm, z=-1.28 to +1.0022 mm.
These outer faces approximate exterior potential decay; they are **not an exact
open boundary or a measured package enclosure**. Domain independence remains
unestablished. The top sheet at +2.2 µm, by contrast, is part of the chosen device.
The owner's acceptance permits this nominal model as input without turning the
old domain checks into PASS.

For each Maxwell extraction, one signal terminal is excited, the other three
signals and both grounds are held at zero, with dielectric continuity at bare
material interfaces. The reference ground is excluded from the four-node matrix.

### Other physical assumptions

- EJmax/h is fixed at **[24,18,25,19] GHz**; no fit after extraction.
- Symmetric effective SQUIDs, negligible loop inductance, zero charge offset and
  idle flux zero; flux control is limited to [0,0.3] Phi0.
- **CJ_total=0 fF** is an approximation, not a measured zero; no extra shunt or
  duplicated junction capacitance is silently added.
- Readout resonators/claws/control-wire loads are absent; their capacitive load
  is explicitly zero. Controls are ideal interfaces, not a simulated wiring network.
- Ground connection is ideal; no ground-via/return inductance is included.
- Part 5 is **closed-system coherent dynamics**: no T1, Tphi, glass dielectric-loss,
  thermal-excitation, pulse distortion, flux-line cross-talk or reset model.
- The zero loss tangent in the electrostatic setup does not establish lossless
  glass or long coherence. Distributed/package modes have not been independently
  bounded by an eigenmode study; this remains a limitation on physical gate claims.

### Geometry picture

![Actual saved glass-stack structure and h12/p2 mesh](../../visualizations/glass_h12_p2/structure_and_mesh.png)

This figure shows the **same nominal physical geometry with the earlier h12/p2
mesh**, not the final h2/p3 mesh. The top ground/glass are hidden in its top-view
rendering. Section z scales are expanded. Sharp-edge EM meshing and quantum
time-step/retained-level convergence are different numerical questions.

## 4. Accepted EM result and what it establishes

The selected artifact is
[`data/em/bb8_glass_h2_p3_final.json`](../../../data/em/bb8_glass_h2_p3_final.json).
The signed **Maxwell C in fF**, ordered [X0,D4,X1,D5], is approximately:

```text
583.560573  -1.030762  -0.241450  -0.068289
 -1.030762 583.557805  -0.068290  -0.241452
 -0.241450  -0.068290 583.559375  -1.030753
 -0.068289  -0.241452  -1.030753 583.560653
```

Full precision C and inverse C are in the artifact and attached capsule.
Convention: **Q=C V**; positive mutual branch capacitance is **-Cij**. Cii includes
mutual loading; capacitance to reference ground is the **row sum**, approximately
582.217–582.220 fF. No matrix scaling, fitting or estimator averaging was applied.

| Final h2/p3 extraction | Value |
|---|---:|
| Palace | 0.16.0, changeset `869ee5c` |
| Host / MPI | rs02, six ranks, one thread per rank |
| Nodes / tetrahedra | 1,694,016 / 9,734,934 |
| H1 field DoF | **44,450,560** |
| Primary iterations per terminal | **151,151,150,150** |
| Exit code | **0** |
| Runtime | **62,372.93 s ≈17 h 20 min** |
| Memory evidence | Approximately 255.75 GiB sampled summed RSS after monitor handover; not unique physical memory or a recovered full-run monitor peak |
| Energy/voltage closure | 6.39e-13 relative |
| Inverse consistency | 2.15e-13 relative |
| Signs / positive energy / row sums | PASS |
| Direct-flux self deficit versus energy C | **About 5.1%** |
| h12/p3→h2/p3 maximum self/mutual change | **1.341% / 4.450%** |
| Corresponding unintended conditional movement | **81.959 Hz; 3.09e-5 rad over 60 ns** |
| Maximum isolated f01 movement | **16.876 MHz**, a separate observable |

Direct-flux disagreement is **not** demonstrated true error of energy C.
The h12/h2 comparison includes an unequal mesh step and another binary/dependency
build; it is not a clean same-build convergence certificate. There is no successful
h4/h5 intermediate extraction or h2 order/vertical pair. All of that remains
recorded. The owner selected the h2 solution as accurate enough for nominal
modeling; **project acceptance and numerical convergence proof are separate**.

The accepted mesh SHA-256 is
`74df7c0d017539bac9bb02883e6a0f477801806f4b13552a7c9aa6275cf941e8`.
Bulk mesh/field data remain in ignored remote results; this review verifies the
compact evidence and hash chain, not a new local byte audit of the remote bulk mesh.

## 5. Circuit/Hamiltonian model

With dimensionless Cooper-pair charges n and phases phi:

```text
C_node = C_EM + diag(CJ_total)                       (CJ_total=0 here)
H = (2e)^2/2 n^T C_node^-1 n
    - sum_i EJmax_i cos(pi Phi_i/Phi0) cos(phi_i)
    + H_drive(t)
EC_i/h = e^2 (C_node^-1)_ii/(2h)
pair coefficient in H/h = [4e^2/h (C_node^-1)_ij] n_i n_j, i<j
```

The inverse is taken from the **whole** node matrix. No floating quantum mode is
eliminated, and no Schur complement or deletion of mutually loaded signal rows
is used to define the full arm. All six pair interactions, counter-rotating terms
and off-diagonal projected cosine terms are retained. We do **not** propagate a
ZZ-only, harmonic/Duffing or rotating-wave Hamiltonian.

### Basis and computational states

- Each isolated mode is diagonalized in charge states -N..N: **37 states at N=18**,
  **45 at N=22**.
- Its lowest L **idle** eigenstates form a fixed local basis. Both n and cos(phi)
  are projected into it; flux changes the complete projected local Hamiltonian.
  This is not an instantaneous-eigenbasis/adiabatic approximation.
- Static checks used **L=3,4,5,7,9**. Dynamics used **L=7 and 9**, hence total
  dimensions **2401 and 6561**. These are not the EM polynomial orders p2/p3.
- The 16 binary inputs are maximum-overlap assigned to idle **dressed** eigenstates
  of the full interacting Hamiltonian, with a deterministic phase gauge. Minimum
  assignment weight is about **0.997279**, above the working 0.5 guard.
- A fixed idle-basis projection can become inaccurate under large flux/drive;
  static idle convergence is not assumed to imply dynamic-basis convergence.

### Static values used for the controls

| Node | f01 (GHz) | Anharmonicity (MHz) | EC/h (MHz) |
|---|---:|---:|---:|
| X0 | 2.49086 | -34.238 | 33.1933 |
| D4 | 2.15257 | -34.412 | 33.1934 |
| X1 | 2.54293 | -34.216 | 33.1934 |
| D5 | 2.21249 | -34.377 | 33.1933 |

Leading isolated-mode exchange estimates are about **2.045 MHz for X0–D4** and
**2.095 MHz for X1–D5**, expressed as g/(2pi). For X0–X1 and D4–D5 they are about
**0.521 and 0.452 MHz**, and the diagonal cross-pair estimates are about **0.139 MHz**.
These are leading estimates, not fitted gate parameters or effective ZZ rates.

For comparison, the old target bands were **4–7 GHz**, anharmonicity **-400 to
-100 MHz**, and intended exchange **5–40 MHz**. The glass-loaded model lies outside
those targets under the inherited EJ hypotheses. Accepting the C extraction does
not establish that those electrical or gate-design targets were met.

The idle conditional-interaction diagnostic is

```text
f_lambda,ij = lambda_ij/(2*pi) = (E11-E10-E01+E00)/(2 h)
```

with the other two dressed computational labels fixed at zero. H2 saved values
are approximately **-11.958 kHz for X0–X1**, **-5.691 kHz for D4–D5**, and
**-16.74 / -9.50 Hz** for the diagonal cross pairs. It is not an isolated f01,
spectator-independent global ZZ term, gate infidelity or fault probability.
For an isolated ZZ term, `H/hbar=lambda ZZ/2`, and evolution `exp(-iHt/hbar)`,
the unitary conditional diagonal-phase contrast is **-2 lambda t** (modulo 2pi),
with magnitude **2|lambda t|**. Earlier EM stability tables instead reported
`delta_phi_lambda=delta_lambda*t`. These conventions must not be interchanged.

## 6. Actual pulse assumptions and bounded selection

### Flux pulse

```text
Phi(t)/Phi0 = A sin^2(pi*(t-start)/T),  start<t<start+T
Phi(t)=0 outside that window; T=60 ns; 0<=A<=0.3
```

Only the higher-frequency check is flux-pulsed for each intended pair. The original
name “adiabatic CZ” describes the intended mechanism; adiabaticity and CZ phase
are **not established** for this 60 ns waveform. Isolated-coefficient |11>–|20>
crossings lie at **0.21836 Phi0** and **0.21347 Phi0** for the two pairs.

Selection used a coefficient-restricted pair model: retain the intended pair's
entries of the full inverse C and its EC values. This is a **Hamiltonian control
restriction**, not a physical two-island EM extraction. A 17-point amplitude grid
over [0,0.3] (spacing 0.01875), then at most 12 bounded search iterations around
the best grid point, used L=7, N=18, dt=0.1 ns and fixed T=60 ns. The objective was
average CZ overlap after local phase corrections. This is limited search, not a
global optimum or an experimental calibration.

| Pair | Selected A/Phi0 | Check/data relative-phase corrections (rad) | Pair-only corrected CZ overlap |
|---|---:|---|---:|
| X0–D4 | 0.2782286 | [1.0340937, 0.0020215] | **0.403323** |
| X1–D5 | 0.2197879 | [0.1461919, 0.0145590] | **0.401629** |

The corrections are derived in that pair-only context and frozen for both
four-mode arms. A successful optimizer stop is **not** a successful gate.

### Microwave rotations

Each nominal H uses temporal **Ry(pi/2), then Rx(pi)**, two rotations of **20 ns**
each. In the local isolated rotating frame, their ideal product is H up to global
phase. The actual simulation uses a **full cosine carrier through n**, not ideal
instantaneous H gates or an RWA drive:

```text
g(t) = exp[-(t-start-T/2)^2/(2 sigma^2)], sigma=T/4=5 ns
H_drive/h = a_GHz g(t) cos[2*pi f_GHz*(t-t_origin)+phase] n/n01
a_GHz = scale*theta/(2*pi*integral_0^T g(t) dt)
```

T and dt are in ns, f and a in GHz; `n01` is positive in the chosen local gauge.
The carrier is the isolated idle f01. Phase is **0 for X(pi)** and **-pi/2 for
positive Y(pi/2)** with this convention; an independent two-level test checks the
quadrature sign. The complete local H is propagated, including off-resonant
transitions. There is **no DRAG term, carrier-detuning optimization, line filter,
AWG distortion or voltage-to-device calibration**.

**Envelope detail for review:** the Gaussian is hard-truncated at 0 and T. Just
inside either endpoint it equals `exp(-2)=0.1353` of its peak, then is zero outside.
It is not a smoothly zero-ended Gaussian. This can introduce spectral wings and
is a candidate control-model issue; it has not been isolated as the cause of the
observed leakage. Even an untruncated sigma=5 ns Gaussian has an amplitude-Fourier
width scale `1/(2*pi*sigma)≈31.8 MHz`, comparable to the anharmonicity magnitude.

The amplitude scale alone was optimized over [0.5,1.5], independently for D4/D5
X(pi) and Y(pi/2), with L=9, N=18, dt=0.05 ns, at most 18 iterations. There was
no simultaneous amplitude/phase/DRAG/duration optimization.

| Node / pulse | Scale | Average target overlap | Average leakage | Worst leakage |
|---|---:|---:|---:|---:|
| D4 X(pi) | 0.652783 | **56.51%** | **25.37%** | 50.65% |
| D4 Y(pi/2) | 0.641812 | **86.21%** | **8.59%** | 17.18% |
| D5 X(pi) | 0.651796 | **56.40%** | **25.42%** | 50.74% |
| D5 Y(pi/2) | 0.641854 | **86.21%** | **8.59%** | 17.18% |

These numerical candidates already perform poorly in isolated-node tests.
`single_qubit_controls.csv` attaches the exact carriers, scales, normalized drive
amplitudes and trial counts. None is represented as a measured hardware fidelity.

### Virtual-Z extension needs scrutiny

The implementation applies the selected local phase correction as an ideal
unitary within the idle-dressed computational subspace and **identity outside
it**. This is an explicit leakage-space extension, not a microscopic control-line
derivation. In a sequence with large leakage and possible return from higher
states, that extension and its relation to microwave carrier/frame updates can
matter. We specifically request your assessment before attributing every observed
effect to device physics or treating the sequence as realistic calibrated control.

## 7. Exactly what schedule was simulated

We compile the preserved layer-1 edge list. Local X0–D4 is slot 0; local X1–D5
is slot 2. The 150 ns intervening slot acts on unmodeled distant modes and is
represented as **local idle**, not as a simulated external gate/environment.

| Absolute time (ns) | Operation in the four-mode simulation |
|---|---|
| 540–560 / 560–580 | D4 Ry(pi/2) / Rx(pi) |
| 580–640 | Flux pulse on X0, intended CZ with D4 |
| 640 | Fixed pair-derived virtual-Z corrections |
| 640–660 / 660–680 | D4 Ry(pi/2) / Rx(pi) |
| 680–690 | Local settling idle |
| 690–840 | Distant slot represented as local idle |
| 840–860 / 860–880 | D5 Ry(pi/2) / Rx(pi) |
| 880–940 | Flux pulse on X1, intended CZ with D5 |
| 940 | Fixed pair-derived virtual-Z corrections |
| 940–960 / 960–980 | D5 Ry(pi/2) / Rx(pi) |
| 980–990 | Local settling idle |

The coherent window is **450 ns**. Both pairs remain dynamical through it, and
no spectator reset, trace-out or reinitialization occurs between the macros.
The microwave reference clock has t_origin=540 ns. The ideal target is the product
of directed CNOTs X0→D4 and X1→D5. The global reset/H preparation before 540 ns is
outside this local map; it is not an explicit physical reset simulation.

We also simulate each **individual 60 ns CZ window**, with all four modes present,
so two-qubit pulse problems can be distinguished from the longer schedule.

## 8. Comparison arms, outputs and definitions

**Full arm:** all six inverse-C charge interactions.  
**No-parasitic arm:** remove only X0–X1, D4–D5, X0–D5 and D4–X1 interaction
coefficients; keep intended pairs, inverse-C diagonals, EJ, pulses, durations and
the **same full-arm idle dressed input/output embedding**. C is not refitted.

The no-parasitic arm is a diagnostic Hamiltonian intervention, **not an
independent channel with matched one-qubit marginals** and not an EM result.

We propagate an isometry W with **16 computational input columns** through the
retained multilevel space. Projection onto the final idle dressed computational
subspace gives a 16×16 map M. We remove only known isolated local precession:

```text
M = diag[exp(+i 2*pi sum_i bit_i*f01_i*T)] V_comp^dagger W
U_error,comp = U_ideal^dagger M
```

We do **not** divide out the full interacting idle evolution, static ZZ or
spectator-conditioned phase. The projected map is generally trace-decreasing;
it is not relabeled as a trace-preserving qubit channel by normalization.

For dimension d=16:

```text
average target-state overlap = [Tr(M^dagger M) + |Tr(U_ideal^dagger M)|^2]/[d(d+1)]
average final leakage        = 1 - Tr(M^dagger M)/d
worst final leakage         = 1 - lambda_min(M^dagger M)
```

Worst leakage ranges over arbitrary computational superpositions, not just the
16 basis states. Average overlap includes lost computational population and is
**not** a leakage-conditioned gate fidelity. Pair-only/isolated scores average
over d=4/d=2, respectively, and are not directly comparable to d=16 scores.

We additionally save all diagonal conditional phases and sampled intermediate
population outside the **instantaneous isolated-node binary subspace**, every
5 ns. Intermediate excursions include dressing and intentional avoided-crossing
population. A separate idle-dressed departure trace is retained. A sampled peak
is not a continuous-time maximum or a final gate-leakage metric.

## 9. Numerical method, checks and complete run set

The propagator uses a fourth-order symmetric **Yoshida composition** of midpoint
local-H / exact commuting charge-interaction Strang steps. All `n_i n_j` terms
commute with each other and their combined exponential is diagonal in the tensor
product of local charge-operator eigenbases. The local and interaction pieces do
not commute with each other; time-step comparisons test that splitting error.
Each substep is unitary in the retained space. Unitarity/isometry preservation
alone cannot establish that the retained basis or time resolution is sufficient.

**36 completed cases, not a statistical sample:**

| Retained levels / cutoff | Time steps (ns) | Contexts × arms | Cases |
|---|---|---:|---:|
| L7 / N18 | 0.1, 0.05, 0.025 | 3 × 2 | 18 |
| L9 / N18 | 0.05, 0.025 | 3 × 2 | 12 |
| L9 / N22 | 0.025 | 3 × 2 | 6 |

The contexts are CZ X0–D4, CZ X1–D5 and the complete local sequence. At most one
conditional extra time refinement was allowed; 0.025 ns was that refinement.
**No 0.0125 ns or 11-level physical-context run has been performed.**

Numerical map comparisons align **one global phase only**, then measure
`||M_b exp(-i phase)-M_a||_2`. No per-state phase fitting is used to reduce the
numerical difference. An observed difference is not a certified bound on either
approximation's error or a stochastic confidence interval.

| Check | Observed | Original status |
|---|---|---|
| Isometry `||W†W-I||_2` | Maximum **4.56e-10** over 36 cases; limit 1e-9 | PASS |
| Idle basis/cutoff phase | About **1.87e-7 rad** in the E5 combined diagnostic; limit 0.001 rad | PASS |
| Charge cutoff N18→N22 at L9 | Map differences <=**2.41e-10** | PASS |
| Single-CZ dt 0.05→0.025, L7/L9 | Map differences **4.25–4.55e-5** | PASS |
| Sequence dt 0.05→0.025, L7/L9 | Map differences **1.21–1.22e-3**, versus 2e-4 | FAIL |
| Sequence worst-leakage time-step change | **2.26–2.38e-4 probability = 0.0226–0.0238 percentage points**, versus 0.02 points | FAIL |
| CZ X0–D4, L7→L9 at dt=0.025 | Map difference about **5.34e-4** | FAIL |
| CZ X1–D5, L7→L9 | Map differences **1.05–1.61e-5** | PASS |
| Sequence L7→L9 | Map differences **5.47–5.48e-4** | FAIL |

The initial L7 sequence dt 0.1→0.05 difference was about **0.0187–0.0188**;
the next halving reduced that substantially. That is useful evidence, but not a
reason to overwrite the predeclared remaining FAIL. `numerical_comparisons.csv`
attaches all 30 comparisons, including recomputed **average** leakage differences
separately from the original **worst** leakage check.

For practical scale, the L9 full sequence's **average** final leakage changes by
about **0.0386 percentage points** between 0.05 and 0.025 ns, and its average
target overlap by about **0.00510 percentage points**. These observed differences
are small compared with ~64.47% leakage, but they are not certified error bars.
The original 0.0226-point number above refers to **worst**, not average, leakage.

## 10. Operation results and what we can infer

At the finest saved settings **L9, N22, dt=0.025 ns**:

| Context | Arm | Average target overlap | Average final leakage | Worst final leakage |
|---|---|---:|---:|---:|
| CZ X0–D4 | Full | **30.08%** | **1.603%** | **6.397%** |
| CZ X0–D4 | No parasitic | 30.07% | 1.732% | 6.910% |
| CZ X1–D5 | Full | **29.82%** | **1.763%** | **7.049%** |
| CZ X1–D5 | No parasitic | 29.85% | 1.495% | 5.984% |
| Two-CNOT sequence | Full | **2.702%** | **64.473%** | **96.274%** |
| Two-CNOT sequence | No parasitic | 2.730% | 64.562% | 96.114% |

Numbers are provisional where the numerical comparisons above failed; extra
digits are supplied for traceability, not a precision guarantee. For the first
CZ candidate, the ground-spectator conditional phase is about **-0.0064 rad**, not
pi. High diagonal survival alone would not make it a CZ.

Full/no-parasitic endpoint-map contrasts are about **0.0364, 0.0456 and 0.0836**
in operator norm for the two CZ windows and sequence. They are not probabilities
of correlated faults. They do not establish a logical-noise benefit or harm.

![Saved initial pulse/dynamics results](../../experiments/E5_2026-11-08_nominal-dynamics-02/diagnostics.png)

### Working interpretation, with limits

1. The implementation and integrity tests support the claim that we are evolving
   the declared finite Hamiltonian consistently. They do not certify the real device.
2. The tested pulse candidates are poor even in isolated/pair models and in the
   no-parasitic arm. It would be misleading to attribute all of the ~64% leakage
   to parasitic correlations or immediately convert it into a QEC noise channel.
3. Weak anharmonicity, short/hard-truncated zero-DRAG rotations, short flux
   excursions, limited amplitude-only optimization and the idealized frame extension
   are concrete issues for review. Their individual causal contributions have
   **not** been experimentally separated here.
4. The observed numerical changes are much smaller than the order-one control
   failure, making exploratory control development reasonable. They still do not
   justify quoting a final gate fidelity or small correlation contrast at arbitrary
   precision. We have not established an error bar of ±0.0002 on the results.
5. These results do not show that every possible waveform/duration fails, nor do
   they require repeating the owner-accepted EM calculation by default.

## 11. Why the tolerances were chosen — and where we were too rigid

The distinction between **numerical agreement**, **gate performance** and **final
scientific precision** is central to this review.

| Criterion | Origin | What is and is not justified |
|---|---|---|
| EM mesh/order phase allocation 0.005 rad / 60 ns = **13.263 kHz** | E2 assumed 0.2 rad pilot signal → 0.01 rad total numerical allowance (5%) → half allocated to mesh/order | Documented heuristic, not derived from a measured spacing contrast or final logical observable. Larger than the current ~12 kHz idle parasitic diagnostic. |
| Later channel event difference <=**1e-3** | Proposed hardware-contract channel-validation tolerance | Future target, not demonstrated sensitivity of this circuit/detector context. |
| Numerical dynamics contribution <=**2e-4** | Hardware-contract budget intended to consume part of the later event tolerance | A working allocation; no completed propagation to logical statistics. |
| E5 map operator-norm difference <=**2e-4** | **Assistant-selected implementation criterion**, borrowing the numerical budget's value | No derivation from the future event observable. It is not a 0.02% gate-error rule and not a physical law. |
| E5 absolute leakage difference <=**2e-4** | Working numerical allocation in the new E5 protocol | Equals **0.02 percentage points**; this is agreement between calculations, not maximum allowed gate leakage. |
| E5 gate overlap >=**0.99**, worst leakage <=**0.001** | Exploratory gate-functionality criteria selected in the E5 implementation | Useful flags, but not specifications supplied by Navnil or derived from BB8 logical sensitivity. |
| Isometry defect <=**1e-9** | Engineering check on unitary numerical propagation | Checks algebraic evolution; does not ensure physical-model or truncation adequacy. |

The protocol was registered before these simulations, so its original FAILs stay.
However, making every map pass 2e-4 **before any exploratory pulse improvement**
was unnecessarily restrictive for the immediate question “why are these gates
performing so poorly?” The user has explicitly asked for practical progress.

**Proposed change in workflow, not in historical results:** use the present
resolution and saved control cases as exploratory evidence; select the next
scientific observable and justify its required accuracy before a confirmatory
claim. Spend stricter numerical effort on a promising control candidate or a
resolved small correlation effect. Do not retroactively relabel original G5 checks
or claim that a map norm is itself an event/logical-failure probability.

## 12. Practical next experiment for your review — NOT EXECUTED

We propose keeping accepted C, EJ and the nominal physical structure fixed, and
starting with a **small isolated single-qubit control study** rather than another
EM or whole-sequence refinement campaign:

1. Check the charge-drive normalization, rotating-frame convention, hard envelope
   truncation and leakage-space frame policy against your preferred formulation.
2. Compare a few rotation durations, for example **20/40/80 ns**, on D4 and D5,
   recalibrating the scalar amplitude for each duration. Both X(pi) and Y(pi/2)
   would give **12 isolated operation settings**, not a large four-mode sweep.
   These values are illustrative, **not a registered or executed experiment**.
3. Decide whether a smoothly zero-ended envelope, DRAG or carrier-detuning/phase
   calibration should be the next single controlled change. Avoid launching a
   broad multi-parameter search before understanding the baseline.
4. Once single-qubit operations are reasonable, review the intended-pair CZ
   duration/envelope before reinserting it into the full spectator schedule.
   The existing 60 ns value is not a measured timing requirement.
5. Confirm the promising candidate with a finer time step/larger retained basis,
   using a tolerance connected to the chosen output. Retain the same candidate
   and controls between full and no-parasitic arms for that comparison.

If durations change, regenerate and explicitly label the physical schedule and
later duration-dependent decoherence assumptions. Do not silently keep a 5880 ns
round or transplant the original SI1000 noise into a different physical timing.

For now there is **no accepted Part 6 reduced noise channel**, no physical QEC
injection, no new logical-failure sampling and no validated spacing rule. The
original G5 numerical assessment remains open. Your review can guide exploration
without requiring that every preliminary pulse candidate be numerically perfected.

## 13. Reproduction, costs, provenance and complete attachments

### Implementation and reproducible experiment

- [`hamiltonian.py`](../../../src/qldpc_study/hamiltonian.py): full charge/cosine
  model, fixed projection, couplings, static dressed-label assignment.
- [`dynamics.py`](../../../src/qldpc_study/dynamics.py): finite pulses, fourth-order
  splitting, frames, maps, leakage, metric definitions.
- [`controls.py`](../../../src/qldpc_study/controls.py): isolated/pair candidate
  selection, flux scans and actual schedule compilation.
- [`e5_dynamics.json`](../../../configs/e5_dynamics.json) and
  [Part 5 protocol](../../PART_5_HAMILTONIAN_DYNAMICS.md): original registered choices.
- [Completed E5 report](../../experiments/E5_2026-11-08_nominal-dynamics-02/note.md),
  [initial failed attempt](../../experiments/E5_2026-11-08_nominal-dynamics/note.md),
  [machine-readable summary](../../experiments/E5_2026-11-08_nominal-dynamics-02/summary.json).
- [Final accepted EM report](../../experiments/GF_2026-11-07_h2-p3-rs02/note.md),
  [owner acceptance](../../experiments/GF_2026-11-07_h2-p3-rs02/owner_acceptance.json),
  [workstation p2/p3 comparisons](../../experiments/GC_2026-11-07_workstation-02/note.md),
  [earlier tolerance/sensitivity review](../E4R_2026-11-06_precision-and-sensitivity/README.md).

To reproduce the **original**, not the proposed next experiment, use a new ID:

```bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
/home/aguilw/quantum-metal/.venv/bin/python scripts/run_e5_dynamics.py register --run-id E5_new_unique_id
/home/aguilw/quantum-metal/.venv/bin/python scripts/run_e5_dynamics.py run --run-id E5_new_unique_id
/home/aguilw/quantum-metal/.venv/bin/python scripts/export_e5_record.py --run-id E5_new_unique_id
```

Part 5 uses the existing local NumPy/SciPy/PyYAML environment; it does not need
Palace or the bulk EM mesh once the accepted matrix is loaded. No shared dependency
was changed. Files live at `C:\Users\aguilw\qldpc-correlated-noise`, with numerical
workers launched through Linux/WSL. Server and workstation EM builds are separately
identified in their provenance; they should not be assumed to be bit-identical.

| E5 execution / verification | Observed |
|---|---:|
| Initial attempt | 40.132 s; missing `cases/` parent at first dynamics output; retained as failure |
| Corrected complete run | **2852.214 s ≈47 min 32 s** |
| Complete propagation cases | **36** |
| Limits | One thread; 8 GiB; 3600 s/worker; 4 h campaign; 500 MiB output |
| Maximum GNU-time worker RSS | **255.6 MiB** |
| Raw successful run | **71.7 MiB**, under ignored `results/e5/` |
| Tests | **56 passed**, including 11 new Part 5 tests |
| Completed record verification | **292 compact / 323 raw file hashes**, all 36 map/metric readbacks |
| Initial-failure verification | **42 compact / 39 raw hashes** |
| Preserved software baseline | **33 inputs unchanged** |

Independent tests cover full charge-basis spectrum agreement at idle/flux, exact
interaction exponentiation, time-dependent DOP853 comparison and refinement,
uncoupled limits, leakage without renormalization, virtual frames, agreement with
the earlier static diagnostic, drive quadrature, directed CNOT/schedule mapping
and file-persistence integration. These are implementation checks, not independent
hardware/model validation. Full and control embeddings/targets were verified identical.

### Attached complete numerical tables

- [`all_36_cases.csv`](tables/all_36_cases.csv): every physical-context calculation,
  its settings, overlap, average/worst leakage, sampled departure and isometry check.
- [`numerical_comparisons.csv`](tables/numerical_comparisons.csv): all 30 numerical
  comparisons, original status, map norm, average/worst leakage changes and units.
- [`single_qubit_controls.csv`](tables/single_qubit_controls.csv): four selected
  rotations, carrier/scale/envelope numbers, isolated outcomes and trial counts.
- [`pair_controls.csv`](tables/pair_controls.csv): both flux candidates,
  corrections, pair-only scores, crossing locations and trial counts.
- [`spectrum.csv`](tables/spectrum.csv): full-precision static inputs/outputs per node.
- [`review_capsule.json`](tables/review_capsule.json): exact C/inverse/provenance,
  original protocol, **all control search trials**, original summary and verification.
- [`MANIFEST.json`](tables/MANIFEST.json): source/table hashes and original-record
  verification counts. Regenerate into a new directory with
  `python3 scripts/build_navnil_e5_review.py --output /tmp/opencode/navnil_review_new`.

The table builder uses only the Python standard library, verifies preserved
records, and performs saved-data extraction/scalar arithmetic. **It launches no
new EM, dynamics or QEC run.** Authored discussion in this document is outside the
table manifest; original experiment manifests and FAIL statuses are unchanged.

This review has been prepared on the Part 5 working branch. It has **not been
sent to Navnil or endorsed by him**. It requests methodological guidance, not a
retroactive approval or a claim that the original numerical/gate criteria passed.
