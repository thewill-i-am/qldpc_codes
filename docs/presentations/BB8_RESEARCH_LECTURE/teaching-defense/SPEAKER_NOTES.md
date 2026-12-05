# Speaker notes — From Physical Layout to Logical Errors: Modeling Correlated Noise in Superconducting qLDPC Codes

Evidence through December 1, 2026 · ECSE 6969 · December 8, 2026

The same narration, defense question and answer are included in the PowerPoint Notes pane.

## 01. From Physical Layout to Logical Errors

Start on the left, where four transmon islands sit in two rows of a nominal chip layout. The pale cutouts are clearances in the ground plane. On the right, these same four labels are circuit wires. The schedule asks X0 to control D4 and X1 to control D5 in the same layer. It does not specify their positions, and it does not make the other physical interactions disappear. We ask the question on the slide for BB8, using a fixed software baseline and controls that distinguish changing the coupling from changing statistical dependence. The full memory has eight data qubits and eight check ancillas. Only four modes receive detailed physical treatment, at one insertion. That distinction matters throughout the lecture: a local change can alter the distribution of a full memory shot without amounting to a model of a full fabricated chip. The final outcome we count is decoded logical failure.

**Defense question:** What is the measured outcome of the memory study?

**Suggested answer:** Whether either of the two decoded logical bits is wrong in a shot.

## 02. Why chip geometry matters for error correction

The circuit tells us who is supposed to interact and when. Geometry tells us which pieces of metal can interact even when the schedule is silent. The two horizontal arrows are intended CNOTs. The dashed links are the other four pair interactions retained in the local charge Hamiltonian; their drawn lengths do not measure their strength. With joint evolution, a disturbance on one pair can be statistically related to what happens on the other. Knowing the two separate output distributions then leaves information missing about which outcomes occur together. The decoder cares about the resulting detector pattern and how it is associated with logical flips. Changing the joint law can therefore raise or lower the failure rate. Later we will compare the physical process with a product constructed to match its prepared pair marginals, using the same frozen decoder in both arms. Simply removing cross-pair Hamiltonian terms answers a different question, and in the archived model those two interventions can move risk in opposite directions.

**Defense question:** Do the dashed links add stabilizer checks?

**Suggested answer:** No. They are physical interactions outside the requested pair gates.

## 03. Follow one shot from metal to memory

Begin at the right edge: the observable is a wrong logical prediction after three rounds. It cannot be read from a capacitance matrix alone. Follow the chain from left to right. Geometry changes electrical interactions. The waveform determines how those interactions act while two gates are being driven. That joint output enters the rest of the circuit, whose measured parities determine what a decoder can infer. Only one gate block is simulated at this physical level; the surrounding circuit and decoder provide a common test. Ask the audience to keep one distinction in mind throughout the lecture: leakage describes the gate endpoint, while logical failure describes the completed shot.

**Defense question:** Why not plot capacitance directly as an error probability?

**Suggested answer:** Capacitance sets an interaction in the Hamiltonian. Gate dynamics, circuit propagation and decoding determine failure.

## 04. Coupling and spacing are different tests

The course progress check asked for a controlled logical-risk sweep and a physical interpretation. The main study was subsequently narrowed to BB8, while a later larger-code exercise was tracked separately. Here the left-hand experiment changes four cross-pair coefficients of the Hamiltonian and leaves the intended couplings, local modes and controls fixed. The zero setting removes those terms by construction. It is neither an ideal gate nor a claim about infinite distance. Divide the physical curve by the physical zero and the matched-independent curve by its own zero, keeping memory basis, continuation and decoder fixed. No tested coefficient doubled either curve's rate. Moving metal can also change intended couplings and local modes. The spatial doubling test compares full risk with risk after turning off the cross-pair terms at the same gap. All four marks represent completed primary extractions. The maximum across the 96 reference comparisons is 1.01943; the fixed pulses still fail the leakage targets.

**Defense question:** Is α = 0 a physical distance?

**Suggested answer:** No. It switches off four Hamiltonian coefficients.

## 05. Q1: Turn up the parasitic coupling without moving the transmons

Read the panels left to right. Each repeats exactly the same four transmon positions. The two solid blue links represent the intended pairs X0 to D4 and X1 to D5. Those links stay the same. The vertical and diagonal orange links represent the four unwanted cross-pair terms. All four are switched off at a equals zero. At each later panel they receive a larger fraction of their own nominal coefficient, up to one. The orange widths illustrate the shared multiplier, not the relative magnitude of different links. The local terms, geometry and pulse waveforms stay fixed. The question is how the decoded BB8 failure probability responds to these five model settings. Zero still has multilevel physical dynamics. The next slide shows the different experiment in which the positions actually change.

**Defense question:** Does a larger orange line mean the rows moved closer?

**Suggested answer:** No. It means a larger multiplier on that link’s nominal Hamiltonian coefficient, with the same 100 µm geometry.

## 06. Q2: Move the rows to change the physical gap

Read the four layouts at the same scale. The intact rows move symmetrically while the twenty micrometer gap within each gate pair stays fixed. Each inset magnifies two facing metal tips by the same factor. The bracket measures the edge-to-edge separation between the rows; it does not measure their center-to-center pitch. Each layout has its own four-terminal Maxwell matrix. Dan supplied the 80, 120 and 160 micrometer electrostatic extractions under the numerical settings of the nominal 100 micrometer case. Changing geometry can change intended coupling and local mode energies as well as the four unwanted terms. The five Q1 multipliers therefore cannot be assigned distances by relabeling the axis.

**Defense question:** Does the 160 µm layout correspond to a particular value of a?

**Suggested answer:** No. Its couplings come from a separate Maxwell matrix, and its logical risk comes from propagating the fixed pulses and scoring the resulting circuit.

## 07. What would doubling logical failure look like?

Imagine running one thousand complete memory shots at each of two settings. If either decoded logical bit is wrong, the shot contributes exactly one failure. Eighty failures give eight percent; one hundred sixty give sixteen percent. The ratio is two, so the test setting has twice the reference failure rate, even though the absolute increase is eight percentage points. Equal shot counts here make the arithmetic easy; in general divide each failure count by its own number of complete shots before taking the ratio. These numbers are made up, including the eight percent. They are not the observed baseline and do not demonstrate a crossover. In a real comparison the reference and context are fixed in advance; sampled rates also need uncertainty to support a doubling claim.

**Defense question:** If both logical bits are wrong, how many failures enter the numerator?

**Suggested answer:** One: the unit is a complete memory shot.

## 08. qLDPC means sparsity that survives growth

Low density is a property of a family, not a visual judgment about a single tiny matrix. A filled cell means the row's check acts on that column's data qubit. Counting across a row gives the check weight. Counting down a column tells us how many checks involve the same data qubit. As we add data and checks, both counts stay bounded in a quantum low-density parity-check family. The sparse cartoon keeps two entries per row and column at either size. The dense cartoon fills half of each row and column, so the number of interactions grows with size. These patterns illustrate support only and do not assert commutation, distance or any performance scaling. Our experiment studies just the corrected BB8 instance. Next we count its actual data and checks on the periodic toric patch.

**Defense question:** Does bounding the size of each check alone establish qLDPC sparsity?

**Suggested answer:** No. The number of checks involving each data qubit must stay bounded too.

## 09. BB8 encodes two qubits in eight data qubits

Start on the left with the unconnected inventory. Count eight blue data circles, four green X-check squares and four purple Z-check squares. Now find the same labels on the right: they have been rearranged to show the periodic toric connectivity, not added to the circuit. The three code numbers are the data count, the number of encoded qubits, and the code distance. Distance two means every weight-one data Pauli is detectable by the ideal checks, but correction of all single errors is not guaranteed. For example, Z on D1 and Z on D3 individually give the same syndrome. Their product has zero syndrome but flips the first logical X, whose saved representative acts on D2 and D3. On the patch, green X checks touch the data edges around a vertex and purple Z checks touch the edges around a plaquette. Dashed links continue on the opposite side of the patch. Each ancilla measures one row, even though only six rows are independent. That leaves a space encoding two qubits. Next, see why a Tanner graph and a matrix encode the same checks.

**Defense question:** How many qubits does the memory circuit use?

**Suggested answer:** Sixteen: eight data and eight check ancillas.

## 10. A Tanner graph maps checks to data

A square is a check and a circle is a data position. An edge means that the data bit participates in that check, which is the same as a one in the corresponding matrix cell. Start with all bits zero, so both checked parities are even. Flip D1. Both checks touch it, so both parities change. There is another way to get the same two changed parities: flip D0 and D2 together. These two explanations have different supports but the same syndrome. A decoder therefore needs a model of which error histories are plausible. This toy uses classical bits to introduce syndrome ambiguity. In BB8, separate sparse X and Z check matrices act on the same data qubits. Keep the roles straight: a Tanner edge marks check participation. It gives no physical wire length, gate direction, or time slot.

**Defense question:** Does syndrome (1, 1) uniquely identify D1?

**Suggested answer:** No. D0 and D2 together give the same syndrome.

## 11. The two check matrices explain the redundancy

These are the actual matrix cells from the corrected code record. The column order is the same in both panels and matches the data wire numbers. The first X row applies X to D0, D2, D4 and D5, and identity everywhere else. Those same four ones are the four edges from X0 in the Tanner graph. Each row contains four ones. Each column occurs in two rows of each type, so the XOR of the four X rows is zero and the same is true for the Z rows. Binary elimination finds three independent rows in each matrix. To check that an X row and a Z row commute, count their overlap. At every shared data qubit, switching the two Pauli operators contributes a minus sign. An even overlap cancels those signs; the matrix product at the bottom records that all the overlaps are even. Thus the eight measured rows really do define commuting checks, with six independent constraints. The circuit can still measure all eight rows. Counting independent rows is what gives two encoded qubits; it does not tell us the schedule or the distance by itself.

**Defense question:** Why do eight measured rows impose only six constraints?

**Suggested answer:** Each four-row block has rank three over GF(2).

## 12. A Z check reads parity without reading the data

Read the circuit from left to right. The ancilla starts in zero. A CNOT toggles its target only if its control is one. With two data controls, the final ancilla bit is the XOR of the two computational-basis values. For ten, the first gate toggles the ancilla and the second leaves it alone. The final ancilla is one, the odd outcome and the minus-one eigenvalue of the two-data Z product. Now put the data in an equal superposition of zero-zero and one-one. Both branches are even: the ancilla toggles zero or two times and finishes in zero either way. Reading it cannot distinguish the branches, so the superposition survives. More generally the ideal measurement projects onto the measured parity sector while preserving coherence within that sector.

**Defense question:** Does an even result tell us whether the data were 00 or 11?

**Suggested answer:** No. Both have even parity.

## 13. X and Z checks use opposite CNOT directions

Both circuits read only the ancilla, and the bit convention is zero for a plus-one eigenvalue and one for minus one. In the X check, the first Hadamard prepares the ancilla's plus state. Its zero branch leaves both data qubits alone; its one branch applies the product of two X operators. If the data are an eigenstate of that product, its eigenvalue multiplies only the one branch. This is phase kickback. The final Hadamard turns the ancilla's relative sign into the Z readout bit. The Z check instead accumulates XOR with the data controlling. In actual BB8, reset, the first X-ancilla Hadamards, four CX layers, the final X-ancilla Hadamards and readout make one round. Both check types run in both memory experiments. The primary X memory prepares logical plus and reads X; logical Z or Y flips its bit. The Z validation prepares logical zero and reads Z; logical X or Y flips its bit.

**Defense question:** Which qubit gets the Hadamards in the X check?

**Suggested answer:** The check ancilla, which controls the CX gates.

## 14. The readout basis determines which error flips the bit

Follow the green path first. X memory prepares all eight data wires in plus, runs three syndrome rounds, and measures the data in X. In the one-qubit example on the right, plus gives bit zero. A Z error takes plus to minus, which yields bit one. The purple path prepares zero and reads the data in Z. In that example, an X error takes zero to one. Read the dashed branches as basis examples rather than as a claim about when faults occur in the circuit. Either memory may encounter errors at many points. A Pauli Y flips either example readout, up to phase. An individual physical fault is not automatically a logical failure. Both BB8 circuits measure all eight check ancillas in each round. The converter combines the checks of the chosen basis with the appropriate final data readout to form detector parities. The two experiments thus share the schedule but probe different logical components.

**Defense question:** Does X memory measure only X checks?

**Suggested answer:** No. It measures both check types. Its declared detector parities use X checks and the final data outcomes in X.

## 15. Four CNOT layers cover all BB8 interactions

Here are all four frames for one round. The rows in each frame preserve the target-list order in the archived CX instruction. That list order is not an execution order within a frame: the gates are disjoint and the baseline schedules them together. Green X ancillas control their gates, while purple Z ancillas are targets. Each column uses all eight data wires and all eight check wires exactly once. Compare the same check across four frames and it visits all four data positions in its matrix row. The named top, left, right and bottom order comes from transferring the Tomita–Svore schedule through the toric relabeling. The two highlighted gates are the intended pair interactions selected for the physical motif. Only their first occurrence in the shot changes in E7. The same two gates appear unchanged under the schedule in rounds two and three.

**Defense question:** Can two CNOTs in one frame share a wire?

**Suggested answer:** No. Every wire appears exactly once per frame.

## 16. Logical failure is scored once per memory shot

A shot produces eight ancilla bits in each of three rounds and eight final data bits. Let mᵣ be the four check bits of the chosen basis in round r, H its check matrix, and b the final data word. The other four checks are measured but do not enter these parities. The first detectors compare the initial check results with their expected signs. The next eight compare consecutive rounds, and the last four combine last-round checks with the corresponding final data parities. The sixteen detector bits are kept even though their XOR is constrained: the converter has rank fifteen. The noiseless-reference convention is built into the converter. The two actual logical flips come from separate parities of final data, not from the detector word. The weight-four Z observable is the actual frozen parity, even though there is a weight-two representative of its logical class. The fixed decoder predicts two flips from detectors alone. If either prediction disagrees with the actual logical result, count one failed shot. Two wrong bits are still one failure, and the denominator is all complete shots rather than the number of logical qubits or rounds.

**Defense question:** How many failures do two wrong logical predictions contribute?

**Suggested answer:** One failed shot.

## 17. Score a shot: two wrong bits still count as one failure

The two entries are the two encoded logical bits in a single memory basis. They do not stand for the X and Z experiments, which are run separately. Imagine scoring the same completed shot against three hypothetical predictions. In the first case the prediction agrees with the actual flips. In the second, one logical bit disagrees. In the third, both disagree. The last two predictions have different numbers of wrong bits but the same block-failure score. The scoring procedure knows the true observable flips for evaluation; that truth is not an input to the decoder. During prediction the decoder receives only the detectors.

**Defense question:** Do three rounds give three independent failure observations?

**Suggested answer:** No. All three rounds produce one detector record and one block-failure score.

## 18. BP+OSD infers faults, then predicts logical flips

The decoder's graph is a circuit-level detector error model. Its variables are candidate fault mechanisms, not the eight bare data positions. Each mechanism has a prior and a column that lists the detectors it flips. In this toy graph, the first fault alone flips the first two detectors. The second and third faults together do the same: their shared flip on detector three cancels. Product-sum belief propagation exchanges soft messages between faults and those detector constraints. The frozen BB8 decoder allows up to eighty parallel iterations and accepts a hard guess that reproduces the detector word. Otherwise, order-zero ordered statistics decoding uses BP reliabilities to prioritize columns and solves the binary constraints on an independent pivot set, without a higher order search. Then it combines the logical effects of the inferred mechanisms. The actual logical results are held back for scoring. Two histories can have the same detectors and different logical effects, so syndrome consistency alone does not ensure success. The decoder and its priors are frozen; leakage flags and inferred geometry do not enter it.

**Defense question:** Can a syndrome-consistent fault guess still fail?

**Suggested answer:** Yes. It can predict the wrong logical effects.

## 19. Three rounds give 96 CNOT slots per shot

This picture expands the schedule across the whole shot rather than showing one round on repeat. Read one column as a parallel layer. A cell gives the data partner for the check named on the left. Use the check type to recover the direction of its CNOT. Four such columns make thirty-two gates in one round, and the three rounds make ninety-six slots. There are still ancilla resets, basis rotations and measurements around those columns. The simulation clock counts three rounds and a final data measurement; it is a timing label for the software experiment, not the duration of the driven motif. Notice the two blue cells in the first column. E7 replaces those particular occurrences by one four-mode process, not those row labels everywhere else. The same data and check labels recur in later rounds, and those later ideal CX slots stay in the schedule with the declared noise and leakage continuation.

**Defense question:** Are both highlighted gates also replaced in round two?

**Suggested answer:** No. The joint insertion is only in round one, layer one.

## 20. A fixed protocol makes the baseline reproducible

The primary corrected reference is the three-round X memory under SI1000 at p equals point zero zero one, with no layout process inserted. The primary decoder uses product-sum belief propagation for at most eighty iterations in parallel and order-zero ordered statistics decoding. In the two highlighted repeats, the local replay found 1,601 and 1,548 failures out of 20,000 shots per seed. The dots show rates and the capped bars are the archived pointwise Wilson intervals. The middle rows switch to BP plus localized statistics decoding. The last rows change the baseline noise to generic depolarizing noise, a descriptive control, not the matched-pair control introduced later. All six local repeats match the corrected historical counts using their registered seeds. Those historical and local runs must not be pooled as independent shots. This establishes the reproducible software comparison protocol, not the performance of a device or the equivalence of the two decoders.

**Defense question:** Is the generic depolarizing run the matched-pair control?

**Suggested answer:** No. It changes baseline noise rather than matching the physical pair marginals.

## 21. Four Xmon islands model two BB8 links

The left view reproduces the archived nominal layout at equal scale in both in-plane directions. Green islands are X checks; blue islands are data qubits. Each cross has a 210 µm center-to-tip reach and 30 µm-wide arms. The white regions are openings in the coplanar ground; the openings merge within each row, but the two islands are still electrically distinct. The horizontal metal-tip gap is 20 µm on each intended link. The 100 µm label is the gap between facing metal tips in adjacent rows, not the row-center pitch of 520 µm. The solid blue links represent CNOTs requested by the first BB8 layer, with X0 and X1 controlling D4 and D5 respectively. All four other capacitive pairs still enter the electrical model. The orange dashed lines identify those pairs; they are not wires or additional checks. This motif represents neighboring links, not a routed full BB8 chip.

**Defense question:** Which dimension changes in a spacing study?

**Suggested answer:** The 100 µm nominal inter-row metal-tip gap is the spacing variable. The intended 20 µm horizontal gap is held fixed.

## 22. The glass cover carries a separate ground plane

The top-view islands sit in the patterned plane at z = 0. In the glass model the same plane contains the coplanar ground, which is electrically distinct from the signal islands. Glass fills the openings and the entire 2.2 µm layer over the patterned plane without a vacuum gap. The finite top ground shares the coplanar ground reference; it is not a fifth dynamical mode. The generic glass permittivity of 4.0 is an explicit assumption, not a cryogenic material measurement. Beneath the patterned plane, a 280 µm silicon substrate has a bare underside facing vacuum. The chip footprint is 2.92 by 3.00 mm. An exterior vacuum region extends 1 mm beyond the modeled chip on each side, above and below. Its distant zero-potential faces approximate exterior decay. Moving the outer faces would test numerical truncation; moving the physical top ground would change the modeled device.

**Defense question:** Why are two kinds of V = 0 surfaces shown?

**Suggested answer:** The top and coplanar grounds are physical conductors in the model. The distant V = 0 faces close the numerical domain; they do not represent package metal.

## 23. Palace extracts capacitance from four voltage solves

Read the panels left to right. In each solve one colored conductor is excited and three outlined conductors stay at zero, along with the common ground. The icons show the boundary conditions, not a field map. Palace uses continuous finite elements to solve the electrostatic dielectric equation for the potential. Divide each solution by its excitation voltage to define a unit-voltage basis field. The archived table reports 19.40954 V in all four solves, so using one volt directly with the exported energies would give the wrong capacitance. Follow the first solve down to the example: twice the stored X0 energy divided by the voltage squared gives the first diagonal. Off-diagonals come from the energy bilinear form between pairs of normalized solutions; four scalar energies alone cannot determine them. A separate diagnostic integrates normal electric displacement on both sides of each internal sheet. That charge estimate was not used to rescale the accepted matrix.

**Defense question:** Can you reconstruct all 16 entries just from the four stored scalar energies?

**Suggested answer:** No. The energies give the diagonals after voltage normalization; the off-diagonals require the cross-energy terms between different basis solutions.

## 24. Mesh refinement changes resolution, not spacing

The left sketches contrast smaller elements at fixed order with a higher-order polynomial on an unchanged element. The 1D curves illustrate polynomial degree; neither is a solved or measured potential. The archived section on the right passes through the lower intended link one nanometer off the row center to avoid slicing along mesh faces. Gray edges are cuts through actual saved tetrahedra. The vertical scale is expanded: the glass is 2.2 µm thick and has planes at z = 0, 1.1 and 2.2 µm. Here h is a near-edge in-plane size target and p is the degree of the polynomial potential on the linear mesh. The colors show the saved energy-normalized recovery indicator for all four excitations, not electric-field magnitude, error density or a certified capacitance error. The image is from h12/p2; the selected extraction uses h2/p3. Neither numerical choice changes the 20 µm intended gap or the 100 µm inter-row spacing.

**Defense question:** Does changing h from 12 µm to 2 µm change either physical gap?

**Suggested answer:** No. h controls the near-edge mesh target. The underlying metal polygons and gaps remain fixed.

## 25. Linear solves passed; mesh accuracy is unresolved

All four h2/p3 linear solves converged in 150–151 iterations and passed the extraction's algebraic checks. The registered mesh screen expected non-increasing changes over equal p3 refinement steps; the maximum unwanted static change instead grew from 14.55 to 33.95 Hz. Raising p from two to three on h12 shifted capacitance entries by up to 14.07 fF. The unequal h12-to-h2 step changed both mesh and executable build. Its 81.96 Hz movement corresponds to 3.09 × 10⁻⁵ rad over 60 ns, within the 0.005 rad guard, but is not a continuum error. The maximum isolated f₀₁ movement was 16.88 MHz, a separate observable. The reconstructed launcher wall time is 62,372.93 s; the log's maximum-rank Palace Total is 62,371.299 s. The monitor's sampled peak sums resident set sizes only after handover and may double-count shared pages. Palace reports a separate memory estimate per node in its own G notation. Mesh convergence was not established and glass domain variations were not run. The owner selected the energy matrix without rescaling it to the direct charge estimates, which remained about 5.1% lower.

**Defense question:** Did the last step passing an absolute phase guard clear the historical convergence screen?

**Suggested answer:** No. The registered trend failed, the build changed on the last step, and the glass domain study was not run. Nominal selection only fixed the downstream input.

## 26. The signed Maxwell matrix retains every pair

Read both axes in terminal order X0, D4, X1, D5. The table is the selected h2/p3 energy matrix: only the display units and rounding have changed. With the other terminal voltages held at zero, exciting one terminal produces positive charge on that terminal and induces negative charge on the others in this convention. That is why the diagonal entries are positive and the off-diagonals negative. A circuit mutual branch capacitance is the negative of its off-diagonal entry, while the branch to reference ground equals the sum across that row. The diagonals are much larger than any mutual term, but neither class of unwanted cross-pair entries is zero. The archive also preserves the full inverse in reciprocal farads. The signs, reciprocity and positive energy are consistency checks on the extracted network; the numerical differences between extractions and the driven dynamics still have to be assessed separately.

**Defense question:** Is the positive diagonal the capacitance of the branch to ground?

**Suggested answer:** No. In the grounded lumped network, the diagonal includes mutual contributions. Its row sum gives the branch capacitance to reference ground.

## 27. The inverse capacitance sets the charge interactions

Start on the left: invert the complete node matrix, not one mutual capacitance at a time. Junction capacitance is set to zero in this model. A diagonal inverse element sets E_C = e²(Cₙ⁻¹)ᵢᵢ/2 for one mode. Point to any link on the right and match it to the pair formula on the left: its inverse-matrix entry multiplies the product of two charge operators. The two solid links join the intended pairs. The four dashed links are the terms we turn off in the no-parasitic Hamiltonian. The graph records which terms occur, not their strengths. The flux waveform changes the Josephson term on the active check. Microwaves separately drive charge, and the retained multilevel basis allows transitions outside zero and one. The physical comparator masks only four cross-pair coefficients after inversion, keeping the diagonal, intended coefficients, full-arm embedding and controls fixed. That does not rebuild pair marginals or represent another layout.

**Defense question:** Why not zero the unwanted entries of C before computing the inverse?

**Suggested answer:** Inversion would then change other charging coefficients too. The controlled comparison masks only the specified pair terms after inversion.

## 28. The transmon Hamiltonian drives a two-CNOT replacement

Start at the orange term. The inverse capacitance supplies the four cross-pair charge interactions. Their nominal values are all multiplied by the same dimensionless coefficient a. Zero switches those four terms off, one uses their nominal values, and the three intermediate points test fractions of those values. The two intended couplings, local transmon terms and drive waveforms stay fixed. Geometry does not change.

Follow the arrow to the right. For each setting, the time-dependent Hamiltonian generates a joint evolution of all four transmons. The circuit receives the resulting process with its surviving quantum states and leakage flags. Now look at the bottom: replace X0 to D4 and X1 to D5 together in round one, layer one. The other 94 CNOT slots retain the circuit-level model under the declared continuation, and the original SI1000 noise is applied once at its scheduled locations. Run the same memory and decoder to score logical failure. The next slides explain where the higher levels and pulses enter this local evolution.

**Defense question:** When a is zero, have we put the two ideal CNOTs back?

**Suggested answer:** No. The joint block still comes from multilevel dynamics with the intended couplings and the same pulses. Only the four parasitic terms are zero; the ideal SI1000 reference is separate.

## 29. Only two of 96 CNOT slots change in BB8

Start with the whole shot at left. Eight data qubits and eight check ancillas participate. Read each round across its four parallel layers: each column has eight disjoint CNOTs, for thirty-two per round and ninety-six in total. The row gives the check and the tile names its data partner. Ancilla resets, Hadamards and measurements are still part of each round, with data preparation before the rounds and final data readout after them. Now follow the two orange tiles in the first column to the zoom. Only X0 to D4 and X1 to D5 in round one, layer one are replaced. For a given multiplier a, the four-transmon Hamiltonian generates one joint process for those four wires. The same pair labels recur in later rounds as ordinary circuit-level slots under the declared leakage rules. The other ninety-four slots and the scheduled SI1000 noise keep their roles in the full experiment.

**Defense question:** Is the first CNOT layer replaced as a whole?

**Suggested answer:** No. Only two of its eight CNOTs are replaced together by one block. The six other gates in that layer stay on the circuit schedule.

## 30. Anharmonicity separates the transmon transitions

A harmonic oscillator has identical spacings between adjacent levels. The left ladder is a conceptual reference: its ground is set to zero and its spacing to one unit, using the X0 first transition as the common energy unit. Here h in the axis label is Planck's constant. The right ladder uses the archived isolated X0 model at idle, not a device measurement or a dressed pair spectrum. The source reports f₀₁ and the difference α = f₁₂ − f₀₁, so adding α to f₀₁ gives the second transition. The cosine Josephson potential softens relative to its quadratic approximation, bringing the upper transition slightly closer. The small displacement is shown to scale. The lowest two states encode a qubit. A drive centered on f₀₁ can distinguish that transition from f₁₂ if its bandwidth and strength are chosen appropriately; anharmonicity does not itself eliminate leakage.

**Defense question:** Why is a drive at the first transition less selective in a harmonic oscillator?

**Suggested answer:** Every adjacent harmonic transition has the same frequency. In the transmon the next transition is about 34.24 MHz below the first, which permits spectral selectivity.

## 31. CZ uses the avoided crossing with a higher level

In the pair labels, the check comes first. Flux shifts its spectrum so the uncoupled |11⟩ and |20⟩ energies would cross near 0.2184 flux quanta. The capacitive interaction mixes them and opens a gap. At each flux sample, E5 diagonalized the Hamiltonian restricted to X0 and D4 and selected the two eigenstates with greatest weight in the instantaneous uncoupled |11⟩/|20⟩ subspace. The blue dots plot plus and minus half their frequency gap; the dashed lines use plus and minus half the uncoupled detuning. The lines guide the eye; they do not track eigenstate identity across flux or show four-body branches. In a driven CZ, the excursion can shift the conditional phase toward π after local phase corrections. The static gap alone does not certify adiabaticity or return to the idle-dressed computational subspace.

**Defense question:** Why can a CZ visit higher levels and still have low endpoint leakage?

**Suggested answer:** Leakage is judged after returning to idle. Higher-level admixture can develop during the excursion and return coherently by the end; the crossing alone does not prove that it did.

## 32. Zero leakage can coexist with a completely wrong state

Both states in this example live entirely in the computational subspace. Even their populations in the zero and one levels are identical. The difference is a relative phase, and measuring in the X basis turns that phase into a deterministic change of outcome. Ask what a leakage monitor would report before revealing what an X measurement would report. In the simulation the no-leakage sector likewise carries the actual returned state into the remaining noisy circuit. This toy phase flip explains why a leakage metric cannot certify gate correctness. It does not identify a phase flip as the cause of the observed change in BB8 Z memory.

**Defense question:** Does an endpoint measurement reveal whether the state visited a higher level earlier?

**Suggested answer:** No. Population may leave the qubit space and return during a pulse.

## 33. Target Hadamards turn a flux-driven CZ into CNOT

For a zero control, CZ does nothing to the target and the Hadamards cancel. For a one control, CZ applies Z to the target, and HZH equals X, the required conditional flip. In the driven model each target Hadamard is compiled into finite microwave rotations, and the controlled phase requires a phase reference. The plot shows only the X1 flux input for CZ2 on X1–D5, not the target microwaves or the entire motif. It uses Campaign IV knots and interpolation laws with the Campaign V finalist's archived 1.08 ns transfer from hold B to hold A. The total CZ2 duration is unchanged. The inter-slot idle edit adds 4 ns elsewhere in the schedule and is not on this local clock. The zooms show the short shaped edges, including the two-piece fall. Returning flux to zero specifies the control endpoint, not the return of quantum population or gate qualification.

**Defense question:** Are these two holds a measured pulse or the standalone CZ2 candidate?

**Suggested answer:** Neither. These knots specify the analytic X1 flux input for the Campaign V chronological finalist 8069cc23…, whose motif did not qualify.

## 34. The frozen h2 controls did not transfer to h12

Target overlap is the unpostselected Haar average over pure computational inputs: average |⟨Uψ|Mψ⟩|², where U is the ideal two-CNOT action and M is the computational return map. We do not renormalize surviving population. The initial E5 sequence used a 60 ns sinusoidal-squared flux excursion and 20 ns Gaussian rotations. It missed the target overlap and left substantial leakage. The later archived h2 controls improved the model substantially but fell short of the displayed goals. The controlled comparison is the bottom two rows, where the h12 replay keeps the h2 physical charge-drive coefficients, timing, and frame, with nine retained levels per node, charge cutoff 22 and a 0.0125 ns step. The full two-CNOT overlap falls to 6.58%. The unpostselected correct basis-output probability also falls from 99.44% to 25.33%, so a reference-phase difference alone does not explain the drop. Both extractions describe exactly the same 100 µm geometry, and the solver build also differs, so this is not a spacing point or an isolated mesh-error estimate. A separate h12 retuning campaign asks a different question.

**Defense question:** Which two rows isolate changing the archived extraction at fixed controls?

**Suggested answer:** Compare archived h2/p3 with the Campaign II h12/p3 replay. The E5 row uses earlier pulses and different timestep settings.

## 35. A superposition can leak more than any basis state

Start on the right. Two basis components in one normalized superposition can both leak to the same state. If their weighted amplitudes point in the same complex-plane direction, add them head to tail and square the length. The positive cross term is why it need not agree with a mixture of the two basis inputs. Opposite phases could instead cancel; the arrows are illustrative, not measured amplitudes. On the left, M = V†W maps the computational inputs back to the dressed computational space. The loss operator I − M†M measures the missing norm without postselection. Its trace divided by 16 gives mean leakage, its largest diagonal gives the largest basis-state loss, and its largest eigenvalue gives the coherent worst. The saved finalist reaches 0.3869% versus a largest basis loss of 0.2873%. Mean and coherent worst exceed the applicable 0.10% limits. A terminal frame update can change overlap without changing this loss spectrum.

**Defense question:** Why is the largest diagonal entry of I − M†M not enough?

**Suggested answer:** It covers only individual basis states. The largest eigenvalue allows coherent superpositions, including interference governed by the off-diagonal entries.

## 36. The h12 finalist still fails both leakage limits

In the IV trajectory, keep the final-worst input fixed at every cut. Its leakage falls from 3.4943% at the first CZ2 hold to 0.3540% at the fall, then rises to 0.4246% after the D5 post rotations. These are changes in one coherent evolution, not independent fault rates. On the matched L7 grid, the V timing edits cut coherent worst endpoint loss by 8.71%. The L9 finalist also changes the basis truncation and phase selection, so it is a separate diagnostic. Its native 99.51% unpostselected Haar-average overlap passes, but both leakage goals fail. Placing the same endpoint in the archived-common frame gives 23.34% overlap without changing leakage. The independently checked half-step trajectory stops at CZ2 fall before the target post rotations and settling; the settled time, basis and crossed holdouts are missing. No prospective candidate risk or spacing result was admitted. The next section returns to the original h2/p3 endpoints at the same 100 µm geometry. The historical single-window risk is conditional on that archive and the chosen leakage-response and circuit models; the Campaign V h12/p3 finalist never replaced those endpoints.

**Defense question:** Does 99.51% overlap and a passed prefix check qualify the full gate motif?

**Suggested answer:** No. Both endpoint leakage gates fail, and the finer check ended before the final endpoint. The saved diagnostic cannot qualify prospective logical risk or spacing.

## 37. Undo the ideal gate to isolate the residual

Follow the blue arc from plus Z through 190 degrees around X. In the middle, start at that endpoint and go back by 180 degrees. The state ends 10 degrees from plus Z, which the small orange arc shows directly. The angles are pedagogical. Removing the ideal means composing with its inverse, not subtracting matrices. For the four-mode system, W propagates inputs from the dressed computational embedding V into the multilevel output. Project onto that embedding and express the return block M in the frozen output frame. Left-multiplication by the ideal two-CX adjoint gives N, the pre-ideal residual; the circuit would restore the ideal when using that error-frame convention.

For input ρ the return has trace Tr(NρN†) and the complement has probability Tr(Qρ). Dividing out the missing mass would hide input-dependent leakage. The actual flagged risk insertion uses the archived nominal h2/p3 process. The h12/p3 finalist failed leakage gates and was not admitted for prospective risk.

**Defense question:** If the projection loses weight, why not normalize M before comparing models?

**Suggested answer:** That would condition on successful return. The comparison is unconditional: keep the original return weight and account for the missing mass on the leakage branch.

## 38. Pauli twirling changes how errors build up

Starting from zero, three identical coherent X over-rotations add to 30 degrees. With the same single-step flip probability p, the stochastic model flips the bit only when an odd number of independent X draws occurs. Two X faults cancel, leaving 3p(1−p)² + p³ after three draws. That illustrates why matching one step does not validate a repeated model. The registered four-qubit candidate uses 256 weights |Tr(PN)/16|² and an input-independent erasure probability Tr(Q)/16. The coherent reference keeps NρN† and the input-dependent loss Tr(Qρ). Each comparison uses identical events and preparations with all trials in the denominator.

VC screens all 6⁴ product inputs in local X/Z bases on the confirmed controls. ML's worst error is D0 jointly with return in the no-parasitic X context with three gate folds and one syndrome round (tied with three rounds). Gate folds are not physical syndrome rounds. Both maxima exceed 0.001; the 20% relative checks on resolved contrasts (|Δcoh| > 0.0004) also failed. These are model discrepancies, not fault rates or decoded logical risks.

**Defense question:** Did the BB8 test reject the Pauli channels in baseline SI1000?

**Suggested answer:** No. It rejected this physical-block surrogate. The scheduled SI1000 Pauli noise remains in the model; the inserted physical process retains live coherence.

## 39. Leaked population can return coherently

Leakage is population outside the dressed computational subspace. A continuous multilevel evolution can bring some of that amplitude back. ML carried the whole state across consecutive local blocks with the same clock, without resetting or projecting between them. Let Mₖ be the return map from the original input through block k. The maximum eigenvalue of M₂†M₂ − M₁†M₁ gives the change in survival for its normalized eigenvector: +0.00598490 as a probability. An absorbing computational-only model has nonincreasing survival for every input, even if its steps vary with time. The mean survival can still fall while a specific input recovers.

This is a gate-block diagnostic, not a BB8 syndrome-round measurement or a universal recovery rate. The scored BB8 circuit inserts the archived multilevel process once. After the boundary it uses the declared flags and continuation; an ancilla flag clears only at its scheduled reset, and a data flag persists to final readout.

**Defense question:** Should we add a 0.59849% return rule to the BB8 suffix?

**Suggested answer:** No. The +0.59849 percentage points is a survival difference for a particular coherent input in uninterrupted local dynamics. It does not specify a transition probability for flagged shots in the circuit.

## 40. A flag instrument keeps coherence within each sector

At the insertion boundary, group the output in the declared dressed coordinates by four live or leaked labels. The order is X0, D4, X1, D5. In 0010, X1 is flagged and the live state is on X0, D4 and D5, so its density matrix has eight rows and eight columns. The panel displays a toy normalized state in that register: only two basis states have support, and their coherence shows up in orange off-diagonal entries. The actual model traces away the leaked degrees of freedom in each sector and retains an unnormalized live density matrix. Its trace gives the branch weight, equivalent to multiplying a normalized conditional state by that weight. Even 1111 contributes a weight, though it has no live quantum state to propagate.

The instrument discards coherence between different sectors. This reduction is scoped to the block-diagonal continuation used at this one insertion. A later coherent physical operation could make discarded coherence observable. No device measurement or hardware-calibrated leak sensor is added at this boundary.

**Defense question:** Does 0010 mean a device reported leakage on X1?

**Suggested answer:** No. It labels the modeled output block in the declared frame. The circuit readout remains at its scheduled position and follows a separate leakage-response hypothesis.

## 41. One circuit isolates four replacement choices

In the frozen X and Z circuits, noisy preparation and the X-ancilla Hadamards lead to the same first batch of eight disjoint CX slots. On these four wires, replace X0 to D4 and X1 to D5 together. This identifies circuit locations, not simultaneous execution of the corresponding physical pulses. The six other CX slots in that batch remain ideal. All eight scheduled post-CX depolarizing channels remain once, as do the later layers, readout and actual next-round reset. Data are not reset after the first readout; the reset in the suffix is for ancillas at the next round.

The four inserts are full, full’s own matched product, no parasitic and no parasitic’s own matched product. No parasitic removes four cross-pair charge terms, with the intended terms, embedding and controls held fixed. It is a physical intervention, not a product construction. The ideal SI1000 reference leaves both original CXs in place; native Stim checks that software baseline separately.

**Defense question:** Is the joint process placed after the two selected ideal CXs?

**Suggested answer:** No. It replaces them as one block in round one, layer one. Only the scheduled post-CX noise follows at the same locations as before.

## 42. Same individual error rates, different joint outcomes

Consider only the marginal fault rate at first. Looking at A alone gives ten percent in both columns, and looking at B alone gives the same answer. A parity probe instead asks whether exactly one fault occurred. In the independent case that probability is twice ten percent times ninety percent. In the always-together case it vanishes. This example is classical and the parity probe is not the BB8 decoder. Its purpose is to expose which information disappears when a joint law is replaced by the product of its marginals. The real control preserves each complete prepared pair output, including quantum coherence within the pair and leakage flags.

**Defense question:** Does independence mean that two faults cannot occur together?

**Suggested answer:** No. With independent 10% faults the joint probability is 1%.

## 43. The product keeps marginals and removes dependence

The row and column totals match in the two toy tables. The joint arm gives five percent probability to both events; an independent product with ten percent marginals gives one percent. This example does not specify any BB8 fault probability. In BB8, A is (X0, D4) and B is (X1, D5). Their prepared input factorizes as σₐ ⊗ σᵦ. For each physical instrument Φ, define Φₐ(ρₐ) = Trᵦ Φ(ρₐ ⊗ σᵦ) and Φᵦ(ρᵦ) = Trₐ Φ(σₐ ⊗ ρᵦ). These are linear, completely positive, trace-preserving pair channels.

At the prepared input their product produces Rₐ ⊗ Rᵦ, matching both complete flagged marginal outputs, including flag weights and coherent live states. It deletes dependence between pairs, not within a pair. Rebuild the product for each physical arm. Matching need not hold at other spectator preparations or for final detector singles after later interactions.

**Defense question:** Why not use the full arm’s product for the no-parasitic arm?

**Suggested answer:** It need not match the no-parasitic arm’s prepared pair marginals. Comparing each physical arm with its own product controls for changes to those marginals.

## 44. Weight the flag sectors to score exact risk

Start with the toy joint law. The decoder sees only d, so both rows with the same detector bit get the same prediction. Compare the predicted and actual logical pairs row by row. The highlighted rows fail; the last row is still only one failure outcome even though both bits disagree. Add their probabilities, 0.06 and 0.03, to get 0.09 exactly in this toy law. These values are not BB8 results.

In BB8, fix the arm, memory basis and one leakage response. Each conditional Born law contributes its flag-sector probability: P(d,o) = ∑ₛ w(s)P(d,o|s). E7R aligned the 32 readouts by scheduled measurement index, since allocating a wire for a leaked readout can change internal IDs. The frozen converter and XOR-noise calculation produce the joint detector and logical law over 2¹⁸ labels, including zero-mass cells. A frozen decoder sees only the detector part. Sum the mass of every mismatch as in the toy example. The finite-model expectation has no sampling error; it still depends on the physical model and continuation. The next slide compares this with the sampled estimate.

**Defense question:** Does normalizing inside each flag sector discard leakage shots?

**Suggested answer:** No. Each conditional law is multiplied by its sector weight, including leaked sectors. The decoder uses the joint detector word and is scored against both logical parities from that same outcome.

## 45. The fixed-cohort sample has its own uncertainty

The November tenth E7R cohort includes twelve contexts with four physical or control arms each, plus two software baseline implementations per memory basis. The five-thousand-shot checkpoint is part of the fifty-thousand total, not extra data or a chance to extend based on a result. Leaked shots stay in the denominator and pilots are excluded. A Wilson interval describes uncertainty in one sampled rate. For simultaneous contrasts, give the fifty-two binomial component bands joint coverage via Bonferroni-adjusted Clopper–Pearson intervals, then project by subtracting opposite endpoints.

In the example the sampled contrast points in the opposite direction from the exact contrast, but its simultaneous interval includes zero. The interval describes uncertainty from sampling the finite model, not a range of hardware predictions. Next, read the absolute exact failure rates over the coupling grid. There the bands describe the range over leakage responses, not confidence intervals.

**Defense question:** Can I subtract the two point estimates and attach the Wilson interval from the full arm?

**Suggested answer:** No. Both rates are sampled, and the registered contrast uses both arms’ simultaneous component intervals.

## 46. Absolute failure rates across the coupling grid

Read the absolute BP+OSD block-failure probability on the same percent scale in both panels: X on the left, Z on the right. At each of the five tested coefficients, the full physical process is compared with an independent product rebuilt from its own prepared flagged pair marginals. The markers show dark continuation with a fair leaked bit. The shaded ranges take the minimum and maximum over dark and randomize, each with leaked-bit-one probability zero, one half, or one. They summarize model choices, not statistical uncertainty. The lines only guide the eye between archived points. At nominal coupling the marked full rate is above its match in X and below its match in Z. The comparison to physical zero asks a different question; the two-intervention example shows why the differences can have opposite signs. Next, divide each rate by its own zero-coefficient rate and compare the result with doubling.

**Defense question:** Why can there be a nonzero full-minus-matched contrast at zero cross-pair coefficient?

**Suggested answer:** The physical zero switch removes four charge terms only. It neither undresses the common preparation nor forces the complete flagged output to be the product of its two gate-pair marginals.

## 47. No tested coefficient doubled logical risk

Read the axis from the blue range near one to the red mark at two. For the physical arm, divide by physical risk at zero coefficient. For its matched arm, divide by the matched risk at zero. Keep the basis, leakage response and decoder fixed. The ideal SI1000 baseline is a different reference. The largest rise within the observed BP+OSD range is 2.15 percent, against a 100 percent rise needed for doubling. BP+LSD independently gives a range of 0.990996 to 1.021553. Of the 120 BP+OSD differences, 29 meet the separate working contrast rule: absolute difference at least 4 times ten to the minus four and combined time and basis margin no greater than 20 percent of that difference. That rule is not a confidence interval. The small range and the absence of doubling only apply to the tested coefficients. The next slide checks whether the contrast signs survive a change in decoder.

**Defense question:** Does the absence of a factor-two point mean the correlation effect is zero?

**Suggested answer:** No. Doubling uses an own-zero denominator, whereas a dependence contrast subtracts the own-matched risk at the same coefficient. Neither comparison validates a geometric distance.

## 48. The decoder swap preserves the contrast signs

Use the left panel for sensitivity to the choice of decoder. In each of the 60 fixed model contexts, score the full process and its own matched control with BP+OSD. Then do the same with BP+LSD. All 60 signs agree. The numbers need not be equal: this check compares signs only. The panel on the right asks a different question. It pairs BP+LSD and BP+OSD on the same observed records within each of the 52 arms and forms simultaneous intervals on the difference in failure rate. Each interval includes zero, with no rejection after Holm adjustment. The estimand there is LSD minus OSD, not full minus own matched. Neither finding rules out other decoder settings or makes the two decoders equivalent. Next, keep the decoder fixed and change how the physical output is interpreted at the insertion.

**Defense question:** Does the absence of a resolved paired difference prove the decoders are equivalent?

**Suggested answer:** No. Both decoders can disagree on individual records. The data did not resolve a rate advantage in the tested settings.

## 49. An active readout probe can reverse the X contrast

Keep the BP+OSD decoder, nominal scale and continuation fixed. The blue point uses the archived live phase in the isolated-occupation instrument. The red point rotates live X0 by plus pi over two while holding the downstream effect fixed. It moves the full-minus-own-matched contrast from positive to negative in this example. Across the two decoders and six response settings, four of the twelve X cells cross zero under this active probe. No Z rates move under this probe in the archived contexts. The two framed instruments, dressed and isolated occupation with the archived phase, are a different comparison. They agree on positive X and negative Z nominal contrasts. Using the strict four-times-ten-to-minus-four magnitude floor in both instruments gives 0/12 X and 12/12 Z cases. Passive co-rotation of state and effect leaves rates invariant. The chosen probe angle is not a calibrated readout tolerance. Next we turn to the separate BB72 literature benchmark.

**Defense question:** Does the active probe uncover a coordinate ambiguity or a measured readout tolerance?

**Suggested answer:** Neither. The effect stays fixed while the live state changes. Co-rotating both would leave every probability unchanged; the chosen angle is a diagnostic, not a hardware uncertainty estimate.

## 50. Bravyi BB72: one of three markers was consistent

This is a separate released-protocol benchmark, not a calibration of the BB8 physical model. A BB72 trial fails if a residual logical Pauli survives anywhere on the block. From q equal to failures divided by trials, transform the count estimate and exact binomial interval using pₗ = 1 − (1 − q)^(1/6). The two noiseless closing cycles do not enter the denominator. The orange ranges are digitized figure coordinates, not author sampling intervals. Divide the local confidence interval by the graph ordinate range. Only the prespecified secondary point at p = 0.004 lies wholly inside [0.80, 1.25]; the primary 0.003 and secondary 0.005 remain inconclusive. At the primary point, the ratio was 0.8814985740167538, with bounds [0.7826620733694815, 0.9909449928973831]. The production cohort included 25,800 shots. Later diagnostics found zero disagreements among 96 held-out paired histories at 0.005; they are outside production and do not recover the historical runtime, counts or stopping rules. This redrawing supports one marker comparison, not a curve or a threshold. Next, a different BB72 study asks how routed geometry changes simulated risk.

**Defense question:** Why not call the two non-overlapping local and marker ranges a failed reproduction?

**Suggested answer:** A digitized marker range measures graphical reading precision only. The predeclared practical ratio rule straddles its boundary at those points, and unknown author sampling variability precludes an exact-count verdict.

## 51. Di Bella varies routing; BB8 varies pair dependence

Di Bella already links routed geometry to decoded BB-memory performance and searches layouts using logical support exposure. On the left, the three values come from the same reported power-law setting and six-cycle BB72 X-sector protocol. They are not Bravyi’s per-cycle block rates. Optimizing the single-layer layout reduced maximum weighted exposure over 36 selected supports by 26.11 percent; that number is an exposure result, not a decoded-failure reduction. Changing routes at fixed operating settings changes closest approaches and therefore can change the local marginal faults. The production emulator samples leading pair events from a twirled interaction. BB8 instead compares a multilevel four-transmon process with a product of its own complete flagged pair marginals at the actual prepared insertion. That preserves within-pair dependence and live coherence while removing inter-pair dependence for this preparation. The literature comparison claims a different estimand, not priority or a common risk scale. Next, follow the BB8 construction and its two distinct interventions to a signed numerical example.

**Defense question:** Why do independent pair-event indicators in Di Bella not give the BB8 matched control?

**Suggested answer:** One sampled joint indicator can still fault both legs. The BB8 control is a product of the complete two gate-pair outputs matched for one prepared prefix, not a statement about independence of fault locations.

## 52. The BB8 pipeline separates two interventions

The contribution is the checked chain from an accepted nominal Maxwell input to a conditional logical risk, with both physical and statistical controls. Inverse capacitance enters the four-transmon Hamiltonian. The driven map feeds one scheduled window, retaining coherence inside each leakage sector. The registered Pauli replacement failed the BB8 absolute guard; its largest discrepancy was 0.009784 against 0.001. Corrected alignment follows semantic measurement indices, without moving measurement or reset. Then frozen BP+OSD scores the exact conditional law. In the shown X context the full arm is worse than its own matched product but better than the physical cross-terms-removed arm. The difference between the two own-matched contrasts is about 1.61×10⁻⁴, below the working floor. All 48 sampled physical/control differences include zero in their simultaneous 95 percent intervals. Exact scoring removes sampling error from the model expectation, not uncertainty in dynamics, EM or readout. Next, state what would be needed to carry this pipeline to physical spacing.

**Defense question:** How can the two effects have opposite signs in one context?

**Suggested answer:** Turning off cross-pair terms changes the physical dynamics and can change both pair marginals. The own-matched product keeps the full process’s prepared marginals and changes only their dependence at the insertion.

## 53. Q2 | D4–D5 coupling falls at the available gaps

Each marker is a separate electrostatic simulation at the indicated metal-edge gap. Dan’s fourth primary matrix is archived at producer commit 31894aa with its solver inputs and audit records. The nominal 100 micrometer matrix uses the same stack and terminal order. Read the left panel as branch capacitance, minus the D4–D5 off-diagonal entry of the signed Maxwell matrix. Read the right panel as the coefficient of a charge interaction obtained from the full inverse matrix. Increasing the gap from 80 to 160 micrometers approximately halves both quantities. The other links need not change by the same fraction. These calculations establish a change in electrical coupling; the subsequent gate and circuit simulations establish its conditional logical effect.

**Defense question:** Is the capacitance directly a ZZ frequency?

**Suggested answer:** No. The full inverse supplies charge-operator coefficients; the multilevel Hamiltonian and control evolution determine the gate response.

## 54. Q2 | The fixed pulses still exceed the leakage limits

Compare the two rightmost geometries with the same pulses. At 120 micrometers the full process exceeds the 99 percent target overlap but has 0.934 percent worst-input leakage. At 160 micrometers worst leakage falls to 0.589 percent, yet overlap also falls, to 98.990 percent. Mean leakage at 160 micrometers is 0.163 percent, above its own 0.10 percent limit. Even with the four cross terms removed the worst leakage is about 0.440 percent. The separate bounded pulse search at 160 micrometers did not yield a candidate meeting the training freeze criteria. These two gate objectives explain why a lower conditional decoded failure rate, considered next, does not qualify the wider spacing for fabrication.

**Defense question:** Does the 99.22% full-arm overlap at 120 µm qualify the gate?

**Suggested answer:** No. The observed mean and worst leakage were about 0.232% and 0.934%, both above 0.10%.

## 55. Q2 | 160 µm has the lowest full-process failure

Read the blue full-process markers across the four gaps. Each is the probability of at least one incorrect logical bit in one complete three-round shot, with dark continuation and a fair leaked readout bit. The bars span the six response rules and the markers are offset for readability. Moving from 120 to 160 micrometers lowers the marked X rate from 8.062495 to 8.014433 percent and the Z rate from 7.992236 to 7.948059 percent. This ordering persists when each response rule is compared separately. The orange squares remove dependence at fixed output marginals; the purple diamonds switch off physical charge couplings at the same spacing. Neither control changes the frozen decoder or nominal pulses.

**Defense question:** Do these data already tell us the optimum spacing?

**Suggested answer:** They rank four discrete fixed-pulse layouts under the declared model. A minimum safe spacing also needs gate, readout and EM qualification.

## 56. Q2 | The 160 µm advantage survives both refinements

Start from nine levels and a 0.0125 nanosecond step. The middle column halves the step; the right column increases the basis to eleven levels while retaining the original step. Each entry is the largest absolute shift in full-process BP+OSD failure across both bases and all six response rules, in percentage points. At each resolution the 160 micrometer gap gives the lowest failure in all twelve matched contexts. Across those comparisons its smallest lead over the next-lowest layout is 0.04173 percentage points, compared with a largest observed numerical shift below 0.000031 percentage points. This comparison tests the propagation at fixed matrices and readout; it does not estimate uncertainty in a manufactured device.

**Defense question:** Does this establish that a 160 µm device will outperform a 120 µm device?

**Suggested answer:** No. It establishes the ranking for the tested model and numerical refinements; engineering gates, EM margins and hardware readout remain separate.

## 57. How many failed shots had endpoint leakage?

A leakage flag here means that at least one transmon is outside the computational subspace at the end of the physical two-CNOT block. Failure means the decoder predicts either logical bit incorrectly after three rounds. The left table divides the joint probability of leakage and failure by the total failure rate. The lower right uses a different denominator: it asks how often shots with leakage fail. At 160 micrometers about half of those shots fail, but only about fourteen to fifteen in ten thousand shots have endpoint leakage. That makes the share of failures coincident with leakage less than one percent in each basis. This accounting does not say which individual failures an intervention could prevent.

**Defense question:** Is the fraction of failed shots with leakage the fraction that a reset would prevent?

**Suggested answer:** No. It measures coincidence. The next slide evaluates a specific ideal reset using the same sector weights.

## 58. What changes after a selective reset?

The intervention acts at the same boundary as the leakage accounting. For each of the sixteen branches it inserts a computational zero only on the flagged transmons and clears their flags. The other transmons keep their full joint density matrix, and the branch keeps its original probability. The no-leakage branch is unchanged. Each output then passes through the same remaining noisy circuit and the same frozen detector-only decoder. The table shows the net difference over all shots, not just over the leaked ones; the positive signs mean less failure after reset. No reset error or additional time is modeled. This ideal operation returns population to the computational subspace without reconstructing a lost logical amplitude.

**Defense question:** Were the flags supplied to BP+OSD to obtain the reduction?

**Suggested answer:** No. Only the simulated intervention reads the flags. Both failure probabilities use the same detector-only decisions.

## 59. One waveform per gap meets the modeled gate targets

The original study transferred a single waveform to all four layouts. The recalibration instead adjusts the flux holds, microwave rotations and frames separately for each gap, keeping the total duration fixed. Each resulting waveform is frozen before evaluation. Read down the first column: the worst endpoint leakage drops from about 1.80 percent to 0.069 percent. Read across the second row: all four worst-input values now lie below the 0.10 percent limit. The separate mean leakage and target overlap requirements also pass. Numerical refinement checks the same waveforms without training them again. These results qualify the modeled full gates under the stated checks; they do not measure an experimental pulse or establish robustness to flux offsets.

**Defense question:** Did retuning eliminate leakage?

**Suggested answer:** No. The population outside the computational space decreased but stayed nonzero.

## 60. Three controls answer three different questions

Start with one physical gap, memory basis and leakage-response rule. For the first comparison, keep the output of each pair at the prepared input but remove dependence between the pairs. For the second, keep the pulse and remove four Hamiltonian coefficients. That intervention can change the pair outputs themselves, so it is a different control. For the third, keep the physical layout and compare the original full process with the recalibrated full process. The chart that follows later uses this third comparison vertically at a fixed gap. Comparing recalibrated points at different gaps changes both the layout and the waveform together.

**Defense question:** Which comparison isolates the effect of changing the waveform at a given layout?

**Suggested answer:** Compare original full against retuned full at that same gap.

## 61. Q1 | Dependence after pulse recalibration

Hold the metal fixed and vary the four cross-pair terms. The pulse is tuned at nominal strength, then frozen at the other four points. At each point the independent control matches the flagged output of both pairs for the prepared input. Compare rows at the same column to isolate dependence. At nominal coupling the full process raises X failure slightly and lowers Z failure relative to its own match. To test doubling, move across a single row and divide by that row’s zero value. No tested setting doubles risk. The exact signs describe a specified finite model; they are not measurements of the signs on a device.

**Defense question:** Is a matched control equivalent to switching off coupling?

**Suggested answer:** No. Matching keeps each prepared pair output. Switching off coupling changes the Hamiltonian.

## 62. Read one spacing before comparing four

Read the original and retuned percentages within the X column first. The new rate is lower, so retuned minus original is negative. In the Z column the same subtraction is positive. Percentage points measure an absolute difference between rates: these numbers are neither relative percent reductions nor counts from a fresh sample. These are exact finite-model probabilities at the reference resolution with BP plus OSD, dark continuation and a fair leaked measurement bit. On the next plot, the two numbers in each column are the blue and orange markers at the rightmost spacing. Comparing those markers vertically repeats precisely this calculation.

**Defense question:** Are the two columns two logical bits in the same shot?

**Suggested answer:** No. They describe separate X- and Z-basis memory experiments.

## 63. Q2 | Retuning improves X memory and worsens Z memory

Compare the two markers at a single gap before moving horizontally. In X the recalibrated point is always lower; in Z it is always higher. The same direction holds for the full set of tested decoders, leakage responses and numerical resolutions. The vertical comparison changes the pulse at fixed geometry. Moving across the recalibrated points instead changes both geometry and waveform, so it ranks combinations rather than isolating a spacing effect. The same-gap physical off test removes only cross-pair coefficients and keeps the waveform fixed. Its largest ratio is far from two under both policies. No interpolation or untested spacing follows from these four calculations.

**Defense question:** Which spacing wins after recalibration?

**Suggested answer:** 160 µm for X and 80 µm for Z. Under the plotted response the Z lead over 160 µm is only 0.000315 pp.

## 64. Returning to the qubit levels does not guarantee a correct gate

The endpoint flag partitions the failed shots into two disjoint groups. Every percentage point in this slide refers to all attempted shots, so the signed contributions can be added. After pulse recalibration the leaked contribution decreases. The increase among failures without endpoint leakage is larger and gives the net increase in Z failure. The computational-return sector is not replaced with a perfect gate, a fresh qubit or a random Pauli. Its joint quantum state retains coherent gate errors, then continues through the scheduled SI1000 circuit. Flags are not sent to the decoder and no outcomes are discarded. This decomposition locates the increase without identifying a unique physical mechanism.

**Defense question:** Can a transient excursion contribute to the no-leakage sector?

**Suggested answer:** Yes. The partition measures leakage at the block endpoint only.

## 65. Evaluate the gate and layout by decoded memory failure

The project connects one physical four-transmon site to a three-round decoded memory. The matched control answers whether dependence matters at fixed prepared pair outputs. The pulse comparison answers a different question: whether a waveform with less endpoint leakage protects the memory better. Both answers depend on the basis. None of the tested settings meets the twofold risk criterion, but that does not locate a crossover between points or establish a device design rule. The external BB72 benchmark is a separate software check and only one of three graph coordinates met its agreement band. Readout, delivered flux and electromagnetic uncertainties remain open before any spacing recommendation for hardware.

**Defense question:** What should a follow-up optimize?

**Suggested answer:** Evaluate both decoded memory bases under credible delivery and readout uncertainties, alongside gate metrics.
