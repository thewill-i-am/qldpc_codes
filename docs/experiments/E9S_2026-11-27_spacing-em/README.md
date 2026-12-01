# E9S spacing EM extractions — 80, 120 and 160 µm (Dan)

**Status:** three primary four-terminal extractions `EXTRACTED` (80, 120, 160 µm).
**Branch:** `research/part-9-spacing-em`, based on `616e7e3` (`research/bb8-leakage-transport`).

Handoff records in the v1 wire format, for `--dry-run --matrix` / `--evaluate`:

- [`d80/dan_80.json`](d80/dan_80.json)
- [`d120/dan_120.json`](d120/dan_120.json)
- [`d160/dan_160.json`](d160/dan_160.json)

All three validate with `scripts/render_bb8_spacing_results.py` (schema, hashes, signed symmetric
positive-definite C, inverse, energy normalization, raw-result binding, full mesh audit including
`fixed-chip-e9s-polygons-and-gaps` and `primary-solver-and-units`). `risk` is `null` by design.

## What was run

Same numerical settings as the accepted 100 µm run `GF_2026-11-07_h2-p3-rs02`: same geometry plan
(h=2 µm near-edge, 250 µm far, 23 graded layers), Palace 0.16.0 binary `443542b3…`, p3, CG+BoomerAMG,
Tol 1e-10, MaxIts 200, EstimatorMG off, no AMR, 6 MPI ranks × 1 thread, 48 GiB RLIMIT_AS per rank.
Only the E9S rigid row translation changes. One attempt each; no retries.

| d (µm) | Nodes | Tetrahedra | H1 p3 DOF | CG iterations | Wall time | Sampled peak RSS |
|---:|---:|---:|---:|---|---:|---:|
| 80 | 1,692,672 | 9,727,206 | 44,415,280 | 151/151/151/151 | 83,365 s (23.2 h) | 254.8 GiB |
| 100 (GF, reference) | 1,694,016 | 9,734,934 | 44,450,560 | 151/151/150/150 | 62,373 s | 255.8 GiB |
| 120 | 1,699,464 | 9,766,260 | 44,593,570 | 151/151/150/150 | 80,262 s (22.3 h) | 255.1 GiB |
| 160 | 1,702,056 | 9,781,164 | 44,661,610 | 150/150/150/150 | 83,692 s (23.2 h) | 256.0 GiB |

rs02 was shared with other users' jobs (load about 50 of 56 cores) during all three runs, which likely explains the longer wall times.

| d (µm) | Max cross-pair mutual (D4–D5) | Intended X0–D4 / X1–D5 | Diagonal |
|---:|---:|---:|---:|
| 80 | 299.80 aF | 1030.9 / 1030.8 aF | 583.56 fF |
| 100 | 241.45 aF | 1030.8 / 1030.8 aF | 583.56 fF |
| 120 | 200.41 aF | 1030.8 / 1030.7 aF | 583.56 fF |
| 160 | 144.85 aF | 1030.7 / 1030.7 aF | 583.56 fF |

## Mesh adapter

`scripts/spacing_geometry.py` translates the archived nominal rows by ±(d−100)/2 µm and reuses the
unchanged `glass_geometry.py` builder. At d=100 it reproduces the archived GF mesh **byte for byte**
(SHA-256 `74df7c0d…`). `scripts/validate_spacing_geometry.py` runs the unchanged glass audit against
the independent rectangle construction at spacing d (a backward-compatible `spacing_um` keyword was
added to `validate_glass_geometry.audit`) plus the two E9S checks. `scripts/run_spacing_em.py`
registers and runs one extraction. Tests: `tests/test_spacing_geometry.py`.

Environment: the repo `.venv` on rs02 was missing gmsh/shapely/PyYAML; the GF-recorded versions
(gmsh 4.15.2, shapely 2.2.0, PyYAML 6.0.3) plus jsonschema were installed.

## Not established

Extraction only. Downstream EM precision, gate functionality at these spacings, off-anchor leakage
transport and decoded risk are untested; no spacing is admitted. Bulk meshes and Palace outputs stay
on rs02 under ignored `results/spacing_em/` (digests recorded as `ARCHIVAL_DIGEST_ONLY`).
