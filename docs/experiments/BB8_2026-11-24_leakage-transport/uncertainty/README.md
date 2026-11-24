# BB8 leakage-transport uncertainty ledger

**Nominal archive replay qualified; the point remains diagnostic.** The ledger
replayed six saved endpoints and 360 arm/context/decoder rates (288 physical
and 72 ideal entries, with the ideal repeated across numerical roles). The
largest replay discrepancy was `4.025e-16`. No EM extraction, propagation, or
sampling was used. A supplemental archive readback of the two available
nominal representations finds no sign reversal for `full − matched_full`,
but a sub-floor sign reversal for `no_parasitic − matched_no_parasitic` in
all 12 Z rows (six continuations × two frozen decoders).

## Fixed-context operational bound

For one fixed preparation, schedule, continuation and decoder, write the
prepared state as `R = ⊕_s R_s` in the common BB8 flag and live-qubit labels;
each block is positive and subnormalized, with total trace one. Let
`P(R) = R_A ⊗ R_B`, with `R_A` and `R_B` the complete flagged pair marginals.
The two pairs are `(X0,D4)` and `(X1,D5)`. The 16-block space is equivalently
the block-diagonal subspace of `C^9 ⊗ C^9`. For the fixed product input and
spectator-state construction, `P(R)` is the prepared output of the linear
CPTP matched-pair control. This use of `P` is a state construction; the map
`R → P(R)` on arbitrary joint states is nonlinear.

The frozen downstream failure effect is `F = ⊕_s F_s` with `0 ≤ F ≤ I`.
Define `Δ_F(R) = Tr F[R − P(R)]` and let `S` be an alternative prepared
correlated state with the same declared output labels. Put
`D(R,S) = ½||R−S||₁ = ½ Σ_s ||R_s−S_s||₁`. For any trace-zero Hermitian `H`,
`|Tr(FH)| ≤ ½||H||₁` by its positive and negative parts. Thus

```text
|Δ_F(S) − Δ_F(R)| ≤ ½ || (S − P(S)) − (R − P(R)) ||₁
                  ≤ D(R,S) + D(P(R),P(S)).

D(P(R),P(S)) ≤ min(1, D(R_A,S_A) + D(R_B,S_B))
              ≤ min(1, 2 D(R,S)).
```

The product inequality is the triangle inequality applied to
`(S_A−R_A) ⊗ S_B + R_A ⊗ (S_B−R_B)`: the trace norm is multiplicative on
tensors and a density operator has trace norm one. Each marginal distance
is at most the full distance by partial-trace contraction. The first bound
can be much tighter when common changes cancel between the two arms. No
factor comes from postselection, and flag weights and live coherences enter
the same trace distance. Recompute both marginals for every candidate.

When the effect also changes from `F` to `G`, the exact signed decomposition is

```text
Δ_G(S) − Δ_F(R) = [Δ_F(S) − Δ_F(R)] + Tr[(G−F)(S−P(S))].
```

The separate effect term is bounded by
`[λmax(G−F) − λmin(G−F)] D(S,P(S))`: subtract the mid-spectrum scalar times
the identity before applying trace-norm duality, using `Tr(S−P(S)) = 0`.
The span includes the extrema over **all** sectors. The API reports this
term separately, including its actual signed value when effects are given.
BP+OSD and BP+LSD each act as the common decoder on both arms; the observed
decoder swap is neither a representation margin nor a paired-shot inference.
A change of output coordinates only must relabel states and effects
consistently before applying these formulas.

These are rigorous inequalities for the specified exact states and effects.
The archived values are floating-point evaluations with positivity, trace,
ordering and cross-readback guards; they are not interval-arithmetic
certificates for the inputs. The bound is for one fixed context and pair of
states. It does not give a process-wide diamond bound, cover omitted
conventions, bound the errors of time/basis/EM extrapolation, or establish a
physical flag discriminator.

## Historical definitions and prospective coverage

* [E8A export](../../../../scripts/export_e8_coupling.py) and the [E8V replay](../../../../scripts/bb8_decoder_robustness.py): differences are signed. A scale-to-zero difference uses the *same arm's* physical zero; a correlation difference subtracts its own operationally matched rate. At fixed cutoff 22, time uses `L9/.0125 → L9/.00625 ns`; basis uses `L9/.0125 → L11/.0125 ns`. Add the two absolute rate movements for each of the two rates in the contrast. The archived implementation screens out `|Δ| < 4e-4`, then compares this sum to `0.2|Δ|`. Ideal SI1000 is separate from physical zero.
* [VC/ML Pauli audit](../../BB8_2026-11-24_pre-em-campaign/audit/README.md): the historical prediction screen uses strict `|Δ_coherent| > 4e-4` and signed prediction error `|Δ_Pauli − Δ_coherent|` against `0.2|Δ_coherent|`, in addition to its own event/precision checks. The ledger reports strict floor membership separately; it performs no Pauli prediction screen.
* [E9S registration](../../E9S_2026-11-10_spacing-preflight/registration.json) and [pipeline definition](../../BB8_2026-11-24_pre-em-campaign/pipeline/README.md): add absolute **contrast** shifts for time and basis (working budget `4e-5`) and separately sum absolute contrast shifts against the primary for the registered same-spacing EM comparisons (budget `4e-5`). Also require summed per-arm absolute rate shifts at most `2e-4`. The existing `4e-4` **signed upper cap** applies to `Δ + observed_dynamics_margin + observed_EM_margin`; a negative reference stays negative. This arithmetic is reported only with that row's complete qualified inputs. It does not authorize spacing or override gate/interface prerequisites.

The ledger never substitutes zero for missing rows. An observed finite
representation hull may signal a straddle even with incomplete coverage. A
complete family hull requires a nonempty declared family and qualified
comparisons for that row; its signed label additionally requires the identity
anchor and a hull excluding zero. Floor membership is separate from the
nonzero sign. Both are statements about the registered members only. The
`0/.5/1` and `dark/randomize` responses and the X and Z preparations stay as
separate contexts; exact rates are not fitted or pooled with archived samples.

## Readback

| Memory / decoder | Archived `full − matched_full` across continuations | Rows passing the E8 numerical resolution arithmetic |
|---|---:|---:|
| X / BP+OSD | `+7.028e−5` to `+7.445e−4` | 2/6 |
| X / BP+LSD | `+7.532e−5` to `+7.300e−4` | 2/6 |
| Z / BP+OSD | `−1.132e−3` to `−1.096e−3` | 6/6 |
| Z / BP+LSD | `−1.132e−3` to `−1.084e−3` | 6/6 |

The largest nominal full-minus-matched E8 arm-wise margin is `6.171e-7`;
the maximum E9S time-plus-basis signed-contrast margin is `1.176e-7`.
For the full arm's time comparison, the maxima of `D(full)` and
`D(product)` are `5.939e-6` and `5.897e-6`, respectively, while the sharper
combined operator bound peaks at `4.947e-7` and the observed fixed-decoder
movement is at most `3.852e-9`. For the basis comparison the corresponding
combined bound and observed movement are `6.746e-7` and `1.138e-7`.
These magnitudes concern comparisons of saved settings. At fixed reference
states, the exact LSD-minus-OSD change in full contrast ranges from
`−1.449e-5` to `+1.219e-5`.

The partial [framed-bare comparison](nominal_bare_comparison.json) reads the
96 archived dressed baseline CSV rates back to `1e-12` and keeps all 24
matched context/decoder comparisons. No X full-contrast pair remains wholly
above the `4e-4` floor; all Z full-contrast pairs remain wholly below
`−4e-4`. For the Z no-parasitic contrast, the dressed values are
`−3.5264e-4` to `−3.1462e-4`, versus framed-bare `+5.411e-8` to
`+2.153e-7`. The straddle vetoes a nonzero family sign already on this
sub-floor subset. This supplement uses the compact rate table, so it has no
archived CQ state arrays for the representation comparison. It leaves
the anchored-completion row and identity-transport qualification open;
it does not substitute the identity-live-phase probe for the framed-bare
hypothesis. The nominal EM comparisons `h4_p3`, `h2_p2` and `tight_linear`
remain missing at the decoded endpoint, so the E9S working signed upper
is null. The predecessor functionality status remains diagnostic.

## Agent 8 / coordinator handoff

```python
from qldpc_study.leakage_uncertainty import build_ledger, operational_bound

op = operational_bound(
    archive_full_blocks, variant_full_blocks, aligned=True,
    reference_matched=archive_matched_blocks, candidate_matched=variant_matched_blocks,
    reference_effect=frozen_decoder_effect,
)
ledger = build_ledger(
    rates_by_numerical_role, spacing_um=100,
    anchor_errors=identity_replay_maxima, identity_transport=True,
    required_conventions=("anchored_completion", "independent_local_observables"),
    conventions=reference_rate_grids_by_representation,
    qualified_conventions=qualified_representation_names,
)
```

Pass `FLAGS`-ordered subnormalized blocks and `rate_row`-shaped rates.
`aligned=True` attests common flag/live labels and comparable preparation;
the API cannot infer this from array shapes. Pass `candidate_effect` only
for an explicit additional effect change. The optional matched bundles
validate product reconstruction; bounds use the derived products. To mark
the identity anchor qualified, supply the maximum full/matched CQ trace
distances and absolute failure-rate and signed-contrast discrepancies
under the actual identity transport, over the registered replay scope;
all four must be `≤1e-10`. The explicit boolean is an upstream provenance
attestation, not an instruction to infer identity from a small risk change.
`em` accepts only registered labels, and `em_provenance_pass=True` requires
verified same-point comparability upstream. Use a separately named ledger
for a separately registered control family. A partial one-arm computation
cannot fill a row requiring both physical arms; the CQ helper itself can
compare one arm and its matched product (e.g. a fixed context with full-only
h12 diagnostics).

### Reproduction

The [nominal registration](registration.json) fixes a 115 s wall cap and
4 GiB address space. One initial traversal hit the wall cap; caching the
verified within-basis preparation and state bundles completed in 110.61 s.
The [compact comparison registration](variants_registration.json) fixes a
10 s cap; that run completed in 0.68 s. Both used one numerical thread.
Both scripts write immutable JSON; use a new filename if any source changes.

```bash
PY=/home/aguilw/quantum-metal/.venv/bin/python
"$PY" -B scripts/bb8_uncertainty_nominal.py \
  --output /tmp/opencode/uncertainty_nominal.json
"$PY" -B scripts/bb8_uncertainty_variants.py \
  --output /tmp/opencode/uncertainty_bare.json
```

The [nominal ledger](nominal_ledger.json) records path hashes and tool
versions. Full replay requires the registered raw archives under `results/`;
the compact comparison and focused tests do not.
