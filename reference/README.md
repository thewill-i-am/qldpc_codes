# Preserved BB8 Software Baseline

`bb8-baseline/` is the **only material imported from the earlier project**:
the corrected BB [[8,2,2]] software baseline, its reproduction records and three
baseline source scripts. `PROVENANCE.json` provides the exact allowlist, source
run/commit information and hashes for all 33 imported files.

- `qualification/`: frozen code/logicals, schedule/timing, memory circuits/DEMs,
  noise/decoders, certificates and complete SI1000 fault inventories.
- `record/`: historical registration, checks, sampling results and provenance.
- `source/`: byte-preserved builder, sampling driver and schedule-audit script.

Historical bytes are immutable. Do not translate, reformat or update files in
the snapshot. Put local adaptations in `src/` or `scripts/`, and new run outputs
in uniquely named `results/` folders. `.gitattributes` disables text conversion
for the snapshot so Git does not invalidate its hashes.

The historical hardware-scope disclaimer is retained only to preserve the
baseline manifest; it is not an adopted device model. No geometry, EM, quantum
dynamics, layout-embedding or repair study was imported. Papers are cited by
historical metadata but their files were not copied.

The old project is not required to rebuild or sample this preserved baseline.
The current historical-record validator was intentionally excluded because it
differs from its recorded source hash. Explicit local checks replace it, without
claiming an exact rerun of that historical validator.
