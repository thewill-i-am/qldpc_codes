# Geometry-informed coherent noise and conditional logical risk in BB [[8,2,2]]

**William Aguilar Calvo and Dan Fiumara · ECSE 6969**  
**Part 9 evidence synthesis · evidence cutoff: E8V_2026-11-10**

## Abstract

We construct a traceable conditional chain from an owner-accepted nominal
four-island electrostatic matrix to multilevel charge-Hamiltonian dynamics,
coherence/leakage-aware circuit integration and decoded BB8 logical risk. The
software reference is the reduced **BB [[8,2,2]]**, exactly equivalent to a
2×2 toric realization, with eight data carriers, eight check ancillas, three
syndrome rounds, SI1000 p=0.001 and frozen baseline BP+OSD. A local physical
motif covers X0--D4 and X1--D5, not an entire fabricated processor.

All {{main_shots}} main records across {{main_arms}} arms are retained, including
leakage. Conditional finite-reference baseline risk is {{baseline_x_pct}}%
in X memory and {{baseline_z_pct}}% in Z memory. At nominal cross-pair strength,
the full process ranges over {{nominal_x_envelope_pct}}% and
{{nominal_z_envelope_pct}}%, respectively, across six declared leakage-response
hypotheses. The five-point fixed-control coefficient grid has per-curve
zero-coupling ratios {{coefficient_ratio_range}} and no admitted factor-two
point. BP+LSD has no paired simultaneous-interval advantage in any of
{{paired_arms}} arms. These are conditional model results: neither a calibrated
device risk nor a unique safe spacing is inferred.

## 1. Research question and study boundary

How do geometry-informed cross-pair interactions affect a BB8 memory under a
fixed code, schedule and decoder, relative to a matched-independent process?
The desired engineering endpoint is a spacing interpretation, but the current
evidence supports a local conditional model and a coefficient-risk study.

The owner's scope amendment removes larger-code reproduction as a requirement.
No generalization beyond BB8 is asserted. The complete circuit has sixteen
qubits; only four transmons receive detailed multilevel physical propagation.
All other slots remain an explicitly specified ideal-circuit/noise interface.
The primary result is X memory; Z memory is a separate validation context.

## 2. Nominal geometry and accepted electrostatic input

The selected architecture is a grounded, unloaded flux-tunable transmon motif
with direct capacitive intended interactions. Its geometry is a new hypothesis
derived from a reviewed cross template, not a measured device copied from a
database. The final nominal stack uses silicon, a 2.2 µm generic-glass cover
and a physical top ground. Readout/control capacitive loading and total
junction capacitance are explicitly zero in this approximation.

The accepted matrix has node order `[X0,D4,X1,D5]`, corresponding to Stim
`[8,4,9,5]`. It is an energy-derived signed Maxwell matrix in farads. The
off-diagonal circuit mutual capacitance is **-Cij**, and the complete matrix is
retained. Its accepted numerical mesh is h={{em_mesh_um}} µm, field order
{{em_field_order}}, at nominal geometric pair spacing
{{nominal_spacing_um}} µm. **Mesh length is not device spacing.**

![Nominal off-diagonal capacitances](figures/nominal_capacitances.png)

The owner selected this solution as the final nominal input. That decision
does not retrospectively pass historical G4 mesh/order/domain convergence
checks. It also does not establish hardware calibration, distributed-mode
closure, readout loading or a physical full-chip Hamiltonian.

Sources: [accepted matrix]({{repo}}/data/em/bb8_glass_h2_p3_final.json),
[owner acceptance]({{repo}}/docs/experiments/GF_2026-11-07_h2-p3-rs02/owner_acceptance.json),
[hardware contract]({{repo}}/docs/HARDWARE_CONTRACT.md).

## 3. Physical Hamiltonian, controls and numerical evidence

The retained model is

```text
H(t) = (2e)^2/2 n^T C_node^-1 n - sum_i EJ_i(Phi_i) cos(phi_i) + H_drive(t)
EJ_i(Phi_i) = EJmax_i cos(pi Phi_i/Phi0),   C_node=C_EM+diag(CJ_total).
```

EJmax/h is fixed at `[24,18,25,19]` GHz and CJ_total=0. Charge cutoff22 and
retained local levels9/11 define the downstream references. Flux-dependent
projected cosine operators, full carriers and all six charge interactions are
retained. No Duffing, rotating-wave or ZZ-only replacement is made. Native CZ
and target rotations implement the intended two-CNOT motif approximately.
Virtual output-frame conventions are frozen; computational return is never
postselected and renormalized to hide leakage.

The selected one-block average target overlap is {{gate_overlap_pct}}%, with
average final leakage {{gate_average_leak_pct}}% and worst-input leakage
{{gate_worst_leak_pct}}%, over {{motif_duration_ns}} ns. The original aspirations
of overlap >=99% and average/worst leakage <=0.1% remain unmet. Numerical
parameter fitting is not measured hardware calibration.

Repeated full-state evolution shows population return and rejects absorbing
computational-only and stationary one-pass reductions. The same physical state,
absolute carrier origin and accumulated frames are carried between repeated
motifs. These are motifs, not complete physical syndrome rounds. Finite step/
retained-level comparisons pass their working tolerances; they are comparative
evidence, not interval-certified continuum or hardware error bars.

Source: [coherent-memory study]({{repo}}/docs/experiments/ML_2026-11-09_coherent-memory-loop/note.md).

## 4. Reduction and correctly positioned circuit integration

Only the first-layer local CX edges **8->4 and 9->5** are replaced by the
physical process. The other three interaction layers precede the real ancilla
measurement. Resets and preparation remain at the actual next-round boundary;
all SI1000 channels and record indices remain fixed, exactly once.

A canonical unitary coordinate completion maps the shared dressed input
embedding into logical binary coordinates, with the frozen output-frame
convention. This is a logical-interface/readout hypothesis, **not** a physical
undressing pulse or calibrated isolated-level leakage classifier. Local flags
refer to that completed coordinate frame.

Outside the four-mode block, two predeclared ideal CNOT extensions are retained:
`dark` skips an interaction involving a leaked participant; `randomize` fully
depolarizes its live partner if exactly one is leaked. Leaked measurements
assign one with probability 0/.5/1 before the original measurement-bit noise.
Neither hypothesis is selected as hardware truth. Data flags persist, and an
ancilla flag clears only at its actual reset.

The local-flag process preserves computational coherence within each sector.
Its validity is the block-diagonal continuation/readout algebra. Population-only
and stronger full-state claims remain rejected: removing inter-sector
coherence has a trace-distance lower-bound witness up to
{{coherence_lower_bound}}. A passing endpoint algebra does not authorize later
Hamiltonian reuse that could turn omitted coherence into a signal.

### Corrections that remain part of the evidence chain

An independent E7 gate caught cross-sector record queries using internal wire
IDs from the no-leak sector. Leaked measurements allocate extra wires. Semantic
measurement-index mapping corrects detector/CQ predictions; original E6W2
quantitative record tables are superseded, not rewritten. Physical Choi and
pair-marginal artifacts are unchanged. All sixteen sectors are subsequently
stress-tested at unit weight, including arbitrary coherent states and wire
renaming, so rare probabilities cannot hide that regression.

Source: [semantic correction]({{repo}}/docs/E7_RECORD_ALIGNMENT_RECOVERY.md),
[closure audit]({{repo}}/docs/experiments/E7C_2026-11-10_closure-audit/note.md).

## 5. Controls and exact decoded-risk evaluation

For the actual product prefix sigma1 tensor sigma2, derive linear CPTP pair
channels by fixing the other pair's input and tracing its output. Their product
matches complete flagged pair output states at insertion. This is not a state
replacement channel, universal nonsignalling assumption or equality of final
detector singles after subsequent interactions. The no-parasitic Hamiltonian
arm is separate and can retain correlations from shared preparation/coordinates.

The coherent sampler reduces commuting deferred raw-record observables to
uniform environment bits and joint Born probabilities on at most four live
core qubits. Only the declared Pauli noise is sampled as Pauli errors; the
physical process is **not Pauli-twirled**. All 32 records enter the original
measurement-to-detector/logical converter.

An independent XOR-noise/Walsh transform over all 2^18 detector/logical cells
and the exhaustive fixed decoder decision function produces a positive
decoded-failure POVM for each sector. Expectations are exact **conditional on
the propagated finite process and declared continuation**; physical integration
and modeling uncertainty remain. Every leakage sector is included.

## 6. Primary decoded-risk and uncertainty results

The primary event is any of the two decoded logical observables wrong. The
frozen baseline BP+OSD is flag-unaware and uses the original SI1000 DEM/priors,
product-sum BP, 80 iterations and OSD_0. The original {{main_shots}}-record
cohort has {{main_arms}} arms x {{shots_per_arm}} shots, two repeat streams and
zero discarded shots. Pilot and later diagnostic shots are separate.

![Representative exact rates and per-arm Monte Carlo intervals](figures/nominal_risk.png)

Per-arm Wilson95 and conservative simultaneous exact-binomial component
bands are reported separately. Shared-baseline ratios use those simultaneous
bands. Monte Carlo correlation differences remain unresolved at this fixed
cohort size; sampling signs are not substituted for exact model expectations.
The point values in the generated tables do not remove physical-model
uncertainty or supply a measured device prediction.

Sources: [E7 counts]({{repo}}/docs/experiments/E7R_2026-11-10_record-aligned-pilot/logical_rates.csv),
[comparisons]({{repo}}/docs/experiments/E7R_2026-11-10_record-aligned-pilot/comparisons.csv).

## 7. Fixed-control coefficient grid

For a=0/.25/.5/.75/1, scale only four cross-pair charge coefficients:

```text
H_a(t)=H_no_parasitic(t)+a[H_full(t)-H_no_parasitic(t)].
```

Local modes, diagonal charging energies, intended couplings, EJ, input
embedding, waveforms, carriers, frames, SI1000 schedule and decoder stay fixed.
Nine new full-H references at three interior scales and three numerical
settings supplement six reused endpoint configurations. Operational matched
controls are rederived at every process/preparation.

![Conditional coefficient-risk grid](figures/coupling_risk.png)

All {{grid_numerical_checks}} numerical checks pass. Largest time and retained-
level decoded-risk variations are {{grid_time_variation}} and
{{grid_basis_variation}}, versus 2e-4. Per-curve ratios to their respective
physical zero-coefficient counterparts span {{coefficient_ratio_range}}.
There is **no factor-two point among the registered scales**. No crossing
between points or outside [0,1] is inferred. {{resolved_contrasts}}/120 contrasts
meet the declared floor/working relative rule; {{subfloor_contrasts}} remain
sub-floor, including zero contrasts.

The physical zero endpoint is not the ideal SI1000 baseline, and the matched
curve has its own matched zero counterpart. Rates are not generally monotonic
or affine in a Hamiltonian coefficient. The software convex-channel mixture
law verified during E7 closure is a different statement and must not be used
to replace propagation at new coupling strengths.

Source: [E8 grid]({{repo}}/docs/experiments/E8A_2026-11-10_fixed-control-coupling/logical_risk_grid.csv).

## 8. Frozen BP+LSD secondary comparison

The secondary decoder uses the original LSD_0 constructor with the same
baseline priors and flag-unaware information. Both algorithms classify the
same {{main_shots}} records; this is paired data, not two independent samples.
Simultaneous95 paired differences use exact discordant-category bounds;
McNemar tests are Holm-adjusted over {{paired_arms}} arms.

![Representative paired differences with simultaneous intervals](figures/paired_decoders.png)

All {{paired_arms}} paired intervals include zero and {{holm_rejections}} tests
reject after Holm adjustment. Exact reference-grid LSD-minus-OSD differences
range over {{decoder_exact_difference_range}}, below the declared contrast
floor. Decisions are not identical: {{decision_differences_x}} X-memory and
{{decision_differences_z}} Z-memory supported detector words differ. There is
no demonstrated statistical superiority or universal decoder ordering. Both
methods share a baseline-model mismatch; no oracle physical prior is supplied.

The converter and DEM have rank15 support: {{reachable_syndromes}} valid
sixteen-bit words. Native LSD is called only there, without removing any of the
sixteen detectors or filtering any record. An initial invalid-input attempt is
retained. Undefined off-support native predictions are sentinel-marked and a
separate Fourier completion is certified unobservable. This is input-domain
validation, not an improvement obtained by changing the decoder.

Source: [paired counts]({{repo}}/docs/experiments/E8V_2026-11-10_reachable-decoder-comparison/paired_counts.csv),
[domain certificate]({{repo}}/docs/experiments/E8V_2026-11-10_reachable-decoder-comparison/decoder_domain_note.md).

## 9. Spacing assessment

The audited geometry set has separations {{geometry_spacings_um}} µm, but these
polygon/mesh checks do not provide corresponding accepted EM matrices for the
current glass stack. The current data/em registry contains
{{accepted_em_count}} accepted nominal matrix at {{nominal_spacing_um}} µm.
Historical mesh/order/boundary variations are not spacing samples.

Therefore **no validated C(distance) relation, pL(distance), unique safe
spacing or spatial factor-two threshold is reported**. The coefficient a is
dimensionless and is not assigned a distance; a=0 is not asserted to represent
an infinite physical separation. Nonmonotonic risk also blocks an unsupported
inverse map. The machine-readable spacing assessment has safe_spacing_um=null.

A future spacing study would need matched-stack geometry-dependent extraction,
downstream-relevant numerical accuracy, intended-function validation and the
same explicit preparation/readout/decoder comparison policy. These are missing
inputs, not simulations executed by this report. The owner's accepted final
nominal matrix remains unchanged; no additional EM campaign is launched.

See [spacing evidence and decision](SPACING_ASSESSMENT.md).

## 10. Conclusions and limitations

The demonstrated contribution is a reproducible conditional local-model chain
with coherent leakage-aware record integration, operational matched controls,
exact finite-reference decoded-risk expectations and independently audited
Monte Carlo/paired statistics. Numerical convergence evidence, statistical
intervals and model-hypothesis envelopes are different quantities.

The major limits are the unloaded four-mode geometry, CJ=0 and EJ hypotheses,
unvalidated hardware readout/codec and leaked-input gate response, absence of
a physical-duration T1/Tphi model, one tested insertion rather than all edges/
rounds, known full-state/repeated-input failures and missing geometry-coupling
transfer. Scoped software/numerical gates pass; historical failures and open
physical gates are preserved. No unique unconditional chip risk, universal safe
spacing or larger-code result is claimed.

The [claim ledger](claim_ledger.csv), [source inventory](SOURCE_INVENTORY.json)
and [reproducibility guide](REPRODUCIBILITY.md) connect each result to its
authoritative evidence, including the semantic-record and native-domain
corrections. Report-only reconstruction uses compact versioned evidence;
full raw replay is a separately identified tier.

## Selected sources

1. Barends et al., *Nature* **508**, 500 (2014),
   https://doi.org/10.1038/nature13171 — native direct-capacitive CZ mechanism;
   its measured device/fidelities are not transplanted to this model.
2. Tomita and Svore, *Phys. Rev. A* **90**, 062320 (2014),
   https://doi.org/10.1103/PhysRevA.90.062320 — schedule background, transferred
   through the frozen exact toric relabeling.
3. [Corrected BB8 baseline provenance]({{repo}}/reference/bb8-baseline/PROVENANCE.json)
   and [frozen decoder contract]({{repo}}/reference/bb8-baseline/qualification/decoders.json).
4. [Reviewed public-source revisions]({{repo}}/data/reference_revisions.json)
   and [physical research notes]({{repo}}/docs/E2_RESEARCH_NOTES.md).
5. [Current project plan and authority policy]({{repo}}/PROJECT_PLAN.md).
