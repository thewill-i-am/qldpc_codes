# Part 5 — Full Four-Mode Hamiltonian and Initial Scheduled Dynamics

**Software/workflow implemented; registered experiment COMPLETED.**
**Numerical validation: BLOCKED. Tested gate functionality: FAIL. E6/QEC: NOT RUN.**

This is the first full Part 5 implementation on
`research/part-5-hamiltonian-dynamics`, using the owner-accepted nominal h2/p3
glass-stack matrix. It implements the capacitance-to-Hamiltonian map, flux spectrum,
finite microwave/flux controls, dynamic spectator context, a no-parasitic control,
complete computational-input isometries, leakage, and time-step/level/cutoff tests.
The negative findings below are retained; an implemented pipeline is not a claim
that the proposed pulses or final numerical resolution have been validated.

![Dynamics and numerical checks](diagnostics.png)

## 1. Fixed inputs and implemented physics

Protocol: `configs/e5_dynamics.json`, registered before physical-context dynamics.
The numerical protocol is `docs/PART_5_HAMILTONIAN_DYNAMICS.md`. Input artifact:
`data/em/bb8_glass_h2_p3_final.json`, including its source-result/acceptance/contract
hash chain. Node order is **[X0,D4,X1,D5]**. The accepted C, EJmax/h=[24,18,25,19]
GHz, idle flux zero and the explicit CJ=0 approximation are fixed. No EM extraction,
geometry change, matrix fitting, EJ retuning or QEC sampling was performed.

`src/qldpc_study/hamiltonian.py` constructs the full multilevel charge Hamiltonian:

```text
H = (2e)^2/2 n^T C_node^-1 n - sum_i EJ_i(Phi_i) cos(phi_i) + H_drive(t)
EJ_i(Phi_i) = EJmax_i cos(pi Phi_i/Phi0)
```

Every one of the six capacitive interactions is retained in the full arm. The
implementation uses the complete projected charge and cosine operators in a fixed
isolated idle eigenbasis, including flux-induced off-diagonal terms. It does not
replace the system with a ZZ-only Hamiltonian, harmonic/Duffing approximation or
rotating-wave model. GHz/ns evolution explicitly includes the 2*pi factor.

The initial/final logical basis is the full-arm **idle dressed computational
subspace**, labeled by overlap with the 16 bare binary states and given a fixed
phase convention. All 16 input columns are propagated together. The same embedding
is used for the no-parasitic arm, which removes only four cross-pair interaction
coefficients while retaining inverse-C diagonals and intended pairs. This is an
artificial Hamiltonian comparison, not a new EM matrix or E6 matched-marginal arm.

## 2. Static spectrum and reachable crossing locations

Static spectra were evaluated with charge cutoff 18 and **3/4/5/7/9 retained
levels**, plus cutoff 22 at nine levels. The idle basis/cutoff phase diagnostic
passes its 0.001 rad criterion; minimum idle assignment weight is approximately
0.997279. Full values and the 41-point-per-pair flux scans are in `static.json`.

The accepted matrix gives f01 approximately **2.491, 2.153, 2.543 and 2.212 GHz**,
and anharmonicities approximately **-34.2 to -34.4 MHz**. Intended leading exchange
estimates remain about **2.05 and 2.09 MHz**. These are numerical circuit-model
parameters, not measured calibration data. They differ from the original broad
design targets, as anticipated after adding the strongly loading top ground.

The isolated-coefficient pair scans locate the |11>–|20> resonance at approximately
**0.21836 Phi0 for X0–D4** and **0.21347 Phi0 for X1–D5**. This shows the nominal
crossing is reachable in the declared flux range, not that a 60 ns excursion
implements CZ. Dressed pair gaps and selected two-state weights are saved.

## 3. Controls and actual schedule context

The experiment tests the inherited **60 ns sin-squared flux pulse** and **20 ns
Gaussian rotations**. Each Gaussian has sigma=T/4, a full cosine carrier at the
isolated idle f01, and **zero DRAG**. The drive acts through the full projected
charge operator. No pulse duration or hardware parameter was optimized.

One bounded control-selection pass was executed:

- Isolated data-node X(pi) and Y(pi/2) amplitude scales, constrained to [0.5,1.5],
  with the complete carrier and retained leakage. The best observed X(pi) overlap
  for D4 is about **0.565**, with **25.4% average leakage**. Its Y(pi/2) overlap is
  about **0.862**, with **8.59% average leakage**. These are failed short-pulse
  candidates, not accepted single-qubit calibrations.
- Pair-only coefficient-restriction models select flux candidates on a 17-point
  grid followed by bounded local search. Pair EC/coupling coefficients come from
  the full inverse matrix, not from deleting signal rows from C. Selected amplitudes
  are **0.27823 and 0.21979 Phi0**. After local phase corrections, pair-only average
  CZ overlaps are approximately **0.4033 and 0.4016**, far below 0.99.
- Local phase corrections are extracted only from pair-only calibration with
  spectators absent, then held fixed in both four-mode arms. Virtual-Z is ideal
  within the idle-dressed computational subspace and identity on its complement;
  this extension to leakage states is explicit.

The schedule is compiled from the preserved BB8 edge order. It evolves the local
motif over **540–990 ns**, with flux windows **580–640 ns** and **880–940 ns**.
Each target H is represented by finite Ry(pi/2), then Rx(pi), before/after its
flux pulse. The intervening distant slot is local idle. All four modes remain
dynamical and are never reset or traced out between gates.

The window starts after the original reset/global-H boundary. This is a local
coherent two-CNOT context, not a full round, a full 16-qubit implementation or a
model of external-neighbor disturbances. `schedule` in each sequence case records
all pulse windows and virtual frames. The ideal target retains the directed
H-target/CZ/H-target CNOT identity.

## 4. Propagation and numerical checks

`src/qldpc_study/dynamics.py` uses fourth-order symmetric Yoshida composition of
midpoint local-H and exact charge-interaction steps. All charge-pair terms commute
with one another, so their combined exponential is applied exactly in the tensor
product of local charge-operator eigenbases. Each substep is unitary in the retained
space, even though the endpoint computational projection can lose population.

**36 cases** completed: three contexts (each single CZ and the local two-CNOT
sequence), two arms, time steps 0.1/0.05/0.025 ns, retained-level confirmation
7→9, and a 9-level charge-cutoff check 18→22. The 0.025 ns calculation was the
single conditional extra refinement permitted by the original protocol. The
experiment stopped at that point; no indefinite time-step or basis search followed.

Endpoint maps are reported after removing only known **isolated single-qubit idle
precession**. The interacting idle evolution is not divided out, so static ZZ,
exchange and spectator-conditioned errors are retained. A single global phase is
aligned for numerical map comparisons, not separate phase fits for each matrix entry.

| Numerical check | Result |
|---|---|
| Propagated-isometry defect <=1e-9 | **PASS in all 36 cases** |
| Idle static basis/cutoff phase and state assignment | **PASS** |
| Charge cutoff 18→22, nine levels | **PASS**; map differences <=2.41e-10 |
| Single-CZ dt 0.05→0.025 ns, seven/nine levels | **PASS**; map differences about 4.3–4.6e-5 |
| Two-CNOT sequence dt 0.05→0.025 ns | **FAIL**; map differences about 1.21–1.22e-3, above 2e-4 |
| 7→9 levels at dt=0.025 ns, CZ X0–D4 | **FAIL**; map difference about 5.34e-4 |
| 7→9 levels, CZ X1–D5 | **PASS**; map differences about 1.0–1.6e-5 |
| 7→9 levels, two-CNOT sequence | **FAIL**; map differences about 5.47–5.48e-4 |

The sequence's worst-final-leakage time-step differences are approximately
2.26–2.38e-4, also slightly above the 2e-4 tolerance. The observed time-step errors
decrease markedly on refinement, consistent with the tested fourth-order scheme,
but this does not override the remaining failed finite-difference checks.

In particular, passing an idle static basis check does not establish that the
same retained basis resolves a large flux pulse or lab-frame microwave dynamics.
The registered map-level test catches that distinction. The direct independent
charge-basis, dense-exponential, and adaptive DOP853 tests validate the algorithm;
the physical-context resolution tests remain separate and partly failed.

## 5. Initial operation results — provisional where resolution checks fail

The finest saved settings are **nine levels, cutoff 22, dt=0.025 ns**:

| Context | Arm | Average target-state overlap | Average final leakage | Worst final leakage |
|---|---|---:|---:|---:|
| CZ X0–D4, dynamic spectators | Full | **30.1%** | **1.60%** | **6.40%** |
| CZ X0–D4 | No parasitic | 30.1% | 1.73% | 6.91% |
| CZ X1–D5, dynamic spectators | Full | **29.8%** | **1.76%** | **7.05%** |
| CZ X1–D5 | No parasitic | 29.8% | 1.49% | 5.98% |
| Two-CNOT sequence | Full | **2.70%** | **64.47%** | **96.27%** |
| Two-CNOT sequence | No parasitic | 2.73% | 64.56% | 96.11% |

Average overlap is the Haar average of the target-state overlap over all **16
four-mode computational inputs**, including population lost to leakage. It is
not leakage-conditioned average gate fidelity. In particular, pair-only scores
average over dimension four, so they cannot be directly compared with these
dimension-16 scores. Worst leakage is the maximum over arbitrary computational
superpositions, obtained from the smallest singular value of the endpoint map.

For the first CZ candidate, the ground-spectator conditional diagonal phase is
approximately **-0.0064 rad**, not the intended pi. Its relevant diagonal magnitudes
remain near one; a high survival probability alone would therefore not make it a CZ.
Full diagonal-map diagnostics, not just this single spectator condition, are saved.

The full/control endpoint map differences are approximately **0.0364**, **0.0456**
and **0.0836** in operator norm for the two CZ windows and sequence. They are
deterministic coherent-map contrasts, not correlated-fault probabilities or E6
matched-marginal controls. The severe sequence leakage is present in both arms:
the tested control hypothesis has a substantial problem even without cross-pair
interactions. This does not prove that every possible pulse family or duration
fails on the accepted circuit model.

Intermediate plots show sampled population outside the instantaneous isolated
binary subspace. This includes idle dressing and intentional avoided-crossing
excursions. A separate idle-dressed departure trace is retained; neither sampled
maximum is a continuous-time leakage bound. All reported losses are retained
without renormalizing a projected state or gate score.

## 6. Resources, retained failure and reproducibility

The completed registration used the existing `/home/aguilw/quantum-metal/.venv/`
environment, one thread, 8 GiB address-space cap, 3600 s per worker, 500 MiB output
and a four-hour active-work ceiling. Actual successful-run time was **2852.214 s
(47 min 32 s)**; maximum GNU-time worker RSS was about **255.6 MiB**. The smaller
initial attempt used 40.132 s and failed only while creating the result directory.
Both registrations and source versions remain separate; the correction has a
focused integration regression. No existing record was overwritten.

Reproduce from the repository root in Linux/WSL using a new identifier:

```bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
/home/aguilw/quantum-metal/.venv/bin/python scripts/run_e5_dynamics.py register --run-id E5_new_unique_id
/home/aguilw/quantum-metal/.venv/bin/python scripts/run_e5_dynamics.py run --run-id E5_new_unique_id
/home/aguilw/quantum-metal/.venv/bin/python scripts/export_e5_record.py --run-id E5_new_unique_id
```

The Hamiltonian/dynamics modules use NumPy/SciPy; the workflow additionally uses
PyYAML and the existing Linux resource-limited command wrapper. It needs no Palace
installation or bulk EM mesh to propagate the accepted matrix. The Windows
filesystem contains the project, while the numerical launcher runs through Linux/WSL.
Shared dependencies were not changed.

The compact record contains static spectra, selected controls and every search
trial, per-context maps/phase diagnostics/traces, schedule locations, convergence
differences, ideal-relative error-map provenance, logs and source snapshots.
Full propagated isometries, embeddings and ideal-relative maps are stored as
compressed NPZ files under ignored `results/e5/`, covered by the raw inventory.
`EXPORT_MANIFEST.json` seals the compact files; this later report and any final
verification addendum are outside it.

The full suite passed **56 tests in 16.70 s**, including **11 new Part 5 tests**:
independent charge-basis spectra at idle/flux, exact charge-interaction exponential,
time-dependent adaptive-integration comparison and fourth-order refinement,
uncoupled idle recovery, explicit leakage loss, virtual-frame behavior, agreement
with the preserved four-mode static diagnostic, coefficient-restriction controls,
drive quadrature, directed CNOT/schedule mapping, and result-persistence integration.

## 7. Current disposition and next action

The full requested implementation and first bounded experiment are available.
**G5 remains open** because map-level time-step/basis validation has not fully
passed. The original fixed-duration pulse family also fails the exploratory gate
overlap/leakage criteria by a large margin. Therefore these are not validated
physical channels for downstream QEC injection.

The next numerical step, if requested, should be a **prospectively bounded
confirmation of the failed contexts at a smaller step and larger retained basis**,
with the current controls frozen and these failures preserved. After numerical
validation, review control duration/envelope/DRAG in a separately labeled protocol;
do not silently replace the 60 ns or 20 ns assumptions. No new EM work is required
by this implementation, and the owner's accepted nominal EM solution is unchanged.
Physical gate validation still depends on the explicit omitted-mode, loading,
control and decoherence assumptions. E6 reduced-channel validation and scientific
QEC sampling have not begun.

## Delivery verification

[`delivery_verification.json`](delivery_verification.json) verified **292 compact
and 323 raw files** for the completed attempt, plus **42 compact / 39 raw files**
for the preserved initial failure. All 36 NPZ/map/metric readbacks matched exactly;
full and no-parasitic arms used identical initial embeddings and ideal targets.
The maximum measured propagated-isometry defect was **4.56e-10**, below 1e-9.
The raw successful run occupies about **71.7 MiB**. Accepted EM/contract inputs,
all 33 software-baseline inputs and the original E4 evaluation were unchanged.
The verification explicitly preserves the failed numerical checks rather than
converting arithmetic consistency into convergence. Repository whitespace checks
passed; no commit or push was requested or performed for this Part 5 work.
