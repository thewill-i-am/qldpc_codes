# Part 4 / E4 — Registered Electrostatic Investigation

## Frozen question and inputs

Use the nominal 100 µm geometry and exact mesh/config hashes in the E3 handoff.
Resolve the meaning of the E2 charge/energy discrepancy, then test numerical
resolution and enclosure sensitivity. Geometry, material identities, node order,
JJ convention and EJ assumptions remain fixed. The QEC baseline and its timing
remain untouched. All outputs belong to new E4 run directories.

The bounded protocol is `configs/e4_convergence.json`, written before new E4
solves. Local code, physical dependencies, relevant Palace source files, solver
binary and baseline inputs are hashed at registration.

## Source-based diagnostic hypothesis

At installed Palace v0.16.0 / changeset 869ee5c:

- `palace/drivers/electrostaticsolver.cpp:100–137` computes Cij from the discrete
  potential-energy bilinear form and symmetrizes by construction.
- `palace/fem/coefficient.hpp:137–230` evaluates local normal εE on the electrode
  faces; TwoSided adds opposite-normal contributions at an internal sheet.
- `palace/models/surfacepostoperator.cpp:285–316` integrates those surface values.
- `palace/models/postoperatorcsv.cpp:95–102` dimensionalizes electric flux using
  capacitance × voltage. `terminal-V.csv` contains the actual excitation voltage.

Therefore agreement of C with energy is partly algebraic, while a pointwise
normal-derivative flux can be less accurate at singular thin-sheet edges. This is
a hypothesis to test, not an excuse to accept the current matrix as converged.

Independently assemble and solve the P1 tetrahedral Laplace problem in SI units
from the saved mesh. Compare: (a) energy C, (b) reaction charges from K·V summed
over Dirichlet terminal nodes, and (c) direct εE·n integrated from both adjacent
tetrahedra. Match the first and third quantities to Palace's normalized outputs.
Reaction/energy agreement alone is not independent physical accuracy evidence;
the independent implementation tests units, material assignment and BC treatment.

## Bounded sequence

1. Replay the E3 nominal mesh at p=1, residual tolerance 1e-8, then 1e-10.
   Run the independent P1 diagnostic on exactly that mesh.
2. At unchanged geometry and enclosure, compare 12/8/5 µm local mesh lengths,
   p=1 and p=2. Reuse a mesh only when its exact bytes and full configuration
   provenance are known; never reuse a previous result by candidate name.
3. Independently vary the contracted symmetric xy padding, top padding and bottom padding by
   1.5 and 2.0 at fixed 8 µm local mesh policy and p=2. Mesh tessellation may
   change on regeneration; those differences remain part of the numerical envelope.
4. If all nominal gates pass, evaluate the 80–160 µm geometric contrast on the
   two finest admitted p=2 meshes. If they do not, leave that stage NOT RUN and
   report the blocking evidence. No geometry/noise optimization follows a failure.

All three mesh resolutions must be admitted for the registered mesh gate. A
mesh exceeding 150k nodes/500k tetrahedra is retained but not solved. Each
subprocess is limited to one thread, 8 GiB address space and 600 s; outputs are
limited to 500 MiB/case and 2 GiB/campaign. The campaign active case-execution
budget is 45 minutes, including local analysis (excluding agent inspection time).
These are operational limits, not evidence of the computer's ultimate capacity.
Independent safe diagnostics may finish after a numerical gate fails, but no
downstream claim advances on a failed or unrun prerequisite.

## Numerical observables and acceptance

Report all self/mutual C entries, row sums, inverse C, actual-voltage energy
closure, direct-flux discrepancy, solver iterations and resources. Preserve
absolute differences near zero rather than misleading relative percentages.

Propagate changes through the already declared **conditional static four-node
model**: charge cutoff 18, retained levels 3/4/5, EJ values fixed from E2. Assign
the 16 dressed computational labels by maximum-overlap matching, with minimum
assignment weight 0.5. For each pair with other spectators in ground labels,
λ/(2π)=(E11−E10−E01+E00)/(2h). This is a numerical-sensitivity diagnostic, not
the scheduled physical model validation of E5, nor a fault probability.

For the declared 60 ns diagnostic window, allocate the original 0.01 rad
phase-error budget as: mesh/order 0.005, domain 0.003, linear solver 0.001 and
static basis 0.001 rad. Convert these budgets to λ in rad/s or λ/(2π) in Hz
explicitly. Require three mesh resolutions, non-increasing successive changes,
and the maximum of last-mesh and finest-order differences within the mesh budget.
For domains, sum the largest movement in each independently varied padding group.
The x/y faces move together because the frozen contract has one `outer_xy_padding`
parameter; this is explicitly not an independent x-versus-y asymmetry study.

A claimed nonzero spacing-induced contrast additionally requires the combined
empirical numerical envelopes to be ≤20% of that contrast. Tiny or unresolved
contrasts remain unresolved; a null finding is legitimate. These are numerical
stability envelopes, not rigorous a posteriori error bounds or 95% confidence
intervals. The future logical-error study still requires sampling uncertainty.

G4 cannot close merely because the solver converged, C is positive/symmetric,
or energy and reaction charges agree. If required numerical checks fail, preserve
the failure and identify the smallest justified next numerical step. Do not
rescale matrices, retune EJ, import an old hardware model or relax tolerances.
