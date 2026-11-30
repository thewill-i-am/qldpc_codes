# BB8 research lecture — oral defense

**Opening answer (about 30 seconds).** We placed a simulated four-transmon process at two first-layer CNOTs in a frozen three-round BB8 memory. We asked two questions: what happens if we turn off the four cross-pair interactions, and what happens if we keep the two prepared pair marginals but make the pairs independent? Those interventions can move decoded failure in opposite directions. The exact results are for the specified finite model. The sampled contrasts are unresolved, and the study does not establish a safe spacing.

Use probability differences or percentage points consistently: `4×10⁻⁴` probability = **0.04 percentage points**. For the frozen matrices, literal directed schedule, record supports, counts and source hierarchy, see [SOURCE_AUDIT.md](SOURCE_AUDIT.md).

## Code, circuit and outcome

**Why call an eight-data-qubit code qLDPC?**

BB8 is the 2×2 periodic toric code in reduced bicycle form. Each of its X and Z matrices has row weight four and column weight two, so each data qubit touches four checks in total. The *family* definition requires row and column weights bounded independently of block length; finite weights in one matrix aren't an asymptotic result. This code is a small testbed, not evidence of good scaling or a threshold. [Constructor and conventions](../../../src/qldpc_study/codes.py) · [frozen matrices](../../../reference/bb8-baseline/qualification/code.json).

**Why eight checks, six independent stabilizers, two logical qubits, and sixteen wires?**

There are four check rows of each type. The product of the four X checks is identity, and likewise for Z; each check matrix has rank three. Subtract six independent constraints from eight data qubits to get two logical qubits. The frozen circuit nevertheless allocates and measures one ancilla per check row, making sixteen circuit wires. The space has distance two: all single-data Pauli faults are detectable, but different single faults can share a syndrome. We do not infer arbitrary one-fault correction or a full circuit-distance proof from the graphlike distance check. [Toric certificate](../../../reference/bb8-baseline/qualification/toric-certificate.json) · [qualification](../../../reference/bb8-baseline/qualification/validation.json).

**Why can Z-memory observable 1 have weight four when the code distance is two?**

Distance is the *minimum* weight among nontrivial logical Paulis. The circuit's frozen Z1 representative is `Z(D0)Z(D1)Z(D4)Z(D7)`, read as `rec[-8] ⊕ rec[-7] ⊕ rec[-4] ⊕ rec[-1]`. Multiply it by the first Z stabilizer to get `Z(D6)Z(D7)` in the same logical class. The raw parities on noisy records need not be identical, so the analysis uses the frozen four-bit parity. In X memory we prepare/read in X and a logical Z component flips the X eigenvalue; in Z memory a logical X component flips the Z eigenvalue. [Z circuit](../../../reference/bb8-baseline/qualification/z_basis_circuit.stim#L90) · [X circuit](../../../reference/bb8-baseline/qualification/primary_circuit.stim#L90).

**Where do 32, 16, 2, 96, and 32,768 come from?**

`32` raw bits = three rounds × eight ancilla reads + eight final data reads. `16` detectors = four first-round, eight round-to-round, four terminal parities from the selected check basis; both check types are still measured every round. `2` logical bits are separate predictions. `96` CX gates = eight disjoint pairs × four layers × three rounds in the frozen circuit. Only round-one layer-one `8→4` and `9→5` are replaced by the joint process. The 16-bit detector word has even parity: XORing all detector bits cancels ancilla records, and the sum of the chosen final check rows is zero. Rank 15 gives `32,768` reachable words. We keep all declared detectors and all genuine records. [Schedule](../../../reference/bb8-baseline/qualification/schedule.json) · [decoder domain](../../experiments/E8V_2026-11-10_reachable-decoder-comparison/decoder_domain_note.md).

**What does a “logical failure” count?**

One failure if either of the two predicted logical flips is wrong on one complete three-round shot; both wrong still counts once. It's a block-level probability for the chosen memory basis, not a per-qubit or per-cycle probability. X is primary, Z is a separate context. The baseline uses SI1000 `p=.001` and flag-unaware product-sum BP+OSD (80 iterations, OSD_0) with fixed original DEM/priors. SI1000 operation-level noise does not imply that detector bits are independent. [Study contract](../../STUDY_CONTRACT.md) · [decoder manifest](../../../reference/bb8-baseline/qualification/decoders.json).

## Model and controls

**What does the 100 µm model actually describe?**

It is the gap between signal-metal edges across the two rows of an unloaded silicon/glass/top-ground four-transmon motif. It is not the 20 µm within-pair intended gap, 520 µm row-center distance or 2 µm near-edge numerical mesh target. The full signed Maxwell matrix obeys `q=CV`; the circuit mutual capacitance is `−Cᵢⱼ`; the charge Hamiltonian uses the *whole matrix inverse*. Extraction/algebra passed and the owner selected this input. The historical convergence gate did not pass, and the h12/p3 alternative is the same layout, with different numerics. [Accepted C and inverse](../../../data/em/bb8_glass_h2_p3_final.json) · [convergence review](../../experiments/GF_2026-11-07_h2-p3-rs02/convergence_review.json).

**If native overlap reached 99.51%, why wasn't the h12 motif qualified?**

The same-column terminal phase adjustment improves native target overlap without changing survival. Mean final leakage (0.11247%) and worst coherent-input leakage (0.38690%) both exceed 0.10%. The largest basis-state loss is only 0.28731%: it misses a coherent superposition with higher loss. If asked to show the calculation, use `M=V†W`; the largest eigenvalue of `I−M†M` is `1−σ_min(M)²`. The independent half-step prefix stops before the settled terminal state, and there is no final basis or crossed holdout. This is a failed numerical design candidate, not device calibration. [Campaign V readback](../../experiments/BB8_2026-11-24_production-closure/audit/final-closeout.md).

**Why not just use a Pauli channel, and what did you use instead?**

The registered uniform-erasure twirl was tested on identical preparations and events with no loss postselection. Its largest local and BB8-context discrepancies were `0.086357` and `0.00978402` (absolute probability), above `0.001`; the registered relative tests also failed. In a separate continuous two-block diagnostic, survival increases by `0.00598490` for a specific normalized input, which an absorbing leak model cannot reproduce. We keep coherent live states inside each flag sector, use all 16 sectors, and apply the declared `dark`/`randomize` leaked-gate and `0/.5/1` leaked-bit rules on the fixed suffix. This is valid for the tested one-window observable algebra; it cannot replace in-flight coherent evolution between blocks or prove that a device implements these flags. [Reduction criteria](../../experiments/BB8_2026-11-24_scientific-closure/compliance/METHODS.md#e6--pauli-error-and-admission-guards) · [coherent memory witnesses](../../experiments/ML_2026-11-09_coherent-memory-loop/note.md).

**What bug was corrected, and did it change the physical channel?**

A leaked measurement can allocate an extra internal wire, so using the no-leak sector's wire IDs addressed the wrong observables in other branches. E7R aligned **measurement index** in each sector instead. This superseded earlier detector/CQ reference numbers, not the physical Choi blocks or matched marginals. The closure then exercised all sectors, including coherent inputs and wire renaming, instead of relying on rare-sector weights to hide failures. [Record correction](../../E7_RECORD_ALIGNMENT_RECOVERY.md) · [closure audit](../../experiments/E7C_2026-11-10_closure-audit/note.md).

**Why have both a no-parasitic arm and a matched-independent arm?**

The first changes the Hamiltonian, preserving intended interactions, preparation and controls. It can change the pair marginals, and a shared preparation or codec can still leave pair dependence. The second replaces a given arm's prepared output by the product of its **complete flagged pair** marginals—within-pair dependence, live coherence and local leakage are retained. It is implemented by tensoring two CPTP maps formed by fixing the other pair's input and tracing its output. It matches the marginals at this cut for the actual product prefix, not for every input or after the suffix. Neither control is the ideal SI1000 software reference. [Control definition and example](../../experiments/BB8_2026-11-24_scientific-closure/contribution/README.md#the-controlled-bb8-result).

**Give one concrete example of why that distinction matters.**

In X/dark/0, the full-process exact failure is about 8.1749%, its own matched control 8.1004%, and no-parasitic 8.2291%. So full minus matched is **+0.07445 percentage points**, while full minus no-parasitic is **−0.05425 percentage points**. Removing dependence and removing cross-pair terms ask different questions, and the signs need not agree. In the same context the sample difference for full minus matched is −0.152 percentage points; its simultaneous interval `[−0.9650,+0.6610]` includes zero and the exact-model contrast. [Archived comparisons](../../experiments/E7R_2026-11-10_record-aligned-pilot/comparisons.csv) · [sampling audit](../../experiments/BB8_2026-11-24_scientific-closure/power/README.md).

## Uncertainty, decoder and interpretation

**How can an exact model result coexist with an unresolved 2.6-million-shot result?**

The exact calculation contracts finite-state Born probabilities and the declared Clifford/noise continuation with a fixed decoder decision effect. The Monte Carlo distributes 2.6M shots across 52 arms: 50,000 per arm, with no discards. Per-arm Wilson intervals are pointwise; the simultaneous work uses CP component error `0.05/52` and then subtracts interval endpoints. All 48 sampled differences include zero. Exact conditional calculations remove shot error from the specified expectation; they don't resolve uncertainty about the input, readout or truncation. Campaign VII's approximate 80% sign-power numbers (8.20M–931M per arm in X; 3.54M–3.77M in Z, full versus matched) assume the model alternatives and original independent-arm rule; no new sample was generated. [E7R archive](../../experiments/E7R_2026-11-10_record-aligned-pilot/note.md) · [VII power](../../experiments/BB8_2026-11-24_scientific-closure/power/README.md).

**Did BP+LSD win?**

No statistically resolved advantage. We paired the decoder outputs **on the very same records**. The exact McNemar tests with Holm adjustment gave zero rejections; all 52 paired simultaneous intervals included zero. The decisions still differ on 5,998 supported X words and 6,025 supported Z words. Both algorithms use the same baseline priors and see no leak flags. The comparison is neither equivalence nor a test of an optimal physical decoder. Pairing decoders also does not create pairing between the physical/control samples. [Paired counts](../../experiments/E8V_2026-11-10_reachable-decoder-comparison/paired_counts.csv) · [frozen synthesis](../../final/BB8_FINAL_2026-11-10/REPORT.md#8-frozen-bplsd-secondary-comparison).

**What does Campaign VII actually show about readout robustness?**

At nominal coupling the archived dressed and isolated-occupation instruments with archived live phases agree on `full−own matched`: positive in X, negative in Z. Of the 12 response/decoder cells per basis, the entire two-instrument range strictly clears `4e−4` in **0 X and 12 Z** cells. Full minus physical zero instead has negative X and positive Z in those instruments. The anchored dressed replay is not a third instrument. A separate active `+π/2` live-X0 probe with the effect fixed creates four X straddles for the matched contrast and twelve for the physical contrast; transforming state *and* effect passively preserves rates. These are finite instrument and diagnostic results, not a hardware readout uncertainty set. [Exact archived readback](../../experiments/BB8_2026-11-24_scientific-closure/exact_risk/README.md).

**Why did the tighter mathematical bounds still fail to prove a general sign?**

For a fixed failure effect, subtract the two *signed* correlation operators, `H=(S−P(S))−(R−P(R))`, before taking its effect bound, so armwise cancellation is retained. Over unit effects the range is negative spectral mass to positive spectral mass; a block-spectrum refinement retains each block's own trace offset even when the total trace is zero. The direct unit-effect bounds tighten by 9.50–52.42% in the finest role and still allow zero for the candidate signs. Exact signs of a few *known* effects can coexist with those broader enclosures. A ±0.01 rad local diagnostic preserves occupation signs, but unrestricted angles give X counterexamples; the diagnostic radius was not measured. [Signed bounds](../../experiments/BB8_2026-11-24_scientific-closure/bounds/README.md).

**There are several `4e−4` rules. Which one is on this slide?**

The reduction test uses historical coherent contrasts **strictly greater** than the floor for the 20% relative screen. The E8 numerical-resolution rule uses **`|Δ| ≥ 4e−4` and movement `≤20% |Δ|`**. VII's framed sign count uses a **strict** whole-hull magnitude floor; it is not the E8 numerical rule. E9S prospectively uses `Δ+m_EM+m_dyn ≤ 4e−4`, a **signed** acceptable additional-risk cap after other gates. None is a confidence level, a hardware tolerance, or the factor-two test. [Pauli method](../../experiments/BB8_2026-11-24_scientific-closure/compliance/METHODS.md) · [VII floor](../../experiments/BB8_2026-11-24_scientific-closure/exact_risk/README.md) · [E9S design](../../PART_9_PHYSICAL_SPACING_STUDY.md#5-intended-function-and-spacing-admission).

## Benchmark, literature and next experiment

**Did you reproduce Bravyi’s Nature curve?**

We ran a separately scoped released-protocol BB72 subset. Only `p=.004` (450/5,000) is graph-coordinate consistent under the predeclared `[0.80,1.25]` ratio rule; `.003` (primary, 536/18,400) and `.005` (526/2,400) are inconclusive. Transform whole-block failure `q` with `1−(1−q)^(1/6)`, counting six noisy cycles but not the two ideal closing cycles. The local intervals are binomial; the published marker ranges are digitization ranges, not author sampling intervals. VII's 30 forced and 96 paired held-out histories are separate diagnostics, not additional production trials. A modern API stale-correction witness does not explain the historical gap; the figure-generating environment/counts remain unknown. This does not validate BB8. [VI production](../../experiments/BB8_2026-11-24_bravyi_benchmark_reproduction/statistics/production/README.md) · [VII replay](../../experiments/BB8_2026-11-24_scientific-closure/README.md#2-bravyi-bb72-what-explains-the-remaining-gaps).

**What does this contribute beyond Di Bella v2?**

Di Bella already varies routes at fixed noise settings and simulates decoded BB failures using a leading Pauli pair emulator. The reported 26.11% is a reduction in *maximum weighted exposure on a selected BB72 support family*, not a decoded failure percentage. We do a different controlled comparison at one site: hold the preparation, schedule and decoder fixed, use a geometry-derived multilevel trajectory, and separate removing cross-pair terms from removing pair dependence while retaining prepared flagged marginals. Matched operating settings across layouts don't in general match those marginals at a fixed cut. We don't claim priority, a better router or directly comparable rates. [Di Bella v2 source audit](../../experiments/BB8_2026-11-24_scientific-closure/di_bella_versions/README.md) · [contribution matrix](../../experiments/BB8_2026-11-24_scientific-closure/contribution/README.md).

**Can I turn your coupling sweep into a safe spacing?**

No. E8 scales four inverse-capacitance charge terms at fixed modes, intended terms and controls. The 120 historical BP+OSD own-zero ratios span `0.990992–1.021549` on five registered settings; no tested point doubles its own-zero risk. Moving islands changes the entire `C`. In the separate spacing study we have audited 80 and 120 µm primary matrices and the nominal 100 µm archive. One three-round shot has lower full-arm failure at 120 µm in every matched X/Z response context across all three numerical settings. The 160 µm matrix and EM margins are still outstanding, and the fixed pulses fail the leakage goals. [E8 grid](../../experiments/E8A_2026-11-10_fixed-control-coupling/logical_risk_grid.csv) · [refined spacing figure manifest](../../../results/bb8_q2_fixed_395d887/q2-figures-three-role/manifest.json).

**What outcome would change the spacing answer?**

Receive genuine signed Maxwell returns with verified geometry/solver lineage and comparable same-spacing EM variants. Then qualify intended gates, dynamics, representation and corrected continuation at those actual points. Keep archived fixed controls distinct from any separately registered training and frozen replay. Within a qualified context compare `p(full,d)` with `r(no-parasitic,d)` at the same distance and policy; if `r` is qualified positive, bound `p−2r` using `m_p+2m_r`. A lower bound at least zero supports doubling; an upper bound below zero supports below doubling. Missing margins leave the point unresolved. One can report admitted tested points, not a continuous safety boundary. [Spacing test and numerical allocations](../../PART_9_PHYSICAL_SPACING_STUDY.md) · [comparison rule](../../experiments/BB8_2026-11-24_scientific-closure/contribution/README.md#what-a-future-spacing-result-would-require).

**Closing line.** The full-arm 120 µm diagnostic remains the lowest at the three tested resolutions. Completing the 160 µm point and qualifying the model, gates and EM uncertainty are the next steps toward an engineering spacing decision.
