# Part 5 — Accepted EM Matrix to Hamiltonian and Scheduled Dynamics

Protocol: `configs/e5_dynamics.json`. Input: owner-accepted
`data/em/bb8_glass_h2_p3_final.json`. This work uses the existing nominal glass
stack and preserves the accepted matrix and historical EM evidence.

## Hamiltonian and units

Use the full signed four-node Maxwell matrix in [X0,D4,X1,D5] order. Add only the
declared CJ diagonal (currently zero), invert once, and construct

```text
H/h = sum_i [4 EC_i/h n_i^2 - EJ_i(Phi_i)/h cos(phi_i)]
      + sum_(i<j) [4 e^2/h (C_node^-1)_ij] n_i n_j + H_drive/h
EC_i/h = e^2 (C_node^-1)_ii/(2h)
EJ_i(Phi_i) = EJmax_i cos(pi Phi_i/Phi0)
```

The numerical operators use GHz and ns, so evolution is `exp(-i 2*pi H_GHz dt_ns)`.
Each isolated mode is diagonalized in Cooper-pair charge states -N..N. Its lowest
L idle eigenstates define a **fixed basis**, in which both n and cos(phi) are
projected. Flux changes the complete projected cosine operator, not merely f01
or a fitted ZZ coefficient. All six pair interactions, counter-rotating terms,
exchange and multilevel leakage are retained. EJ and glass geometry are not fitted.

The idle computational embedding uses maximum-overlap assignment of the 16 bare
binary states to dressed eigenstates, with a 0.5 minimum assignment weight and a
deterministic phase gauge. The projected 16x16 evolution is trace-decreasing when
population leaves that subspace; do not renormalize it. Save the full propagated
isometry under ignored results for auditing leakage.

## Controls and comparison arms

The existing 60 ns sin-squared flux family and 20 ns Gaussian microwave rotations
are hypotheses being tested. Use bounded pair-only/isolated-node control selection
once, freeze the selected amplitudes and local phase corrections, and run the same
controls in both four-node arms. Do not alter pulse duration, geometry or EJ to
hide a failure. Report the selected candidate's actual gate performance.

The full arm uses every interaction. The no-parasitic arm removes only four
cross-pair charge-interaction coefficients, preserving the same inverse-C diagonal
and intended interactions. Both use the **same full-arm idle computational
embedding**, reference frame, pulses and durations. This is an artificial
Hamiltonian control, not a new capacitance extraction or the E6 matched-marginal
control. Zero-coupling and exact independent-system limits are implementation tests.

The microwave drive is proportional to n with a Gaussian envelope and the full
cosine carrier; DRAG is zero in this initial explicit variant. Virtual-Z corrections
are ideal rotations within the idle-dressed computational subspace and identity
outside. This defines the leakage-space extension instead of discarding it.

The coherent schedule window is **540–990 ns**, covering local layer-1 slots 0
and 2 with the actual 580–640 / 880–940 ns flux windows and local idling through
the distant slot 1. Spectators persist; no intermediate reset/tracing is applied.
Preparation/reset/global H before the window and other device modes are outside
this local map, so it is not complete-device or repeated-round QEC dynamics.

## Numerical validation and output interpretation

Use a fourth-order Yoshida composition of midpoint local-H and exact commuting
charge-interaction splits. Each interaction step is diagonal in the tensor product
of local charge-operator eigenbases. The 16 computational inputs are propagated
together. Independent dense-exponential and DOP853 tests validate the integrator;
step-size and retained-level checks validate each physical operation context.

Report endpoint maps, ideal-relative error maps, average target-state overlap,
average/worst final leakage, and sampled intermediate population outside the
instantaneous isolated computational subspace. The latter includes dressing and
intentional avoided-crossing excursions and is not a continuous-time leakage bound.
Remove only known **single-qubit isolated idle precession** in the reporting frame,
not the full interacting idle Hamiltonian: static parasitic phases must remain.

The registered numerical allowance is 2e-4 for global-phase-aligned map operator
norm and leakage differences, with a 1e-9 propagated-isometry defect. Primary
levels 7 versus 9 and dt 0.1 versus 0.05 ns are checked; at most one 0.025 ns
confirmation is allowed if time-step convergence fails. All 3/4/5/7/9 levels and
charge cutoffs 18/22 are represented in the static review. Fixed-idle projection
under flux is an approximation whose large-amplitude convergence is tested rather
than assumed from static idle checks.

Implementation checks, numerical stability, and gate functionality are separate.
The exploratory gate criterion is overlap >=0.99 and worst final leakage <=0.001;
failure does not mean the integrator is wrong. Passing finite-model checks does not
establish physical gate calibration: the inherited omitted-mode/eigenmode check,
loading and control assumptions, and a physical decoherence model remain explicit
limitations. Coherent maps can support Part 6 validation only with their numerical
and operation-context qualification. No Pauli/channel reduction or QEC injection
is performed in Part 5.
