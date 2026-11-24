# BB8 extended fixed-control coupling — static preflight

**Decision: `DEFER_NO_OPTIONAL_DYNAMICS`.** The static preflight passed in 7.95 s
(single thread, 122 MiB peak RSS). No new propagation, EM jobs, or samples were
run. Tier 1 retains priority; any expensive diagnostic run is a coordinator
decision. The inherited nominal controls fail the gate-functionality screen.

[Prospective registration](registration.json) · [Evidence JSON](preflight.json) ·
[E8A measurement record](../../E8A_2026-11-10_fixed-control-coupling/baseline_performance.json)

## Fixed setup and charging screen

The registration binds the owner-accepted `bb8_glass_h2_p3_final.json`, the sealed
E8A physical/control setup, and the corrected BB [[8,2,2]] baseline (three X/Z
memory rounds, SI1000 p=0.001, frozen BP+OSD). It keeps E8A's EJ, CJ=0, N22,
intended pairs (X0–D4 and X1–D5), isolated modes, waveforms, carriers, frames,
and nominal full-arm dressed inputs fixed. It changes only the four cross-pair
entries of inverse C and the corresponding charge-interaction coefficients:
`H(a) = H_no_parasitic + a (H_full − H_no_parasitic)`. The reconstructed
coefficients matched all five E8A registration points exactly in this run.

| Scale | Min eigenvalue of inverse C (F⁻¹) | 2-norm condition number | Max cross charge coefficient (MHz) | Positive definite |
|---:|---:|---:|---:|:---:|
| 0 (physical no-parasitic control) | 1.7105985e12 | 1.003541 | 0 | yes |
| 1 (nominal full) | 1.7100930e12 | 1.004370 | 0.109982 | yes |
| 1.25 | 1.7099663e12 | 1.004578 | 0.137478 | yes |
| 1.50 | 1.7098396e12 | 1.004786 | 0.164973 | yes |
| 2.00 | 1.7095863e12 | 1.005202 | 0.219965 | yes |

Both the eigenvalue and Cholesky checks pass at each point. The inverse-C
diagonals and intended terms stay fixed. Inverting the scaled matrix gives
algebraic diagnostics only; there is no geometry-to-coupling or spacing inference.
The physical scale-0 anchor is distinct from both an ideal SI1000 reference and
an operational matched-marginal channel.

## Fixed embedding and gate admission

Both nominal embedding archives matched their E8A hashes. The 6,561×16 (L9)
and 14,641×16 (L11) inputs have isometry defects below 7.5e-15 against the
1e-9 guard, and minimum nominal bare-state assignment weight 0.997279. The same
input basis is held at every scale. The static off-subspace idle-H norm is
about 0.511, 1.023, and 2.046 MHz at 1.25, 1.5, and 2, respectively, at both
level settings. It is approximately zero at scale 1. This measures static
mixing for the fixed input basis; it does not estimate propagated leakage.

| Inherited first-block reference | Average target overlap (≥99%) | Average final leakage (≤0.1%) | Worst final leakage (≤0.1%) |
|---|---:|---:|---:|
| Full, scale 1 | 98.97748% | 0.29733% | 1.25405% |
| No-parasitic, scale 0 | 98.98531% | 0.20587% | 0.86047% |

Both anchors miss all three [existing working aspirations](../../E9S_2026-11-10_spacing-preflight/registration.json).
Gate performance for 1.25, 1.5, and 2 is **unmeasured**. The static pass admits
no engineering or new logical-risk claim.

## Resource comparison and stopping decision

E8A's comparable grid ran nine new full-motif jobs with two single-thread
workers and reused six endpoint configurations. It measured **8,919 active s**
(2.48 h), 16,747 summed worker elapsed seconds, 2.32 GiB sampled peak aggregate
RSS including the parent, and 59.91 MiB raw output. The historical caps were
12 jobs, 7,200 s/job, 14,400 active s, 8 GiB aggregate, and 256 MiB raw output.

| E8A numerical role | Observed elapsed seconds/job | Historical max worker RSS |
|---|---:|---:|
| L9, dt=0.0125 ns | 998–1,207 | 0.69 GiB |
| L9, dt=0.00625 ns | 1,753–1,880 | 0.69 GiB |
| L11, dt=0.0125 ns | 2,062–3,098 | 1.66 GiB |

An equivalent extension would also require nine new jobs before any finer checks
(up to three more in an E8A-style design). Even one scale at the three reference
settings represents roughly 4,814–6,185 summed worker seconds by the historical
role ranges. E8A supplies a cost comparison, not a runtime bound: stationary
solve behavior, caching, compression, and host contention can change. The local
CPU/memory/disk arithmetic screen passed for the historical envelope, but this
snapshot does not establish availability alongside Tier 1. The fastest precursor
took 998 s, so there is no sub-minute full-motif precedent.

If separately authorized after Tier 1, propagation above 1 requires a separately
reviewed extension of the E8A worker (its existing scaler accepts only [0,1]),
a fresh resource budget, pointwise time/basis and interface checks, and fresh
matched marginals before any decoded comparison. This preflight registers no
dynamic jobs.

## Recheck

From repository root, using the existing venv and the registered local archives:

```bash
timeout 60s /home/aguilw/quantum-metal/.venv/bin/python -B scripts/bb8_extended_coupling_preflight.py preflight --stdout
```

`register` was run before `preflight`; both write once by default. The read-only
recheck verifies the registered byte hashes before computation. The three focused
extension tests and the existing E8A coefficient test passed.
