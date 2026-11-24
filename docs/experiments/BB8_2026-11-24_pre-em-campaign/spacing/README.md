# BB8 physical spacing — Dan's EM handoff

**Current evidence:** the owner-accepted **100 µm** extraction is the only actual
EM point. **80, 120 and 160 µm** have sealed analytic geometries; their EM and
logical-risk results are missing. The archived nominal fixed-control risk is
diagnostic: both physical arms fail the intended-function criteria and a
downstream EM precision margin is missing. No tested spacing is admitted.

## Quick start: return three primary records

| Edge gap (µm) | Row offsets `[lower, upper]` in y (µm) | Ground strip (µm) | Y clearance-to-chip (µm) | Record |
|---:|---:|---:|---:|---|
| 80 | `[+10, −10]` | 20 | 1010 | [Dan's 80 template](examples/dan_80.template.json) |
| 100 | `[0, 0]` | 40 | 1000 | [Normalized archive example](examples/nominal_100.json); reuse only |
| 120 | `[−10, +10]` | 60 | 990 | [Dan's 120 template](examples/dan_120.template.json) |
| 160 | `[−30, +30]` | 100 | 970 | [Dan's 160 template](examples/dan_160.template.json) |

Copy the three templates into separately named attempt directories. Return one
JSON per completed primary distance, its hashed evidence described below, and
any separately recorded failed/unresolved attempts. A failed or unavailable
extraction does not populate a primary matrix. An `EXTRACTED` payload only
establishes an auditable electrostatic result for that model. It does not
establish downstream precision, gate functionality or decoded risk.

From the repository root (project Python ≥3.11, `jsonschema`, `numpy`; plot also
uses `matplotlib`):

```bash
PY=/home/aguilw/quantum-metal/.venv/bin/python
P=docs/experiments/BB8_2026-11-24_pre-em-campaign/spacing
"$PY" scripts/render_bb8_spacing_results.py --templates "$P/examples" --plot "$P/spacing_results.svg"
"$PY" scripts/render_bb8_spacing_results.py "$P"/examples/*.json --summary "$P/spacing_results.json"
```

Replace the example paths with returned results to validate/render them. No
arguments means archive-only input. Omitted points stay missing. The script
checks local file hashes and refuses changes to the nominal record, duplicate
results across spacings, or mismatched geometry. No mesh or solver is invoked.

[Current spacing plot (SVG)](spacing_results.svg) shows max cross-pair mutual
capacitance and the actual per-context finite-model risks and ratios at 100 µm.
Open circles mark diagnostic/unresolved results. Missing spacings are labeled in
the status strip with no y-value and no connecting lines. All six mutual values
and every context/reference are available in the [JSON summary](spacing_results.json).

At 100 µm, the max cross-pair mutual is **241.451646 aF** (D4–D5). Both
archived control arms fail the nominal aspirations:

| Physical arm | Average target overlap | Average final leakage | Worst final leakage |
|---|---:|---:|---:|
| Full | 0.98977478 | 0.00297333 | 0.01254050 |
| No parasitic | 0.98985310 | 0.00205870 | 0.00860466 |

## Geometry and nominal provenance

- Use the [original E9S registration](../../../../configs/e9_spacing_study.json)
  and the [sealed S0 polygons](../../E9S_2026-11-10_spacing-preflight/preflight.json).
  Each template points into `/candidates/{0,1,2,3}` in grid order; here 1 is the
  nominal geometry. WKT coordinates are **mm**. The signal-metal edge gap is
  `d`; row-center distance is `420+d` µm. Translate the entire rows, including
  signal polygons, clearances and symbolic junction markers. Keep a **20 µm**
  intended tip gap, **30 µm** tip overlap and **30 µm** clearance to coplanar
  ground where the metal faces that ground. Inter-row ground strip is `d−60`.
  X clearance-to-chip remains 1000 µm; do not resize the chip to restore Y clearance.
- Keep the centered **2920 × 3000 µm** silicon/glass/top-ground footprint. The
  [glass stack](../../../../configs/hardware_glass_top_ground_v1.yaml) specifies
  silicon `z=−280…0 µm`, εr=11.45; continuous glass `z=0…2.2 µm`, εr=4.0, no
  intervening vacuum gap; zero-thickness PEC sheets at z=0 and top ground at
  z=2.2 µm. Preserve the coplanar opening/ground ownership. No backside metal,
  junction capacitance or readout/control load. Bare silicon underside/sides and
  glass sides remain dielectric–vacuum interfaces.
- The primary vacuum exterior stays 1000 µm laterally, below silicon and above
  the top ground; its six Dirichlet zero faces are computational, distinct from
  the two grounded physical sheets. Fixed primary bounds (mm): min
  `[-2.46,-2.50,-1.28]`, max `[2.46,2.50,1.0022]`. Independently excite all four
  signals and normalize by actual voltages. Terminal order and ownership are
  `[X0,D4,X1,D5]`, Stim `[8,4,9,5]`. Intended terms are X0–D4 and X1–D5; the
  other four off-diagonals are cross-pair terms. Ground is not a fifth terminal.
- [Authoritative nominal matrix](../../../../data/em/bb8_glass_h2_p3_final.json)
  (SHA-256 `40a152806b611634137862c09c4e21d9e0204ccfd174432eb530edb8ed5c7235`)
  is run `GF_2026-11-07_h2-p3-rs02`, h=2 µm, p3, 44,450,560 H1 DOF. The
  [raw result](../../GF_2026-11-07_h2-p3-rs02/raw_result.json),
  [owner decision](../../GF_2026-11-07_h2-p3-rs02/owner_acceptance.json),
  [audit](../../GF_2026-11-07_h2-p3-rs02/audit.json),
  [solver config](../../GF_2026-11-07_h2-p3-rs02/config.json) and
  [registration](../../GF_2026-11-07_h2-p3-rs02/registration.json) are checked
  read-only. Nominal mesh/binary hashes are archive digests; bulk bytes are not
  verified locally. The owner selection is retained exactly; no nominal rerun
  is requested and historical convergence is not retroactively passed.

## Exact v1 wire format (Agent 2 integration)

The [JSON Schema](../../../../configs/bb8_spacing_handoff.schema.json) is
Draft 2020-12. **One object per primary spacing** (not an array or collection).
All top-level keys are required and unknown keys are rejected:

| Key | Exact contract |
|---|---|
| `schema_version`, `status`, `spacing_um` | `1`; `NOT_RUN` / `EXTRACTED` at 80/120/160, `OWNER_ACCEPTED_FINAL` at 100; numeric `80`, `100`, `120`, `160`. Only the normalized archived 100 record can occupy that slot. |
| `C_F`, `C_inverse_per_F` | Signed energy-derived Maxwell `q=C V`, and its full inverse; each a finite numeric 4×4 JSON array in `terminal_order`. Never use fF, absolute-valued off-diagonals, flux estimates, fit values or coefficients in these fields. In a `NOT_RUN` template both are `null`. |
| `units`, `terminal_order` | Exact keys and values: `{"spacing_um":"um","C_F":"F","C_inverse_per_F":"1/F","near_edge_mesh_length_um":"um","mesh_coordinates":"mm"}`; `['X0','D4','X1','D5']` (JSON double quotes). |
| `geometry`, `boundaries` | Copy the complete fixed declarations from the relevant template. `row_y_offsets_um` is `[lower,upper]`; `clearance_to_chip_edge_um` is `[left,right,lower,upper]`. `geometry.polygons` is an artifact reference plus `json_pointer` and `units:"mm"`. Independently audit what was actually meshed. |
| `mesh` | `null` until extracted. Then `method`, `near_edge_mesh_length_um:2`, `far_mesh_length_um:250`, `geometry_order:1`, `nodes`, `tetrahedra`, `H1_degrees_of_freedom`, `artifact`, `geometry_plan`, `geometry_audit`. Retain grading, conforming layered interfaces and mesh metrics. Use the **actual solver configuration**, not the nominal geometry-plan's inherited solver defaults, for p/tolerance. |
| `solver` | `null` until extracted. Then `name`, `version`, `changeset`, `binary`, `configuration`, `field_order:3`, `linear_method`, `linear_relative_tolerance:1e-10`, `linear_max_iterations`, `mesh_length_scale_m:0.001`, `adaptivity:false`, `mpi_ranks`, `threads_per_rank`. Register any solver/build difference and demonstrate comparability. |
| `provenance` | `null` until extracted. Then `run_id`, `hostname`, `source_repository`, `source_commit` (40 lowercase hex), `source_modifications` (empty only if clean), `registration`, `raw_result`, `acceptance_record` (`null` for Dan's submissions). Registration preserves exact command, environment, relevant source/tool versions and hashes, cost/limits and retries. |
| `risk` | `null` for Dan's EM-only return, even when `EXTRACTED`. For a nonnominal point, generate it through [`--evaluate --export-handoff`](../pipeline/README.md#export-an-evaluated-nonnominal-point). Nominal risk is read separately from the pinned archives. |

Artifact convention: `{"path":"repo/relative/file","sha256":"<64 lowercase hex>"}`
for accessible metadata, computed on raw bytes. For `mesh.artifact` and
`solver.binary` use `{"locator":"…","sha256":"…","availability":"LOCAL"}`
(repo-relative bytes verified) or `availability:"ARCHIVAL_DIGEST_ONLY"` (record a
retrievable host/archive locator; verified metadata but no local bulk-byte check).
Keep large bulk outputs out of Git. Keep native outputs and, when needed, emit
normalized compact JSON sidecars without replacing the native bytes:

1. **`mesh.geometry_plan` / `solver.configuration`:** actual design and native
   config; record settings and tags, materials/boundary roles, terminations,
   actual excitation units and dimensional scale. In GF the terminal tags are
   1–4, physical ground tags 101/102, artificial zero faces 111–116 and bare
   interface tags 201–204. Equivalent alternate tags need explicit mapping.
2. **`mesh.geometry_audit`:** independent audit JSON in the GF style: `status`,
   `mesh_sha256`, `nodes`, `tetrahedra`, `H1_p3`, `checks:[{check_id,status,observed}]`.
   Reuse [GF check IDs](../../GF_2026-11-07_h2-p3-rs02/audit.json); the renderer's
   `AUDIT_CHECKS` is the minimum. A new point adds `spacing_um`, the exact
   `geometry` object, `solver_configuration_sha256`, `expected_terminal_order`,
   and two checks: `fixed-chip-e9s-polygons-and-gaps` and
   `primary-solver-and-units`. Record observations proving the serialized mesh
   and actual config satisfy the template: coordinates, gaps/JJ markers,
   material volumes/ownership, terminal and boundary roles and numerical settings.
3. **`provenance.raw_result`:** [GF raw-result shape](../../GF_2026-11-07_h2-p3-rs02/raw_result.json).
   Require `status:"PASS"`, `execution.returncode:0`, all nine `algebraic_checks`
   true; matching `matrix.C_F`, `matrix.C_inverse_per_F`,
   `matrix.all_terminal_solves_converged:true`, `matrix.H1_unknowns:[DOF]`, four
   items each in `voltage_V`, `energies_J` and `solver_iterations`, and the
   finite 4×4 `C_charge_F` direct-flux diagnostic, all under `matrix`. Preserve
   energy closure and flux disagreement. New returns also bind the raw record
   with top-level `spacing_um`, `run_id`, `terminal_order`, `mesh_sha256`, and
   `solver_configuration_sha256` matching the handoff. The renderer checks
   `C` sign/symmetry (`1e−25 F` absolute), positive definite energy, positive
   row sums, `||C C^{-1}−I||∞ ≤ 1e−8` and `C_ii = 2 U_i / V_i²` to `1e−8`
   relative. These are algebra guards, not an absolute element tolerance or
   accuracy certificate.

## Frozen controls, contrasts and decision

**Fixed nominal physical controls are primary.** Resolve the archived ML
waveform dependencies, then keep EJmax/h `[24,18,25,19]` GHz, amplitudes,
durations, carrier frequencies/phases, nominal virtual Z, BB8 schedule,
SI1000 `p=.001` and flag-unaware BP+OSD priors/settings fixed. Use one local
first-layer insertion in the registered three-round code with all twelve
X/Z × dark/randomize × leaked-one 0/.5/1 contexts. Rebuild the full Hamiltonian,
inverse-C, local spectra/modes, all six charge interactions, and full-arm dressed
input/frame from each genuine `C(d)`. Share that d-specific input/frame across
the two physical arms. Same-d **no parasitic** drops the four cross-pair charge
interactions only; the local and intended terms stay geometry specific.
For each physical arm rederive the **operational matched-independent** linear
CPTP pair product using fixed spectator inputs and verify the complete flagged
insertion-site marginals. Revalidate the corrected semantic record interface
and continuation hypotheses pointwise. Recalibration is a separate prospective
arm only: bounded flux amplitudes and output virtual-Z at fixed duration, with
its own preregistered optimization/cost budget; never substitute it for a failed
fixed-control point. No postselection or duration-dependent decoherence claim.

For each `d` and context use `full`, `independent_full`, `no_parasitic`, and
`independent_no_parasitic`. Primary `Δ(d) = pL(full,d) − pL(independent_full,d)`
is signed. Separately report the no-parasitic minus its matched control and the
difference of those two contrasts (the E7 additional-correlation definition);
neither replaces `Δ` in the decision. The corrected E7R `exact_finite_model_rate`
is used only for nominal diagnostics, not as newly sampled data. Existing
shot counts, seeds, stopping procedure and 95% intervals remain attached to
their original cohort; EM/dynamics working variation is distinct from model
hypotheses and statistical uncertainty.

Every ratio compares the **same context**, with distinct references:

| Comparison label | Numerator | Reference for the ratio and for `≥2×` |
|---|---|---|
| `full_vs_same_d_no_parasitic` | `full(d)` | physical `no_parasitic(d)` at **that same d** |
| `<arm>_vs_own_100um` (one per arm) | `<arm>(d)` | the **same arm** at 100 µm |
| `full_vs_ideal_SI1000` | `full(d)` | ideal-window SI1000 of the same memory basis; no physical geometry |

`≥2×` is a **risk penalty**, not a gain. For numerator `p` and positive
reference `r`, test signed excess `p−2r` with margin `m_p+2m_r` from their
observed absolute rate variations. Report at least 2× only if the lower excess
is nonnegative, below 2× only if the upper excess is strictly negative,
otherwise unresolved. A null margin or a reference whose lower bound includes
zero leaves the test unresolved; zero reference yields no ratio. The frozen
exact ideal software rate has zero EM/dynamics variation in this model. No
nominal downstream EM-based margin has been established, so the own-100 µm
ratios are diagnostic, including the nominal self-ratio. Never substitute the
same-d physical control for the 100 µm reference or use the E8 zero-coupling
endpoint as an infinite separation. Report factor-two points only within
conditionally admitted rows; an empty list is not evidence of no crossover.

Downstream JSON uses `risk.control_policy:"FIXED_NOMINAL_PHYSICAL_WAVEFORMS"`,
`estimator:"EXACT_FINITE_MODEL"`, one hashed evaluation checkpoint in `evidence`,
the schema's `checks`, including `both_decoders_admitted`, and `gates` for each
of the two physical arms. `contexts` keys are
`x/dark/0`, `x/dark/0.5`, etc. Each row has `rates:{<arm>:p}`,
`rate_margins:{<arm>:m}` or `null`, and `delta_margins:{"EM":m_EM,"dynamics":m_dyn}`.
The renderer verifies the projection against the committed exact results and
their C, configuration and endpoint identities. Rows display BP+OSD; BP+LSD
must also pass for admission. Per-arm margins sum both absolute dynamics
differences and each registered EM difference. If any EM variant is missing,
`rate_margins` and `delta_margins.EM` are null; only observed dynamics and
diagnostic rates can be reported.

Both one-block physical arms must keep nominal duration and pass unpostselected
overlap ≥0.99, average final leakage ≤0.001 and worst final leakage ≤0.001. All
contexts must pass scientific dependency checks, each absolute rate variation
≤2e−4, EM/dynamics margins ≤4e−5 each (`m_sum ≤8e−5`), and
`Δ + m_sum ≤4e−4`. Negative `Δ` stays negative. As a separate effect-resolution
test, label the signed contrast resolved only if `|Δ| ≥4e−4` and
`m_sum ≤0.20 |Δ|`; an unresolved small effect may still meet the *upper-bound*
acceptance rule when its margins and all guards exist. In their absence the
point stays unresolved/diagnostic. These are conditional working margins.

Return only `admitted_tested_spacings_um`, possibly empty or disconnected, and
`smallest_admissible_tested_spacing_um` (null if empty). Never impose
monotonicity/interpolate/extrapolate or invert a coupling-coefficient curve.
`safe_spacing_um`, `distance_factor_two_threshold_um` and an absolute
continuous-model `capacitance_entry_tolerance_F` stay null in this handoff.

## Dependency checklist before admission

- [x] Sealed E9S S0 polygons, terminal/Stim order, fixed physical stack and
  archived 100 µm EM lineage. Reuse the original nominal matrix and any valid
  archived numerical evidence; a future comparability diagnostic, if separately
  justified and authorized, must not replace that point. Do not run the old
  hard-coded remote runner or relax nominal source guards.
- [ ] Spacing-aware layered mesh adapter and independent serialized audit for
  80/120/160. Confirm geometry, materials, shape quality, conductor tags,
  actual-voltage energy extraction and separate flux diagnostic.
- [ ] Explicit execution/resource registration: intended host, binary digest,
  measured memory/time/disk forecast, per-attempt and cumulative caps, retain
  failures and account for retries. E9S's design ceilings are not permission to
  launch work or to extend the grid.
- [ ] Comparable EM precision evidence: review available same-model archives,
  linear residual sensitivity, h4/p3 and h2/p2 comparisons, and independent
  exterior diagnostics at fixed physical geometry (the E9S 80/160 µm padding
  variants each change one artificial padding from 1000 to 1500 µm).
  Propagate actual differences through full-H and the full-minus-matched contrast. An
  inverse-C Jacobian, solver residual, percentage-C guess or unrelated mesh
   history is not a downstream margin. At 100 µm, use actual registered h4/p3,
   h2/p2 and tighter-linear sensitivity evidence if available; the accepted
   h2/p3 Palace extraction is not rerun. Without the comparison evidence,
   nominal downstream EM precision remains incomplete.
- [ ] Resolve and hash executable nominal waveforms, E7R semantic interface,
  E7C continuation assumptions, frozen schedule and decoder table sources;
  verify mode continuation, gate functionality, frame/codec, matched marginals
  and charge-cutoff22/L9/L11 time/basis precision per E9S ahead of interpreted
  risk. Use the nominal gate failure as an explicit feasibility blocker, not a
  reason to weaken functionality requirements.
- [ ] Conditional inference only after actual comparable EM and all pointwise
  guards; no new Monte Carlo cohort under this handoff. If registered later,
  record counts, seeds, stopping/pairedness and simultaneous 95% uncertainty
  separately from the finite-model and physical sensitivity results.
