# Campaign VII · E7R correlation contrast and fixed-cohort power

**Disposition: the archived E7R sample did not resolve a correlation contrast.**
At the archived exact-model alternatives and using the original simultaneous
interval rule, 90% power needs about **9.56 million–1.09 billion shots per arm
in X** and **4.13–4.40 million per arm in Z** for full minus matched, depending
on the declared leakage response. These numbers describe hypothetical repeats
of the finite-model experiment. The original cohort remains 50,000 shots per
arm. This read-only analysis generated no shots.

![Archived full-minus-matched contrasts and per-arm power estimates for every X/Z leakage-response context](e7r_contrasts_and_power.png)

## Corrected archive and confidence family

The source is the [corrected E7R export](../../E7R_2026-11-10_record-aligned-pilot/EXPORT_MANIFEST.json):
the earlier reference-wire mismatch was repaired by semantic record-index
alignment before the scientific cohort ([correction note](../../E7R_2026-11-10_record-aligned-pilot/record_correction_note.md)).
The script verifies the compact exports by SHA-256 and aggregates their
[incremental counts](../../E7R_2026-11-10_record-aligned-pilot/sampling_counts.csv).
The two repeats each contribute 2,500 + 22,500 shots to every arm, with 208
distinct archived stage/repeat seeds. Total: **2,600,000 shots, 210,118 failures,
5,917 flagged shots, zero discards**. A failure means either of the two
decoded logical bits is wrong, with flags retained and the same flag-unaware
BP+OSD decoder in each arm. Pilot admission records and separate E7C diagnostic
shots are excluded. This aggregation starts from sealed count rows; the
[prior independent audit](../../BB8_2026-11-24_pre-em-campaign/audit/README.md)
already replayed the underlying raw shot records.

The [E7 protocol](../../../PART_7_COHERENT_FLAG_PILOT.md#fixed-sampling-loop-and-uncertainty)
and [historical exporter](../../../../scripts/export_e7_pilot.py) specify the
family: **12 contexts × 4 physical/control arms + 2 bases × 2 baselines = 52
binomial proportions**. `ideal_window` and `native_stim` are both in the 52;
the ideal baseline is shared by the ratios in a given memory basis. The four
physical/control arms are full, its matched independent control, no-parasitic,
and its own matched independent control. No leakage-response hypotheses are
pooled. The nominal family error is $\alpha_F=0.05=1/20$, so the two-sided
component error is $\alpha_c=0.05/52=1/1040$, and each component tail uses
$t=\alpha_c/2=1/2080$ (about `0.00048076923`). Bonferroni sums the 52 failure
probabilities to at most 0.05; it does not require independence for coverage.
This is a conservative 95% simultaneous guarantee, not an assertion that the
actual family noncoverage is exactly 0.05.

For $k$ failures in $N$ shots, invert the binomial tails
$\Pr_L(K\ge k)=t$, $\Pr_U(K\le k)=t$. Equivalently the interior
Clopper–Pearson (CP) endpoints are beta quantiles
$B^{-1}(t;k,N-k+1)$ and $B^{-1}(1-t;k+1,N-k)$, with $L=0$ at $k=0$
and $U=1$ at $k=N$. Reference for the inversion: the
[NIST/SEMATECH *e-Handbook of Statistical Methods*, §7.2.4.1](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm)
(“Exact Intervals”); original method: [Clopper & Pearson, *Biometrika* 26 (1934), 404–413](https://doi.org/10.1093/biomet/26.4.404).
Project the simultaneous rectangle to $p_A-p_B$: $[L_A-U_B,U_A-L_B]$.
For a general signed contrast, use lower endpoints for positive coefficients
and upper endpoints for negative coefficients to get the lower bound, and
reverse them for the upper bound. The same rectangle covers shared-baseline
ratios; there is no new multiplicity divisor for contrast count or tail count
beyond the split already shown.

Readback reproduces [52 component bands](archived_arms.csv),
[48 difference bands](archived_differences.csv) and all 48 archived ratio bands.
**Every difference contains zero**; every ratio contains one. All 52 archived
exact-model probabilities are within their component bands. The historical
[nominal-risk figure](../../../final/BB8_FINAL_2026-11-10/REPORT.md#6-primary-decoded-risk-and-uncertainty-results)
is [rebuilt here](nominal_risk.png) using the same dark/fair-bit rows. Its bars
are **pointwise Wilson 95%** intervals for individual probabilities. The
figure at the top instead shows the **simultaneous CP contrast** and the
hypothetical power budgets.

## Magnitude in the real rows

Here $\Delta=p_\mathrm{full}-p_\mathrm{matched\,full}$, on the decoded
block-failure probability scale. The matched control preserves the flagged
pair marginals at the insertion for the actual preparation. The no-parasitic
Hamiltonian arm is a different process with different marginals and can retain
correlations of its own. For example, in Z/dark/0.5 the archived exact
full-minus-no-parasitic difference is **+0.000943605**, whereas full-minus-matched
is **−0.001131874**. A negative matched contrast does not imply that adding the
cross-pair couplings improves total logical risk.

| Context | Full / matched failures (each of 50,000) | Sampled Δ (pp) | Simultaneous 95% CI (pp) | Exact-model Δ (pp) | Exact-model change vs matched |
|---|---:|---:|---:|---:|---:|
| X / dark / 0 | 4071 / 4147 | −0.152 | [−0.9650, +0.6610] | +0.07445 | +0.919% |
| X / dark / 0.5 | 4082 / 4158 | −0.152 | [−0.9660, +0.6620] | +0.04987 | +0.613% |
| Z / dark / 0.5 | 4107 / 4055 | +0.104 | [−0.7065, +0.9145] | −0.11319 | −1.386% |

`pp` denotes percentage points (100 × probability difference). At 50,000
the contrast half-width is about **0.81 pp**, roughly **16×** the exact effect
in X/dark/0.5 and **7.2×** in Z/dark/0.5. Both sampled signs reverse the exact
model sign in these two rows. Across all six contexts per basis the nominal
model gives X $\Delta=+7.0283\times10^{-5}$ to $+7.4446\times10^{-4}$
and Z $\Delta=-1.1319\times10^{-3}$ to $-1.0962\times10^{-3}$.
The sampled signs provide no simultaneous evidence of correlation; intervals
including zero also do not establish equality. Four of the six X magnitudes
are below the separate `4e-4` working contrast floor. The size estimates below
target *sign exclusion*, not the floor, the 20% numerical rule, or any hardware
sign criterion under alternative representations or leakage responses.

## Fixed-N power under the original analysis

Plan equal **new-cohort** sizes $N$ per arm: two independent binomial
counts with fixed failure probabilities $p_\mathrm{full},p_\mathrm{matched}$
set to the archived finite-model rates, independent shots within arm,
unchanged frozen decoder/continuation, unchanged 52-component allocation,
and no optional stopping. Power is the probability the **same two-sided
projected band** excludes zero **with the true sign**, under that alternative.
The exact sign orders the alternative for calculation; the confidence rule
remains two-sided. A target is for one predeclared contrast unless stated
otherwise, not a probability of familywise resolution. The analysis is not a
retrospective significance test and does not use the noisy sampled differences
as the assumed effects.

**Deterministic evaluation.** Write $a,b$ for the higher- and lower-risk
arms under the alternative. For each lower-risk count $j$, find the smallest
$i_*(j)$ with $L(i_*)>U(j)$. Sum
$\sum_j\Pr_b(K=j)\Pr_a(K\ge i_*(j))$; independence is required for this
factorization. Strict inequality leaves a zero-touch unresolved. The code
uses monotone CP endpoints and binomial survival functions, retaining a
central binomial count range for each arm. The omitted probability is bounded
by the sum of the recorded binomial tail masses (at most about `4e-13` per
direction, apart from floating-point error). It also calculates the probability
of wrong-direction exclusion at 50,000 by swapping the arms. There are no
power-simulation seeds or synthetic records. The tests independently invert
binomial tails and exhaustively enumerate a small-N product distribution to
validate the threshold summation, including truncation and boundary cases.

**Choosing sizes.** Let $s_i=\sqrt{p_i(1-p_i)}$,
$z_c=\Phi^{-1}(1-1/2080)=3.301545$. First-order planning uses the *sum*
of separate component half-widths, $z_c(s_a+s_b)/\sqrt N$. The independent
estimator has SD $\sqrt{s_a^2+s_b^2}/\sqrt N$. This gives the seed

$$
N_{\rm seed}(\gamma)=
 \left(\frac{z_c(s_a+s_b)+\Phi^{-1}(\gamma)\sqrt{s_a^2+s_b^2}}
 {|\Delta|}\right)^2.
$$

Round up on a three-significant-digit sizing grid and increase by a grid step
if necessary until the binomial sum reaches the target; these are checked
planning budgets, not least integers over the discrete coverage function.
Merely putting the true difference at the estimated band edge ($\gamma=.5$)
is not a high-power design. For X/dark/0.5 and Z/dark/0.5 this width-only
approximation gives 13.14M and 2.54M per arm; 90% power takes 21.4M and 4.13M.
This calculation does not replace the E7R rectangle with a direct z test on
the difference or reduce multiplicity to the displayed rows.

| Basis | Bridge | Leaked-one probability | Exact Δ (pp) | 80% N/arm (M) | 90% N/arm (M) |
|---|---|---:|---:|---:|---:|
| X | dark | 0 | +0.07445 | 8.20 | 9.56 |
| X | dark | 0.5 | +0.04987 | 18.4 | 21.4 |
| X | dark | 1 | +0.02530 | 71.3 | 83.1 |
| X | randomize | 0 | +0.02054 | 109 | 127 |
| X | randomize | 0.5 | +0.01378 | 242 | 282 |
| X | randomize | 1 | +0.00703 | 931 | 1,090 |
| Z | dark | 0 | −0.11319 | 3.54 | 4.13 |
| Z | dark | 0.5 | −0.11319 | 3.54 | 4.13 |
| Z | dark | 1 | −0.11318 | 3.54 | 4.13 |
| Z | randomize | 0 | −0.10962 | 3.77 | 4.40 |
| Z | randomize | 0.5 | −0.10962 | 3.77 | 4.40 |
| Z | randomize | 1 | −0.10962 | 3.77 | 4.40 |

[Machine-readable sizes, exact rates, and evaluated probabilities](e7r_fixed_n.csv).
Two arms cost $2N$ shots per context (42.8M X and 8.26M Z for dark/0.5 at
90%). At the archived 50,000, correct-sign power is **0.00056%** in X/dark/0.5
and **0.00285%** in Z/dark/0.5; across all twelve rows it is about
**0.00017%–0.00285%**. If all 52 original arms were assigned the same horizon
of 1.09B, the total would be **56.68B** shots. The twelve selected contrasts
have disjoint streams, so under full independence across arms their joint
correct-sign power at that common horizon is the product, about **90.24%**.
This is an illustration for those twelve contrasts, not a guarantee for all
48 registered differences or a proposed run. The approximate $1/\Delta^2$
scaling also means that halving the assumed magnitude at similar rates
quadruples the required size; model uncertainty is not a sampling error bar.

## Genuine decoder pairing and physical-arm bounds

**E8V pairs decoder decisions on the same existing shots.** Its estimand is
$p_\mathrm{LSD}-p_\mathrm{OSD}$ within a fixed process arm. If $n_+$ is
LSD-only wrong and $n_-$ is OSD-only wrong, the estimate is
$(n_+-n_-)/N$. Apply CP to the two discordant-category probabilities
of each of 52 arms with component $\alpha=0.05/104=1/2080$ (tail
$1/4160$), then subtract. The categories within a pair need not be
independent. In [actual E8V rows](e8v_paired_readback.csv) for dark/0.5/full:

| Basis | Both correct | LSD-only wrong | OSD-only wrong | Both wrong | Discordance | Paired Δ and simultaneous 95% CI (pp) |
|---|---:|---:|---:|---:|---:|---:|
| X | 45,596 | 322 | 322 | 3,760 | 1.288% | 0.000 [−0.252, +0.252] |
| Z | 45,559 | 334 | 302 | 3,805 | 1.272% | +0.064 [−0.186, +0.314] |

All 52 paired bands contain zero; the [archived Holm-adjusted McNemar
analysis](../../../reviews/NAVNIL_E8_DECODERS_2026-11-10/README.md#paired-analysis-and-uncertainty)
rejects none. On those same two full contexts the [exact E8V grid](../../E8V_2026-11-10_reachable-decoder-comparison/exact_decoder_grid.csv)
gives decoder contrasts of −1.42e-5 and −4.46e-6 in probability units. Those
are different estimands from failure differences between physical processes at
fixed BP+OSD. A narrower E8V interval does not transfer to a physical contrast.

**E7R physical arms are independently sampled.** No joint failure counts were
observed across full and matched; row order, repeat labels or post-hoc shared
seeds cannot identify a valid variance-reducing coupling. A future paired
simulation would need a prospectively specified joint generator, verified
marginal record laws (including leakage and noise) and independent pairs across
trials. For any such hypothetical coupling of Bernoulli failures $A,B$, with
marginal probabilities $p,q$ and discordance $d=\Pr(A\ne B)$, the sharp
Fréchet bounds and variance are

$$
|p-q|\le d\le \min(p+q,2-p-q),\qquad
\operatorname{Var}(\overline{A-B})=[d-(p-q)^2]/N.
$$

These follow from $d=p+q-2\Pr(A=B=1)$, with the overlap between
$\max(0,p+q-1)$ and $\min(p,q)$. In dark/0.5 the X range for $d$
is `[0.000499, 0.163145]`, and the Z range `[0.001132, 0.162214]`. The
independence comparator $p+q-2pq$ is about `0.14984` and `0.14906`,
respectively. The attainable statistical variance ranges are approximately
`[0.0033, 1.089]` and `[0.0076, 1.088]` times the independent variance. Those
are bounds on variance for fixed margins, not bounds on CP sample sizes.

To show the size of the assumption, at the **mathematical best-overlap**
endpoint one direction of discordance has probability zero. Inserting the
other direction's binomial count and the zero count into the 104-component
rule above, the strict CP decision in these examples needs at least **21**
discordances. It would have **91.18%** power at **55,000 pairs** in X/dark/0.5
and **93.45%** at **25,000 pairs** in Z/dark/0.5 (via `nested_coupling_power`).
This describes a hypothetical nested Bernoulli law only; it gives neither
observed covariance nor a feasible coupling of the full circuit records. No
physical pair was formed or used for the independent power calculation.

## Why exact finite-model risk is primary here

The frozen BB [[8,2,2]] single-window experiment has only 16 detector bits and
two raw logical bits. Conditional on a flagged core state, the original
record-aligned Clifford continuation and categorical Pauli noise give an exact
finite joint law by XOR/Walsh processing of the $2^{18}$ detector/logical
cells. The exhaustive frozen decoder turns each cell into a failure indicator;
contracting its pulled-back effects with the **subnormalized** core states
over all 16 flag sectors produces the model's decoded risk,
$p=\sum_f\operatorname{Tr}(F_f\rho_f)$. This is deterministic and retains
coherence at insertion, the registered readout/reset continuation and all
leakage weight. The [E7C closure audit](../../../E7_CLOSURE_AUDIT.md) and
[E8V support check](../../E8V_2026-11-10_reachable-decoder-comparison/decoder_domain_note.md)
validate the record alignment and decoder-domain handling; the
[pre-EM audit](../../BB8_2026-11-24_pre-em-campaign/audit/README.md) independently
recovered the native support and frozen effects. Agent 10 reads the archived
exact rates rather than redoing that physics, and uses them as planning
alternatives and conditional computational results, not as measurements.

For this finite model, spending millions of additional same-model shots would
estimate a computable expectation less precisely. The existing Monte Carlo is
useful as an independent sampler/interface check and for communicating sampling
resolution. More shots cannot constrain numerical truncation, the representation
and readout hypotheses, device calibration, or the missing EM/spacing mapping.
Exact here means no Monte Carlo uncertainty for the declared finite model,
not exact knowledge of a device. Preserve the unresolved archived sampling
verdict alongside those conditional calculations.

## Reproduce

From the repository root, with the approved environment:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  /home/aguilw/quantum-metal/.venv/bin/python scripts/bb8_vii_power.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  /home/aguilw/quantum-metal/.venv/bin/python -m pytest -q tests/test_bb8_vii_power.py
```

The script writes only the derived tables, figures and [readback receipt](readback.json)
in this directory (or `--output`); archive bytes are unmodified. The receipt
records source commits, export seals, tools and shot totals. The deterministic
rebuild took about 65 s and 147 MiB peak RSS here; it launched no sampling,
physics propagation, or decoder rebuild.
