# Campaign VI · Proposal source and scope record

[Compliance checklist](CHECKLIST.md) · [Production methods/results](PRODUCTION_ANNEX.md) · [Methods/results template](METHODS_RESULTS_TEMPLATE.md) · [Evidence follow-up](FOLLOW_UP.md)

## Scope chronology

1. **October 30, 2026 — original ECSE 6969 progress check ([PC](#source-register)).** It called for reproducing **a published BB code/circuit benchmark** from Bravyi et al. before adding correlations. It explicitly identified BB8/Tomita–Svore as a development transfer. It named no code parameters, paper panel, number of points, sampling budget, or reproduction tolerance for the published benchmark. The PDF is a plan, not an execution record.
2. **November 6, 2026 — owner-directed amendment ([AM](#source-register)).** The repository records the owner's decision to limit the main study to BB `[[8,2,2]]` in its equivalent 2×2 toric realization and remove the larger-code benchmark from its deliverables and exit criteria. The recorded decision is quoted below; the original owner message is not available in the reviewed sources. [Part 1's local reproduction](../../P1_2026-11-06_bb8-baseline-reproduction/note.md) is evidence for the corrected BB8 software baseline under that amended scope. It does not fulfill the October 30 published-benchmark item.
3. **November 24, 2026 — user-requested separate Campaign VI benchmark workstream ([VI](#source-register)).** The [coordinator design](../production_design.json) and [sealed registration](../production/registration.json) authorize BB `[[72,12,6]]` at three Fig. 3a points (`p=0.003` primary, `0.004` and `0.005`). These are prospective campaign choices, not terms from PC. The [production annex](PRODUCTION_ANNEX.md) reports the three completed points and their comparison limits separately from the main BB8 report and Dan's [physical-spacing work](../../BB8_2026-11-24_production-closure/DAN_RUNBOOK.md). This authorization does not undo the November 6 amendment, extend to the rest of Fig. 3, or authorize transferring the BB72 findings to BB8. The paper contains no published BB8 performance row or curve.

## Exact source wording

The excerpts below retain the PDF wording, with line wraps and line-end hyphenation removed. `[1]` and `[3]` are the PDF's reference numbers.

**PC p. 1, §2, “Baseline and controls”:**

> Reproduce a published BB code/circuit benchmark [1] before adding correlations. The illustrated BB8/Tomita–Svore transfer [3] is a development model, not that reproduction. Fix code, schedule, baseline noise and BP+OSD per comparison; test BP+LSD separately [7].

**PC p. 2, ref. [1], use statement:**

> Use: published BB-code and syndrome-circuit benchmark to anchor the planned baseline reproduction; BB8 is not a reproduction of its larger-code benchmarks.

**PC p. 1, §3, “Deliverables and plan”:**

> Target a reproducible baseline, coupling/noise model and logical-error/decoder comparisons; spacing guidance depends on validation. Steps: reproduce the baseline, validate channels, then sweep noise. Proposed roles—William: geometry, EM and physical modeling. Dan: fault injection, QEC sampling and decoders. Both: integration, uncertainty analysis, report and presentation.

**AM, original `PROJECT_PLAN.md`, §1, lines 28–33 (repository wording, not a transcript of the owner):**

> **Explicit amendment to the PDF:** its larger-code published-benchmark reproduction requirement is removed from this project's deliverables and exit criteria. Bravyi et al. remains background literature, not a reproduction claim or prerequisite. No larger BB code or cross-code generalization is in scope. The BB8/Tomita–Svore model remains a documented transfer to this reduced code; it is not presented as reproduction of the larger Nature benchmarks.

## Source register

| ID | Citation and location | Verified SHA-256 (original bytes) |
|---|---|---|
| PC | William Aguilar Calvo and Dan Fiumara, *From Physical Layout to Logical Errors: Modeling Correlated Noise in Superconducting qLDPC Codes*, ECSE 6969 Project progress check, October 30, 2026, pp. 1–2. `C:\Users\aguilw\Downloads\Progress_Check_William_Dan (1).pdf` (`/mnt/c/Users/aguilw/Downloads/Progress_Check_William_Dan (1).pdf` in WSL), 1,699,996 bytes. This is the copy named by the project plan; no separate course proposal PDF was identified in the locations checked. | `102e7ac0d7d4963f9b6edb79445904a266c1b6d1f60d14457925b2513c7ca1e0` |
| BR | S. Bravyi, A. W. Cross, J. M. Gambetta, D. Maslov, P. Rall, and T. J. Yoder, *High-threshold and low-overhead fault-tolerant quantum memory*, Nature **627**, 778–782 (2024), [DOI: 10.1038/s41586-024-07107-7](https://doi.org/10.1038/s41586-024-07107-7), PC ref. [1]. [Repo-root `benchmark_bravy.pdf`](../../../../benchmark_bravy.pdf) and `C:\Users\aguilw\Downloads\benchmark_bravy.pdf` match (2,799,060 bytes each). See print p. 780 (PDF p. 3), Table 1, Fig. 2 and rate definition; print p. 781 (PDF p. 4), Fig. 3; and Methods, “Decoder” and “Data availability” (PDF p. 8). These are publication locators, not a choice of production targets. | `0eac61b2f22ce7b617f0aa432fb8d461ad91be9fb41a071367f0f8dabb04179d` (both copies) |
| AM | Git revision `bb8116ab6073a08c1d19ddcc145e044a36aeed24` (November 6, 2026), `PROJECT_PLAN.md` l. 5, §1 ll. 7–33 and `AGENTS.md` ll. 3–10. Also visible in the current [project plan](../../../../PROJECT_PLAN.md#1-study-scope-and-governing-sources) and corroborated by [Nov. 6 E2 research notes](../../../E2_RESEARCH_NOTES.md#1-sources-and-scope-amendment). Hashes are of `git show <revision>:<path>` stdout, not mutable working copies. | `PROJECT_PLAN.md`: `a3c88556d3af8eb6442a6f38d4a10b5104933e96c7cbc45e3a785f73e084f3c5`; `AGENTS.md`: `efde4c12ecab23ee690089a900b704bdc7111c13c4e5b3b9fba2042ac6c34769` |
| VI | User instruction for the separate Campaign VI workstream, with operational scope fixed by the [coordinator design](../production_design.json) and its [sealed registration](../production/registration.json). These register a new run, not a revision of PC or AM. | No independent file artifact for the user message. Design and registration digests are in the [production annex](PRODUCTION_ANNEX.md#evidence-paths-and-digests). |

Two other Downloads documents were inspected to distinguish them from PC: *Physical Root-Cause Mapping and Malignancy-Aware Repair of Superconducting qLDPC Layouts* (`Physical_Root_Cause_Mapping_qLDPC_Project_Report (2).pdf`, cover, September 2026 detailed research plan, SHA-256 `b18a8be08687c6884d480fc58ee8d76070a0bf32ba5187a876c472a65570380c`) and *From Extracted EM Values to a Causal qLDPC Root-Cause Result* (`Next_Steps_Experiments.pdf`, cover, October 26, 2026 immediate technical execution plan, SHA-256 `b5290655cac0e420b87f573606e051cb20097a0c8691e7808459802e30be650c`). They are historical planning context, not the October 30 course progress check or authority for the current benchmark.

PDF hashes were computed over the source files with `sha256sum`; the PDFs were left in place. The proposal record preserves the source locations, citations, and checked excerpts without republishing the files.
