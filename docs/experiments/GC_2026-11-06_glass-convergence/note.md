# Glass-Stack Numerical Convergence Investigation

**Outcome: PROGRESS_BUT_BLOCKED; full convergence and G4 are NOT ESTABLISHED.**

Six new Palace configurations completed successfully, reusing the earlier
successful extraction as the baseline. Linear-solver and static-basis checks pass.
The observed conditional-interaction differences fit the retained phase allocation,
but the registered in-plane trend criterion fails and the full C matrix still
shows significant resolution/order sensitivity. Domain tests were conditionally
deferred under the registered protocol, not silently declared passed.

![Saved convergence comparisons](convergence.png)

## 1. Registered question and fixed controls

`configs/glass_convergence.json` was registered before any new PDE execution.
Hold fixed the four signal polygons, 2.92 x 3.00 mm chip, 280 um silicon, 2.2 um
glass at epsilon_r=4.0, physical top/coplanar grounds, bare substrate, terminal
order and material assignments. The baseline numerical outer faces remain 1 mm
outside the stack. EJ=[24,18,25,19] GHz, idle flux and CJ=0 are retained hypotheses.

The protocol separated:

1. A same-mesh estimator-preconditioner control, admitted only if it preserved C
   and reduced measured runtime.
2. Primary linear tolerance 1e-8 → 1e-10, with the selected estimator fixed.
3. Near-conductor in-plane lengths **20/16/12 um**, all p2 with the original z grid.
4. A separate vertical test at h16: glass cells **2 → 4**, plus subdivision of the
   adjacent silicon and first upper-vacuum interval. Physical thickness stays 2.2 um.
5. **p1/p2 on the exact same h12 mesh**.
6. Conditional, independent xy/top/bottom numerical-padding tests at factors
   1.5 and 2, only if the preceding numerical prerequisites passed. Physical
   top-ground height and chip dimensions would remain fixed.

Limits were one heavy case/thread, **3600 s per solve**, 8 GiB address space,
500 MiB/case, 2 GiB/campaign, 150k mesh vertices, 500k tetrahedra, 800k H1 DoF,
at most 12 new configurations and a **three-hour active-work ceiling**. Prior run
costs remain historical records; this is a separately requested convergence task.

Pre-registration saved-data analysis and two planar mesh-cost forecasts are
explicitly preserved under `registration_sources/`. A combined h12 mesh plus the
vertical refinement forecast 581,418 tetrahedra, above the existing operational
500k guard. Therefore the registered vertical test uses h16. This is a resource
admission choice, not evidence that the machine cannot solve a larger mesh, and
not a test of joint finest-h/finest-z convergence.

## 2. Definition of the frequency diagnostic

```text
f_lambda,ij = lambda_ij/(2*pi) = (E11-E10-E01+E00)/(2*h_Planck)
delta_phi_lambda = 2*pi*delta_f_lambda*(60 ns)
```

The other two dressed computational labels are held at zero. This is a
**conditional static energy contrast**, not an individual qubit transition
frequency, spectator-independent global ZZ coefficient, calibrated gate phase
or fault probability. The whole C matrix is propagated through the fixed
four-node Hamiltonian. No EJ/control retuning or matrix correction was performed.

The historical allocations remain 0.005 rad for mesh/order, 0.003 for domain,
0.001 for the linear solver and 0.001 for static truncation. The 0.005 rad
allocation corresponds to **13,262.912 Hz** over 60 ns. The largest baseline
conditional interaction is only **12,187.888 Hz** in magnitude. Thus passing that
absolute allocation alone cannot demonstrate useful relative precision or resolve
a small geometry-induced contrast. No new arbitrary percentage gate was introduced
to hide this unresolved scientific-precision question.

## 3. Cases and actual resource use

| Case | Field order | H1 DoF | Complete solver interval | Peak process-group RSS |
|---|---:|---:|---:|---:|
| Existing h20 baseline, reused | 2 | 370,219 | 1066.2 s | 2.89 GiB |
| Estimator multigrid control | 2 | 370,219 | 1123.7 s | 3.44 GiB |
| h20, tighter primary tolerance | 2 | 370,219 | 1089.4 s | 2.88 GiB |
| h16 | 2 | 434,327 | 1264.0 s | 3.38 GiB |
| h12 | 2 | 678,539 | 1998.2 s | 5.27 GiB |
| h16, refined vertical layers | 2 | 508,255 | 2521.2 s | 3.96 GiB |
| h12, lower field order | 1 | 87,120 | 200.4 s | 1.66 GiB |

The estimator multigrid control reproduced every reported C entry exactly, but
was not faster in this observation (1123.7 versus 1066.2 s). It was therefore not
adopted; all accuracy comparisons use the original Jacobi estimator. This is a
measured method choice, not proof that multigrid can never help this problem.

The h16, h12 and vertically refined meshes independently passed all 74 existing
geometry/material/interface checks. The h12 mesh has **495,282 tetrahedra**, close
to the registered 500k guard; its topology is reused without regeneration for p1.
No physical dimension changed between these accuracy comparisons.

All six new configurations completed, including all four terminal excitations,
and passed the registered algebraic checks. The measured charged active work,
including preparation and saved-matrix review, was **8225.381 s (2 h 17 min 5 s)**,
below the 10800 s ceiling. Resource exhaustion was **not** the exit reason.

## 4. Observed differences

Percentages below use the first/reference configuration as denominator, entry by
entry, then report the maximum. They are observed changes, not true-error bounds.

| Comparison | Max absolute C change | Max self-entry change | Max mutual-entry change | Max conditional-frequency change | Phase change over 60 ns |
|---|---:|---:|---:|---:|---:|
| Primary tolerance 1e-8 → 1e-10 | 1.00e-10 fF | 1.62e-11% | 7.13e-9% | 6.68e-6 Hz | 2.52e-12 rad |
| h20 → h16, p2 | 3.010 fF | 0.4866% | 1.2340% | **38.736 Hz** | 1.4603e-5 rad |
| h16 → h12, p2 | 9.929 fF | **1.6133%** | **5.9313%** | **88.225 Hz** | 3.3260e-5 rad |
| Vertical refinement at h16 | 0.2294 fF | 0.03728% | 0.17737% | **0.641 Hz** | 2.4152e-7 rad |
| h12 p1 → p2, same mesh | **79.785 fF** | **11.6415% of p1** | **34.5274% of p1** | **915.212 Hz** | 3.4503e-4 rad |

For X0 specifically, the p2 diagonal is **618.384 → 615.449 → 605.547 fF** at
20/16/12 um. The same h12 mesh at p1 gives **685.285 fF**. The vertical test gives
615.228 fF versus 615.449 fF at h16. This points to in-plane/order sensitivity as
the unresolved direction in the tested range; tighter linear tolerance and the
tested vertical refinement have much smaller effects. It does not assign the
p1/p2 difference as the error of p2 or identify a continuum limit.

The fixed-EJ **isolated transition-frequency** changes are a different observable:
the largest are **5.808 MHz**, **19.874 MHz**, **0.437 MHz**, and **147.980 MHz** for
the two h steps, vertical test, and p1/p2 comparison respectively. The old 13.263 kHz
allocation applies to the conditional interaction, not these transition frequencies.
Small changes in the conditional contrast therefore must not be presented as
blanket spectral or capacitance convergence.

Full signed per-entry changes are in `evaluation-01.json`; all extracted C entries
and direct-flux estimates are in `matrix_entries.csv`. No entry was fitted,
symmetrized after extraction, rescaled or replaced by an average.

## 5. Gate results and stopping decision

| Registered check | Result | Explanation |
|---|---|---|
| Linear solver | **PASS** | Tighter primary residual tolerance has negligible propagated effect. |
| Static basis and charge cutoff | **PASS** | Retained levels 4→5 and charge cutoff 18→22 meet the 0.001 rad allowance with stable computational-label assignments. |
| Mesh/order absolute phase allocation | **Satisfied on tested differences** | `max(last h step, finest p1/p2 difference) + vertical difference` is about **0.00034527 rad**, below 0.005 rad. |
| Registered non-increasing h-change criterion | **FAIL** | The maximum conditional-frequency change grows from **38.736 to 88.225 Hz**. |
| Combined mesh/order gate | **FAIL** | The protocol requires both the allocation and the h-trend criterion. |
| Numerical exterior/domain | **NOT RUN** | All six conditional cases were deferred because the mesh/order prerequisite did not pass. |
| Spacing contrast and scientific precision justification | **OPEN / NOT RUN** | Neither is established by this numerical screen. |
| Overall G4 | **NOT ESTABLISHED** | No retrospective threshold or criterion change. |

The meshes are independently regenerated and non-nested, with unequal changes
in actual element count. A non-monotone pair of small diagnostic changes **does
not prove mathematical divergence**. Nevertheless, the predeclared trend condition
was not met; it cannot be discarded after observing these results. The larger
latest C changes and substantial same-mesh order differences independently limit
any claim that the full matrix has settled.

Direct-flux self estimates remain distinct from energy C: the largest deficit is
about **18.70% at h20/p2**, **17.96% at h16/p2**, **15.09% at h12/p2**, **18.74% in
the vertical test**, and **26.58% at h12/p1**. These are estimator disagreements,
not certified errors of energy C. The apparent trend in one estimator difference
does not replace the registered observable comparisons.

`domain_admission_decision.json` preserves the explicit reason for leaving the
six exterior cases unrun. No additional mesh was selected to obtain a favorable
trend, and no automatic refinement loop followed the gate failure.

## 6. Interpretation and next methodological decision

The requested check has established **small observed conditional-interaction
changes at the tested settings**, and good stability against the primary residual
tolerance and tested vertical refinement. It has **not established full C/spectral
convergence or exterior-boundary independence**.

The next focused numerical design would be a **nested, local in-plane refinement
comparison near the signal edges**, with the same physical stack and explicit
cost admission, rather than another primary-tolerance or vertical-only sweep.
Before further expense or a success claim, specify which matrix/spectral/interaction
precision answers the scientific question; the historical phase allowance is larger
than the largest baseline interaction. A prospective protocol may address that
question, but this record's failed gate remains. No new follow-up solve is launched.

## 7. Evidence and reproducibility

- Configuration: `configs/glass_convergence.json`.
- Workflow: `scripts/run_glass_convergence.py` (`register`, `prepare`, `solve`,
  `select-method`), with immutable run/case directories and per-case source snapshots.
- Analysis: `scripts/analyze_glass_convergence.py`; compact export:
  `scripts/export_glass_convergence.py`.
- Raw meshes/fields: `results/glass_convergence/GC_2026-11-06_glass-convergence/`.
- Compact tables: `cases.csv`, `comparisons.csv`, `matrix_entries.csv`, and the
  complete `evaluation-01.json` / `closure.json`.

The initial existing result is reused by hash, not counted as a fresh solve.
`raw_inventory.json` and `EXPORT_MANIFEST.json` preserve the new evidence; this
later report, plot and delivery-verification addendum are explicitly outside the
sealed compact export. The plot can be rebuilt from `cases.csv` using the supplied
`plot.py` in a new record directory.

The full suite passed **39 tests in 1.63 s**, including preservation of physical
layer thickness during domain/vertical changes, zero-mutual reference handling,
and a regression ensuring that small absolute differences do not override a
registered non-monotone failure. Earlier records, baseline inputs, and original
G4 failures remain preserved. All differences are deterministic observations,
not statistical samples, 95% confidence intervals or rigorous error bounds.

The [delivery verification](delivery_verification.json) checks the compact/raw
hashes, recomputes the comparison-table arithmetic from saved matrices/spectra,
verifies the distinction between the satisfied absolute allocation and failed
trend, and confirms the preserved baseline, deferred domain cases and stopped
Palace processes. It also hashes this report and the supplemental plot/source.
