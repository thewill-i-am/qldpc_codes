# BB8 leakage-transport risk adapter

`scripts/run_bb8_transport_risk.py` adds a diagnostic consumer of the sealed
geometry runner. It verifies the 69-file predecessor export before each run.
The adapter's immutable `BB8_TRANSPORT_DIAGNOSTIC_V1` reports carry an evidence
kind, a control family, code and source digests, and an explicit diagnostic-only
decision. They are not renderer inputs. Neither the adapter nor its delegated
commands launch dynamics, EM extraction, or sampling.

## Invocation

From the repository root, using the existing study environment:

```bash
PY=/home/aguilw/quantum-metal/.venv/bin/python
RUN=scripts/run_bb8_transport_risk.py
"$PY" -B "$RUN" --dry-run --matrix PATH_TO_ORIGINAL_DAN_RETURN.json
"$PY" -B "$RUN" --evaluate --matrix PATH_TO_ORIGINAL_DAN_RETURN.json \
  --grant PATH_TO_EXISTING_GRANT.json --em-comparison h4_p3=PATH_TO_COMPARISON.json \
  --representations --output results/bb8_leakage_transport/dan-case-01
"$PY" -B "$RUN" --nominal-replay --representations
"$PY" -B "$RUN" --fixture --output /tmp/opencode/bb8-transport-fixture
"$PY" -B "$RUN" --h12-prefix
"$PY" -B "$RUN" --h12-tail --representations
"$PY" -B "$RUN" --recalibration-status
```

- **Dan returns.** `--dry-run` forwards the original EM-only JSON record to the
  sealed CLI. Keep all audited geometry, stack, terminal, mesh, solver and raw
  result links, with `risk: null`. The adapter does not synthesize missing
  metadata or rewrite the matrix. The normalized 100 µm predecessor handoff
  passes; the unfilled 80 µm template is refused.
- **Checkpoint evaluation.** `--evaluate` invokes the old exact readback using
  the original grant and committed arm/role endpoints. The old readback may
  commit its own exact stages. The adapter verifies the returned checkpoint
  and binds the component and endpoint digests. Supply `--em-comparison`
  repeatedly for separately audited variants with completed endpoints.
  `--representations` adds a separate scored grid for the primary and each
  supplied comparison. The `h4_p3` example is a partial family; the report
  identifies missing comparisons and leaves the transported EM margin null.
- **Immutable outputs.** `--output` writes `checkpoint.json` only in a
  subdirectory of `results/bb8_leakage_transport/` or `/tmp/opencode/`. Identical
  content is reusable. Changed input, code, or result needs a new directory.
  `--dry-run` writes nothing. Readback is capped at one numerical thread, 4 GiB
  address space and 180 s; the delegated CLI retains its own 115 s cap.

## Evidence and exact scoring

| Stage | What is checked and scored |
| --- | --- |
| Nominal regression | Digest of the certified old exact checkpoint; all six independently re-read fixed-frame endpoints; Agent 2's `AnchoredTransport` at identity against the legacy port and saved Choi sectors. `--representations` also re-contracts all contexts and both frozen decoders. |
| Strict transport | Agent 2's one-step anchored completion in native retained-level coordinates; Agent 3's `bare_instrument` with nominal live phase and its identity-phase probe; legacy codec on the same fixed-frame endpoints. The one-step result does not measure path, discretization, or charge-coordinate-convention sensitivity. |
| Synthetic fixture | Both toy representations have survival `0.96`. The full-minus-matched event contrasts are `+0.0384` and `−0.0004`. This is a sign reversal, with only the positive side strictly beyond the registered `4e-4` floor. Toy context and decoder labels exercise the interface grid. |
| Archived h12 prefix | Sealed first CNOT through `1473.1307469348549 ns`: re-read arrays, target, time, nominal frame, isometry and prefix metrics. Raw and framed map differences were zero; mean computational survival was `0.9831561304489203`. No BB8 endpoint score is defined at this intermediate boundary. |
| Archived h12 tail | Consumes Agent 6's published `em_sensitivity/h12_tail_result.json` only after validating the registration, execution/admission receipts, prefix binding, contiguous guarded tail boundaries, endpoint bytes, embedding, target and full frame. If complete, `--representations` computes full and newly matched-full at L9/0.0125 ns only. No no-parasitic arm, finer time, larger basis, or same-distance registered EM precision evidence is supplied by this case. |
| Recalibration status | Reads Agent 5's separate family registration and published status, when present. This does not supply fixed-control endpoints, margins or controls. |

The helper `src/qldpc_study/leakage_risk_integration.py` checks the common 16
flag sectors and derives input flag effects from each Choi bundle. It rebuilds
the matched control separately for each actual preparation, physical arm and
representation by tracing the complete flagged pair states and tensoring them.
This matches off-diagonal live coherences as well as flag probabilities. Exact
event probabilities contract the state with the E7R/E8V effects without
postselection. The additional `any_detector` and `any_raw_logical` effects
come from the corrected record converter; `any_raw_logical` is the inclusive
raw observable event, distinct from failure after decoding.

The integrated nominal run checked twelve contexts per numerical role with
both frozen decoders. Its legacy baseline rates differed from the sealed exact
rates by at most `1.26e-11` (the adapter retains total trace roundoff instead of
renormalizing); all six anchored port and saved Choi differences were zero, and
the anchored and legacy exact events agreed exactly. The nominal gate misses
and missing EM sensitivity still apply.

The completed h12 tail readback gives `0.0658461` target overlap and `0.0321073`
average dressed leakage; all three gate aspirations fail. In the one-role
exact diagnostic, the observed representation family reverses the signed
full-minus-matched contrast in 6 of 12 contexts for each decoder. The published
recalibration worker receipt was read separately as status only.

Local immutable readbacks (ignored results):

| Checkpoint under `results/bb8_leakage_transport/` | SHA-256 |
| --- | --- |
| `agent8-nominal/checkpoint.json` | `a5d15b3a3584bce9597a2bbadc490ad14f830d35aff1b2a057ed5e31680b4595` |
| `agent8-h12-tail/checkpoint.json` | `68d610bc26acba0dc6ccd0c83c7010e54a320b61c24d6682575a7a102d40a269` |

Time changes (`time − reference`), basis changes (`basis − time`), available
same-geometry EM changes, and conditional representation envelopes are reported
separately. A sign reversal vetoes a robust sign. Neither a conditional family
envelope nor the number of evaluated contexts fills a missing variant, path or
representation. The adapter does not combine these diagnostics with sampled
uncertainty or apply an all-purpose 20% tolerance. See the
[campaign registration](../registration.json) for the scope of contrast tests.

## Current inputs for the next run

- Actual audited 80/120/160 µm Dan primary returns and any matching, independently
  audited numerical variants; completed exact evaluations require the original
  strict coordinator-granted endpoint checkpoints. No actual new Dan return
  was available for integration testing.
- A matched h12 no-parasitic arm and independent finer-time and enlarged-basis
  runs would be needed to compare those axes. The complete Agent 6 tail receipt
  provides only the fixed-control full arm and is not an EM precision variant.
- A separately registered and validated off-anchor path/step and representation
  sensitivity assessment for any future admission decision. The one-step native
  identification and isolated-level occupation are diagnostic conventions.

The focused suite is `tests/test_bb8_transport_risk_adapter.py`. Set
`OPENBLAS_NUM_THREADS`, `OMP_NUM_THREADS`, `MKL_NUM_THREADS`,
`NUMEXPR_NUM_THREADS`, and `BLIS_NUM_THREADS` to `1` for test runs.
