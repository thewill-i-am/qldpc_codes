# E4R — Bounded Precision, Sensitivity and Boundary Review

**Status: saved-evidence review; expert response pending. G4 remains NOT PASSED.**

This packet addresses three decisions before further numerical work: the scientific
justification of the precision target, which capacitance entries drive the saved
diagnostic movements, and the physical meaning of the grounded enclosure.

The numerical tables and copied geometry/configuration are in `evidence/`.
They are generated from existing records by `scripts/build_e4_review.py`, using
only Python's standard library. No EM or spectrum evaluation is part of that script.

## A. Does the scientific question require 13.3 kHz?

**Finding: the numerical rule has a documented origin, but its downstream
scientific necessity is not demonstrated in the reviewed records.**

| Step in the requirement | Existing evidence | Qualification |
|---|---|---|
| 60 ns diagnostic window | `configs/hardware.yaml:95`; `docs/HARDWARE_CONTRACT.md:183–185` | A target pulse duration/hypothesis, not calibrated gate timing. |
| 0.2 rad pilot signal | `configs/hardware.yaml:109`; contract:253–259 | A budgeting assumption; not an established spacing contrast or scheduled-gate result. |
| 0.01 rad total allowance | Same sources: 5% of the assumed signal | Documented signal/error heuristic. |
| 0.005 rad mesh/order share | `configs/e4_convergence.json:47–54`; `docs/PART_4_EM_CONVERGENCE.md:74–87` | Half the total; no downstream-sensitivity derivation for this particular split was found. |
| At most 20% of a nonzero spacing contrast | Same G4 sources | Contrast stage remains NOT RUN, so this condition supplies no measured absolute frequency target yet. |
| Event differences <=1e-3, numerical dynamics contribution <=2e-4 | `configs/hardware.yaml:118`; contract:277–284 | Proposed later channel-validation criteria; no validated propagation from this static EM diagnostic to those events. |

The exact conversion is

```text
f_ij = lambda_ij/(2*pi) = (E11-E10-E01+E00)/(2*h)
phi_lambda = lambda*t = 2*pi*f*t
0.005 / (2*pi*60e-9) = 13,262.911924 Hz
```

**Convention matters:** this is the coefficient angle `phi_lambda` for
`H/hbar = lambda*ZZ/2`. The nonlocal controlled-phase magnitude for that isolated
term is `2*phi_lambda`; it is not interchangeable with the reported angle.
The saved four-node diagnostic conditions the other two dressed labels on zero.
It is not a spectator-independent global ZZ coefficient or calibrated gate phase.

At h8/p2, the four saved static coefficient angles over 60 ns are **1.285975,
1.021549, -0.020544 and -0.020054 rad**, for X0--X1, D4--D5, X0--D5 and D4--X1,
respectively. They do not establish a universal 0.2 rad operating signal, and they
are not scheduled evolutions. Their size is not a reason to relax the budget.

A cheap algebraic scale check illustrates the missing link: for an **isolated**
ZZ twirl, `q=sin^2(phi_lambda/2)`, changing an assumed 0.2 rad to 0.205 rad changes
q by **0.000502797**. This is neither a detector-event tolerance nor a logical-risk
bound; it cannot justify the later 1e-3/2e-4 criteria. Repeated gates, spectators,
calibration, coherence and leakage require a validated mapping.

**Decision A — pending scientific review:** retain the historical G4 rule and its
FAIL. Before funding another convergence attempt, identify the downstream
observable, physical context/window and scientifically useful absolute or relative
precision, then justify its propagated EM allowance and allocation. The evidence
does not currently establish that 13.263 kHz is either necessary or sufficient for
that outcome. Any revision must be prospective, with an independent confirmation;
this review changes no threshold. It also does not promote an unconverged matrix
to E5 or authorize new channel/QEC work.

## B. Which entries explain the saved movement?

We reused the stored h8/p2 Jacobian (5 levels/node, charge cutoff 18, fixed EJ/flux)
and computed only

```text
contribution[k,ij] = J_h8_p2[k,ij] * (C_case[ij] - C_h8_p2[ij])
observed change = sum(contributions) + unassigned linearization residual
```

Off-diagonal coordinates perturb both symmetric entries and are counted **once**.
The attribution is in signed **Maxwell coordinates**, not independent physical
branch variations: changing a branch would also change diagonals. The entries
can move together under remeshing. Percentages below use the sum of absolute
contributions, not the small cancelling net result or a probability distribution.

For h8/p2 → h5/p2, the largest observed diagnostic movement is X0--X1:

| Maxwell entry/group | Linearized contribution (kHz) | Share of absolute contributions |
|---|---:|---:|
| C[X0,X0] | -1542.807 | 46.40% |
| C[X1,X1] | +1635.844 | 49.20% |
| C[X0,X1] | -65.904 | 1.98% |
| Remaining seven, signed sum | +21.181 | 2.42% |
| **Linearized total** | **+48.314** | — |
| **Observed movement** | **+49.364** | — |
| **Unassigned residual** | **+1.050** | — |

The absolute contributions sum to **3324.867 kHz**, about **68.8 times** the net
linearized movement. The two check-node diagonals account for about **95.6%** of
that absolute sum. The data-node pair shows a similar cancellation: C[D4,D4] and
C[D5,D5] contribute -1573.774 and +1633.285 kHz to D4--D5; its observed movement
is +7.332 kHz versus +6.803 kHz linearized, with +0.530 kHz residual.

The largest saved padding movement, bottom padding x1.5, differs: C[X1,X1]
contributes +110.419 kHz, C[X0,X1] +67.897 kHz, and C[X1,D5] +9.590 kHz to
X0--X1. The full prediction is +193.476 kHz versus +200.916 kHz observed, with
+7.440 kHz residual. This is a **wall-change plus remeshing comparison**, not an
isolated boundary-effect measurement.

[The complete small table](evidence/attribution.md) includes all ten independent
entries for both dominant pairs. The CSVs retain **280 entry contributions and
28 pair/comparison summaries**: four pairs across the last p2 mesh step and all
six saved padding cases. They reproduce the previously saved sums, observed
movements, absolute sums and maximum residuals. The residual is retained, not
allocated to whichever entry looks most important. In small near-zero movements,
the residual can even change the sign of the linearized prediction.

**Decision B — evidence-based focus for review:** investigate the relative
stability of self loading at both terminals and its propagation through the
conditional spectrum, together with the relevant mutual entries. Targeting only
C[X0,X1] or one terminal is not supported by these data. The 91.43% edge-localized
recovery indicator from E4A does not map these coordinate contributions to a
particular spatial error. Ask whether balanced terminal resolution or a
diagnostic-specific estimator would address this cancellation at acceptable cost.
No specific mesh change is selected here. The saved local Jacobian is **not**
extrapolated to attribute the p3/AMR differences; those matrices are context only.

All these quantities are **observed differences and local first-order
attributions**, not certified error bounds, independent error budgets, or 95%
confidence intervals.

## C. Compact physical and numerical brief for EM review

### Geometry and boundary target

```text
Top view, not to scale; centers in micrometres:

       X1 (-220,+260)  ---- intended pair ----  D5 (+220,+260)
          |                                      |
          |   vertical cross-tip spacing 100 um   |
          |                                      |
       X0 (-220,-260)  ---- intended pair ----  D4 (+220,-260)

Intended horizontal facing-tip gap: 20 um; cross half-length: 210 um.
Both rows have two separate islands; the drawn lines are not metal connections.
```

| Item | Current declared model |
|---|---|
| Node order | [X0,D4,X1,D5], Stim [8,4,9,5]; intended pairs X0--D4 and X1--D5 |
| Cross/clearance | 30 um arm width, 30 um ground clearance; upper-row orientation 180 degrees, lower row 0 degrees |
| Substrate | Silicon, epsilon_r=11.45; x,y in [-1000,+1000] um, z in [-280,0] um |
| Outer box | Vacuum to x,y=+/-1400 um and z=+/-560 um; all six outer faces V=0 |
| Metal/reference | Four zero-thickness PEC islands; connected ground sheet outside clearances at z=0; ideal ground bond to enclosure |
| Terminals | Each signal excited independently, other signals at zero; actual saved excitation 19.40954 V, normalized in C extraction |
| Palace attributes | X0=5, D4=3, X1=4, D5=2; ground attributes [8,9,10,11,12,13,1] |
| Electrical hypotheses | EJmax/h=[24,18,25,19] GHz; idle flux=0; CJ_total=0 approximation; no readout/control capacitive loading |
| Field/geometry order | p varies between cases; geometry remains straight-sided/order 1 |

Exact WKT polygons, ground polygon, symbolic JJ gaps, placement, terminal mapping
and the nominal p3 Palace configuration are included in `evidence/`. The config's
original output/mesh paths are provenance, not portable executable inputs in
this small packet. Large meshes and fields are retained in the original records.

For orientation, the **unconverged h8/p2 Maxwell C in fF**, in the node order above:

```text
 115.216408   -2.671548   -0.549253   -0.140184
  -2.671548  115.272204   -0.140060   -0.548886
  -0.549253   -0.140060  115.256685   -2.665389
  -0.140184   -0.548886   -2.665389  115.207757
```

`matrices.json` supplies full precision in F and fF for the reference, h5/p2,
six padding cases, original p3, adapted p3 and same-adapted-mesh p2, with their
saved conditional diagnostics. Cii includes mutual loading; it is not simply
capacitance to ground. No entry is corrected, fitted or replaced by an average.

**Boundary finding:** the executed mathematical problem is a finite grounded
box. The YAML and contract describe an enclosure/ground return, while the domain
gate treats moving those walls as numerical truncation. The available records do
not establish an actual package matching this box, nor an approved open-domain
limit. This review therefore cannot decide the intended physical target by itself.

**Decision C — expert/owner input pending:** specify whether the nominal walls
belong to the physical hypothesis or approximate an open boundary. For a finite
physical box, wall changes are model sensitivity in a new prospective protocol.
For an open target, define that boundary model and how an interior-discretization
controlled comparison would work. Neither interpretation changes the old domain
FAIL or cures the separate mesh/order FAIL.

### Measured cost and what has already been tried

Palace v0.16.0, changeset `869ee5ced4850384410a7aeebc7c25f4c01be161`.

| Existing case | Final H1 DoF | Complete case time | Peak RSS | Remaining interaction-stability issue |
|---|---:|---:|---:|---|
| Original fixed-mesh p3 | 464,987 | 140.5 s | 2.56 GiB solver | 93.393 kHz vs saved fine p2 |
| One native conforming AMR step at p3, including initial solve | 713,476 | 370.0 s | 4.00 GiB process group | 88.802 kHz step; indicator decreased 8.3% |
| p2 on the same adapted mesh | 217,755 | 68.1 s | 1.65 GiB process group | 145.101 kHz vs adapted p3 |

These finite comparators are not truth estimates. Marking 112 cells required
54,614 additional tetrahedra through conforming closure. Operating limits were
one heavy case/thread, 8 GiB address space, 600 s/case, 150k vertices/500k tets and
a prospective 800k H1-DoF guard. The old cumulative 2700 s allowance was not reset;
closure recorded 992.484 s before finalization, not a fresh budget for a next run.

### Request to Navnil or another EM reviewer

**Prepared for review; not sent. Reviewer response: pending.**

> Does this physical realization and this conditional diagnostic justify requiring
> 13.3 kHz stability, and what specific methodological change has a credible chance
> of reaching the justified precision within our measured resources?

Please return three short decisions:

1. **Precision/observable:** with the scientific owners, identify the useful
   downstream observable and the rationale for retaining or prospectively revising
   this allowance. Confirm the lambda-versus-controlled-phase convention and
   whether ground-spectator static conditioning answers that question.
2. **Method:** given the signed cancellation table, identify one concrete change
   and why it should affect the controlling entries/observable. State an expected
   discriminating result, approximate DoF/RAM/time and a stopping condition, or
   conclude that no cost-justified next solve is supported.
3. **Boundary:** select the intended physical enclosure or open-domain hypothesis
   and the corresponding valid comparison; specify the unresolved model assumption.

Only a specific, resource-admitted test following that written decision should be
registered next. The present action is to review this packet, not to fill an unused
case quota. No expert approval or physical adequacy is implied by its preparation.

## Evidence, verification and reproduction

- Start with this brief and `evidence/attribution.md`; the entire folder is the
  review handoff, not the full repository.
- `evidence/MANIFEST.json` hashes every generated attachment and its source files;
  geometry/configuration copies retain original bytes. The brief is a later
  interpretation outside that attachment manifest.
- `evidence/analysis.json` retains the original Jacobian, coordinate conventions,
  budget conversions and consistency checks; both full CSVs retain signed values.
- Generation took **0.0123 s** of measured processing, with **zero new PDE
  executions and zero new spectrum evaluations**. This is separate saved-data
  review work; the closed experiments and their budget records are not rewritten.

From the repository root, reproduce into a new, nonexistent directory whose
parent already exists:

```bash
.venv-physics/bin/python scripts/build_e4_review.py --output /tmp/opencode/E4R_reproduction
```

The builder refuses to overwrite an existing directory. It verifies source
hashes, reproduces all 28 saved comparison summaries and 280 contributions, and
checks that the original failed G4 evaluation matches the adaptive closure hash.

Final verification passed for **11 attachments, 25 source hashes and all 33 frozen
baseline inputs**. An independent decimal-arithmetic check of every contribution
differed from the floating-point table by at most **1.49e-11 kHz**. This checks
arithmetic/transcription only, not the physical accuracy of the stored Jacobian.
All **26 existing tests passed in 1.29 s**, including small synthetic P1 and
uncoupled-spectrum fixtures; no Palace case or physical experiment was rerun.
The tracked whitespace and frozen-file comparisons also passed. Expert review
remains pending, and G4 remains NOT PASSED.
