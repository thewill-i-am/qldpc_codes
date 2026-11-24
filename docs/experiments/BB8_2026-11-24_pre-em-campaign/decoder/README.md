# BB8 decoder robustness

**Result: the signed correlated-minus-matched contrast and the absence of a
factor-two point are robust to the frozen BP+OSD → BP+LSD substitution on the
five registered E8V reference scales.** The original paired sample does not
resolve an advantage for either decoder.

## Results

All differences below are absolute probability differences. Ranges span the
six registered leakage hypotheses per memory: two bridge rules (`dark`,
`randomize`) × leaked-readout-one probability {0, .5, 1}.

| Memory | Decoder | Nominal full − matched (`a=1`) | No-parasitic − its own matched (`a=0`) | Nominal correlated / no-parasitic |
|---|---|---:|---:|---:|
| X | BP+OSD | +7.0283e−5 to +7.4446e−4 | +3.2403e−5 to +5.8326e−4 | 0.992312–0.995842 |
| X | BP+LSD | +7.5317e−5 to +7.2997e−4 | +3.5011e−5 to +5.8685e−4 | 0.992305–0.995863 |
| Z | BP+OSD | −1.13188e−3 to −1.09621e−3 | −3.5264e−4 to −3.1637e−4 | 1.009503–1.011855 |
| Z | BP+LSD | −1.13163e−3 to −1.08402e−3 | −3.5259e−4 to −3.1462e−4 | 1.009638–1.011861 |

- The two decoders give the **same contrast sign at all 60 context/scale
  points**. Nominal correlated risk is below its own no-parasitic endpoint in
  every X context and above it in every Z context. The correlated-minus-matched
  contrast asks a different question and retains the signs shown above.
- The correlated and matched curves are each divided by their **own** exact
  physical zero for the same decoder and context. Across all curves, the ratio
  is **0.990992–1.021549 (BP+OSD)** and **0.990996–1.021553 (BP+LSD)**.
  **0/120 registered ratios** reach 2 for either decoder and both classify
  every point the same way. This is a finite grid test, with no inferred
  crossing between points or outside the grid.
- Reference-grid LSD-minus-OSD rates range from **−2.0771e−5 to −2.4027e−6**;
  the decoder's change to the signed correlation contrast ranges from
  **−1.4493e−5 to +1.2188e−5**. Both ranges are well below the E8A absolute
  contrast floor of 4e−4. The numerical rule also requires the sum of observed
  time/basis variations of the two rates to be at most 20% of the contrast;
  29/120 scale-versus-zero entries pass both criteria for each decoder.
- The **exact ideal SI1000 baseline** is separate from the physical zero arm,
  which retains intended couplings, imperfect control and shared nominal
  preparation. The exact X rates (OSD, LSD) are **0.07737503956, 0.07736745530**
  (difference −7.5843e−6); the Z rates are **0.07748304780, 0.07747870681**
  (difference −4.3410e−6).
- All **2,600,000** archived measurements replayed across the 52 paired arms.
  All 52 family-wise simultaneous 95% intervals for LSD-minus-OSD include zero;
  there are **zero Holm-adjusted McNemar rejections**. The exact rates have no
  shot-based error bars. The paired CSV retains the sampled ideal-window and
  native-Stim baselines, original seeds, 50,000 shots per arm, counts and
  intervals. The original cohort and its fixed stopping rule are unchanged.

## Provenance and independent readback

- The authority is the passing [E8V domain successor](../../E8V_2026-11-10_reachable-decoder-comparison/decoder_domain_note.md),
  including its [export manifest](../../E8V_2026-11-10_reachable-decoder-comparison/EXPORT_MANIFEST.json)
  and [registration](../../E8V_2026-11-10_reachable-decoder-comparison/registration.json).
  It registers source commit `a546bc721ddb1532d4a3f0d8b77f499c13f21450`; the
  replay verifies all **122 registered inputs** and **28 registered source files**
  against their hashes. The JSON records the manifest and plan hashes, table
  hashes, analysis code hash, software versions and generated file hashes.
- `decisions_x.npz` and `decisions_z.npz` are the actual E8V tables. The corrected
  Stim measurement converter and DEM spans independently verify rank 15, with
  **32,768 reachable 16-detector words per memory**. The saved native LSD array
  has sentinel **255** on every impossible word. Its separate `lsd` array
  agrees with native predictions on support and uses OSD only as a mathematical
  completion off support. There are **5,998 X / 6,025 Z** disagreements on
  reachable words. The original primary table matches E7R byte-for-byte at the
  array level. No decoder backend was invoked, and no record was discarded.
- Recontracted all **720 decoder rates** (12 contexts × 15 saved scale/role
  processes × two arms × two decoders) with E7R sector kernels and E8A saved
  Choi blocks plus input densities. The continuation calculation does not read
  saved failure effects or run the original effect builder: it reconstructs the
  classical XOR-noise law, scores successes conditional on each quantum mask,
  and weights them by the Born masses of the saved flagged densities. Shared
  channel utilities reproduce the registered operational matched pair control.
  Max difference from the E8V exact grid is **7.98e−15**. The 240 time/basis
  checks have maximum variation **3.23e−7**, within the **2e−4** admission guard.
- Direct sums of the archived E7R joint detector/logical distributions provide
  a second check on **96** endpoint rates (full, matched full, no-parasitic,
  matched no-parasitic, both decoders), with maximum discrepancy **8.40e−15**
  against a **1e−10** replay guard. The ideal baselines also cross-check against
  the two E7R baseline joint files. All 192 sector kernels pass the support
  checks, and the maximum absolute mass outside the domain in the joint/noise
  laws is zero.
- The exact comparison uses both flag-unaware frozen decoders with the same
  baseline DEM/priors. Its scope is the conditional BB8 model and fixed control
  coefficient grid; it does not yield a geometry-to-spacing map, calibrated
  hardware risk, or a general decoder ordering.

## Deliverables and reproduction

| Artifact | Contents |
|---|---|
| [X curves](decoder_curves_x.svg), [Z curves](decoder_curves_z.svg) | Reference rates, signed process contrast, own-zero ratios and LSD-minus-OSD rates |
| [Grid](decoder_grid.csv) | 120 decoder/context/scale rows with both exact arms, each arm's zero, ideal baseline ratios/differences and resolution labels |
| [Nominal endpoints](nominal_endpoints.csv) | 24 decoder/context rows with all four endpoint arms, both signed contrasts and their change |
| [Decoder differences](decoder_differences.csv) | 60 context/scale rows with signed LSD−OSD differences in rates, contrast, changes versus zero and ratios |
| [Baselines](baselines.csv), [Paired counts](paired_counts.csv) | Exact ideal baselines (2 rows) and original empirical counts/intervals (52 rows) |
| [Numerical checks](numerical_checks.csv), [JSON summary](decoder_robustness.json) | 240 time/basis checks and audited results/provenance |

From the repository root, using the designated venv:

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 BLIS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
(ulimit -v 2097152 && timeout 118s /home/aguilw/quantum-metal/.venv/bin/python scripts/bb8_decoder_robustness.py)
(ulimit -v 2097152 && timeout 118s /home/aguilw/quantum-metal/.venv/bin/python -m pytest -p no:cacheprovider -q tests/test_bb8_decoder_robustness.py tests/test_decoder_comparison.py tests/test_decoder_domain.py)
```

The executable audit requires the locally available hash-registered raw
artifacts under `results/`; a compact-only checkout can read these reports and
run the focused tests but cannot repeat the full replay without those files. An
initial per-group implementation reached the 118 s timeout; the batched
implementation delivered the reports in **35.79 s**, peak RSS **151,252 KiB**.
The focused suite passed **14 tests**. No new shots or Hamiltonian propagation.
