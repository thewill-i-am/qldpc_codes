# BB8 transport performance — Agent 9

**Result:** The prepared exact evaluator sped up the guarded rate contraction
by **5.35–6.18×** on two archived BB8 contexts. For the full-H propagation
probes, concatenating two 16-column inputs was **9–29% slower** than calling
the existing split kernel twice. Reuse the prepared effects; keep the default
propagation width at 16 columns without a workload-specific reason to batch.

## Retained full-H measurements

Each row is a sequential process on BASUK-LAB02, with one numerical thread,
a 2 GiB address-space cap and a 90 s alarm. Both windows use the actual archived
ML waveform and the matrix-specific full-H idle dressed embedding, shared
between the two arms. The nominal charge-drive convention is held fixed. Each
window is 0.125 ns at the center of the first microwave pulse or first rising
CZ ramp. Timing is the median of three full `FusedChargeSplit.evolve` calls
including kernel construction and its Gram check. The reference uses 20 steps
per window, the time and basis roles 10. The JSON files retain every sample,
peak process RSS, the precise pulse clock and source hashes. Shared host load
varied across rows; e.g. differences between the two L9 roles are not an
intrinsic change in cost per split step.

| Matrix / arm | Role (levels, step ns) | Microwave / ramp, ms per step | Dressed setup, s | Cold first-plateau 128-vector build, s | Peak RSS, MiB | Extrapolated driven + ramp only, min per block |
|---|---|---:|---:|---:|---:|---:|
| h2 / full | reference (9, .00625) | 18.0 / 13.5 | 6.3 | 6.1 | 228 | 33.6 |
| h2 / full | time (9, .0125) | 33.8 / 27.4 | 10.1 | 7.0 | 236 | 31.8 |
| h2 / full | basis (11, .0125) | 44.0 / 47.3 | 27.3 | — | 480 | 42.6 |
| h12 / full | reference (9, .00625) | 10.8 / 10.8 | 12.5 | — | 283 | 20.8 |
| h12 / full | time (9, .0125) | 12.5 / 16.3 | 13.7 | 7.7 | 283 | 12.4 |
| h12 / full | basis (11, .0125) | 33.4 / 31.3 | 52.7 | — | 601 | 31.8 |
| h2 / no-parasitic | time (9, .0125) | 8.54 / 8.43 | 4.6 | 3.4 | 228 | 8.2 |
| h12 / no-parasitic | time (9, .0125) | 9.01 / 10.16 | 9.6 | 2.8 | 307 | 8.8 |

`Dressed setup` times the full-arm dressed eigensolve and checks, including
the h2 anchor solve for h12. The longest completed process took 59.85 s. Two
combined h2/full/basis invocations did not return a record within their bounded
run; `--split-only` recovered the L11 split and idle embedding timings with
the stationary build explicitly omitted. The h12/reference stationary build
was also omitted because it is the same matrix/level/flux as h12/time. The
no-parasitic reference and basis roles have no new timings.

- **Time budget:** Extrapolation multiplies the microwave and ramp medians by
  `ceil(interval / dt)` at each actual waveform boundary (per role:
  102,400 + 12,800 steps at .00625 ns; 51,200 + 6,400 at .0125 ns). For all
  three full-arm roles this is about **108 min for h2** and **65 min for h12**,
  using the measured medians. These are split-only planning scenarios: they
  omit stationary action/builds, constant-segment fallback, endpoint I/O, and
  scientific checks. There are five constant intervals and three flux keys;
  fallback on all constant intervals would add ~210k reference or ~105k
  time/basis steps. No stationary admission was tested in these probes. The
  [historical h12 prefix](../../BB8_2026-11-24_pre-em-campaign/em_sensitivity/h12_full_h_followup/review.json)
  actually required both the 128- and 256-vector solves for the first plateau,
  taking 4.65 s and 11.87 s respectively; its complete measured scope was a
  221.9 s first-CNOT prefix. The [historical h2 jobs](../../BB8_2026-11-24_pre-em-campaign/pipeline/benchmark.json)
  timed three cycles, so their wall times are not one-block measurements.
- **Memory and storage:** L9 (D=6,561) and L11 (D=14,641) require respectively
  1.60 and 3.57 MiB for a D×16 complex128 bundle; batching doubles this payload
  before kernel temporaries. A full-arm first-plateau sparse Hamiltonian is
  ~31 MiB at L9 and ~107 MiB at L11. Caching 128, 256, 384 and 512 real
  eigenpairs for each of three flux keys would store ~192 and ~429 MiB of
  eigenvalues/vectors alone. Those cache sizes exclude eigensolver workspace
  and sparse intermediates. Archived three-cycle h2 workers peaked at about
  0.47–1.17 GiB; new short-window high-water values do not size a full worker
  or guarantee that two jobs fit. One uncompressed `states` + `embedding`
  payload is ~3.20/7.15 MiB (L9/L11), about 27.1 MiB across six single-endpoint
  role/arm bundles per matrix before metadata and additional artifacts.
- **Caching and batching:** A same-key in-process stationary spectrum lookup
  took 1.9–4.9 µs compared with 2.8–7.7 s for measured cold builds. Cache only
  within a fixed matrix, arm, basis, flux and prefix; recalculate the input-
  and duration-dependent eligibility check each time. The two L9 time roles
  at different steps can share an embedding only when the matrix and basis
  are actually identical (e.g. reference and time at the same matrix). The
  split batch/repeated ratio was 1.10–1.29 in the six full-arm probes, with a
  maximum absolute full-state operator-norm difference of `1.20e-15`. The
  h12/no-parasitic/time row was an exception (1.13× speedup, three repeats).
  Across the full-arm rows, the doubled state width did not pay for the saved
  gate setup. Batching cannot join different matrices, clocks, carrier/frame
  histories or time steps.

## Exact evaluator optimization

[`PreparedBB8TransportEffects`](../../../../src/qldpc_study/bb8_transport_performance_exact.py)
snapshots the two effects in one certified context and packs the 16 sectors.
It checks the full state trace and sector spectra once per five-bundle call
for both decoders, then computes the exact `sum_ij rho[i,j] F[j,i]` contraction
without forming each `rho @ F`. If roundoff puts a candidate outside `[0,1]`,
the upstream evaluator decides that value with its original guard. There is
no probability clipping or replacement of an NP norm. Use the existing context
resolver before constructing a bank and prepare a new one for changed effects.

| Certified nominal context | Baseline, ms per 10 rates | Prepared, ms | Prepare once, ms | Speedup | Max abs error against archived joints |
|---|---:|---:|---:|---:|---:|
| X / dark / 0 | 2.420 | 0.452 | 0.457 | 5.35× | `3.05e-16` |
| Z / randomize / 0.5 | 2.816 | 0.456 | 0.705 | 6.18× | `2.50e-16` |

Each timing is the median of ten batches of 30 calls on the ideal, full,
no-parasitic and two matched-marginal flagged states from real archived
nominal reference endpoints. The baseline calls `geometry_risk_exact.rate`
for each state and decoder. The independent check decodes the sealed joint
distributions for each nonideal arm by summing their reachable failure bins;
the largest error versus the direct trace evaluator, including ideal, was
`3.20e-16`. Eight unit tests include a dense complex direct-sum oracle and
failure and boundary cases. The speedup applies only to the final contractions:
source resolution took 5.7 s and context validation 1.6–1.8 s per context in
this run. A context's cached 2×625 complex128 values occupy 19.5 KiB. Reuse the
certified bank across roles and variants only where the decoder/bridge
hypothesis and effect arrays agree. These checks concern the archived codec;
they do not establish transport validity at another matrix.

## Reproduce

From the repository root (output optional; redirects can target a new file):

```bash
PY=/home/aguilw/quantum-metal/.venv/bin/python
timeout 95s "$PY" -B scripts/benchmark_bb8_transport_performance.py \
  physics --matrix h2 --arm full --role reference
timeout 95s "$PY" -B scripts/benchmark_bb8_transport_performance.py \
  physics --matrix h12 --arm full --role basis --split-only
timeout 95s "$PY" -B scripts/benchmark_bb8_transport_performance.py exact
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  timeout 35s bash -c 'ulimit -v 2097152 && exec "$1" -B -m pytest -q -p no:cacheprovider tests/test_bb8_transport_performance_exact.py' _ "$PY"
```

`exact` needs the hash-verified ignored ML/E7R/E8V archives under `results/`;
`physics` only needs the source documents. The initial h2/full/reference and
h2/full/time JSONs bind the script before the addition of `--split-only`; the
measured split and stationary paths for those records are the same. No new
full motifs, EM jobs or decoder shots were run.
