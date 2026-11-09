# First-CZ full-sequence local loop

## Motivation and scope

Owner-authorized on November 9, 2026. Start from the numerically confirmed
`VC_2026-11-08_frozen-controls` smooth-D4 finalist. Its full-arm overlap is
0.98984064, average final leakage 0.00293157 and worst computational-input
leakage 0.01479764. Prefix leakage motivates a first-CZ study, but does not
establish a unique causal gate attribution.

This is a **new experiment** with exploratory practical goals of overlap >=0.99,
average leakage <=0.005 and worst computational-input leakage <=0.01. Original
aspirations are reported separately. Earlier scientific decisions are retained.

## Registered search

Configuration: `configs/e5_cz_local_loop.json`. Runner:
`scripts/run_cz_local_loop.py`. Use the existing
`/home/aguilw/quantum-metal/.venv/bin/python` with one numerical-library thread
per worker. Two workers reuse the existing memory-monitored spawn pool.

The complete four-mode sequence is evaluated for every candidate. Two coordinate
sweeps vary the first CZ amplitude, ramp duration and hold duration, using +/-
steps halved in the second sweep. Ramp changes compensate the hold to preserve
CZ duration; independent hold changes recompile all subsequent pulse and frame
times. If practical goals are still unmet, test local D4 detuning and DRAG
adjustments. The second pair, geometry, capacitance matrix, EJ, carrier
frequencies, code, idle intervals and parent internal frame corrections are fixed.

Rank using `1-overlap + 0.5*worst_leakage + 0.25*average_leakage`. Require an
improvement of at least 1e-5, and no more than 2e-4 overlap or worst-leakage
regression relative to the search baseline. This prevents a low-leakage,
incorrect operation from winning. Full-arm exploratory output-phase fits are
retained and frozen for finalist checks in both arms. No projection
renormalization, internal state repair or arm-specific fit is used.

## Confirmation and stopping

Search resolution is L7, dt=0.025 ns; search candidates remain exploratory.
At most one improved finalist is evaluated in both arms at L9/L11 with
dt=0.0125 ns, plus L9 with dt=0.00625 ns. Compare maps and leakage with the
registered 2e-4 tolerances and isometry with 1e-9. Confirm improvement against
the preserved parent at the final resolution; otherwise retain the parent as
the validated reference.

At most 24 jobs, four active hours and 500 MiB of outputs; at most two search
hours, with a 6000-second confirmation admission reserve. There are at most
17 search jobs and six confirmation jobs. Stop searching on practical goals,
exhausted registered coordinates or resource admission limits. There is no
unbounded optimization or automatic budget extension. Every tested candidate,
failed check, classical fit and deterministic selection is retained.

Registration snapshots sources, physical controls, environment versions and
input hashes before propagation. Resumption verifies sources and reuses sealed
jobs; decisions are replayed deterministically. Session wall time is retained.
The controller uses an exclusive advisory lock to prevent duplicate launches.

## Running and monitoring

```bash
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python scripts/run_cz_local_loop.py register
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python scripts/run_cz_local_loop.py run
```

Outputs: `results/pulse_calibration/CL_2026-11-09_first-CZ-local-loop/`.
Inspect `controller.log`, `decision_*.json`, `search_review.json`, job-level
`attempts/*/progress_*.json`, and finally `review.json`. Execution PASS alone
does not mean the practical, numerical or original targets passed. These are
finite closed-system local-motif simulations, not hardware or QEC validation.
