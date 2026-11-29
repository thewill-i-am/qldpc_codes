# Campaign V — Agent 4 chronological motif selection

**[Explicit L9 finalist](finalist-result.json): native overlap passed; both
leakage limits failed.** Candidate SHA-256:
`8069cc23f0c41272a2b65a332cb7c3a12aaf8c19281ce12d55ff2cbbabbff703`.

| Role | Native overlap | Mean loss | Coherent worst loss |
| --- | ---: | ---: | ---: |
| Verified IV f9, L7 | 0.99507079 | 0.00116576 | 0.00424596 |
| Best trial, L7, inherited phases | 0.99477399 | 0.00113864 | 0.00387594 |
| Explicit L9, selected fall phases, before terminal Z | 0.99151905 | 0.00112468 | 0.00386905 |
| Explicit L9, frozen final ledger | 0.99510105 | 0.00112468 | 0.00386905 |

The same-numerics L7 worst-loss reduction was **8.71%**. The L9 values
also change basis and use newly selected phases, so the L7-to-L9 difference
does not isolate a waveform effect. Same-state terminal Z changes overlap
with no measurable leakage change. The L9 checkpoint readback verified all
20 selected boundaries and their hashes, with a maximum isometry defect of
`1.38e-11`. It reused boundaries 1–5 and executed 19,737 split steps after
the first fall. This is producer-side readback, not independent validation.
Both L9 leakages exceed `0.001`, and the edited CZ2 has no independent local
qualification; the candidate is not eligible for Agent 5's holdout run.

[L7 search result](result.json): 7,739 unique points across 13 explicit early
points and 16 thin panels. The best point added **4 ns** to the inter-slot idle
and moved **1.08 ns** from CZ2 hold B to hold A. At L7 it reduced worst loss
from `0.00424596` to `0.00387594`; mean loss was `0.00113864`. No L7 point met
the worst-loss limit. The maximum thin versus explicit panel-winner operator
norm difference was `4.32e-11`. The L7 search and L9 preflight took 2,423.71 s;
the search stopped before the last retimed panel and the initial L9 forecast
did not admit a two-full-trajectory replay. The finalist-only replay took
359.96 s, for **2,783.67 / 3,000 s** cumulative active time. Agent 2's separate
`8a73a0dd…` result still fails standalone worst loss and spectator spread;
the remaining 216 s could not cover another complete two-map L9 phase freeze.

[Registration](registration.json) binds the actual h12/p3 full-H matrix, the
Campaign IV f9 two-plateau CZ2, authoritative CZ1, verified microwave charge
coefficients and phase ledger, and [Agent 1's diagnosis](../diagnosis/AGENT4_HANDOFF.md).
Both original mean and worst leakage goals are `≤ 0.001`; the native overlap goal
is `≥ 0.99`. The optimizer ranks the largest eigenvalue of `I − M†M` on all
16 input columns. It does not optimize just the IV worst vector or suppress a
transient leakage peak at the expense of final return.

## Finite search and freeze

1. **L7 fast:** verify the IV center and probe CZ1 hold and inter-slot idle
   perturbations using full-column propagation. Scan finite CZ2 hold
   redistributions with the real chronological prefix, transition and landing
   edits. Keep the verified IQ envelopes and deterministic midpoint clock.
   Include both landing-knee shifts and the longer final fall at fixed total
   recommended by the diagnosis. The shorter final fall would exceed the
   registered slew cap. Each thin panel includes the actual backward-propagated
   readout through the D5 IQ suffix. The contraction projects only at the true
   endpoint, using both complete plateau spectra. Explicit L7 propagation
   checks panel winners. The inherited phases are fixed during this search.
2. **Physical selection:** for each admitted shortlist point, the explicit
   L9/N22/0.025 ns run designates baseline CZ fall maps in advance. Their bounded
   intermediate corrections are frozen, and the drive suffix is evolved with
   the new phase ledger. Only identical forward prefixes can be reused. The
   designated post-selection endpoint supplies the terminal row phase. That
   phase changes overlap on the same columns; it does not reduce leakage.
3. **Independent decision:** the frozen candidate digest binds the model,
   waveform, clock, and all phase events. An Agent 4 result is selection evidence.
   Agent 5 alone can qualify it on independently registered replays and local
   prerequisites. A changed CZ2 is not covered by its predecessor's standalone
   readback; a changed inter-idle is part of the physical clock.

The guarded run starts only after the Agent 7 demo releases its slot. It uses
one pinned CPU and numerical thread, a 4 GiB hard address-space limit, measured
dispatch gates, and a 3,000 s watchdog. No additional warm-start family, EM
extraction, or shots are in this registration. Raw arrays and per-point
receipts are under `results/bb8_v_motif/agent4-attempt-01/`.

The launch snapshot was empty after the demo termination receipt. The L7
benchmark ran on CPU 11. At 17:19:15 UTC, after Agent 2 also pinned to CPU 11,
Agent 4 moved its worker affinity from CPU 11 to CPU 8. Affinity stayed at
one CPU and the original watchdog deadline was unchanged.

The one-shot dispatch command was:

```sh
/home/aguilw/quantum-metal/.venv/bin/python -B scripts/run_bb8_v_motif.py run \
  8c825b1334281c7f994e5efcf2a992c1a3bf01488875ecd331d5f76e64decebc \
  --slot-release results/bb8_production_calibration/agent7-two-plateau-archive-demo/completion.json
```

`shortlist.json` indexes the L7 screen receipts. The [finalist-only
registration](finalist-registration.json) reserves at most 575 s of the
remaining original allocation for the first-ranked point. It stops the
baseline at the second designated fall map and charges the selected run for
the suffix after the first fall. Run it with:

```sh
PYTHONPATH=scripts:src /home/aguilw/quantum-metal/.venv/bin/python -B \
  -m qldpc_study.bb8_v_motif_finalist run \
  2cc34a11f52b06251b4e1ac4a9d6edfc5c468b1a51fc4dd4994c825f37922c3a
```

The finalist's raw files are in `results/bb8_v_motif/agent4-attempt-01-finalist/`.
The state chain in `selected.json` links every boundary to its predecessor hash
for independent review. The producer's candidate hash is computed over
`physical` in `frozen-candidate.json` as sorted compact ASCII JSON with no
final newline.
