# Citation review — December 10, 2026

**Scope:** bibliographic and citation-to-claim review of the owner's final Fig6
report, followed by a local document rebuild. The revised report has **20
references** (previously 13) and **five footnotes linking nine repositories**.
Scientific values and the six vector figure assets are preserved.

## Coverage

| Report material | Attribution and review outcome |
|---|---|
| BB construction and published benchmark | Bravyi et al. retained; added a citation at the block matrices, identified supplement Sec. 2, and linked the released simulator at revision `fa77e3333d3ec44c79d8f914dd24c040d1da471b`. |
| Periodic toric construction | Added Kitaev, *Annals of Physics* **303**, 2–30 (2003). The specific BB8 transfer remains the project's construction. |
| Geometry-dependent correlated noise | Di Bella **v2** retained deliberately. Its Secs. II, V.B and VI support the model attribution, 26.11% exposure reduction and separate decoded simulation claim. This does not assert a universal ordering of logical risk. |
| Schedule, SI1000 and decoders | Tomita–Svore, Gidney–Newman–McEwen, Stim, Roffe et al. and Hillmann et al. retained at their respective uses. |
| Layout and field tools | Quantum Metal, SQuADDS, Gmsh and Palace references retained, with printed repository footnotes. Project-specific dimensions, stack assumptions and solver settings are traceable through the README evidence map. |
| Inverse-capacitance Hamiltonian | Added Vool–Devoret at Eq. (1), alongside Koch et al. |
| Flux-driven CZ crossing | Added Martinis–Geller, the specific gate reference; moved Wood–Gambetta to the leakage definition. The citation does not validate the project's pulse calibration. |
| Pauli reduction | Added Geller–Zhou for the twirling construction. The report still states that the tested reduction failed its local and circuit-level checks. |
| Sampling uncertainty | Added Clopper–Pearson for binomial bounds and explained the Bonferroni adjustment behind simultaneous contrast intervals; added Wilson for pointwise intervals and Holm for multiple testing. |
| Original numerical results and figures | Supported by the archived data and replay records linked in the [evidence-by-page table](README.md#evidence-by-page), rather than attributed to external literature. |

References are numbered in first-appearance order. No material external-method
attribution gap was identified after these additions. This is a focused report
review, not an exhaustive literature survey or independent validation of every
scientific result.

## Source checks and repository access

- Journal metadata were checked against DOI/Crossref records and author arXiv
  records. Crossref rate limits were resolved using DOI content negotiation or
  primary arXiv records, including [Tomita–Svore](https://arxiv.org/abs/1404.3747).
- Quantum Metal's reference follows its
  [recommended BibTeX](https://github.com/qiskit-community/qiskit-metal/blob/main/Qiskit_Metal.bib).
  Its Zenodo DOI is an all-versions identifier, not a pin to v0.8.1; the footnote
  separately identifies the version used.
- Quantum Metal v0.8.1 and Palace v0.16.0 release records were checked. Palace's
  [versioned capacitance example](https://github.com/awslabs/palace/blob/v0.16.0/docs/src/examples/spheres.md)
  documents energy-based Maxwell-matrix extraction.
- The public GitHub tool repositories resolved successfully. Gmsh's official
  site identifies `https://gitlab.onelab.info/gmsh/gmsh` as its source repository;
  direct retrieval of that GitLab server timed out during this review.
- `https://github.com/thewill-i-am/qldpc_codes` matches the local Git remote but
  initially returned **404 without authentication**. After the owner made it
  public, an unauthenticated GitHub API check on December 10, 2026 returned
  **HTTP 200 with `private: false`**, confirming public access. The PDF retains
  the conditional access note from the initial review.
- The Di Bella comparison remains pinned to
  [arXiv:2604.01040v2](https://arxiv.org/abs/2604.01040v2), matching the archived
  comparison; it has not been silently updated to v3.

## Preservation and checks

The [pre-review snapshot](before_citation_review/) preserves the owner-supplied
PDF, reconstructed source, text, README and intake receipt with SHA-256 hashes.
The current PDF and both `lecture22` PDF aliases use the new build.

The [build receipt](build_receipt.json) records pagination, citation/link checks,
visual inspection, numerical-evidence checks and delivered hashes.
No new sampling, gate propagation or electromagnetic solve was performed.
