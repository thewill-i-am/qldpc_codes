# Reproducibility, authority and audit tiers

## A. Portable report reconstruction

All canonical report numbers and figures are rebuilt from versioned compact
JSON evidence. No ignored raw wavefunction, sample archive, external repository,
Palace installation or new simulation is required for this tier.

From the repository root, with the existing project interpreter:

```bash
/home/aguilw/quantum-metal/.venv/bin/python scripts/build_final_report.py
/home/aguilw/quantum-metal/.venv/bin/python scripts/verify_final_report.py
```

The default package is exclusive: a sealed existing build is verified/reused,
not overwritten. A semantic rebuild may target another directory:

```bash
/home/aguilw/quantum-metal/.venv/bin/python scripts/build_final_report.py --output docs/final/BB8_REPORT_REBUILD
/home/aguilw/quantum-metal/.venv/bin/python scripts/verify_final_report.py --output docs/final/BB8_REPORT_REBUILD
```

Rebuild identity concerns canonical data/claims and source hashes. Image/PDF
rendering can differ across Matplotlib/font/platform versions; a build's own
manifest seals its actual output bytes. The generator records the interpreter,
versions, base commit, branch and pending worktree status. E8V/report sources
may be pending commit; hashes, not an invented commit attribution, identify them.
No dependencies are installed or updated by this workflow.
The report-only dependency subset is recorded in
[requirements-report.txt]({{repo}}/environment/requirements-report.txt);
`BUILD_CONTEXT.json` records the versions actually used. The full hardware-tool
environment is unnecessary for this reconstruction tier.

## B. Full historical raw-evidence replay

These checks require the ignored, hash-inventoried raw data from the corresponding
campaigns. Restore/retain those archives or reproduce them with their sealed
configs and source snapshots. Portable report reconstruction is not falsely
described as replaying the original sampling/physical propagation.

```bash
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python scripts/verify_e7_record_recovery.py
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python scripts/verify_e7_closure.py
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python scripts/verify_e8_followup.py
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 /home/aguilw/quantum-metal/.venv/bin/python scripts/verify_e8_decoder_domain.py
```

No command above changes evidence, fits a new channel or adds shots. The original
E7R {{main_shots}}-shot cohort and its seed/stopping policy remain unchanged.
E7C's 196608 diagnostic shots are separate. E8 coefficient and decoder stages
do not create new Monte Carlo cohorts.

## Evidence authority and corrections

1. Frozen corrected BB8 qualification files define code, circuit, noise and
   decoder settings. Prior-project reuse is limited to that baseline.
2. `data/em/bb8_glass_h2_p3_final.json` plus its owner acceptance define the
   selected nominal matrix; earlier variants/failures remain historical.
3. Corrected E7R semantic record-index references supersede E6W2 detector/CQ
   numbers. Physical Choi/pair-marginal artifacts are unchanged.
4. Reachable-domain E8V is the secondary-decoder authority. Native LSD is not
   called on impossible detector words; all sixteen detectors remain present.
5. Exact finite-process expectations, observed numerical variations, hypothesis
   envelopes and Monte Carlo confidence intervals are separate result types.

The input inventory seals each exact file and, where applicable, checks its
upstream campaign manifest. Claim IDs in `claim_ledger.csv` locate source fields.
Historical failures are not relabeled as passes by this final synthesis.

## C. New physical claims

A new geometry, loading model, readout response, later physical insertion or
coupling range needs its own prospective model/validation contract. This report
does not authorize those runs, invert coefficients into distance or infer a
safe spacing. See [spacing assessment](SPACING_ASSESSMENT.md).
