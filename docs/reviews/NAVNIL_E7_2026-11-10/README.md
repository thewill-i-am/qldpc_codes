# E7 — Coherent/flag-aware BB8 integration and decoded-risk loop

**Part 6 checkpoint:** `1d7565b2ca1749448fc4cb27682f9ec294f43a05`, committed on
`research/part-6-channel-validation`.
**New branch:** `research/part-7-circuit-fault-integration`.
**Runs:** E7P and E7R, within one 7200-active-second envelope.
**Result:** `PASS_SCOPED_E7_INTEGRATION_AND_FIXED_SAMPLING`.

## What completed

All twelve conditional X/Z-memory, dark/randomize-bridge and 0/.5/1 leaked-readout
pilots passed, followed by the predeclared fixed 5000 then 50000 total-shot
stages. The final cohort contains **52 arms x 50000 = 2.6 million shots**:
48 physical/control context arms and four ideal-window/native-Stim baselines.
Pilot shots are excluded. Every leakage sector is sampled; **zero shots are
discarded**. The same saved SI1000 baseline DEM and BP+OSD product-sum,
80-iteration, OSD_0, one-thread decision rule is used throughout. Flags are
recorded diagnostically but are not extra inputs to this baseline decoder.

This is one insertion of the validated local process into the first CX batch
of the frozen three-round BB8 circuit, under the declared logical-coordinate
codec and external leakage-response hypotheses. It is not full-device quantum
propagation, repeated physical-window injection or a hardware calibration.

## Independent integration gate caught a reference defect

E7P verified both exhaustive 65536-entry decoder tables and complete baseline
record responses, then stopped at a **1.422e-3** discrepancy against an E6W2
reference. The independent generator and per-sector Heisenberg responses agreed.
The defect was cross-sector record identity: a leaked measurement allocates an
extra internal wire, but E6W combined sectors using the no-leak sector's wire IDs.

The prospective [record-alignment recovery](../../E7_RECORD_ALIGNMENT_RECOVERY.md)
maps each query by **physical measurement index** to that sector's actual record
wire. This fixes final detector/logical events and conditional data at the real
reset boundary. The correction uses the original Heisenberg contraction, not
the E7 sampler to manufacture an expected answer. Mixed-sector and fully leaked
conditional-readout regression tests exercise the defect directly.

The physical Choi blocks, states, canonical codec, pair marginal controls,
noise, hypotheses, frozen decoder, seeds and cohort sizes **do not change**.
Original E7P failure and Part 6 commit/export bytes remain immutable. E6W2's
**quantitative detector/CQ predictions are superseded** by the
[corrected references](../../experiments/E7R_2026-11-10_record-aligned-pilot/corrected_window_review.json).
For example, corrected full-X leakage-hypothesis event spread is **1.42444e-3
at D1**, rather than the historical D2 value. Hypothesis sensitivity remains.

## Exact coherent record generation and decoder certificate

The generator preserves the arbitrary coherent state on up to four live core
qubits. Gaussian elimination of commuting deferred record Paulis separates
uniform environment bits from joint Born probabilities of commuting core
measurements. It samples the actual categorical Pauli-noise channels; the
physical process is **not Pauli-twirled**. The output is all **32 raw records**,
converted by the original Stim measurement-to-detector/logical converter.

As an independent certificate, exact binary XOR factorizations of the declared
Pauli noise and Walsh-Hadamard transforms cover all **2^18 detector/logical
outcomes**. The frozen exhaustive decoder table defines a positive decoded-
failure POVM, giving exact finite-model rates. Full joint distributions reproduce
those rates separately. This is conditional finite-model exactness, not an
uncertainty-free hardware prediction.

| Integration check | Result |
|---|---:|
| Baseline/deterministic Pauli full-record parity error | 8.89e-16 |
| Raw-record parity queries per baseline signature | 160 |
| Baseline signatures per memory | 3 |
| Largest physical/control event discrepancy versus corrected E6W | 6.81e-11 |
| Largest time/basis decoded-risk variation | 3.19e-7 versus 2e-4 |
| Largest probability roundoff correction | 1.53e-10 versus 1e-9 |

Conditional branch normalization samples complete sector probabilities; it is
not computational-return postselection. Only bounded floating-point CDF
corrections are applied and logged. No propagated Hamiltonian state is repaired.

## New decoded logical-risk results

The primary outcome is **any of the two decoded logical observables wrong**.
The following are exact rates within the declared finite model; physical-model
uncertainty and numerical-reference qualifications remain.

| Memory | Ideal/native baseline | Full process across six hypotheses | Matched independent full process |
|---|---:|---:|---:|
| X (primary) | 0.07737504 | 0.08174895--0.08251354 | 0.08100448--0.08244326 |
| Z (validation) | 0.07748305 | 0.08054113--0.08056199 | 0.08165819--0.08167303 |

Thus correlation is not uniformly harmful: in this finite model full-minus-
matched-independent is **positive in X memory** (about 7.03e-5 to 7.44e-4) and
**negative in Z memory** (about -1.132e-3 to -1.096e-3). The no-parasitic arm is
kept separately; it is not assumed to be an independent process because the
shared input embedding/coordinate interface can retain correlations. Additional
correlation contrasts subtract its own matched independent control.

For completeness, no-parasitic exact rates range over 0.08229144--0.08285806 in
X memory and 0.07959753--0.07980365 in Z memory. The full-versus-no-parasitic
comparison changes both marginal errors and correlations; it is distinct from
full-versus-matched-independent. In particular, a beneficial correlation
contrast in Z does not imply that adding cross-pair couplings improves the
total Z-memory risk relative to the no-parasitic arm.

The finite nominal risk ratios over all registered physical arms/hypotheses
range from **1.0273 to 1.0709** relative to the ideal baseline. This is not a
coupling grid, a pL>=2pL(0) crossover or a spacing result.

### Monte Carlo is reported separately

Each final arm has two independent 25000-shot repeat streams, each assembled
from the fixed 2500 plus 22500 increments using predeclared independent stage
seeds. Per-arm 95% Wilson intervals and conservative simultaneous 95%
Clopper-Pearson component bands across all 52 arms are preserved. Differences
and ratios use those simultaneous bands; baseline reuse does not bypass the
familywise coverage. No effect-based optional stopping or hypothesis pooling.

For the representative `dark`, unbiased-readout context:

| Memory / arm | Failures / shots | Estimate | Per-arm 95% Wilson interval |
|---|---:|---:|---:|
| X / ideal window | 3836/50000 | 0.07672 | [0.07442, 0.07909] |
| X / full | 4082/50000 | 0.08164 | [0.07927, 0.08407] |
| X / matched independent | 4158/50000 | 0.08316 | [0.08077, 0.08561] |
| Z / ideal window | 3919/50000 | 0.07838 | [0.07606, 0.08077] |
| Z / full | 4107/50000 | 0.08214 | [0.07977, 0.08458] |
| Z / matched independent | 4055/50000 | 0.08110 | [0.07874, 0.08353] |

**Monte Carlo correlation-difference simultaneous bands include zero** at this
cohort size. Sampling signs are not substituted for the exact conditional-model
differences. All exact finite-model rates fall inside their simultaneous bands
in this run; no seeds are repeated to obtain that outcome. Native Stim baselines
provide independent checks of the same baseline model, not another physical arm.

## Resources, recovery and verification

Both verified decoder tables are reused exactly. One registered reference-audit
job recomputes all twelve corrected windows. After all pilots pass, fourteen
combined workers execute the same two fixed scientific stages, publishing 28
immutable stage views; views are not additional sampling or hidden process jobs.
Conservative cumulative definitions are **41/48**. Cumulative active execution,
including the initial failure, correction, pilots, fixed sampling and analysis,
is **167.78 s / 7200 s**. Tests/export/read-only audits are separate. No new
Hamiltonian/EM propagation or decoder tuning occurs.

Latest full test suite: **123 tests pass**. Independent readback reconverts and
redecodes all **2.6 million raw records**, recomputes counts and confidence
intervals, freshly checks **6298 observed decoder decisions**, verifies **48
complete joint distributions** and **1536 categorical-versus-binary noise
characters**. Corrected references, scientific stage views, exact decoder reuse
and cumulative limits have separate provenance.

## Stopping decision and readiness

### Final software closure audit

The separately registered [E7C audit](../../E7_CLOSURE_AUDIT.md) now protects the
semantic record correction over **every one of the sixteen flag sectors** in
all twelve contexts, without rare-event dilution. Pure and mixed coherent
states provide 384 unit-trace cases. Full characteristic operators supply 192
live-core Hilbert-space checks, with largest error **1.33e-15**. Fresh-wire
permutations preserve all physical labels, real readout/reset ordering,
measurement conversion, record characters and conditional data. The legacy
unaligned contraction is diagnostically rejected in all 24 mixed-sector cases.

For `E_s=(1-s)E_ideal+s E_arm`, seven predeclared s values and four arms give
**336 mixture points**. Maximum affine decoded-risk error is **5.14e-16**;
maximum full-distribution discrepancy is **5.56e-16**. Independent verification
recomputes the sector operators/states, compares eight complete 2^18 midpoint
distributions and reconverts/redecodes **196608 diagnostic records** from two
independent density-mixture/global-branch samplers. All pass. The original E7R
2.6-million-shot cohort, seeds, intervals and stopping decision remain unchanged.

This s is a **software convex-channel parameter**, not a Hamiltonian coupling
scale, a new calibration, an amplitude interpolation or an E8 physical sweep.
The audit uses 12 jobs and **301.17 active seconds of 3600**, with **125 tests
passing**. Its [sealed result](../../experiments/E7C_2026-11-10_closure-audit/review.json)
closes the software/interface work for this E7 checkpoint.

Scoped **G7 integration passes**, and the fixed exploratory cohort is complete.
The pipeline can support a separately registered coupling/parameter study using
this tested insertion and retaining the leakage-response arms. The present
result does not validate other insertion positions, repeated leakage-bearing
inputs, an actual hardware readout response, a geometry-to-spacing mapping or
a unique unconditional physical logical-error rate. Full physical G6/G8 claims
remain conditional on those model boundaries.

## Evidence

- [Protocol](../../PART_7_COHERENT_FLAG_PILOT.md),
  [semantic recovery](../../E7_RECORD_ALIGNMENT_RECOVERY.md).
- [Main review](../../experiments/E7R_2026-11-10_record-aligned-pilot/review.json),
  [logical counts/intervals](../../experiments/E7R_2026-11-10_record-aligned-pilot/logical_rates.csv),
  [comparisons](../../experiments/E7R_2026-11-10_record-aligned-pilot/comparisons.csv),
  [sampling seeds](../../experiments/E7R_2026-11-10_record-aligned-pilot/sampling_counts.csv).
- [Corrected E6W predictions](../../experiments/E7R_2026-11-10_record-aligned-pilot/corrected_window_review.json),
  [first E7 failure](../../experiments/E7P_2026-11-10_coherent-flag-pilot/review.json).
- [Cumulative closure](../../experiments/E7R_2026-11-10_record-aligned-pilot/RECOVERY_CLOSURE.json),
  [decoder tables](../../experiments/E7R_2026-11-10_record-aligned-pilot/decoder_tables.json),
  [source/test evidence](../../experiments/E7R_2026-11-10_record-aligned-pilot/software_tests.json).
- [Final closure audit](../../experiments/E7C_2026-11-10_closure-audit/note.md),
  [exact/sector checks](../../experiments/E7C_2026-11-10_closure-audit/review.json),
  [125-test XML](../../experiments/E7C_2026-11-10_closure-audit/software_tests.xml).

```bash
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python scripts/verify_e7_record_recovery.py
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python scripts/verify_e7_closure.py
```
