# E9S — Physical-spacing registration and next-stage readiness

**Branch:** `research/part-9-spacing-study`. **Stage executed:** S0 only.

The owner requested active development of a comparable geometry → C(distance)
→ logical-risk study. The [prospective protocol](../../PART_9_PHYSICAL_SPACING_STUDY.md)
and [machine-readable configuration](../../../configs/e9_spacing_study.json)
now specify the geometry, precision, intended-function, control and tested-point
decision policy. The [sealed S0 packet](../../experiments/E9S_2026-11-10_spacing-preflight/note.md)
contains the registration, polygons, source hashes, conditioning derivatives,
nominal gate screen, environment and readiness flags.

## What is actually established

- Analytic candidate polygons at **80/100/120/160 µm** match an independent
  rectangle-based construction. Intended tip gap **20 µm**, overlap **30 µm**,
  signal shapes and symbolic junction connections are retained.
- The **2920×3000 µm physical chip and primary exterior are fixed**. Restoring a
  1 mm clearance margin at each spacing would change the physical chip and is
  deliberately excluded. Y margins instead range from 1010 to 970 µm.
- All ten symmetric inverse-C derivative directions match finite differences.
  These are conditioning checks, not decoded-risk sensitivities or an EM error
  certificate. The capacitance-entry tolerance remains null.
- The complete suite passes **137 tests in 18.43 s**, including four new tests
  for independent geometry, invalid ground strip, inverse derivatives and
  refusal to promote failed gate/spacing claims.
- No new mesh, PDE solve, multilevel propagation or sampling campaign occurred.
  No C(distance) points beyond the accepted nominal are fabricated.

## Control-functionality issue to address before an expensive series

Read-only inspection of the archived finest one-block results gives:

| Nominal physical arm | Average target overlap | Average final leakage | Worst final leakage |
|---|---:|---:|---:|
| Full | 0.9897747842 | 0.0029733300 | 0.0125405035 |
| No parasitic | 0.9898531024 | 0.0020587013 | 0.0086046602 |
| Existing aspiration | >=0.99 | <=0.001 | <=0.001 |

Sources: [ML reference selection](../../experiments/ML_2026-11-09_coherent-memory-loop/selected_reference.json),
[full finest result](../../experiments/ML_2026-11-09_coherent-memory-loop/jobs/dadcac0f6d5e022a63da58c91185fb1dd9e9ab02534009f00b7b253d6948c60a/result.json),
[no-parasitic finest result](../../experiments/ML_2026-11-09_coherent-memory-loop/jobs/e0d453b6b6c33a56b82cf3a41fcb5c270368f84756a02103a922ebcdaeaee564/result.json),
all at `/best/cycles/0/metrics`.

Removing cross-pair charge interactions from the nominal model does not by
itself meet the intended-function targets. This is not proof that no actual
geometry can work: genuine C(d) can also change local and intended terms. It is
a concrete reason to evaluate nominal control feasibility before paying for a
complete spatial extraction series. Do not promise that separation alone fixes
the gate, weaken the aspirations, or treat the no-parasitic arm as infinite
physical separation.

## Next executable milestone: S1 preparation

1. Implement a **spacing-aware layered mesh adapter** using these candidate
   polygons, fixed chip/material footprint and explicit terminal/boundary tags.
   Independently audit material volumes, sheet ownership, nondegeneracy and
   nominal equivalence. The archived nominal builder's source checks stay intact.
2. Resolve and hash all nominal waveform dependencies, then review intended-gate
   feasibility under the frozen-control policy. A calibration study, if pursued,
   needs its own finite parameter/search budget and a separately labeled curve.
3. Register the actual execution host, solver binary/hash, measured resource
   forecast, per-job/cumulative wall time, RSS and disk limits. The nominal h2/p3
   problem has roughly 44.45M H1 DOF; old local 8 GiB limits are not a valid host
   forecast. S0 does not launch the old remote runner.
4. Use the staged response/cost pilot to choose a downstream-relevant absolute
   C precision and decide whether the complete finite family is affordable.
   Propagate actual numerical C differences to the full-minus-matched contrast;
   inverse conditioning or solver residual alone does not establish that budget.

The prospective count ceiling is 19 four-terminal EM attempts and 118 dynamics
attempts, including pilots/failures/retries; it is not a resource grant or a
target to exhaust. Measured host-dependent caps remain unregistered, so PDE
admission is false. New simulations stop at a concrete limitation rather than
automatically extending spacing, refinement or calibration families.

## Interpretation

The registered working acceptance rule uses an additional-correlation risk
ceiling of 4e-4 in every declared context, with a summed observed numerical
contrast budget <=8e-5 and separate gate/interface admission. It is a prospective
conditional design rule, not a fabrication specification. At most a finite
admissible tested set may be returned. `safe_spacing_um`, the minimum admitted
tested spacing and the spatial factor-two threshold are all currently null.

The earlier [final report](../../final/BB8_FINAL_2026-11-10/README.md) stays sealed
at its E8V evidence cutoff. No commit/push or dependency change was performed.
