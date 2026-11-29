# Campaign VI — Bravyi et al. BB72 benchmark reproduction

**Branch:** `research/bb-bravyi-benchmark-reproduction`. **Submission:** December 8, 2026.

**Result:** The released simulator completed **25,800 unique trials** at three
prespecified points of the blue BB `[[72,12,6]]` series in Nature Fig. 3a.
All three estimates met the local precision target. **`p=0.004` was consistent
with its published plot marker** under the frozen pointwise rule. The primary
`p=0.003` and the secondary `p=0.005` were **inconclusive**. The independent
audit gave the execution a **conditional pass** and the primary comparison
an **inconclusive** verdict. This is a separate literature reproduction;
the geometry-aware physical study uses BB `[[8,2,2]]` under its own contract.

## 1. Sources and selected experiment

Bravyi, Cross, Gambetta, Maslov, Rall and Yoder, *High-threshold and
low-overhead fault-tolerant quantum memory*, Nature **627**, 778–782 (2024),
[DOI 10.1038/s41586-024-07107-7](https://doi.org/10.1038/s41586-024-07107-7).
The local 11-page [`benchmark_bravy.pdf`](../../../benchmark_bravy.pdf) was
verified against the publisher, SHA-256
`0eac61b2f22ce7b617f0aa432fb8d461ad91be9fb41a071367f0f8dabb04179d`.
The authors' online Methods, separate [Supplementary Information](https://www.nature.com/articles/s41586-024-07107-7#MOESM1),
and [arXiv v2](https://arxiv.org/abs/2308.07915v2) were cross-checked.
The [paper analysis](paper/README.md) documents definitions, code families,
publication references, and the vector marker extraction. The publisher,
preprint and official repository did not provide numerical Figure 3 counts.

The [official simulator](https://github.com/sbravyi/BivariateBicycleCodes/tree/fa77e3333d3ec44c79d8f914dd24c040d1da471b)
is pinned to `fa77e3333d3ec44c79d8f914dd24c040d1da471b`, Apache-2.0. All six
official file hashes are recorded in [upstream.sha256](environment/upstream.sha256).
The clone in `external/BivariateBicycleCodes/` was clean after execution.
Campaign IV/V retain their inherited seals; the tracked base is
`616e7e38d1b5382f9bb693b249ec30e62d9abe57` and the subsequent sealed worktree
packets were carried forward without rewriting them.

| Item | Registered setting |
|---|---|
| Published subset | Nature printed p. 781 (PDF p. 4), Fig. 3a, blue BB72 diamond series |
| Code | `[[72,12,6]]`, `(ℓ,m)=(6,6)`, `A=x³+y+y²`, `B=y³+x+x²` |
| Data and ancillas | 72 data qubits, 36 X-check and 36 Z-check ancillas |
| Rounds | Six noisy syndrome cycles (`N_c=d`), then two appended noiseless closing cycles in the released runner |
| Physical error probabilities | `p=0.003` primary; `0.004` and `0.005` prespecified secondary |
| Decoding | CSS min-sum BP to 10,000 iterations, `ms_scaling_factor=0`, OSD combination sweep, order 7, merged setup priors |
| Shot failure | Any residual nonidentity logical Pauli on the full encoded block, testing the X and Z components of the same physical shot |
| Plotted normalization | `q = failures/N`, `p_L = 1 − (1 − q)^(1/6)`; the ideal closes do not enter the denominator |

## 2. Noise, circuit, version and wrapper checks

Noisy locations are sampled independently. At a CNOT, with probability `p`
the ideal gate is followed by a uniform choice among the 15 nonidentity
ordered two-qubit Paulis. At a listed idle, probability `p` selects X/Y/Z
uniformly. A noisy preparation creates the orthogonal state with probability
`p`; a noisy measurement flips its bit with probability `p`. Both CSS decoders
see the same joint Pauli sample. No SI1000 parameters or BB8 priors enter this
benchmark. For example the probability of both CNOT endpoint bits flipping
in one projected sector is `4p/15`, not the product of endpoint marginals.
The released schedule has eight rounds and seven CNOT layers per cycle;
the measured syndrome history uses adjacent differences through both closing
cycles. A last noisy Z reset can affect the first closing measurement, so
the second closing cycle is operationally relevant. The supplement describes
an ideal final syndrome; the implementation's extra closing history rows
are retained and documented. See the [noise and decoder audit](noise_decoder/README.md).

The [independent structural audit](circuit/README.md) verified both `36×72`
CSS check matrices, rank 30 each, commutation, weight-six checks, weight-three
columns, 12 paired logicals, schedule, ideal output, and deterministic fault
cases. The final setup dimensions are `288×2269` for X errors and `288×2233`
for Z, with 12 extra logical rows in each augmented matrix. The independent
static distance certificate is **6**; six-fault witnesses certify a circuit
distance **upper bound** of 6, without an exhaustive circuit lower-bound
search. Eight forced correction checks passed in the cached primary setup.

The [replay environment](environment/README.md) uses isolated CPython 3.12.14,
`ldpc==0.1.53`, `bposd==1.6`, NumPy 1.26.4, SciPy 1.12.0 and a wheel-hash lock.
The local legacy API exposes `osdw_decoding`. A deterministic zero-after-
nonzero syndrome probe vetoed substitution of modern `ldpc==2.4.1`, which
left a stale correction property on that probe. The legacy wheel is a
reproducible local choice, not a recovered historical build.

The official checkout remained unchanged. The **execution wrapper** selects
BB72, `p` and six noisy cycles in memory, supplies only the matching offline
setup, seeds distinct NumPy MT19937 streams, observes the original ordered
`P`/`Z`/`X` outcomes, and replaces author logging/result-file I/O with sealed
chunks. It retains the original sampler, constructors, BP fallback to OSD,
prior calculation, Z-first short-circuit, and block failure decision. A Z
failure leaves the X decision unobserved. BP nonconvergence does not alone
count as a logical failure. Fresh decoders per chunk and registered chunk
boundaries give reproducible local streams, not the authors' streams.

## 3. Production counts, confidence intervals and exact scope

A **1,000-trial diagnostic pilot** at `.003` observed 29 failures and measured
65.1 s cold setup and 98.5 s sampling. Its interrupted replay and its shots
remain separate. A held-out readback executed 16 new trials twice with fresh
decoders, matching circuit digests and labels; it was also excluded. The
[prospective design](production_design.json) and [sealed production registration](production/registration.json)
fixed all three sample counts and seeds before production. No adaptive top-up
or favorable-point filtering was used.

| Physical `p` | Failures / trials | Block failure `q` | Local `p_L` [95% exact CI] | Fig. 3a digitized `p_L` [coordinate range] | Registered conclusion |
|---:|---:|---:|---|---|---|
| **0.003** primary | **536 / 18,400** | 0.02913043 | **0.00491507** [0.00450851, 0.00534820] | 0.005575815 [0.00539707, 0.00576048] | **Inconclusive** |
| 0.004 | **450 / 5,000** | 0.09000000 | **0.01559556** [0.01419581, 0.01709295] | 0.014638987 [0.01416970, 0.01512381] | **Graph-coordinate consistent** |
| 0.005 | **526 / 2,400** | 0.21916667 | **0.04039377** [0.03706203, 0.04392791] | 0.032839819 [0.03178707, 0.03392744] | **Inconclusive** |

The 95% equal-tailed Clopper–Pearson interval is formed on the block count,
then transformed at both endpoints. All observed relative wider sides are
≤15% (8.81%, 9.60%, 8.75%). The published coordinates come from vector diamonds,
not from the fitted curve. Dividing the local interval by the graph ordinate
range gives conditional ratio intervals **[0.7827, 0.9909]**, **[0.9386, 1.2063]**,
and **[1.0924, 1.3819]**. The prescribed practical ratio band is `[0.80,1.25]`.
Only the second interval is wholly inside; the others extend across a boundary,
so neither demonstrates a discrepancy under that rule. The local intervals lie
below the digitized range at `.003` and above it at `.005`. These differences
are not explained by graph-read precision alone. Original sampling uncertainty
and stopping details are not available to test an exact-count discrepancy or
equivalence; historical decoder or release differences and sampling variability
cannot be separated. See the [production discrepancy audit](noise_decoder/PRODUCTION_DISCREPANCY.md).

![Published versus reproduced BB72 logical failure](statistics/production/comparison.png)

- **Figure A:** [point comparison PDF](statistics/production/comparison.pdf), including separate graph-coordinate and local sampling uncertainties.
- **Figure B:** [relative discrepancy PDF](statistics/production/discrepancy.pdf) and [PNG](statistics/production/discrepancy.png).
- **Figure C:** [measured runtime PDF](statistics/production/runtime.pdf) and [PNG](statistics/production/runtime.png).
- **Data:** [statistics and reproducibility](statistics/production/README.md), [CSV](statistics/production/summary.csv), [raw production ledger](production/README.md).

## 4. Compute and independent execution verdict

The supervised run used at most four workers pinned to distinct physical
cores, one numerical thread each and a 4 GiB address-space cap. It completed
in **1296.240 s elapsed** (21.60 min) and conservatively charged **5623.755
allocated worker-seconds**, below the 1900 s and 6800 worker-s caps. Cold
setup timings for the three points were 74.41, 61.26 and 61.05 s. Unique
online worker times were 1955.07, 1255.16 and 1403.14 s respectively. Peak
recorded RSS was 697,424 KiB for setup and 77,076 KiB among reaped online jobs.
The matching **three 40-shot replays** were excluded from the totals. There
are **1,512 unique failures**, **132 complete nonoverlapping shards** and
**135 verified online/replay exits**. No production trial was discarded.

The initial controller interruption left three **setup-only supervisor exit
receipts missing**. Their grants, cache bytes, completed worker publications
and logs verified, no setup was repeated, and the controller charged each
entire 300 s reservation. All online sampling exits are present. The
[independent production audit](audit/PRODUCTION.md#final-independent-adjudication--november-24-2026)
therefore records a **conditional execution pass**, an **inconclusive primary
scientific comparison**, a **graph-coordinate pass at the preregistered
secondary `.004`**, and **formal paper-count equivalence not run**.

## 5. Proposal and next step

The original progress check requested reproduction of a published BB
code/circuit benchmark before adding correlations. Its November 6 amendment
removed that as a requirement of the main BB8 physical study. Campaign VI
executes the newly authorized separate benchmark subset: it supplies a
faithful released-protocol run and a pointwise match to one published marker,
with the primary and other secondary outcomes disclosed. This addresses
the original item **at the scope of a completed subset attempt and one
qualified graphical match**. It does not establish an exact historical
replication, a reproduced curve, a threshold, or the order the original
proposal expected. See the [compliance checklist](proposal/CHECKLIST.md) and
[professor-facing methods and results](proposal/PRODUCTION_ANNEX.md).

No part of this BB72 benchmark depends on Dan. The BB8 physical-spacing
question still requires the audited **80/120/160 µm** Maxwell returns,
fixed and separately recalibrated physical runs, comparable EM variation,
and appropriate numerical/interface and risk admission. The
[Campaign V runbook](../BB8_2026-11-24_production-closure/DAN_RUNBOOK.md) remains
the entry point. No electromagnetic job, transmon calibration, or new
physical-spacing claim was made by this benchmark.

## 6. Portable verification

**721 integrated tests passed** (216.88 s). Execute from the repository root:

```bash
python3 scripts/verify_bravyi_campaign.py
```

The [export manifest](EXPORT_MANIFEST.json) seals this package, and the
[execution ledger](execution_ledger.json) records all nine workstreams.
The verifier checks the frozen production, local statistics, upstream hashes
if the clone is present, and the local paper if supplied. The published PDF
and upstream clone remain external inputs identified by their digests. Offline
pickle caches are machine-local and not needed for portable counts. The
[environment](environment/README.md) and [production ledger](production/README.md)
give exact source replay and status instructions. Any fresh reproduction
requires a separate registered output directory and streams.
