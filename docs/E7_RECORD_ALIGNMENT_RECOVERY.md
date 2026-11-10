# E7 cross-check: corrected semantic measurement identities

E7P independently recovered the complete baseline record distribution and both
frozen decoder tables, but rejected the first physical-window comparison before
large sampling. Its generator and per-sector Heisenberg checks agreed. The
cross-sector E6W contraction used the no-leak sector's fresh-wire identifiers
in every other sector. A leaked measurement allocates an extra readout wire,
so identical physical measurement indices have different internal wire IDs.

The correction maps each query by **measurement index** to the corresponding
sector's record wire, for final detector/logical events and conditional data
at the actual reset boundary. Physical process Choi blocks, the canonical codec,
pair marginals, states, noise, circuit ordering and leakage hypotheses do not
change. Regression tests independently compare mixtures of all flag sectors to
the E7 sampler, and test exact first-readout conditioning with fully leaked data.
Old response predictions remain sealed and are superseded, not rewritten.

## Prospective recovery within the same E7 envelope

- Reuse two verified exhaustive BP+OSD tables and baseline audits exactly.
- One analysis job recomputes the twelve E6W references using the original
  Heisenberg algorithm with the corrected semantic mapping. It does not use the
  E7 sampler to construct its expected results.
- Re-run the twelve independent integration/pilot jobs against those references.
  The original 1e-9 physical-event guard remains unchanged.
- After every pilot passes, execute the same fixed 5000 then 50000 total-shot
  stages, same seeds and two repeats, bundled in one worker per context. Each
  scientific stage retains its own immutable result view and raw records.
- Forty-one conservative cumulative worker definitions fit the original 48
  ceiling. Recovery active time is 7200 s minus all predecessor execution; no
  aggregate extension, new physics, hypothesis selection or optional stopping.

The Part 6 commit stays immutable. E6W2 quantitative detector/CQ predictions
must be interpreted using the corrected reference report generated here. Its
physical process/Choi and marginal checks remain valid. Conditional-model and
hardware/full-state qualifications remain those of the original E7 protocol.
