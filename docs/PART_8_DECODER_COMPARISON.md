# E8D — Frozen BP+OSD versus BP+LSD comparison

The E8 coefficient grid is checkpointed before this new branch. Project-plan
item 8.5 requires a separate BP+LSD comparison before the final interpretation
stage. Reuse the same E7R 2.6-million-record cohort and all E8 physical processes;
there is no new Hamiltonian, geometry/EM or Monte Carlo campaign.

Use both decoder constructors exactly as saved in the G1 `decoders.json`,
including common product-sum BP/80 iterations/parallel one-thread settings,
OSD_0 versus LSD_0 and the frozen baseline DEM/priors. No flags are extra decoder
inputs, no settings are optimized and the primary results remain unchanged.
Compile/exhaustively tabulate both two-logical-bit decisions for all 65536
detector strings and audit repeated/reordered probes. Structural identity, if
observed, is a result for this particular baseline matrix/configuration, not
universal decoder equivalence.

## Paired empirical comparison

Apply both fixed decision functions to each identical raw measurement record.
Count both-correct, LSD-only-wrong, OSD-only-wrong and both-wrong outcomes. Keep
all leakage shots. The final 52 arms each retain their original 50000 shots and
seeds. New paired confidence statements do not replace primary confidence bands.

For each arm report per-decoder Wilson95 and a conservative simultaneous95
interval for `p_LSD-p_OSD`: exact Clopper-Pearson bands for the two discordant
category probabilities use alpha=.05/(2*52), followed by their difference.
This Bonferroni construction does not assume independent estimates from the
same shots. Report exact McNemar tests, Holm-adjusted across the fixed 52-arm
family, separately from the interval classification. No additional sampling,
optional stopping, reweighting or hypothesis selection is allowed.

## Exact conditional grid

The unchanged coherent/flag kernels define a positive decoded-failure POVM for
each decision table. Compare the endpoint rates with full saved 2^18 joint
distributions, reproduce primary rates within 1e-10, and evaluate both decoders
over all five coupling coefficients, three numerical settings, twelve external
contexts and correlated/matched processes. Secondary time/basis variations must
be <=2e-4. Neither decoder receives a physical-model-aware prior: this measures
algorithm choice under a common baseline-model mismatch, not the separate
benefit of learning the true physical correlated channel.

## Resources and stopping

Two decoder jobs plus twelve context jobs; 14 jobs maximum, 1800 s/job, one
active hour, 256 MiB raw output, two one-thread workers and 8 GiB aggregate limit.
Seal sources and all input hashes prospectively. Stop at fixed completion or a
failed settings/record/numerical/resource gate, retaining every failure or null
comparison. All physical/hardware and spacing limitations remain those of E8A.
