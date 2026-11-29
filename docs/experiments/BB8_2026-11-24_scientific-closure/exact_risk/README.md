# Campaign VII — exact BB8 representation risk

**Completed on all five archived E8 coefficient scales.** At the nominal full
endpoint, the framed instruments agree on the sign of full minus matched
(`+` in X, `−` in Z) and on the opposite sign of full minus no-parasitic (`−`
in X, `+` in Z). The historical dressed X full-minus-matched contrast clears
the `4e−4` floor in two contexts per decoder; the framed bare contrast clears
it in none. The difference in floor classification survives the time/basis
screen. Results describe the archived finite model and the named instruments.

## Evidence and calculation

- Re-read 15 terminal isometries with all 16 columns: six selected ML
  endpoints (full and no-parasitic, three numerical roles each) and nine
  E8A interior endpoints. The E8A `cycle_1.npz` files contain the raw `W`,
  shared `V`, raw/framed maps and target; their sealed job and cycle receipts
  bind the terminal clock, waveforms and accumulated frame. The raw maps and
  archived calibrated maps were reconstructed. Scale is the E8 cross-pair
  Hamiltonian coefficient multiplier, with controls and isolated modes
  fixed. The 100 µm label identifies the source geometry; it does not assign
  different spacings to the five points.
- Followed [Agent 7's instrument convention](../instrument/HANDOFF.md): the
  legacy dressed port and anchored completion are identical because the
  archive uses the same labeled embedding at all five scales for each level
  count. The anchored calculation tests identity, not a distinct trajectory.
  The isolated occupation instrument flags levels `≥2`, traces the discarded
  level labels, and applies the archived live phase on each live site. The
  X/Z dark/1 BP+OSD slice reproduces [Agent 7's reported values](../instrument/results.md)
  to their displayed precision.
- Rebuilt each arm's complete flagged pair-marginal product at the same X/Z
  insertion preparation. Both the correlated and the matched states retain
  all 16 sectors. Scoring uses the E8 normalization by total mass once, with
  the original E7R/E8V kernels and the sealed reachable-domain BP+OSD and
  BP+LSD effects for all 12 basis/bridge/leaked-one contexts.
- The prospectively fixed `+π/2` phase on live X0 acts on the framed bare
  parent; the active calculation keeps the decoder effect fixed and rebuilds
  its own match. It is a separate diagnostic, outside the framed hull.
  Phase left the sector masses unchanged within `2.12e−33`; passive co-rotation
  of both state and effect reproduced correlated and matched probabilities
  within `2.78e−17`. A fixed-effect phase shift measures sensitivity to that
  assumption, not a coordinate ambiguity or calibrated readout error.

The saved Choi blocks, the anchored identity port, and anchored identity rates
replayed with zero observed error. Legacy rates agreed with E8V within
`1.67e−16` and with the directly scored nominal joint archives within
`4.58e−16`. The rebuilt complete pair-marginal residual was at most `7.57e−11`
before whole-bundle normalization. `report.json` includes the frame and
endpoint checks, 154 input SHA-256 entries and exact numerical replay checks.

## Nominal results

Each basis has 12 cells (six response contexts × two decoders). The table
counts cells whose **whole framed hull** is strictly beyond the `4e−4` absolute
floor. The ranges and row-by-row statuses are in the CSV files.

| Nominal contrast | X framed sign / above floor | Z framed sign / above floor |
|---|---:|---:|
| Full − its own matched | Positive, 0/12 | Negative, 12/12 |
| Full − no-parasitic | Negative, 6/12 | Positive, 12/12 |
| No-parasitic − its own matched | Positive, 0/12 | Straddles zero, 0/12 |
| Matched full − matched no-parasitic | Negative, 6/12 | Positive, 12/12 |

For example, in X/dark/1 BP+OSD, full minus matched is `+2.53010e−4`
(anchor) versus `+1.18642e−4` (framed bare). Full minus no-parasitic in the
same context is `−6.34443e−4` versus `−5.99816e−4`. At fixed effect the phase
probe gives `+9.41246e−5` and `+2.46161e−4` for those two contrasts,
respectively. Across all nominal cells the separate probe adds four X sign
straddles for full minus matched and twelve X sign straddles for full minus
no-parasitic; none are beyond the floor on **both** sides. It produces no Z
rate movement in these archived contexts.

## Five-scale results

At scale 0 the Z framed hull for correlated minus its own matched straddles
zero in all 12 cells (all individual values are sub-floor). At scales `.25`
and `.5` it is negative and sub-floor in all 12 Z cells; at `.75` and `1` the
negative hull clears the floor in all 12. The X hull for the same contrast
stays positive at all five points but never clears the floor as a family.
When comparing the **correlated physical** endpoint at each scale with the
correlated scale-zero arm, the Z framed hulls at `.25` and `.5` straddle zero,
are positive but sub-floor at `.75`, and are positive and above floor at
`1`. The X hulls are negative at all four nonzero scales and above floor in
`0, 0, 4, 6` of 12 cells, respectively. The largest framed reference-role
correlated ratio to the physical scale-zero arm was `1.029164`, with no
observed factor-two crossing on the tested grid.

For each contrast, `contrasts.csv` gives both signed time shifts
(`reference − time`), both signed basis shifts (`basis − time`), their
armwise absolute sum, and the status under the historical E8 arithmetic:
`|Δ| ≥ 4e−4` and armwise margin `≤ 0.2 |Δ|`. Its `strictly_above_floor`
column uses `>` (a separate sign/floor classification). Historical legacy
margins come from E8V and the published E8A BP+OSD scale-vs-zero contrasts
and statuses replay exactly. The same historical rule is applied to new
representation rows; the observed time/basis margins are not confidence
intervals or a representation, readout, EM, or hardware error bound.

## Reproduce and reuse

```sh
mkdir -p results/bb8_vii_representation_risk
/usr/bin/time -f 'wall_s=%e peak_RSS_KiB=%M exit=%x' \
  /home/aguilw/quantum-metal/.venv/bin/python -B scripts/run_bb8_vii_representation_risk.py
/home/aguilw/quantum-metal/.venv/bin/python -B -m pytest -q tests/test_bb8_vii_representation_risk.py
```

Passing archive readback: **57.65 s wall**, **257,816 KiB peak RSS**, one
numerical thread, 4 GiB address-space cap and 240 s in-process deadline
across both archives. A second run took 54.05 s and verified byte-identical
CSV, JSON and NPZ output. Initial invocations stopped before scoring on a syntax
error and a malformed expected-digest literal; their fixes did not change
the design or data. The readback ran no propagation, EM, sampling, or native
decoder compilation.

- [Design](design.json), [audit and input hashes](report.json),
  [1,440 exact rate rows](rates.csv), [1,248 contrast rows](contrasts.csv).
- [Agent 9 prepared-state and effect schema](prepared_schema.md), with the
  locally published NPZ and its digest.
