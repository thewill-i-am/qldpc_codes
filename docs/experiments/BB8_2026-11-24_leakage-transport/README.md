# BB8 Campaign II — leakage transport, control recovery, and spacing readiness

**Branch:** `research/bb8-leakage-transport`. **Submission:** December 8, 2026.
**Status:** transport instability diagnosed and controlled for the declared
anchor/path; physical flag interpretation and spatial admission remain open.

## Executive summary

- **The old complement is discontinuous.** Its tiny rank-one correction can
  approach a finite reflection, changing which transmon is flagged while leaving
  dressed computational survival invariant for a fixed physical endpoint. The
  effect can move detector and logical probabilities if the circuit continuation
  retains the original local flag and phase semantics.
- **The anchor-preserving transport works on the cases tested.** A thin projector
  rotation transports the original complement without independently rebuilding
  it at every matrix. At h2/p3 it reproduces all six archived ports and Choi
  bundles exactly. At the completed h12/p3 endpoint, tested short-path/step
  choices moved the exact correlation contrast by at most `1.03e-9`; replacing
  the local basis identification moved it by at most `1.04e-6`. This does not
  cover arbitrary matrices, paths, or readout instruments.
- **Finishing the archived h12/p3 motif exposed a large fixed-control failure.**
  The full two-CNOT overlap is **6.5846%**, versus **98.9775%** for the archived
  same-step h2/p3 reference. h12 final average and worst leakage are **3.2107%**
  and **12.3537%**. Both extractions represent 100 µm; mesh and executable/build
  differences are confounded. This is one numerical role with unusable gates.
- **Recalibration recovers local rotations, not the motif.** Four microwave
  classes passed held-out checks under the declared h12 frame. The first CZ
  failed leakage and numerical validation; the registered run stopped there.
- **Dan's pipeline is ready for audited intake and scoped exact diagnostics.**
  Physical inference still requires actual 80/120/160 µm inputs, numerical and
  representation checks on each point, and functioning gates. Nothing in this
  campaign adds a physical distance point.

## Workstream dashboard

| Agent | Result | Status | Evidence |
|---|---|---|---|
| 0 | Coordinated allocations, source authority, integration and package | PASS | [Registration](registration.json), [execution ledger](execution_ledger.json), [compact seal](EXPORT_MANIFEST.json) |
| 1 | Legacy failure reproduced analytically and in frozen detector/decoder effects | PASS | [Diagnosis](diagnosis/README.md) |
| 2 | Matrix-free anchored complement, exact nominal identity, static path checks | CONDITIONAL PASS | [Transport and API](transport/README.md) |
| 3 | Independent isolated-level occupation instrument, framed nominal comparison | CONDITIONAL PASS | [Observables and exact rates](observables/README.md) |
| 4 | Independent stress fixtures and saved h12 endpoint path/alignment comparison | CONDITIONAL PASS | [Stress results](stress/README.md), [h12 path table](stress/h12_path_result.json) |
| 5 | Warm-start carrier trials and holdouts, followed by first-CZ guard | CONDITIONAL PASS locally; CZ FAIL; recalibrated motif NOT RUN | [Calibration](calibration/README.md) |
| 6 | Registered h12 fixed-control continuation and independent endpoint readback | PASS for executed endpoint; engineering gate FAIL; additional numerical roles NOT RUN | [Full-motif results](em_sensitivity/README.md) |
| 7 | Operational contrast bounds and resolution/unknown-margin bookkeeping | CONDITIONAL PASS | [Uncertainty ledger](uncertainty/README.md) |
| 8 | Hash-bound nominal/archived replay, strict Dan intake and diagnostic adapter | CONDITIONAL PASS; new spacing execution BLOCKED | [CLI and checkpoint interface](pipeline/README.md), [compact certificate](replay_certificate.json) |
| 9 | Guarded exact contraction speedup and representative full-H cost measurements | PASS for measured kernels | [Performance](performance/README.md) |
| 10 | Independent source, logic, and prospective admission audit | CONDITIONAL PASS; spatial admission BLOCKED | [Audit](audit/README.md), [final corrected readback](audit/followup.md) |

## 1. What changed in the leakage representation?

The legacy unitary contains a normalized rank-one update. If its update
direction tends to a real unit vector `d` while its magnitude tends to zero,
the active update can tend to `I − 2 d d†`, whereas the zero-update branch is
identity. The problem is in the complementary coordinates; an isometry and
CP/TP instrument can still assign different meanings to the same local labels.

The rank-one fixture held the output fixed at `|2000>` and moved probability
near one from `1000` to `0100` at epsilon `1e-6`. A guarded smaller step at
`1e-8` stopped. Under the unchanged BB8 continuation, the controlled fixture
moved detector distributions by up to `0.2342` total variation; in the tested
Z/dark/0 example the exact full BP+OSD rate moved from `0.77612` to `0.69019`.
Transforming the continuation consistently with the coordinates reduced the
maximum detector TV below `6.57e-12`. These are engineered stress states.

The new rotation uses successive computational projectors with explicit
labels, overlap guards and a transported copy of the nominal complement.
Reordering or rephasing an internal basis with the corresponding inverse label
map is harmless. A closed path can still rotate the complement: the independent
stress loop changed a sector effect by `1.26e-6` at constant dressed survival.
The tested h12 straight and diagonal-first paths in C are artificial paths
between two extractions of the same geometry. Their results are finite
sensitivity checks, not a path-independent certification.

The independent alternative measures each isolated mode's `{0,1}` versus
`≥2` occupation and traces out flagged modes. It is a positive complete
instrument with a specified phase on the live modes. It is physically
interpretable **under that declared occupation/readout hypothesis**; the
archived dressed computational projector defines a different survival event.
Neither mathematical choice has been calibrated as the chip's readout.

## 2. Nominal preservation and exact-risk margins

The six h2/p3 endpoints contain both physical arms and three time/basis roles.
The original 288 physical-arm rates replay to `2.78e-17`, with 96 independent
joint-distribution checks. The additive replay compares the legacy and
identity-transported instruments at the same endpoints: all ports and Choi
blocks match, and the exact event difference is zero. A difference of at most
`1.26e-11` versus the sealed scalar rates comes from retaining trace roundoff
in the additive replay. The independent audit also reproduces 864 event
probabilities and 96 decoded rates; archival conclusions remain valid in their
original convention.

| Finest nominal reference | Full minus its own matched control, dressed | Full minus its own matched control, framed isolated-level occupation |
|---|---:|---:|
| X, both decoders and six hypotheses | `+7.03e-5` to `+7.44e-4` | `+1.14e-4` to `+2.03e-4` |
| Z, both decoders and six hypotheses | `−1.13e-3` to `−1.08e-3` | `−2.09e-3` to `−2.04e-3` |

The two framed hypotheses preserve the **primary nominal sign** in all 24
rows. No X full contrast stays wholly above the `4e-4` floor across the tested
hypotheses; Z stays below `−4e-4`. The secondary nominal Z contrast
`no_parasitic − matched_no_parasitic` straddles zero **below** the floor. These
checks do not certify the original five-scale grid against alternative
conventions throughout that grid. Its coefficient results remain scoped to
the original procedure.

The uncertainty ledger keeps time, retained basis, EM configuration, flag/live
frame, leakage response and archived sampling uncertainty separately. A
rigorous fixed-context bound on a contrast shift is the trace distance between
the full flagged states plus the trace distance between their prepared matched
products (or the tighter norm of the difference of contrasts). Numerical
evaluations use the stated finite states; the bound does not cover untested
physical representations. Nominal EM margins are still unknown. In particular,
the `4e-4` floor, 20% contrast rule, `2e-4` dynamics comparison and `1e-9`
isometry tolerance retain their registered roles.

## 3. Fixed-control h12/p3 sensitivity versus recalibration

The final fixed-control comparison reuses the sealed h12 prefix and retains
the h2 physical drive coefficient, phase clock, and frame. Only the remaining
tail is propagated. No h2 propagation was needed. The tail completed in
**643.70 s** including preflight, peak RSS **345,376 KiB**, with ten guarded
checkpoints and maximum isometry defect `6.53e-11`. Both full arms use their
respective dressed subspaces with the same labels; neither satisfies the
engineering targets. The h12 failure triggered the registered stop before
finer-step and larger-basis whole-block jobs.

| Full motif | h2/p3 archived same step | h12/p3 completed |
|---|---:|---:|
| Average target overlap | 98.9775% | 6.5846% |
| Mean correct basis-output probability, without postselection | 99.4380% | 25.3287% |
| Average leakage | 0.2973% | 3.2107% |
| Worst leakage | 1.2540% | 12.3537% |

A separate exact diagnostic computes the **h12 full arm and its own
preparation-matched control**, for X/Z, both decoders and all six hypotheses at
L9/N22/0.0125 ns. The independent re-contraction of 192 rates reproduced the
adapter to `4.11e-15`. The framed legacy, anchored and isolated-level
instruments give positive h12 full-minus-matched contrasts in all 24 rows.
The zero-live-phase **stress probe** reverses all six X signs for each decoder
and no Z signs, despite essentially unchanged flags for that instrument. This
demonstrates phase sensitivity under the frozen suffix, not a reversal between
the framed instruments and not an admitted h12 sign. The h12 no-parasitic arm
and its control are absent, as are h12 time/basis and qualified EM margins.

For recalibration, a separate 42-propagation, **562.08 s** attempt selected
carrier shifts of **−14.270 MHz (D4)** and **−14.652 MHz (D5)**. Checked native
overlaps ranged from **99.9809% to 99.9931%**, with worst leakage at most
**0.0271%** across microwave classes. The first D4 rotation improved from
**6.61% to 9.16%** in the *same* archived h2 four-mode frame; its **99.9931%**
overlap uses the specified h12 native frame. Its measured worst leakage
decreased from `1.72e-4` to `4.22e-5`. These are local pulse, not full-motif,
improvements. **CZ1** still had **1.6398% mean and 6.6751% worst leakage** at
its finer numerical check, and failed map/leakage tolerances. There is no
qualified recalibrated motif or logical-risk comparison. A future flux-ramp
study should vary controlled knobs prospectively, check time and retained
levels independently, and freeze full-arm-selected pulses for both arms.

## 4. Readiness for the actual geometry returns

1. Keep the original [Dan return schema and metadata](../BB8_2026-11-24_pre-em-campaign/spacing/README.md),
   including the four signed F terminals `[X0,D4,X1,D5]`, fixed chip and stack,
   solver/mesh hashes and reported actual extraction settings. Run the new
   [`--dry-run` wrapper](pipeline/README.md) against the original returned JSON.
2. Measure costs on the target host and reserve the roles before launching.
   Start with a registered gate/pointwise validity screen; if the point cannot
   qualify, keep its diagnostic and assess whether remaining jobs are justified.
3. Use the two same-geometry physical arms with one common full-derived
   preparation and frame. Compare a declared anchor transport family and a
   separate readout hypothesis under identical BB8 continuation and freshly
   matched pair marginals. Stress-test live-phase sensitivity; do not infer
   an admissible family from a finite diagnostic hull.
4. Complete the actual time, basis and audited same-distance EM variants before
   assigning a precision-qualified contrast. A missing margin remains unknown.
   The adapter returns a diagnostic type and cannot promote it through the
   original spacing exporter. An explicit new scientific admission stage must
   verify the pointwise representation and EM margins before any spacing claim.

**Measured scheduling information.** The exact-kernel preparation is
**5.35–6.18×** faster at the final contraction on two archived contexts, to
`3.1e-16` against independently decoded joints. This is not full pipeline
wall-time speedup. At 16 input columns the ordinary full-H call beat wider
batching on the tested full arms. For a primary matrix, plan up to **six**
full-H jobs (2 arms × 3 roles), plus separate jobs for admitted EM variants.
Historical complete-job costs imply roughly **1.7–5.2 serial worker-hours**
for six similar-cost jobs; current physical split probes extrapolate **65–108
minutes for three full-arm driven/ramp roles alone**, excluding stationary
fallbacks, I/O, and exact qualification. These are planning scenarios, not a
grant or a qualified forecast for a matrix Dan has yet to deliver. Budget
checkpoint storage separately: about **27 MiB** for the six bare endpoint
bundles before metadata and intermediate checkpoints. Peak whole-job L11
stationary allocation remains unmeasured for new matrices. Both large jobs
used one worker and one numerical thread per allocation and overlapped in time.

## 5. Verification and conclusion

The full suite passed **254 tests** in 90.31 s. The nominal Maxwell SHA-256 is
`40a152806b611634137862c09c4e21d9e0204ccfd174432eb530edb8ed5c7235`.
Both historical manifests remain verified. Rebuild the [compact seal](EXPORT_MANIFEST.json)
readback using `python scripts/verify_bb8_leakage_campaign.py`. For full
replay, use the workstream commands and the local hashed raw checkpoints under
`results/`. Execution receipts distinguish new physics from archival readback,
and retain the failed early readback, phase-sensitive fixture, timeout and
trace-output failures at their actual scope. No new Palace solve or Monte Carlo
sample was required.

**Q1, correlated coupling:** answered on the historical grid under its
declared coherent/flag interface. The present study preserves the nominal
result and exposes the size and limits of additional representation sensitivity.
**Q2, physical spacing:** still open. No tested spacing is admitted; safe
spacing and a spatial factor-two threshold remain `null`.
