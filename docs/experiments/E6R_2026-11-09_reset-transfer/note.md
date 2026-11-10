# E6R — Reset/preparation loop: completed pilot, cost-limited closure

**Run:** `E6R_2026-11-09_reset-transfer`. **Status:** `PILOT_COST_LIMITATION`.
**Two-block transfer:** **NOT TESTED**. One new 40 ns driven pilot completed;
the six full second-block reference jobs were not admitted.

## Intended experiment

The [sealed protocol](../../PART_6_RESET_TRANSFER.md) specifies two frozen motifs
separated by ideal isolated-level X readout, unbiased leaked-level assignment,
complete all-level ground reset and instantaneous lab-frame ancilla H01
preparation. Data coherence, first record, absolute carrier time and accumulated
software frames are retained. No data redressing, computational projection or
physical waiting interval is inserted. This is a declared motif benchmark,
not an actual full BB8 syndrome-round boundary or calibrated hardware reset.

The interface enlarges the input domain beyond the original 16D dressed
computational embedding. One common reachable-data basis is constructed from
first-block states of both arms and all three saved numerical configurations;
no second-block output trains this basis. For omitted probability pmax from the
complete 16x16 input effect, the compression bound is `sqrt(pmax)+pmax`.

| Common data-basis rank | Largest first-boundary compression bound |
|---|---:|
| 4 | 4.85354e-2 |
| 8 | 3.20824e-3 |
| 12 | 2.86171e-4 |
| 16 | 1.64874e-5 |
| 20 | 1.06794e-6 |
| 25 | 2.21626e-7 |

Within the registered rank family, **25** is the smallest reference rank meeting
1e-6, and **20** is the smallest model rank meeting 1e-5. These bounds include
the lifted-basis checks against saved L11 states. Omitted input support would
be explicitly flagged and analytically bounded, not mislabeled as a fully
propagated exact reference.

The implementation distinguishes first-boundary compression loss (no second
record exists) from second-output data loss resolved by both records. Identity
and complex multilevel branch-sum tests check coherent outputs, normalization
and both flag locations. This is implementation evidence, not a measured
two-block transfer result.

## What actually ran

A new **L9, dt=0.025 ns, 25-input-column full-H pilot** propagated the first
40 ns of the second motif after physical reset/preparation. It used the shifted
absolute-time waveform and first-block software offsets. The pilot completed
in **54.933 worker seconds**, used about **91.34 MiB process highwater RSS**, and
had isometry defect **1.40003e-12**, below 1e-9. No reference time/basis comparison
or full second-block measurement was executed; norm preservation alone does
not establish propagator accuracy.

After sealing that successful worker result, the parent controller failed during
context compilation with `ModuleNotFoundError: qldpc_study` because its import
path omitted `src`. The failed session, traceback and original source bytes are
preserved. The worker result was not discarded or recomputed.

## Corrected cost admission and stopping decision

A separate [cost audit registration](pilot_cost_audit_registration.json) records
a second operational issue: the original controller's forecast omitted the
pilot/target time-step factor in its base scaling. The supplemental cost audit
uses the measured pilot and the explicit formula

```text
one wave = pilot_seconds * (640 ns / 40 ns)
           * (levels / 9)^4 * (0.025 ns / target_dt)
forecast = 2 * sum(three two-worker waves) + 3 * 900 s
```

The two arms are assumed concurrent within each configuration wave. The factor
two is the registered safety factor; 900 s/configuration reserves eigensystem
cost. This is a conservative planning estimate, not measured full-family runtime.

| Two-worker configuration wave | Scaled driven pilot cost before safety/reserve |
|---|---:|
| L9, dt=.0125 | 1757.85 s |
| L9, dt=.00625 | 3515.70 s |
| L11, dt=.0125 | 3922.67 s |

The corrected baseline forecast is **21092.43 s = 5.859 h**, exceeding the
registered **14400 s = four active hours** (14342.48 s remained after the failed
controller session). Therefore **zero full second-block jobs were admitted**.
The campaign closes at cost admission; its allowance is not extended. The
physical model is neither validated nor rejected by this stop.

Total charged pilot-session plus cost-audit execution is **58.485 s**; the
raw snapshot at closure is **4.544 MiB** against 512 MiB. One of at most 12 jobs
was defined. Test/export/read-only verification time is reported separately.

## Verification and next decision

- **107 software tests pass**, with [XML](software_tests.xml) preserved.
- Independent [read-only verifier](supplemental_sources/scripts/verify_e6_reset_transfer.py)
  passes **73 sealed-file checks**, recomputes **36 omitted-input effects**,
  checks reset/plus preparation directly, recomputes the pilot isometry defect
  and confirms corrected non-admission. No new propagation is performed by it.
- [Input-domain checks](input_domain_checks.csv), [review](review.json),
  [closure](closure.json), [delivery checks](delivery_verification.json),
  [manifest](EXPORT_MANIFEST.json).
- The planned two-block analysis is archived explicitly as **unexecuted source**.
  No end-to-end quantum-record, contrast, convergence or decoded-QEC result is
  inferred from it.

A successor needs a corrected parent entrypoint and explicit dt-scaled cost
gate, then a newly authorized/registered allowance sufficient for the baseline
forecast plus convergence/analysis reserve. About six hours only covers the
current conservative baseline estimate; eight hours is a reasonable proposed
ceiling for a new bounded attempt, not a claim that all refinements will finish.
The existing four-hour campaign remains closed. Full G6 and scientific E7
injection remain open.

Read back this record:

```bash
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python scripts/verify_e6_reset_transfer.py
```
