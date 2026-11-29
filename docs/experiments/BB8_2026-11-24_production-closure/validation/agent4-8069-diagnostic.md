# Agent 5 numerical diagnostic: Agent 4 motif `8069cc23…`

Prospective registration, 2026-11-24 18:10 UTC, under the coordinator's
limited diagnostic grant. The [registration](agent4-8069-registration.json)
binds the [published finalist link](agent4-8069-link.json) and executable.
Engineering eligibility is false: the L9/N22/.025 ns anchor has mean/worst
leakage `.0011246801453` / `.0038690485338`, both above `.001`.

- **Anchor:** read and reproject the producer's actual 20 hashed column
  boundaries and check their clocks, physical-state chain, Z events, drive
  offsets and isometry. Do not run that anchor again.
- **Primary:** propagate the fixed motif from its 540 ns origin at
  L9/N22/.0125 ns, with all 16 initial dressed columns, 63,473 driven split
  steps and six stationary intervals. **Optional:** L11/N22/.025 ns (31,737
  driven steps) only after completion of the primary role and measured time
  and memory admission. No crossed role. Compare the completed roles to the
  anchor in both frames and give settled-CNOT1 and final leakage and map
  movement separately. The `2e-4` bound applies to each observed edge only.
- Replay the frozen analytic flux, all IQ coefficients, the actual 154 ns
  inter-slot idle, both driven-axis fall events, and the terminal event at
  3131.8416297559997 ns. All 16 columns retain their tails throughout. No
  propagation checkpoints from the anchor seed either refinement. The exact
  normalized context hash is
  `19b2b277a5a2ac42c142cd6d5ccecf8995f61c9497f23a84bcf10e5ec1ba320e`.
- Use one CPU, one numerical thread, 4 GiB hard address-space limit and one
  external hard watchdog for the total 2,400 s. Benchmark each role with the
  actual kernel before dispatch. For initial sizing, Agent 4 measured about
  6.26 ms per L9 driven step and 14–15 s per L9 stationary eigensystem on this
  host; the primary ceiling of 1,500 s allows a conservative multiplier
  for this independent implementation. The L11 basis ceiling is 1,520 s,
  conditional on the measured forecast plus a 45 s reserve fitting the
  remaining total allocation. The two per-role ceilings are not cumulative
  entitlements. Preserve exact blocker(s) and any completed role; do not
  retry or substitute a different setting. Only diagnostic evidence is
  possible, regardless of the observed movement.

## Full-role forecast stop and separately registered subset

The full-role benchmark completed without a trajectory. It forecast
**1,944.404 s** versus the primary role ceiling of **1,500 s**. The hard total
budget had 2,261.718 s left after reserve, so this is specifically a registered
role ceiling veto, not a hard wall expiry or a numerical gate failure.
The [stop receipt](agent4-8069-full-role-stop.json) pins the exact execution,
benchmark and blocker. It records return code 2, 93.376 s charged, and zero
trajectory roles dispatched.

The coordinator's subset instruction authorizes a distinct, prospectively
[registered CZ2-fall prefix](agent4-8069-prefix-registration.json), after the
prior worker exited. It uses the same measured kernel/CPU and the slice of the
measured forecast for the first 17 boundaries. This is a fresh half-step from
540 ns through 2961.8416297559997 ns, with no anchor-state seeding. Compare the
first settled CNOT and the CZ2 fall against the original anchor at those same
cuts. There is no terminal phase event yet at the CZ2 fall. This scope omits
the last D5 Ry/Rx and settling interval. The basis, crossed and settled full
motif endpoint remain untested. An exclusive lock serializes the subset with
the initial attempt; the 2,200 s residual cap plus 93.376 s spent is below the
same 2,400 s allocation. There is no further retry.

## Observed prefix result

The [readback](agent4-8069-prefix-result.json) verifies all 17 new hashed state
boundaries. The new L9 embedding is byte-identical as an array to the original
Agent 4 L9 embedding. The maximum full-column isometry defect was
`9.93399e-10` (below, but close to, the `1e-9` guard). The prefix charged
462.810 s; total charged time including the full-role forecast veto was
**556.186 s**, on one CPU/thread with a 4 GiB address-space limit.

| Cut | Map movement (both frames, one global phase) | Mean leakage movement | Worst leakage movement | Half-step worst leakage |
|---|---:|---:|---:|---:|
| Settled CNOT1, 1556.2 ns | `1.04140e-4` | `5.25141e-8` | `1.45620e-7` | `0.00209689` |
| CZ2 fall, 2961.8416297559997 ns | `1.63494e-4` | `6.43839e-8` | `1.89155e-7` | `0.00329273` |

The observed changes lie within `2e-4` **at those two cuts only**. Coherent
worst leakage remains above `0.001` there at the finer step. This is a
chronological prefix comparison, not standalone CZ2 or an independent
terminal motif measurement. The last two D5 rotations and settling were not
recomputed. Same-dt basis was never benchmarked or run after the primary veto;
the crossed role was not registered. Numerical qualification remains null and
engineering eligibility remains false.
