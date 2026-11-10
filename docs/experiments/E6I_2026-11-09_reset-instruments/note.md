# E6I — Coherent terminal reset instruments with contrast-qualified compression

**Run:** `E6I_2026-11-09_reset-instruments`. **Result:** PASS for the declared
terminal instrument, initial input domain and finite-reference reduction scope.

## Construction

Following [E6B's transfer failures](../E6B_2026-11-09_readout-reset/note.md), this
distinct [registered study](../../PART_6_RESET_INSTRUMENTS.md) slices the complete
reference isometry into ancilla-indexed Kraus operators. The boundary is ideal
isolated-level X/Z ancilla readout plus complete all-level reset to ground.
Zero/one/unbiased leaked-level assignments remain explicit alternatives.

The input is the complete initial **16D dressed computational domain**, in
X0,D4,X1,D5 order. The output retains two coherent multilevel data nodes, a
two-bit classical ancilla record and an outcome-resolved discarded-data flag.
Reset ancillas are implicitly ground. There is no postselection, probability
renormalization or removal of desired measurement backaction. Positive weighted
Kraus maps and positive loss effects supply CP/trace preservation within 1e-9.

## Two separate cutoff decisions

All predeclared cutoffs L=2/3/4/5/9 were evaluated. The original sealed
[review](review.json) selects **L=4** for the absolute model budget 8e-4, with a
separate observed numerical-reference budget 2e-4. Its largest uniform model
bound is 2.4031e-4; L3 fails the common selection.

The supplemental [precision audit](contrast_precision_review.json) applies the
existing resolved-contrast requirement: the paired prediction error must be
at most `20% * 4e-4 = 8e-5`. L4's largest paired bound is **2.57890e-4**, so L4
does not meet this stronger generic requirement. **L=5 is the smallest common
contrast-qualified cutoff** and is used in the portable library:

| Arm / blocks | L5 uniform output trace-distance bound | Reset escape from initial input domain |
|---|---:|---:|
| Full / 1 | 1.40489e-6 | 0.00300856 |
| Full / 3 | 2.34107e-6 | 0.00861636 |
| No parasitic / 1 | 1.08374e-6 | 0.00311637 |
| No parasitic / 3 | 1.51952e-6 | 0.00689368 |

The uniform bound is `sqrt(pmax)+pmax`, using the complete omitted-input effect.
The largest paired finite-reference bound is **3.86059e-6**. Including both
arms' observed time-plus-basis probe paths and the numerical guard gives a
largest working bound **7.06352e-5**, below 8e-5. The uniform reduction statement
is relative to the finite reference, including external-reference inputs; the
additional reference margin is observed on declared probes, not a uniform
discretization or physical hardware uncertainty certificate.

## Portable operators and reuse boundary

[instrument_library.json](instrument_library.json) indexes four NPZ bundles
(about 4.06 MiB combined). For each basis, `kraus_Z` / `kraus_X` has shape
`(81,25,16)`; the ancilla-level index is lexicographic 9x9. `weights_<assignment>`
has shape `(4,81)`, and `loss_<basis>_<assignment>` has shape `(4,16,16)`.
For record c, apply `sum_a weights[c,a] K[a] rho K[a]†` and put
`Tr(loss[c] rho)` in that record's separate loss flag. Retained data order is
D4,D5, each with five isolated levels; records are 00,01,10,11.

This is a one-use initial-domain instrument. Even complete reset produces
states outside the original dressed input domain, with worst escape 0.00861636.
It therefore cannot be composed across arbitrary rounds by feeding its output
back into the same 16D input map. An explicit preparation/reset interface and
an enlarged-input reference are required. It is not a repaired SC generator,
a calibrated hardware channel, or unconditional full G6/E7 admission.

## Resources and verification

Four jobs used **250.178 active seconds** of 1800 and **65.606 MiB** raw output
against 128 MiB. The separate precision postprocessing took 0.031 s. No new
trajectory or QEC sampling was generated. These are deterministic numerical
comparisons; shot counts, sampling seeds and statistical 95% intervals do not
apply to their errors.

The independent read-only verifier passes **181 sealed-file checks** and 24
instrument/basis/assignment checks. It independently reconstructs the Kraus
tensors from reference states, checks positive loss/normalization, directly
applies the map on a fixed-seed mixed input, recomputes input-domain escape and
reads back paired precision decisions. This is distinct from unit tests.
The full software suite passes **104 tests**; the exported XML also preserves
the earlier 104-test pass. Parent ML and SC audits pass with historical failures
and hashes retained.

- [Cutoff checks](cutoff_checks.csv), [precision checks](contrast_precision_checks.csv),
  [overview](overview.png), [resource closure](closure.json).
- [Supplemental registration](contrast_precision_registration.json),
  [delivery checks](delivery_verification.json), [manifest](EXPORT_MANIFEST.json).
- [Combined E6 review and next validation boundary](../../reviews/NAVNIL_E6_2026-11-09/README.md).

Recheck saved artifacts without rerunning experiments:

```bash
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python scripts/verify_e6_boundaries.py
```
