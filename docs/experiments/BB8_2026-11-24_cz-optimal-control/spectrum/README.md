# Campaign III: static h2/p3–h12/p3 CZ spectra

[Optimizer handoff](optimizer_handoff.md) · [Registration](registration.json) ·
[L5 sweep](primary.json) · [L7 spot checks](check.json)

Both intended `11↔20` crossings have the same sampled center for h2 and h12
where the L5 projectors remain stable. The measured gap at that sample is
about **0.14–0.15 MHz larger at h12**. The L7 checks preserve this direction
and the detuned amplitude ranges used in the handoff. They also move the
static hold estimates enough that a narrow hold-only window is not reliable.

## Tracked avoided crossings

Gaps below are in MHz. Spectator bits are `X1,D5` for X0–D4 and `X0,D4` for
X1–D5. The bracket is the adjacent **L5 grid** interval; it is not a flux
uncertainty estimate. L7 gaps are at the L5 sample, for the same supported
contexts only. L7 is a pointwise check, without interpolating or following the
entire ramp path again.

| Edge | Sample (Φ₀); bracket | h2 L5 / L7 gaps | h12 L5 / L7 gaps | L5 spectator coverage |
|---|---:|---:|---:|---|
| X0–D4 | 0.21850; [0.21825, 0.21875] | 5.356–5.379 / 5.380–5.391 | 5.517 / 5.512 | h2 all four; h12 `00`,`10` |
| X1–D5 | 0.21350; [0.21325, 0.21375] | 5.530–5.532 / 5.524–5.527 | 5.680–5.682 / 5.663–5.666 | all four in both arms |

On h12 X0–D4 at `0.21825 Φ₀`, the `01` and `11` doublets change which
same-parity root they include. Their minimum squared overlaps with the previous
spectral projector are both about 0.592, below the 0.90 floor. The nearest
excluded same-parity root is about 0.39–0.40 MHz away. The L5 track therefore
does not qualify an isolated crossing for those two spectator settings. At
the same L7 sample, the two-dimensional character score is about 0.997 and
the nearest excluded roots are about 6.5 MHz away. This is a retained-basis
sensitivity flag, not evidence of a resolved extra physical resonance. Both
h12 edges also have intervals on the rise where singleton labels or doublet
tracking lose qualification, e.g. around `0.20925 Φ₀` on X0–D4 and `0.054 Φ₀`
on X1–D5. The handoff therefore uses plateau-only estimates for both edges.

## Archived plateau and warm-start comparisons

The [replay registration](../../BB8_2026-11-24_pre-em-campaign/em_sensitivity/h12_full_h_followup/registration.json)
fixes both peaks and 20 ns rise/fall times. The original
[h2 finalist](../../VC_2026-11-08_frozen-controls/finalist_confirmation_review.json)
uses the same peaks, with a 1 ns shorter CZ1 hold; no duration enters the
static eigensolves. The archived peaks lie about **2.54 and 2.43 mΦ₀** below
the supported sampled centers. At those peaks, the `|20,s⟩` probability in
the computational-like `11,s` eigenstate is about **10.2% / 10.9%** at h12
L5 and **10.8% / 11.4%** at h12 L7, respectively. These are eigenstate
characters, not populations prepared by the rise or residual gate leakage.

| Edge | Archived flux (Φ₀) | Replay hold (ns) | Prior conditional ±8 ns window | h2 half-cycle, L5 → L7 (ns) | h12 half-cycle, L5 → L7 (ns) |
|---|---:|---:|---:|---:|---:|
| X0–D4 | 0.215957711 | 573.13 | 565.13–581.13 | 613.4–614.3 → 591.4–592.8 | 601.9–602.8 → 581.0–582.2 |
| X1–D5 | 0.211066758 | 568.60 | 560.60–576.60 | 576.5–577.8 → 559.4–560.6 | 563.9–565.2 → 547.7–548.8 |

The half-cycle is `500 / |ζ_s(MHz)|` ns, with
`ζ_s = E11,s − E10,s − E01,s + E00,s` expressed in MHz. It uses static
computational-like energy assignments and ignores ramp phase. At the archived
peaks the rates are negative in all four contexts; changing L moves h12
`ζ_s` by up to 30.0 kHz (CZ1) and 26.4 kHz (CZ2), more than the spectator
span at either peak. These differences explain why the ranges are selection
seeds rather than phase predictions.

The [previous warm start](../../BB8_2026-11-24_leakage-transport/calibration/README.md)
selected microwave carriers and made **no new CZ selection**: CZ1 vetoed the
hold search (`0.066751` worst leakage on its L9 check), and CZ2 was withheld.
For the same archived ramps, [Agent 5's archived-map readback](../phase/README.md)
combines the L7 rates here with measured endpoint phase to estimate a separate
`586–588 ns` diagnostic interval for CZ1, outside the old window. That estimate
is for the archive flux/ramp only. The [shared Campaign III search](../search/registration.json)
instead scans holds to 1200 ns on a broader registered detuning/ramp grid; see
the handoff for where the recommended bands sit relative to its grid.

## Method and run record

- Use the two byte-pinned signed Maxwell matrices in `X0,D4,X1,D5` order,
  `EJ/h = [24,18,25,19] GHz`, `CJ = 0`, zero idle flux and charge offset,
  charge cutoff 22, and all six inverse-capacitance interactions. Vary only
  the intended check's flux. L5 means five retained local levels per mode
  (four-mode dimension 625); L7 means seven (dimension 2401).
- Resolve exact total charge-reflection parity; the maximum omitted off-block
  Frobenius bound is `4.18e-13 GHz`. Diagonalize the lowest 40 roots plus one
  cutoff guard per parity. Maximum within-block eigenpair residual is
  `6.51e-14 GHz`. Reference `11,s` and `20,s` use instantaneous isolated local
  levels, while tracking overlaps are in the common idle product basis.
- For each spectator setting, select the rank-two spectral projector with
  greatest joint reference weight. Require minimum squared principal overlap
  ≥0.80 against the two references, ≥0.90 against the neighboring tracked
  projector, and ≥0.05 MHz from excluded same-parity roots. A supported
  crossing is an interior positive gap minimum with a character exchange on
  either side inside a contiguous stable bracket. This avoids interpreting
  changes in individual eigenvectors or crossings across opposite parities
  as leakage channels.
- The L5 job sampled 364 fluxes per edge/matrix (coarse step `0.001 Φ₀`,
  fine step `0.00025 Φ₀`, exact archive peak); the L7 job used eight per
  edge/matrix. The h12 recommendation intersects all spectator settings and
  requires ≤0.10 `|20,s⟩` admixture, a stable plateau doublet, and bounded
  same-sign rates. It omits the ramp integral when the path guard fails.
- L5: **28.29 s** supervisor wall / **90,952 KiB** worker peak RSS.
  L7: **10.66 s** / **184,400 KiB**. One numerical thread and hard 3 GiB
  address-space cap per job. Full sweep CSVs and execution logs reside under
  ignored `results/bb8_cz_spectrum/{primary,check}/`; paths and CSV SHA-256
  digests are in the checked-in result records. Seven focused tests passed.

Run `scripts/bb8_cz_spectrum.py register`, `... run primary`, then
`... run check` with `/home/aguilw/quantum-metal/.venv/bin/python -B`. The
runner is write-once; use a disposable workspace with empty output paths for
a fresh repeat. To test the existing receipts/code, run
`PYTHONPATH=src /home/aguilw/quantum-metal/.venv/bin/python -B -m pytest -q tests/test_bb8_cz_spectrum.py`
with single-thread numerical environment variables. This record contains only
retained-basis static selection guidance. Final acceptance uses the registered
full-H 16-column map with independent time-step and level checks.
