# Submission revision — December 10, 2026

These notes describe the **earlier 11-page revision**, preserved before the owner supplied
the final nine-page Fig6 edition. See [README.md](README.md) for the current report.
The numerical evidence below remains the historical claim map; its page and table numbers
refer to that earlier edition.

[Earlier revised PDF](before_fig6_final/Final_Report.pdf) · [standalone LaTeX](before_fig6_final/Final_Report.tex) ·
[original PDF](original_2026-12-10/Final_Report.pdf) ·
[numerical readback](revision_evidence.json) · [earlier build receipt](before_fig6_final/build_receipt.json)

## Changes

- Page 2 now gives the BB72 baseline comparison, failure count, 95% interval,
  normalization and scope. Figure 1 describes the qualified one-of-three-point result.
- Section 4.7 specifies the code, noise, rounds, decoder and block-wide failure
  event. Table 3 includes local 95% intervals and explicitly approximate published values.
- Section 3.1 confirms the actual nominal mesh/solver prescription. Table 4 and
  the limitations report archived nominal-layout sensitivity, distinguish a
  mesh-only comparison from a changed-build comparison, and identify the open
  exterior-domain check.
- Figure 3 remains the first results figure on page 5. Its source/data and the
  quantitative Pauli validation on page 4 are unchanged. Q1 remains full versus
  own matched product at fixed coupling; Q2 remains full versus cross terms off
  at the same physical gap. The comparison with Di Bella is retained.

This revision is a **local read-only evidence audit and report rebuild**. The
EM extractions and BB72 sampling are historical. The padding check is new
geometry arithmetic only, not a mesh or electrostatic solve.

## Numerical claim map

Paths below are relative to the repository root. All newly displayed values
and percentage changes are recomputed by
`docs/submission/ECSE6969_2026/report/audit_revision.py`; its saved output,
`revision_evidence.json`, includes input hashes and numerical library versions.
`check_evidence.py` checks the displayed rounding against those records.

| Claim | Saved evidence / computation |
|---|---|
| BB72: 536/18,400 at p=.003; 450/5,000 at .004; 526/2,400 at .005 | `docs/experiments/BB8_2026-11-24_bravyi_benchmark_reproduction/statistics/production/analysis.json`, `summary.csv` |
| Per-cycle rates 0.0049151, 0.0155956, 0.0403938 and their 95% intervals | Same aggregate counts; `scripts/analyze_bravyi_benchmark.py::summarize_counts`: exact binomial interval on q, then transform each endpoint by `1-(1-q)^(1/6)` |
| Approximate published rates .005576, .014639, .032840; conditional ratio bounds | `docs/experiments/BB8_2026-11-24_bravyi_benchmark_reproduction/paper/nature_fig3a_bb72_raw_reference.json`, matched by nominal p to **Nature Fig. 3a, blue BB72 diamonds, printed p. 781 / PDF p. 4**; `statistics/production/analysis.json` |
| h2: 241.45165 aF and 0.10998232 MHz | `data/em/bb8_glass_h2_p3_final.json`; byte-checked against `docs/experiments/GF_2026-11-07_h2-p3-rs02/raw_result.json` and `postpro/terminal-C.csv` |
| h12: 248.37526 aF and 0.11012714 MHz | `docs/experiments/GC_2026-11-07_workstation-02/cases/h12_p3/result.json`, key `matrix.C_F` |
| h16: 251.85990 aF and 0.11022026 MHz | `docs/experiments/GC_2026-11-07_workstation-02/cases/h16_p3/result.json`, key `matrix.C_F` |
| h2→h12: +2.8675% mutual, +0.1317% charge coefficient | `revision_evidence.json`, `em.comparisons[0]`; `(variant/baseline - 1)*100`. Mesh **and binary/host** change |
| h16→h12: −1.3836% mutual, −0.0845% charge coefficient | `revision_evidence.json`, `em.comparisons[1]`; same-build, same settings, near-edge mesh only |
| 2 µm near-edge, 250 µm far mesh, 1,000 µm exterior padding; p3 and 1e−10 linear tolerance | `docs/experiments/GF_2026-11-07_h2-p3-rs02/geometry_plan.json`, **actual** `config.json`, `audit.json`, `solve.stdout.log` |
| 1,000→1,500 µm lateral padding preserves physical conductors | `audit_revision.py`, `revision_evidence.json: em.domain`; existing `scripts/glass_geometry.py::planar_regions/layers_um`, `configs/hardware_glass_top_ground_v1.yaml`, saved `docs/experiments/E3_2026-11-06_deterministic-motif/s100/geometry.json` |

The charge coefficient is calculated by the existing
`src/qldpc_study/hamiltonian.py::TransmonSystem`: **4 e²(C⁻¹)[1,3]/h**, with the
entire four-terminal matrix inverted. The matrix uses F; output is converted
from GHz to MHz. Terminal order is `(X0,D4,X1,D5)`, so indices `[1,3]` are D4–D5.
Mutual capacitance is `−C[1,3] × 10^18` aF, not the signed off-diagonal itself.
The nominal rounded values match Figure 4's **241.45 aF / 0.109982 MHz**.
No two-node reduction or reciprocal of a single matrix entry is used.

## Published protocol and recovered-record limits

The publisher PDF was downloaded again and matches the archived SHA-256 exactly:
`0eac61b2f22ce7b617f0aa432fb8d461ad91be9fb41a071367f0f8dabb04179d`.
The three saved vector-diamond centers were checked against that PDF.
They are simulation markers, **not the fitted curve or Table 1's p=.001 point**.
The graph-coordinate ranges are digitization allowances, not confidence intervals.

Identifiable external sources:

- [Bravyi et al., Nature, main text and Fig. 3a](https://www.nature.com/articles/s41586-024-07107-7):
  `N_c=d=6`; `p_L=1-(1-P_L(N_c))^(1/N_c)`. This is a normalized **per-cycle
  block** probability, not a single-observable probability or the complete-shot q.
- [Supplementary Information](https://static-content.springer.com/esm/art%3A10.1038%2Fs41586-024-07107-7/MediaObjects/41586_2024_7107_MOESM1_ESM.pdf),
  §2, printed pp. 5–7 (PDF pp. 6–8): independent location faults, uniform
  nonidentity Pauli faults, ideal final syndrome, any nonidentity logical Pauli
  among all 12 logical qubits. §4, printed p. 10 (PDF p. 11): min-sum BP,
  10,000 iterations, combination-sweep OSD; most published points accumulated
  at least 100 errors. Download SHA-256:
  `c036a7a2c1a609316b62b1d05fb1a09c03f359374e018c331ac9b59d6aed54d9`.
- [Released decoder setup](https://github.com/sbravyi/BivariateBicycleCodes/blob/fa77e3333d3ec44c79d8f914dd24c040d1da471b/decoder_setup.py)
  and [runner](https://github.com/sbravyi/BivariateBicycleCodes/blob/fa77e3333d3ec44c79d8f914dd24c040d1da471b/decoder_run.py):
  BB72 polynomial option `(ell,m)=(6,6)`, `A=x³+y+y²`, `B=y³+x+x²`;
  seven CNOT layers per eight-stage syndrome cycle; OSD order 7, min-sum
  scaling factor 0; **two** appended noiseless cycles and the union of X/Z
  logical failures on the same sampled circuit. The released defaults are
  BB144/12 cycles; the campaign README records the wrapper's BB72/6-cycle
  selection. That missing wrapper cannot be re-audited here.

The two ideal closes in the released code differ from the supplement's
one-ideal-cycle description. We document the released protocol, without asserting
it is the identical implementation that produced the historical plot. The local
archive records CPython 3.12.14, NumPy 1.26.4, SciPy 1.12.0, `ldpc==0.1.53`,
`bposd==1.6`; the authors' exact historical environment is unknown.

The surviving production summaries say fixed N with excluded pilots/replays.
They supply actual archived aggregate failure counts, but **not** the raw
production shards, seed list, wrapper, registration file or full original seal.
The registration digest survives in `analysis.json`; it is not a substitute for
those bytes. This revision rechecks interval arithmetic, not a raw-shot recount
or a new sampling run. One secondary point satisfies the recorded practical
ratio band [0.80,1.25]; the primary .003 and secondary .005 remain inconclusive
under that rule. Their local intervals lie outside the plotted coordinate ranges.
The authors' pointwise count uncertainty is unavailable.

Recovery covered the clean starting tree at `fa74f73f02bbbafd805911c11ce9f5397679798c`,
all local and remote-tracking branches, reachable/reflog objects, Git's
unreachable-object check, worktree registration and relevant archived bundles.
There is one local worktree. Remote branch heads matched the local tracking
refs; no additional BB72 campaign branch or raw production packet was recovered.
The EM tarball is an older h12/p2 reference, not a missing BB72 or domain run.
Earlier E4 padding results use a different physical stack and cannot qualify
the glass/top-ground nominal model.

## EM controls, provenance and open checks

- Nominal run: `GF_2026-11-07_h2-p3-rs02`, Palace 0.16.0 / changeset `869ee5c`;
  coarser runs: `GC_2026-11-07_workstation-02`, same changeset, different binary.
  Their registrations retain source repository/commit, source modifications,
  tool versions and binary/mesh hashes. Historical bytes were not edited.
- All three compared extractions use field order 3, six MPI ranks, one thread
  per rank, CG/BoomerAMG, tolerance 1e−10, MaxIts 200, AMR off, the same
  20 µm fine-band extent and 250 µm far-size prescription, fixed vertical
  grading, terminal definitions and dielectric stack. **The geometry-plan
  solver defaults still say p2/1e−8; the actual consumed Palace config and
  solver log establish p3/1e−10.**
- `scripts/bb8_archived_em_sensitivity.py::load_cases` verifies existing archive
  hashes, positive definite signed Maxwell matrices, grounded row sums,
  energy/voltage closure, saved inverses and successful four-terminal solves.
  The h2 original terminal CSV is also checked directly. The coarser portable
  records contain result JSON and solver logs; their bulk meshes/field arrays
  and original terminal CSVs are not in this checkout.
- Increasing only lateral exterior padding to 1,500 µm changes the outer
  rectangle from `[-2.46,2.46]×[-2.50,2.50]` mm to
  `[-2.96,2.96]×[-3.00,3.00]` mm. The chip remains
  `[-1.46,1.46]×[-1.50,1.50]` mm; signal polygons, coplanar ground, top-ground
  footprint and all z planes remain identical. This passes a geometry-level
  independence check only. No capacitance or percentage change is assigned
  to that unsolved variant.
- Palace, Gmsh and MPI launchers are absent locally. The prescribed
  `/home/aguilw/quantum-metal/.venv/` does not exist on this macOS host.
  The archived h2 extraction alone took about 17.3 hours and 255.75 GiB sampled
  summed RSS (`GF_.../note.md`, `solve.execution.json`), so a finer rebuild is
  not a feasible local submission-day fallback.

**Still unverified:** refinement below the selected 2 µm mesh; current-stack
exterior-domain sensitivity; an electromagnetic continuum error bound; propagation
of these matrix variations into the full driven/logical comparison; original BB72
raw shots/seeds and exact historical paper-count equivalence. The nominal
capacitance change is percent-level even though this one inverse coefficient
changes much less. Neither result validates a physical spacing recommendation.

## Checks and delivery

An isolated scratch Python 3.12 environment was used for archive arithmetic and
PDF inspection; shared dependencies were not changed. Numerical versions are
in `revision_evidence.json`. The report was compiled with pdfLaTeX/latexmk,
and reflowable text regenerated with Pandoc. The original 11-page PDF and its
source/text are byte-preserved under `original_2026-12-10/`.

The earlier build receipt records hashes, page count, rendered-page comparison,
internal-link checks and tool versions. Rendered pages and verbose build
outputs remain under ignored `results/submission_2026-12-10/`.
