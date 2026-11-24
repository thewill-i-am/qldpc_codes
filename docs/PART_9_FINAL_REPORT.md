# Part 9 — Final evidence synthesis and delivery checks

**Branch:** `research/part-9-final-report`. **Evidence cutoff:** E8V, November 10,
2026. **Status:** report delivery/traceability PASS; geometry-to-spacing transfer
NOT ESTABLISHED. This is a synthesis of existing BB [[8,2,2]] evidence.

## Delivered artifacts

Start at the [package index](final/BB8_FINAL_2026-11-10/README.md):

- English [final report](final/BB8_FINAL_2026-11-10/REPORT.md) and HTML version.
- Twelve-slide [presentation PDF](final/BB8_FINAL_2026-11-10/PRESENTATION.pdf),
  HTML slides and Markdown source.
- Five figures, three canonical result CSVs, a twelve-claim evidence ledger,
  `metrics.json`, explicit null-valued spacing assessment, source inventory,
  build context and byte-sealing output manifest.
- [Reproducibility guide](final/BB8_FINAL_2026-11-10/REPRODUCIBILITY.md), separating
  compact-evidence reconstruction from full raw-record/physical-state replay.

The build configuration is [e9_final_report.json](../configs/e9_final_report.json).
It explicitly prioritizes corrected E7R and reachable-domain E8V evidence.
Historical failed/superseded records remain preserved.

## Executed verification

Using `/home/aguilw/quantum-metal/.venv/bin/python` with the four numerical thread
limits set to one:

1. Full software suite: **133 passed**, 25.42 s. Three new report tests check
   evidence-domain separation, cross-stage count conservation and detection of
   a swapped discordant-count direction.
2. Builder and standalone verifier: **PASS_REPORT_TRACEABILITY_ONLY**. Twenty-six
   package files are byte-sealed. Twenty-eight scientific source files are
   inspected; the full inventory also includes generator/verifier/configuration,
   templates and report requirements, with eleven applicable upstream manifests.
3. Independent compact-count audit reconciles all **52 primary and 52 paired
   rows**, totaling **2,600,000 original records**. It independently recalculates
   Wilson intervals, discordant-category exact bounds, McNemar p-values and Holm
   adjustment, and cross-checks OSD failures against the original E7R counts.
   This does not claim another raw-record replay.
4. All twelve claim-ledger JSON pointers resolve, all three canonical result
   CSVs agree with authoritative rows, all **75 local links** resolve, PNGs
   decode, and the PDF contains **12 pages**. Figures and PDF pages were reviewed.
5. Separate-directory rebuild at `/tmp/opencode/BB8_FINAL_REBUILD_2026-11-10`
   passes its own verification. **Seven products are byte-identical** to the
   delivered package: `metrics.json`, `spacing_assessment.json`,
   `SOURCE_INVENTORY.json`, `claim_ledger.csv`, `nominal_rates.csv`,
   `coupling_grid.csv` and `paired_counts.csv`. Rendered image/PDF bytes are not
   required to be platform-independent.
6. All **48 unique inventoried inputs/upstream manifests** pass Git's ignore
   check: compact reconstruction requires no ignored raw arrays. E8V and E9
   include pending worktree files, explicitly identified by their hashes and
   build context. They must accompany a future checkpoint/clone; no new commit
   or push was inferred.

The default builder verifies/reuses a sealed existing package and rejects
unsealed generated products rather than overwriting them. For a fresh semantic
rebuild use `--output` with another directory whose parent already exists.

## Interpretation and stopping decision

- Primary finite-model nominal X risk: **8.1749–8.2514%**, across six declared
  continuation/readout hypotheses; Z: **8.0541–8.0562%**. These envelopes are not
  confidence intervals or hardware predictions.
- No factor-two point appears in the five registered coefficient scales; this
  says nothing about an untested continuous crossing or a physical distance.
- All 52 simultaneous paired decoder intervals include zero; no Holm-adjusted
  McNemar test rejects. The decoders make different decisions but the cohort
  does not establish statistical superiority.
- G4 remains historically NOT PASSED; owner acceptance supplies the nominal
  input without relabeling convergence. Gate aspirations and broader physical
  readout/loading/leakage/round-reuse validation remain open.
- Geometry checks at 80/100/120/160 µm and one accepted current-stack matrix at
  nominal 100 µm do not establish C(distance). The 2 µm label is mesh length.
  `safe_spacing_um=null` and `distance_factor_two_threshold_um=null` are retained.

Plan item 9.3 is delivered with these limits. Items 9.1–9.2 cannot be promoted to
validated spacing guidance from this evidence. The evidence-synthesis task stops
here; future physical transfer requires its own explicit study contract.
