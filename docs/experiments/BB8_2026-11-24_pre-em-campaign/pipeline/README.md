# BB8 fixed-control geometry → logical-risk pipeline

**Status:** verified 100 µm reuse/replay; prospective execution prepared. No new
EM extraction, full-motif propagation, or Monte Carlo shots were launched here.
There are no admitted tested points or safe-spacing estimates.

## Run and handoff interface

From the repository root:

```bash
PY=/home/aguilw/quantum-metal/.venv/bin/python
timeout 115s "$PY" -B scripts/run_bb8_geometry_risk.py --dry-run
timeout 115s "$PY" -B scripts/run_bb8_geometry_risk.py --nominal-replay \
  --output /tmp/opencode/bb8-geometry-nominal
timeout 115s "$PY" -B scripts/run_bb8_geometry_risk.py --benchmark
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 \
  timeout 115s "$PY" -B -m pytest -q -p no:cacheprovider tests/test_geometry_risk_pipeline.py
```

- `--dry-run [--matrix PATH]` validates and resolves sources, prints the content-
  and environment-bound `case_id`, the executable waveform, and blockers. It
  writes nothing. Omit `--matrix` to select the original accepted nominal
  artifact. The canonical handoff is Agent 7's
  [`bb8_spacing_handoff.schema.json`](../../../../configs/bb8_spacing_handoff.schema.json)
  with `spacing_um`, `terminal_order`, `C_F`, `C_inverse_per_F`, `units`, and
  supporting geometry/mesh/solver/provenance. The
  [normalized 100 µm handoff](../spacing/examples/nominal_100.json) also works;
  the empty Dan templates are rejected. A nonnominal primary matrix requires a
  successful signed energy-derived four-terminal extraction and its audited
  same-geometry mesh/config/raw-result chain. The matrix validator rejects
  duplicate JSON keys, nonfinite values, wrong types/units/order, wrong shape,
  non-Maxwell signs, nonpositive energy and an inconsistent inverse. No unit
  inference, matrix correction or terminal reordering is done.
- `--nominal-replay [--matrix PATH] [--output DIR]` reruns the 100 µm analysis
  from the saved arrays. Its six physical source bundles are in ignored ML
  `results/`, with digests in the sealed export; E7R and E8V ignored `results/`
  are also needed for the compiled kernels, joints and effects. Missing raw
  files block the replay with a path, rather than silently substituting a rate
  table. With `--output`, rerun the same command to verify/reuse the checkpoint;
  changed inputs or kernel bytes require a new output directory. Omit `--output`
  to print the complete report and input digests without writing.
- `--propagate --matrix PATH --grant GRANT --arm {full,no_parasitic}
  --role {reference,time,basis}` runs one registered job. `--evaluate --matrix
  PATH --grant GRANT` consumes the six committed arm/role checkpoints, computes all
  rates, and returns a diagnostic unless the point qualifies. The reference is
  L9/0.00625 ns, time comparison L9/0.0125 ns, basis comparison L11/0.0125 ns;
  charge cutoff is 22. Exact rate output has one row per basis/bridge/leaked-bit
  probability/decoder, for each role. Each row carries the ideal baseline, both
  physical arms, both matched-independent controls, signed differences, and
  same-context ratios (including each process relative to its nominal rate).
- `--em-variant LABEL` prepares/runs a registered numerical EM comparison using
  the same interface and physics. `--evaluate ... --em-comparison LABEL=PATH`
  (repeat for each label) reads the completed comparison cases from the same
  ledger and publishes the point decision. Allowed labels: `h4_p3`, `h2_p2`
  everywhere; `tight_linear` only at 100 µm;
  `lateral_padding`, `below_substrate_padding`, `above_top_ground_padding` only
  at 80/160 µm. Comparison handoffs use the primary field names with the one
  registered numerical setting changed, `status: EXTRACTED`, `risk: null` and
  no `acceptance_record`. The separate audited raw return must bind spacing,
  run ID, mesh/solver hashes, terminal order and its own `numerical_variant`
  in the mesh audit. They are not replacements for the primary Dan handoff.
  The campaign lacks these returns; this path has no real nonnominal evidence
  yet. An archived different mesh/footprint or coefficient scale is not a
  registered spacing comparison. The already accepted h2/p3 nominal is reused;
  no same-host repeat of that Palace extraction is required or authorized. The
  nominal EM margin stays unknown without actual sensitivity comparisons.

  Variant audits must include the primary material/tag/geometry check IDs,
  `fixed-chip-e9s-polygons-and-gaps`, and `variant-solver-and-units`. They bind
  actual H1 DOFs for the polynomial order and voltage-normalized extraction.
  Evaluation and export verification compare the native solver and geometry
  plan with the same-distance primary. Only the registered numerical settings
  and run output/mesh paths may differ; the solver build, execution host,
  material and boundary contracts, shared grading, excitation voltages, and
  unperturbed settings must agree. Mixed comparisons do not supply a margin.

### Export an evaluated nonnominal point

Once the relevant checkpoints exist, keep the original primary `risk: null`
record under the repository (for example, in ignored `results/`). Supply a new
output filename and any completed EM comparisons. This example illustrates 120 µm:

```bash
"$PY" -B scripts/run_bb8_geometry_risk.py --evaluate --grant GRANT.json \
  --matrix results/bb8_geometry_risk/CAMPAIGN/primary_120.json \
  --em-comparison h4_p3=results/bb8_geometry_risk/CAMPAIGN/h4_p3_120.json \
  --em-comparison h2_p2=results/bb8_geometry_risk/CAMPAIGN/h2_p2_120.json \
  --export-handoff results/bb8_geometry_risk/CAMPAIGN/evaluated_120.json
"$PY" -B scripts/render_bb8_spacing_results.py \
  results/bb8_geometry_risk/CAMPAIGN/evaluated_120.json
```

Export comes from the committed evaluation checkpoint, not from stdout or a
handwritten `risk` block. The renderer reconstructs the projection from the
referenced exact checkpoints, checks endpoint seals and file hashes, and binds
it to the original C record, raw extraction, solver configuration, current
campaign configurations and pipeline code. It rejects edited rates or stale
sources. The original EM return and the published examples need no changes.

The handoff displays BP+OSD rows; admission also requires BP+LSD to pass. For
each arm the rate margin is `|reference−time| + |time−basis|` plus the sum of
`|reference−EM variant reference|` over all required EM variants. Contrast
margins are computed separately from changes of the signed full-minus-matched
contrast. A partial comparison family still supports diagnostic BP+OSD rates
and the measured dynamics contrast margin, but `rate_margins` and
`delta_margins.EM` are `null`. There is no contrast upper bound or admission.

The low-level entry points are in `geometry_risk_pipeline.py` (validation,
persisted checkpoints, decisions), `geometry_risk_physics.py` (physics,
process, controls), and `geometry_risk_exact.py` (exact insertion evaluation).

## Physics and comparisons

The full-H adapter uses `TransmonSystem` and the existing continuous/fused
four-mode propagation kernels. It recomputes the complete inverse, all local
charge and cosine operators, all six charge interactions and the idle dressed
embedding. It guards bare assignments and checks mode continuation from the
nominal point using charge-basis overlap. Both physical arms use that same
embedding. The no-parasitic arm zeros only the four inter-pair terms; it
retains that geometry's capacitance, local modes and two intended interactions.
The explicit nominal controls are recompiled from the ML plan and matched
field-by-field to the saved waveform. This includes the pulse clock, carrier,
detuning, angle, amplitude, DRAG, flux shapes and both virtual-Z sources. At new
geometry the physical drive coefficient is normalized by **nominal** `n01`,
not the geometry-dependent matrix element, and the reported endpoint uses the
same nominal demodulation frequencies. This preserves detuning and phase
errors instead of retuning them away.

Endpoint readback recomputes `V†W` and its fixed-frame map using the nominal
isolated frequencies, executable waveform duration, and chronologically
accumulated virtual-Z events plus final correction. Both stored maps must agree
within `1e-10` operator norm, and the saved target must be the exact two-CNOT
target, before the gate metrics or channels are computed. Workers also record
the waveform identity, duration, frequencies and offsets; nominal readback
checks the archived ML controls and offsets for all six endpoints.

The one-cycle ML numerical rule compares L9 time refinement and L11 basis
refinement against L9 at `dt=.0125 ns`: the global-phase-aligned map difference
and changes in average and worst leakage must each be ≤`2e-4`, with endpoint
isometry defect ≤`1e-9`. Overlap changes are reported; the declared overlap
target is screened independently in each role.

The stable dressed-coordinate completion and all 16 flag sectors are checked
against the full physical output. Matching means tracing out each spectator
pair for the *actual frozen insertion preparation*, yielding pair CPTP channels
and a product with the same complete flagged pair marginals. It is not a
universal marginal-matching or hardware readout claim. Corrected semantic
record indices are verified for all sectors against Stim using zero plus all
32 unit records. Exact probability is the contraction of those sectors with
the sealed BP+OSD and BP+LSD failure effects; all actual support lies in the
32,768 reachable 16-bit syndromes, and native LSD is never used off support.
The replay also recomputes representative Fourier effects and makes bounded
native prediction probes. No postselection, twirling, or resampling is used.

The [independent audit](../audit/followup_pipeline.md) exhibited a discontinuous
change in flag identity for a tiny change in the rank-one completion basis,
despite the isometry and channel checks passing. The nominal convention is
retained for archival replay. Off-anchor transport remains `NOT_ESTABLISHED`,
so prospective physical outputs are diagnostic until a controlled gauge
sensitivity study or continuous completion is registered and validated.

`ADMITTED_TESTED_POINT` requires interface checks, gate functionality, summed
per-rate absolute observed shifts (dynamics and EM) ≤`2e-4`, summed absolute time/basis contrast shifts ≤`4e-5`,
summed observed EM contrast shifts ≤`4e-5`, and signed full-minus-matched plus
those margins ≤`4e-4` in **every** registered context for both decoders. Missing
EM precision or a failed gate gives `DIAGNOSTIC_ONLY`; a failed scientific
input/algorithm guard refuses execution. The observed margins are working
numerical comparisons, not certified uncertainty bounds.

## Registered compute boundary and restart

Physical work requires an explicit coordinator registration JSON and an allowlist
entry for the exact `case_id` / arm / role. No grant is supplied by this work.
The registration keys are `schema_version: 1`, `status: COORDINATOR_REGISTERED`,
`campaign_id`, `hostname`, `python_sha256`, `threads: 1`, `max_attempts`,
`cumulative_wall_seconds`, `cumulative_disk_bytes`, `benchmark`, and `jobs`.
`benchmark` supplies repository-relative `path`, `sha256`, `hostname`; its
record must bind that hostname, `python_sha256`, `threads`, and `forecasts`
keyed by `full/reference`, etc. Each allowlisted job contains `case_id`, `arm`,
`role`, integer `wall_seconds`, `address_space_bytes`, `disk_bytes`, and positive
integer `forecast_wall_seconds`, `forecast_memory_bytes`, `forecast_disk_bytes`.
Caps must be ≥1.25× their forecasts, and forecasts cannot understate the
target-host benchmark. Cap fields reserve the whole allocation per attempt;
failed and interrupted attempts count. There is no implicit retry, parallel job
dispatch, or new campaign ID on exhaustion. The job guard limits address space,
file size, CPU and elapsed time; parent death kills the physical worker.

The ledger under `results/bb8_geometry_risk/<campaign_id>/` (or the replay
directory supplied explicitly) uses exclusive locks, immutable JSON definitions,
SHA-256 endpoints and atomic commit markers. Rerunning a completed job verifies
and reuses it. `--retry` spends a new reservation and reruns only the unfinished
arm/role from its beginning; restart granularity is the completed arm/role,
not an integrator time step. Every failed attempt remains in the ledger. Readback
uses one thread, a 4 GiB address-space cap, and a 115 s deadline.

## Verified nominal results

At **100 µm**, the analytical polygons reproduced the two 100 µm row gaps,
20 µm within-row tip gaps, 30 µm overlaps, fixed 2920×3000 µm chip, and 40 µm
ground strip. Ten analytic inverse-C derivative directions agreed with centered
finite differences within `2.99e-10` relative norm. The L9/L11 rebuilt dressed
embeddings, fixed-frame maps, saved Choi blocks and gate metrics matched archived
values at reported precision. The worst replayed complete pair-marginal defect
was `7.56e-11`.

All **288** archived arm rates (2 bases × 2 bridges × 3 leaked-bit probabilities ×
4 arms × 2 decoders × 3 numerical references) and the ideal comparators agreed
within `2.78e-17`. Direct decoding of the E7R saved joint distributions reproduced
all **96** finest-reference arm rates within `4.03e-16`. There were 65 native
reachable-domain probes per decoder and basis. The maximum observed absolute
dynamics variation was `3.19e-7`; the largest sum of time and basis contrast
changes was `1.18e-7`. The signed full-minus-matched range at the finest reference
was `[-1.13188e-3, +7.44464e-4]` for BP+OSD and `[-1.13163e-3, +7.29971e-4]`
for BP+LSD.

| 100 µm one-block gate | Average overlap | Average leakage | Worst leakage |
|---|---:|---:|---:|
| Full | 0.9897747842 | 0.0029733300 | 0.0125405035 |
| No parasitic | 0.9898531024 | 0.0020587013 | 0.0086046602 |
| Target | ≥0.99 | ≤0.001 | ≤0.001 |

The physical motif is 2031.735662 ns; both arms miss all three gate targets.
The [fixed-frame nominal certificate](nominal_frame_certificate.json) records
the actual replay's command, resource use, source and configuration digests,
and exact checkpoint identity. All six recomputed raw and fixed-frame maps
matched at stored precision. The largest map, average-leakage and worst-leakage
differences across roles were `1.29e-5`, `1.57e-7`, and `1.18e-6`, respectively;
the ML numerical rule passed while the physical gate targets still failed.
The [updated benchmark record](frame_benchmark.json) gives measured
wall time and RSS for this host, including a 0.25 ns microwave slice at L9
(`dt=0.00625 ns`, 40 steps) and L11 (`dt=0.0125 ns`, 20 steps). This is a kernel
timing, not a full-job forecast. The six saved ML
**three-cycle** runs took 1390–6755 s and 0.47–1.17 GiB peak RSS; one endpoint
archive was 2.9–6.3 MiB. These historical costs and the microbenchmark show why
a 120 s/4 GiB software-preflight allowance cannot authorize a full response run.
The missing evidence is audited new `C(d)` and registered EM comparisons,
target-host full-job forecasts/compute grant, and satisfactory fixed-control
gate metrics wherever admission is to be claimed.
