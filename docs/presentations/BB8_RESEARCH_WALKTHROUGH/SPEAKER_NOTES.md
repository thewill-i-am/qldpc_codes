# Speaker notes

From Physical Layout to Logical Errors — Modeling Correlated Noise in Superconducting qLDPC Codes

William Aguilar Calvo and Dan Fiumara · Rensselaer Polytechnic Institute · ECSE 6969 — Quantum Information Processing  
Submission: December 8, 2026 · Evidence cutoff: November 24, 2026


## 01. From Physical Layout to Logical Errors

Start with the two intended check–data pairs, X0–D4 and X1–D5. On the left are the nominal layout polygons; on the right are the two circuit operations they model. Nearby pairs can interact even when the circuit never asks them to. During driven gates, these interactions can produce joint effects that would be missed if we modeled each pair separately. Whether the decoder gets a logical bit wrong depends on how those effects show up in the measurement record. This ECSE 6969 project follows that question in BB [[8,2,2]], a small bivariate bicycle code equivalent to a 2×2 toric code. The full memory circuit uses eight data qubits and eight check ancillas; only four transmons are modeled in physical detail, at one insertion. The broader September 2026 research plan proposed diagnosing and repairing risky routes. An October 26 plan narrowed that earlier work to a parallel-overlap comparison and a repair. Those were planning documents. The October 30 course progress check set the questions we follow from the November 10 report through the later campaigns.

**Takeaway:** The outcome is whether the decoder gets a logical bit wrong, not how large a stray coupling is.

## 02. Why chip geometry matters for error correction

An abstract quantum error-correction circuit tells us which qubits interact and when, but it says nothing about where they sit on a chip. In this motif, the four qubits are modeled as transmons. Nearby transmons can couple capacitively even if the circuit never schedules a gate between them. The two solid arrows show the intended CNOTs from check ancillas to data qubits. The four dashed links show unintended interactions between the two pairs. During a gate, the state of one pair can then affect the other, so knowing the error rate of each pair separately no longer tells us how often errors occur together. Joint errors can change the pattern of check outcomes the decoder sees. Depending on which patterns become more or less likely, the logical failure rate can rise or fall. We will return to the controls on the right when we compare those risks.

**Takeaway:** Chip geometry can change which errors occur together even when the error-correction circuit stays fixed.

## 03. Coupling and spacing are different tests

The October 30 progress check proposed a published Bravyi benchmark, a Pauli reduction to validate, and a controlled risk sweep. The owner’s November 6 amendment limited the main study to BB8 and dropped the larger-code benchmark prerequisite. The corrected local BB8 rerun served that scope; Campaign VI later attempted a separate BB72 subset. For Q1, the five marks on the left are registered settings of a multiplier for four cross-pair Hamiltonian terms, with controls fixed. Those marks are not risk data. Zero switches off those terms; it is not an infinitely distant device. For Q2, the point on the right is one interaction coefficient computed from the accepted 100 µm matrix. It cannot define a curve. Moving the pairs can change intended couplings and local modes as well as stray terms, so each gap needs a fresh extraction. The inequality compares logical failure at a with the zero point of the same curve: same memory basis, readout assumptions, decoder, and arm type. A doubling is a criterion, not a required outcome. Report a crossing only if a tested point supports it.

**Takeaway:** A dimensionless coupling coefficient cannot be relabeled as a distance in micrometers.

## 04. E0–E9 link the baseline to decoded risk

The progress check proposed that William handle geometry and physics, Dan handle circuit integration and decoding, and both share the analysis and reporting. E0 defines the memory-shot outcome and fixes the comparison; E1 reproduces the corrected software baseline. E2 gets the circuit’s check–data connections into a physical model, E3 makes the geometry reproducible, and E4 supplies the electrostatic input. An accepted nominal matrix lets E5 simulate driven multilevel dynamics without establishing mesh or domain convergence. E6 tests whether the model can be simplified without losing the outcomes we need. The Pauli shortcut failed; a coherent, leakage-aware interface passed for the declared window. E7 places it in the frozen circuit and checks the records. E8 scores logical failure and compares decoders, and E9 freezes the evidence and registers the proposed spacing study. Later Campaigns I–V replay and stress-test parts of the chain and prepare new-matrix intake. VI is the separate benchmark, and VII tests which archived BB8 results persist under changed readout assumptions. We start with the circuit that defines the comparison.

**Takeaway:** Each stage passes forward a specific artifact, with limits on what the next stage can claim.

## 05. A Tanner graph maps checks to data

Read the graph as a picture of a binary matrix: squares are check rows, circles are data columns, and a line stands for a one. Each check reports the parity of its group: even or odd. Here C0 checks D0 and D1; C1 checks D1, D2, and D3. A flip at the shared position D1 changes both parities, giving the syndrome (1, 1). Simultaneous flips at D0 and D2 also give (1, 1), so a decoder uses the relative likelihood of candidate errors as well as the syndrome. The term qLDPC means quantum low-density parity-check. In a qLDPC family, each check touches only a bounded number of data qubits, and each data qubit belongs to only a bounded number of checks as the code grows. BB8 has separate sparse matrices for X and Z checks on the same data qubits. A Tanner edge marks participation in a check; it gives neither the gate direction nor the distance between devices.

**Takeaway:** A syndrome reports which parities changed, not which data positions flipped.

## 06. BB8 encodes two qubits in eight data qubits

In [[8,2,2]], the first number counts data qubits, the second counts encoded logical qubits, and the third is the code distance. Distance two means a Pauli acting on two data qubits can change the encoded state without changing the ideal syndrome. A single data-qubit Pauli error is detectable in the ideal code, but distance two does not guarantee that the decoder can identify and correct every such error. BB8 has an exact 2×2 periodic toric realization: its X rows are stars and its Z rows are plaquettes. Each matrix has four rows, eight columns, and four ones per row. The XOR of all four rows of either type is zero, and three rows of each type are independent over GF(2). The two types therefore give six independent stabilizers, leaving eight minus six, or two, logical qubits. The circuit still uses one ancilla per measured row. Dashed links wrap across the periodic boundaries.

**Takeaway:** The circuit measures eight check rows, but only six are independent stabilizers.

## 07. The memory basis determines what flips the bit

The two columns describe one encoded qubit. In Z memory the logical basis states are |0⟩ and |1⟩; in X memory they are |+⟩ and |−⟩, the normalized sum and difference of |0⟩ and |1⟩. The frozen BB8 circuits start both logical qubits in the +1 eigenstate of the chosen logical basis operator: |+⟩ in X memory or |0⟩ in Z memory. They read the same basis at the end. A logical X swaps |0⟩ and |1⟩ but leaves an X-basis readout unchanged. A logical Z swaps |+⟩ and |−⟩ but leaves a Z-basis readout unchanged. A logical Y swaps the readout states in either basis, up to a phase. The table describes logical Pauli actions, not which single physical faults the decoder corrects. Both memory circuits still measure both types of check each round. The project uses X memory for the primary baseline and Z memory for validation.

**Takeaway:** The basis you prepare and measure determines which logical errors change the recorded bit.

## 08. Four CNOT layers cover all BB8 interactions

The Tanner graph specifies which pairs must interact, but the syndrome circuit also needs an order and a CNOT direction. In the saved schedule, every check ancilla and every data qubit appears exactly once in each of four layers, so there is no shared qubit within a layer. The X-check ancilla controls its CNOTs into data; the data controls CNOTs into Z-check ancillas. Each round resets all check ancillas, applies Hadamards to the X ancillas, runs the four CNOT layers, applies the X-ancilla Hadamards again, and reads out all eight ancillas. The canonical schedule transfers a Tomita–Svore surface-code ordering through the exact toric relabeling. The software baseline schedules the eight disjoint operations of each layer in parallel. The two pairs selected for the later local motif, X0→D4 and X1→D5, are in layer 1.

**Takeaway:** One pass through the four saved layers visits all 32 Tanner edges exactly once.

## 09. Logical failure is scored once per memory shot

A shot is one full memory experiment: prepare data in the chosen basis, run three ancilla measurement rounds, then measure the eight data qubits in the same basis. Both the X-memory baseline and the Z-memory validation circuit record 32 raw bits. A detector is a parity of measurement records compared with its noiseless reference. In X memory, four X-check detectors anchor the first round, eight compare consecutive rounds, and four close the experiment by combining the last check outcomes with final data parities. In Z memory the same construction uses Z checks instead. Both check types are still measured in every round. Two other parities of the final data outcomes track the logical observables in the chosen basis. The decoder uses the 16 detector bits to predict the two logical flips. Score one failure if either prediction is wrong, even if both are wrong. Divide by the total number of complete shots.

**Takeaway:** The logical failure rate is the fraction of complete three-round shots that fail.

## 10. A fixed protocol makes the baseline reproducible

A controlled channel comparison holds the BB8 circuit and schedule, baseline noise, and primary decoder fixed while varying the channel under test. Start with the two primary points: the corrected three-round X-memory circuit with SI1000 at p = 0.001 and no added physical channel. BP+OSD uses product-sum belief propagation with at most 80 iterations and ordered statistics decoding of order zero. With exactly 20,000 shots per seed, the local reruns failed on 1,601 shots at seed 71101 and 1,548 at seed 71102. Error bars are pointwise 95% Wilson intervals. The BP+LSD arm varies the decoder; the generic depolarizing arm varies the noise model and is a descriptive control, not the matched-marginal control used in later channel comparisons. The six reruns matched the historical counts exactly at the same seeds. Treat those as repeated executions of the same registered protocol, not independent data to pool. This is software reproduction evidence.

**Takeaway:** All six seeded reruns reproduce their historical counts, giving a software reference for controlled comparisons.

## 11. Four Xmon islands model two BB8 links

Start with the buried metal plane. These are the archived Quantum Metal TransmonCross polygons in their original relative positions. Each island has a 210 µm center-to-tip reach and 30 µm-wide arms. The pale regions are clearances in the coplanar ground. The openings within each row merge, but the islands remain electrically distinct. The two same-row links, X0–D4 and X1–D5, are requested CNOTs in the first BB8 layer, with each X check controlling its partner data qubit. The four other pairs still have reciprocal capacitance: two along the columns and two along diagonals. These are not routed wires or extra stabilizer incidences. A marks the 20 µm intended tip gap; B marks the 100 µm inter-row tip spacing. The row centers are 520 µm apart. This geometry isolates a pair of neighboring links and their spectator interactions, not a routed or fabricated full chip.

**Takeaway:** The local BB [[8,2,2]] model retains all six capacitive pairs even though the schedule requests only two gates here.

## 12. Flux-tunable Xmons sit below a grounded glass cover

Read the section from the patterned plane at z = 0. The islands model directly coupled, grounded, flux-tunable Xmon transmons with no separate coupler, readout resonator or control wire. Junction gaps are open in electrostatics. Both in-plane distances remain fixed: 20 µm between the intended facing tips and 100 µm between the rows. Glass fills the 2.2 µm layer immediately above the ideal zero-thickness patterned plane, including the clearance openings. Its relative permittivity of 4.0 is an uncalibrated generic-glass assumption, not a cryogenic measurement. The finite top ground shares the coplanar reference. The 280 µm silicon has a bare underside exposed to vacuum, without backside metal. The modeled chip is 2.92 by 3.00 mm. Beyond the chip, the outer computational faces sit 1 mm from its sides, bottom and top and impose zero potential to approximate exterior decay. Moving those faces tests numerical truncation; moving the top ground changes the device model.

**Takeaway:** The top ground is part of the device model; the outer zero-potential faces are a numerical boundary.

## 13. Palace gets capacitance from potential energy

Palace 0.16.0 (changeset 869ee5c) solves the static dielectric equation, divergence of ε times the potential gradient equal to zero, using continuous H1 finite elements. Set one terminal to a nonzero potential and hold the other three and all ground boundaries at zero; repeat for each terminal. An individual stored energy gives Cii through twice the energy divided by voltage squared. Palace obtains Cij from the potential-energy bilinear form across two normalized basis solutions, not from the four scalar energy totals alone. The archived terminal table reports 19.40954 V for each excitation, so checking the diagonal from exported joules requires that voltage rather than an assumed 1 V. Separately, Palace integrates the two-sided normal electric displacement at the internal sheets and divides by excitation voltage to estimate charge-based capacitance. That estimate is a diagnostic; it was not used to correct the selected matrix. The schematic marks boundary potentials only. It shows no sampled field or recovery indicator.

**Takeaway:** Four voltage-basis solves produce the energy-derived matrix without fitting or rescaling it.

## 14. Mesh refinement changes resolution, not spacing

The left crop shows the archived h12/p2 surface triangles at the lower intended link, X0–D4. The right crop shows a section through actual tetrahedra, taken 1 nm off the row center to avoid slicing on coplanar faces. The vertical scale is expanded. Gmsh triangulates a conforming plane with finer cells near signal edges and coarser cells away from them. The planar partition is extruded through prescribed vertical layers; each triangular prism is split into three tetrahedra. At h2 the near and far in-plane targets are 2 and 250 µm, while glass still has planes at 0, 1.1 and 2.2 µm. Field order p is independent of the linear mesh geometry. Neither h nor p changes the 20 µm intended gap or the 100 µm inter-row spacing. The archive also contains a recovery-indicator image; its colors represent a numerical estimator, not electric-field magnitude or a certified error bound.

**Takeaway:** The physical gaps are fixed; h is a near-edge in-plane mesh target and p sets the potential approximation order.

## 15. The glass mesh/order convergence screen failed

The original vacuum-stack G4 failed mesh/order and domain checks. For the later glass stack, the registered p3 mesh criterion required the changes between successive mesh levels to be non-increasing. The maximum unintended static conditional-frequency change grew from 14.55 Hz to 33.95 Hz across the two equal steps. On the same h12 mesh, raising order from p2 to p3 moved C by up to 14.07 fF. The later h12/p3 to h2/p3 comparison moved C by up to 7.93 fF and unintended conditional frequencies by up to 81.96 Hz. At 60 ns that frequency change gives 3.09 × 10⁻⁵ rad, within the 0.005 rad allowance. An absolute phase allowance does not by itself establish relative precision. The last mesh step was larger and crossed binary builds, so it does not establish an asymptotic rate or a certified error bound. The glass domain variations were not run; the historical G4 conclusions stand.

**Takeaway:** Meeting one absolute phase guard did not establish convergence or reverse the failed mesh/order result.

## 16. The owner selected rs02 h2/p3 for nominal use

The picture is the saved layout of the nominal glass-stack geometry at 100 µm spacing, not a rendering of the h2 mesh. The resource numbers refer only to the accepted run on rs02, with a 2 µm near-edge target and cubic H1 potential. The serialized mesh contains 1,694,016 nodes and 9,734,934 tetrahedra; the H1 space has 44,450,560 degrees of freedom. Six MPI ranks with one thread apiece completed the terminal solves in 151, 151, 150 and 150 iterations. The elapsed launcher time was reconstructed across monitor handover. The 255.75 GiB figure is a sampled peak of summed process RSS after handover, not a whole-run or unique-memory measurement. The algebraic checks and static-basis diagnostic passed, while direct-flux self estimates were about 5.1% below the energy estimates. The owner selected the uncorrected energy matrix for circuit and Hamiltonian modeling without requiring h12/p3 accuracy or treating the historic convergence gates as passed.

**Takeaway:** The selected matrix is the downstream nominal input; the run does not certify continuum accuracy.

## 17. The accepted Maxwell matrix keeps both signs

This heatmap is the accepted h2/p3 energy matrix from the 100 µm layout. Every cell is the archived value multiplied by 10 to the fifteenth to convert farads to femtofarads, then rounded only for display. The color scale is symmetric-log; use the printed cell values for comparisons. Read the matrix in the same row and column order, X0, D4, X1, D5. With other terminals held fixed, a positive voltage on one node produces positive charge there and negative induced charge on the other nodes. The positive circuit branch mutual is the negative of the corresponding Maxwell off-diagonal. A branch to reference ground is given by the positive row sum, not by the diagonal alone. The observed symmetry, signs, positive energy and inverse consistency support the extraction convention. Downstream charging uses the full inverse node matrix; in this unloaded approximation the added junction capacitance is set to zero. No capacitance value is itself a fault probability.

**Takeaway:** Keep the full signed matrix in terminal order before forming its inverse for the charging Hamiltonian.

## 18. The inverse capacitance sets the interactions

Start with the signed four-terminal Maxwell capacitance matrix from the glass-stack extraction. After the declared junction-capacitance approximation, the model inverts the whole matrix once. Its inverse diagonal sets the local charging energies; its off-diagonal entries multiply products of charge operators and supply all six pair interactions. The Josephson cosine sets the local spectrum, and the flux pulse changes its coefficient on the active check transmon. A separate microwave term is proportional to the projected charge operator on the driven node. The operators are retained in a fixed multilevel idle basis, so the model allows exchange and higher-level transitions instead of using only fitted ZZ shifts. For the no-parasitic comparison, zero only the four cross-pair coefficients after inversion; retain the two intended terms, the full-arm dressed computational embedding and the pulse schedule. The sketch shows term membership, not coupling strength or physical distance.

**Takeaway:** The full Hamiltonian keeps the same multilevel physics for intended gates and their spectators.

## 19. CZ borrows a higher transmon level

The qubit uses the two lowest transmon levels, |0⟩ and |1⟩. The next state, |2⟩, is outside that computational subspace. The arrows label transition frequencies: for nominal X0, 1→2 is 34.2 MHz below 0→1. This unequal spacing is anharmonicity, and it lets a frequency-selective drive distinguish the transitions. Pair labels put the check transmon first. Flux changes its spectrum until the isolated energies of |11⟩ and |20⟩ come close; capacitive coupling mixes those states and opens the avoided crossing shown by the saved E5 samples. The interaction shifts the phase of the |11⟩ component relative to the other computational states. A CZ aims for a conditional π phase modulo 2π after local phase corrections. Higher-level admixture during the pulse can be intentional. What matters at the end is return to the idle-dressed computational subspace; residual probability outside it is endpoint leakage. Campaign III also tracked the crossing with all four modes: for h12 with both spectators in zero, the static gap was 5.52 MHz at 0.21850 flux quanta. This guides pulse design but does not establish return.

**Takeaway:** A reachable avoided crossing helps design a CZ, but the driven pulse must also return population.

## 20. Target Hadamards turn a CZ into a CNOT

Read the equation rightmost first and the circuit strip left to right in time. Apply a Hadamard to the target, then CZ to both modes, then a second Hadamard to the target. If the control is |0⟩, CZ acts as identity on the target and the two Hadamards cancel. If it is |1⟩, CZ acts as Z on the target and HZH equals X, giving the conditional flip. In the scheduled model, each target Hadamard is compiled into finite microwave rotations. The plot shows only the CZ2 flux step on X1 from the Campaign V chronological finalist. It reconstructs the analytic input from the Campaign IV control knots and the recorded Campaign V timing edit: 1.08 ns moved from hold B to A without changing CZ2 duration. The separate 4 ns inter-slot idle edit is outside this local plot. The edge zooms show the shapes and the return to zero bias; population return must be tested on the propagated states, not read off the flux curve. This waveform is a model input, and the complete motif did not qualify.

**Takeaway:** The flux waveform implements the CZ step between the two target rotations.

## 21. Nominal calibration did not transfer to h12

The first completed E5 attempt used a 60 ns sin-squared flux pulse and 20 ns Gaussian rotations without DRAG. Its full-arm two-CNOT sequence had 2.70% target overlap, 64.47% mean leakage and 96.27% coherent worst leakage at the finest saved setting; some numerical checks still failed. The later archived h2 waveform improved the nominal result markedly, but missed the engineering goals. Campaign II finished an h12 replay with the same physical drive coefficients, timing and frame as the archived h2 comparison, at the same numerical setting. h12 overlap fell to 6.58%, and its unpostselected correct basis-output probability also dropped from 99.44% to 25.33%, so reference-phase differences alone cannot explain the failure. Both Maxwell extractions describe the same 100 µm glass-stack geometry; differences in mesh and executable build are confounded. In a separate warm start, four recalibrated h12 microwave classes passed their local holdouts. The first CZ still failed the leakage and numerical checks, so that recalibrated motif was not run.

**Takeaway:** Replaying the h2 controls on h12 tests sensitivity to the archived model inputs at one spacing.

## 22. A coherent input can leak more than any basis state

Let V be the idle-dressed computational embedding and W the full propagated columns of the four-mode isometry. The projected map M equals V dagger times W. For any normalized computational input, the probability outside that computational subspace is one minus the squared norm of M acting on the input. Therefore mean leakage is the trace of I minus M dagger M divided by sixteen, and worst leakage is the largest eigenvalue of that matrix, equivalently one minus the smallest squared singular value of M. The maximizing eigenvector may combine basis inputs with specific relative phases. In the Campaign V L9 finalist, the worst single basis state lost 0.2873%, while a coherent input lost 0.3869%; the mean was 0.11247%. Both registered leakage caps were 0.10%. These are unrenormalized endpoint probabilities, not transient occupation peaks. A terminal output Z changes overlap with the ideal gate but cannot restore lost norm or change this loss spectrum.

**Takeaway:** Testing the 16 basis states alone understates the worst endpoint loss in Case V.

## 23. h12 reached 99.51% overlap and still failed

Read the four h12 scores as stages, not as a same-frame trend. Campaign II’s fixed replay scored 6.58% in the archived h2 frame. The retimed Campaign III diagnostic ended at 41.77% native overlap after applying its legacy final calibration; the same columns scored 97.75% before the terminal events and 97.86% after only the first. Campaign IV used a new phase policy and a two-plateau CZ2; its coarse L7 native overlap reached 99.5071%, with 0.4246% coherent worst leakage. Changing a CZ-fall phase can change subsequent microwave drives and needs physical replay. A terminal Z acts at readout on fixed columns. For the selected Campaign V L9 finalist, it raised native overlap from 99.1519% to 99.5101%; the archived-common score fell from 26.0986% to 23.3394%. Mean and worst leakage stayed at 0.11247% and 0.3869%, both above 0.10%. The independent half-step prefix stopped at CZ2 fall, before the post rotations and settling. No terminal time, basis or crossed check qualified the motif, and no spacing result was admitted.

**Takeaway:** A high native-frame overlap cannot replace leakage checks or a complete independent holdout.

## 24. Remove the ideal gate to expose the residual

Start with the driven four-transmon two-CNOT motif and specify the intended logical operation U_ideal in the same computational coordinates. For inputs in the dressed computational subspace, project the physical output back onto that subspace and express it in the frozen output frame. The resulting amplitude map M describes the part that returns. It is not renormalized: for input state ρ, Tr(MρM†) is the return probability, and one minus that trace is the leakage probability. This is not a state conditioned on successful return. Left-multiply M by U_ideal† to express the returned amplitudes in the pre-ideal error frame: N = U_ideal† M, so M = U_ideal N. This is an algebraic comparison, not an inverse pulse or an extra circuit gate. With perfect implementation and no leakage, N would be the identity. Since N†N = M†M, removing the ideal preserves the loss effect I − N†N as well as the input dependence of the leakage probability.

**Takeaway:** Factor out the intended gate in software while preserving the probability that leaves the computational subspace.

## 25. The Pauli twirl failed the event tests

The reference removes the intended two-CNOT operation to isolate the error, then keeps the coherent computational return and the input-dependent probability of leakage. The candidate replaces that return with a Pauli mixture and assigns the average leakage probability to an erasure flag. Compare the same event in the same preparation and arm, counting all trials in the probability denominator. VC tested local X/Z outcomes over all 6⁴ product preparations and found maximum errors of 0.086357 (full) and 0.074478 (no parasitic). ML tested detector and raw logical parity events jointly with computational return. Its maximum error, 0.00978402, occurs for D0 and return in the no-parasitic X context with three local gate folds and one syndrome round; the same maximum occurs with three rounds. The working absolute limit was 0.001. The relative tests also failed: above a coherent contrast of 0.0004 in magnitude, errors were limited to 20% of that contrast. These are model discrepancies, not Pauli fault weights or decoded failure rates.

**Takeaway:** Reject the tested Pauli reduction before using it to predict decoded logical failure.

## 26. Leaked amplitude can return in a later gate block

The schematic illustrates amplitude leaving and returning; it does not trace a particular level or pulse. ML carried the multilevel state, its phases and the drive clock through successive two-CNOT gate blocks without an intermediate projection or reset. Survival is population in the dressed computational subspace. The normalized top eigenvector of M₂†M₂ − M₁†M₁ witnesses a full-arm survival increase of 0.00598490 between blocks 1 and 2, even as average survival falls by 0.00239395. An absorbing computational-only model cannot reproduce this increase for the same input. Cubing the first return map also missed some three-block local probabilities by 0.0604; clock and frame dependence may contribute alongside leakage feedback. Group the uninterrupted gates before reducing the state. SC's continuously evolved surrogate matched the declared detector and raw logical parity events jointly with return, plus survival and the erasure flag, in 16 layouts. Its largest event error was 2.92×10⁻⁵ versus 10⁻³; full-state reconstruction and some broader relative-contrast tests still failed. One or three motif folds in a single layer-1 window and one or three syndrome rounds were separate test variables.

**Takeaway:** An absorbing loss model cannot reproduce input-specific return, even if it captures average loss.

## 27. Keep live quantum states inside each leakage sector

The later E6W/E7R interface applies once in round 1, layer 1 of the frozen three-round BB8 memory, at CX 8→4 and 9→5. The trace of each live density block is its sector probability. Sum all sectors; the block-diagonal continuation keeps live coherence but cannot use coherence between sectors. The other CXs, measurements and resets stay in place. The modeled leakage response either skips an affected CX or randomizes its sole live partner, and assigns a leaked bit of one with probability 0, 0.5 or 1. Corrected E7R checks aligned measurement indices across sectors and validated detector singles and pairs, raw logical parities, first-readout events and flagged data conditioned on the first records. Those checks supersede the older E6W2 record predictions. Campaign II reproduced the archived ports with anchored coordinates and compared isolated-level occupation. Campaign VII changed live phases without changing flags, yet shifted the probability of a fixed X-memory event. The flag interface is not a hardware leakage detector. Neither the grouped endpoint checks nor this one-window agreement justifies applying a collapsed flag map between coherent gates or across later syndrome rounds.

**Takeaway:** Use the flagged instrument only for the validated window and declared leakage-response assumptions.

## 28. Replace two CX edges in the first round only

Start at the first CX instruction in the saved X- and Z-memory circuits. The noisy preparation and ancilla Hadamards have already happened. Replace only the two highlighted ancilla-to-data edges by the joint four-mode process, leaving the other six slots in that batch and its post-CX noise where they were. Three more CX layers and the readout Hadamards precede the first ancilla measurement. No reset or measurement is moved next to the motif. Ancilla flags clear at the actual next-round reset; leaked data flags persist until final readout. Outside the motif, the dark rule skips a CX involving leakage, while randomize fully depolarizes the live partner when exactly one leaks. Combine those two rules with leaked-bit-one probabilities 0, 0.5, and 1 before the original bit noise. These are six alternative continuations per memory basis, not six statistical replicates or calibrated responses. The calculation refers to the specified single-window observable interface.

**Takeaway:** The physical motif replaces one window; the scheduled circuit still produces the records.

## 29. Three controls answer different questions

First apply the full process to the actual product prefix. To build the matched channel for pair A, hold B's prepared input fixed and trace out B's output; reverse the roles for pair B. These are linear completely positive trace-preserving channels, not state replacements. Their product removes between-pair dependence while preserving the complete prepared flagged pair marginals at insertion, including coherence within live blocks. In the toy example both full pair-event marginals are 10%, but independence changes the joint probability from 5% to 1%. The toy no-parasitic arm can instead have 4% and 6% marginals, so its own product gives 0.24%, not 1%. The physical no-parasitic endpoint has fixed controls and can retain dependence from shared preparation or coordinates. The ideal SI1000 reference bypasses the physical process. Later circuit operations can turn different joint states into different singles, so no final marginal matching follows. The toy probabilities illustrate the logic and are not BB8 measurements.

**Takeaway:** Matching holds at insertion for the prepared prefix, not for final detector singles.

## 30. E7R: 2.6M records and an exact risk calculation

E7R repaired the independent reference query: a leaked measurement can allocate an extra internal wire, so equal measurement indices need not have equal wire IDs across sectors. The correction maps semantic indices without changing the physical Choi blocks. The frozen converter maps 32 raw bits to 16 detector and two raw logical bits. Sampling draws all 16 flag sectors at their weights, joint Born outcomes on at most four live core qubits, uniform environment bits and declared categorical Pauli noise. Each main arm runs 5,000 then 50,000 total shots, split into two repeat streams; the 5,000 are not extra. Independently, the Walsh transform of the joint is the Born transform times the classical noise characteristic. For a Bernoulli XOR mask m with probability q, its factor is 1 when the parity query has even overlap with m and 1−2q otherwise. For two-qubit depolarization at p the equivalent binary factors use q = [1−(1−16p/15)^(1/8)]/2. This factors only declared noise. Pulling back the frozen decoder score gives a positive failure effect per sector.

**Takeaway:** Exact probabilities are conditional model expectations; the 48 sampled difference intervals all include zero.

## 31. Decoded risk moves with the cross-pair coupling

Read the horizontal axis as a dimensionless multiplier of four cross-pair inverse-charge terms, not a scaling of all couplings or a distance. At a = 0, the intended pair terms remain; at a = 1, the cross terms have nominal values. The local modes, input embedding, waveforms, frames, baseline noise, schedule, and BP+OSD settings stay fixed. At each scale, propagate the physical model for that coefficient and rebuild its own preparation-specific matched control. The vertical axis is the exact conditional block-failure probability in percent; the X and Z panels have different vertical scales. X risk moves down on the plotted grid, whereas Z falls and then rises. The fills summarize the minimum and maximum over six leakage-response hypotheses per basis, not sampling intervals. Connecting lines guide the eye between registered points. The shape is not a calibrated response to distance, and it is not the affine law of a software mixture of two complete channels.

**Takeaway:** The exact X and Z risks respond differently to the same dimensionless coefficient scan.

## 32. No factor-two crossover on the tested grid

A factor-two crossover at a tested point would require p(a) ≥ 2p(0) with the same memory, leakage response, decoder and arm type in numerator and denominator. The correlated arm is compared with the no-parasitic physical process. The independent arm is divided by the matched control for that physical zero. Neither denominator is the ideal SI1000 software reference. The plot places the 120 exact reference ratios next to the factor-two criterion. All 120 numerical admission checks passed, but only 29 of 120 absolute scale-to-zero contrasts meet the working rule: |Δ| ≥ 4×10⁻⁴ and summed observed armwise time and basis movements at most 20% of |Δ|. That rule concerns numerical resolution of differences, not whether a ratio has doubled. The observed ratios only address the five registered coefficients. No crossing is inferred between or beyond them, and no validated relation assigns a physical separation to a coefficient, including zero.

**Takeaway:** No sampled coefficient doubles its own-zero risk; the grid does not establish a spacing threshold.

## 33. Same records, no resolved decoder advantage

The difference is LSD failure minus OSD failure, estimated from discordant outcomes on each shared record. In X/dark/0 full, 289 records fail only LSD and 329 fail only OSD, so the paired sample difference is −40/50,000. Use simultaneous intervals on the two discordant categories and exact McNemar tests with Holm adjustment across all 52 arms. Both decoders see the same detector bits and baseline priors, without flags or retuning. The converter reaches 32,768 of the 65,536 possible detector words per memory; E8V avoids impossible native LSD inputs without removing a detector or filtering a shot. The decision tables differ on 5,998 reachable X words and 6,025 Z words. Separately, on the original five exact reference scales, both methods give the same correlated-minus-own-matched sign in all 60 context/scale cells, including physical zero. BP+LSD own-zero ratios span 0.990996–1.021553, also 0/120 at factor two. That is a fixed-decoder check in this archived model.

**Takeaway:** Agreement on model contrast signs neither means identical decisions nor ranks the decoders statistically.

## 34. Campaign VII: framed signs agree at nominal

Campaign VII compares the archived dressed instrument (its anchored completion is an identity replay) with isolated occupation ≥2 using the archived live phase. For each arm and prepared prefix it rebuilds its own flagged pair product before exact scoring. Each memory has 12 cells: six responses times two decoders. Count a cell only when both framed contrasts for that same response and decoder are strictly beyond 4×10⁻⁴ on the same side of zero. For full minus own matched this gives 0/12 X and 12/12 Z; full minus no-parasitic instead has negative X and positive Z framed signs. The separate +π/2 live-X0 probe holds the decoder effect fixed and adds four X sign straddles for the matched contrast and twelve for the physical contrast, with no Z rate movement in these archived contexts. General effect bounds still allow zero. Separately, all 48 original simultaneous Monte Carlo difference intervals cover zero. Neither the magnitude floor nor phase stress is a confidence interval, and neither the exact model nor more shots supplies calibrated hardware risk or a safe spacing.

**Takeaway:** The X sign agrees across these two instruments, but no X matched contrast clears the floor in both.

## 35. BB72: one plotted marker was consistent

Campaign VI used Bravyi et al.’s released simulator for BB [[72,12,6]], separately from the BB8 device study. A trial counts once if either decoded sector leaves a nonidentity logical Pauli anywhere on the 12-logical-qubit block. The fraction q of failed trials is converted to a block rate per noisy cycle using the sixth root of the survival probability. Neither the two ideal closing cycles nor the number of logical qubits enters the normalization. The local 95% exact binomial intervals are computed on q and then transformed. The diamonds here are read from the published plot, and their bars give coordinate ranges, not author sampling intervals. At p = 0.004, 450 failures in 5,000 trials give q = 0.09 and a normalized rate of 0.01560, versus the digitized 0.01464. Only this point’s conditional ratio range lies wholly inside the preset [0.80, 1.25] band. The primary result remains inconclusive; the original counts and pointwise sampling intervals were unavailable.

**Takeaway:** Campaign VI supports a qualified pointwise match to Fig. 3a, not reproduction of the full curve.

## 36. Di Bella varies routing; BB8 varies pair dependence

Di Bella v2 already uses a model of geometry-dependent Pauli pair faults to compare routed BB memories at matched operating settings. The logical-aware single-layer search reduced maximum weighted exposure by 26.11% over the selected BB72 logical supports. Lower simulated decoded failure at the tested coupling points was a separate result. Even with the same kernel and noise settings, changing routes changes pair-fault weights and can change local marginals. BB8 asks a different question for one four-transmon motif, starting from a nominal capacitance matrix and driven multilevel dynamics. At the declared insertion, each arm’s independent control takes the product of its own two flagged gate-pair output marginals. It removes dependence between pairs while keeping the within-pair outputs for that preparation, not for arbitrary inputs. The calculation keeps coherence within each leakage-flag sector and includes every branch under the stated continuation rules, with the same schedule, baseline noise and decoder. The comparison is conditional on that device model; it establishes neither hardware calibration, a spacing rule, nor priority.

**Takeaway:** BB8 asks what between-pair dependence changes at one modeled site for a fixed preparation.

## 37. BB8 supports a conditional one-window result

Return to the two pairs from the opening. Di Bella already showed that modeled routing can affect decoded BB memory. Here the narrower result is that, at one fixed BB8 insertion, turning off cross-pair Hamiltonian terms and making the two prepared pair outputs independent are different interventions. In an archived X-memory case the full process scores worse than its own matched control but better than the no-parasitic process. We can compute both differences exactly for the specified finite model. The 2.6 million sampled records are a separate check: their simultaneous intervals did not resolve the dependence contrasts, and paired decoding did not establish an advantage for BP+LSD. Campaign VII found that nominal contrast signs agree under two specified framed instruments, but a separate active phase change can reverse some X-memory signs. Exact scoring removes shot error from a model expectation; it cannot tell us which readout hypothesis a device realizes. The coefficient sweep supports no factor-two point on its grid, and the inconclusive BB72 primary remains a separate result.

**Takeaway:** Removing cross-pair coupling and removing pair dependence can move decoded risk in opposite directions.

## 38. The spacing test needs audited matrices

These are the four registered local geometry candidates, not four extracted capacitance matrices or measured devices. The bracket marks the minimum signal-metal gap between rows. The ground strip is a separate dimension between the two clearances. The chip footprint, materials and intended within-row gap and overlap are held fixed. Only the archived 100 µm matrix is accepted as a nominal model input; its missing electromagnetic error margins and failed engineering checks still matter. At the Campaign VII cutoff, the 80, 120 and 160 µm extractions were still NOT_RUN in the spacing intake. The next step is to take Dan’s genuine signed Maxwell matrices and comparable numerical variants, verify their geometry and solver lineage, and run fixed-control feasibility checks. Any recalibration needs its own registration. Before admitting a point, check intended-gate performance, numerical variation, the readout and circuit interface, and the matched-control risk calculation. Another nominal replay or more shots cannot supply the missing geometry evidence. That is why the safe-spacing and distance-crossover fields remain unset.

**Takeaway:** The next step is to validate what changes when the geometry changes.
