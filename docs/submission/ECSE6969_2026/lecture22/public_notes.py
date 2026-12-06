"""Spoken script and rehearsal takeaways keyed by the visible Bloch-edition titles."""

SCRIPT = {
    'From Physical Layout to Logical Errors': (
        'Picture two gates running side by side. Suppose each gate looks exactly the same when inspected on its own. Could the memory still fail more often because of what the gates do together?',
        'The outcome of interest is a lost logical bit after decoding. The opening question is whether testing the two gate pairs separately gives enough information to predict that outcome.'),
    'Four Xmon islands model two BB8 links': (
        'Each cross is a superconducting island. Trace the solid link across the top row, then the one across the bottom. Those are the two intended gates. The dashed links connect different rows: the circuit never requests those gates, but the metal islands still interact.',
        'Disjoint wires in a circuit diagram need not be electrically independent on a chip. The four islands make that distinction visible.'),
    'Q1: Turn up the parasitic coupling without moving the transmons': (
        'Read left to right. The crosses stay put. Only the four orange links get stronger, until they reach their nominal values. At each point, compare the joint gate output with a control that keeps the individual pair outputs the same.',
        'Q1 isolates a change in the model’s coupling coefficients. Zero switches off four terms; it does not turn the remaining driven gates into perfect gates.'),
    'Q2: Move the rows to change the physical gap': (
        'Now watch the metal tips instead of the orange lines. Their separation grows from 80 to 160 micrometers. Each drawing is a new layout, so each needs its own electrical calculation.',
        'A physical gap is a different input from the Q1 multiplier. Moving metal can change several electrical properties at once; there is no direct conversion from the multiplier to micrometers.'),
    'How a chip layout becomes a logical failure rate': (
        'Follow the arrows. The layout gives a capacitance matrix. The matrix and the pulses give a gate output. The memory circuit produces measurements. The decoder makes a prediction that can finally be scored.',
        'Each step hands a different quantity to the next. A capacitance is an input to dynamics; a logical failure is a verdict on an entire memory shot.'),
    'X and Z memory label what is prepared and read out': (
        'Look at the green sphere: reset prepares zero, and the final measurement is in Z. On the blue sphere, a Hadamard after reset prepares plus, and the final measurement is in X. Each experiment prepares eight data qubits, runs three check rounds and scores two logical bits. The purple arrow shows how adding a phase gate prepares plus-i on one qubit.',
        'X and Z are two separate memory experiments, not the names of the two logical bits. Y is a reference for understanding the picture; the BB8 results compare X and Z.'),
    'From the Maxwell matrix to two CNOT slots in BB8': (
        'Start with the matrix on the left. Its inverse sets the charging part of the Hamiltonian. Add the junction terms and the applied pulses, then evolve the four transmons. On the right, their joint output takes the place of two CNOTs.',
        'The circuit receives the operation produced by the pulse simulation. Applying the two ideal CNOTs again would count those gates twice.'),
    'The residual is what remains after removing the intended gate': (
        'Imagine asking for a 180-degree rotation and getting 190 degrees. To describe just the error, undo the intended 180 degrees on paper. What remains is a ten-degree rotation. The little orange arc is that leftover error.',
        'Removing the ideal gate is a mathematical comparison. The angle belongs to this one-qubit example; it is not an angle measured for either BB8 gate.'),
    'Return and a correct gate are different questions': (
        'Start at level zero and aim for level one. In this example, 95 percent reaches one, 4 percent ends at zero and 1 percent ends at two. Count the bottom two levels together: 99 percent returned to the qubit space. Only 95 percent reached the intended level.',
        'A leakage check asks which levels are occupied. It can miss a wrong value or a wrong phase that stays inside the qubit levels.'),
    'Two error models pass different information to the next gate': (
        'On the left, the next gate acts on the actual quantum state, including its relative phase. On the right, a random draw selects an error pattern. One possible pattern is XX: the same draw flips two qubits together.',
        'Two distinctions matter here. Replacing coherent amplitudes with random Pauli patterns is one modeling choice. Making the two gate pairs independent is another. A Pauli model can still have correlated errors.'),
    'One matching measurement does not validate the next one': (
        'After one step, both models predict a flip about 0.76 percent of the time. Now repeat three times without measuring in between. Three small rotations add to a larger angle. Three random flips produce a flip only if their number is odd. The final probabilities separate: 6.70 versus 2.24 percent.',
        'One matching measurement does not establish that two models leave the same state for the next operation. Three repetitions illustrate that point; the actual BB8 block is inserted once.'),
    'The tested Pauli-plus-erasure shortcut missed the tolerance': (
        'Give both models the same input and ask about the same event. The largest allowed probability difference was 0.10 percentage points. The observed maximum was 8.64 points locally and 0.98 points in the BB8 test. Both exceeded the limit, so the calculation retained the joint quantum state within each leakage sector.',
        'The numbers measure disagreement between two predictions, not the chance that the memory fails. Only the tested gate approximation was rejected; the circuit’s scheduled noise still applies.'),
    'Only two of 96 CNOT slots change in BB8': (
        'Count the grid: eight CNOTs per layer, four layers per round, three rounds. That makes 96 slots. Now find the two highlighted slots in the first layer of round one. A single four-transmon simulation supplies both gates together.',
        'The experiment changes one place in an otherwise common circuit. It does not simulate all 96 CNOTs from pulses or repeat the physical block every round.'),
    'What is simulated at the other 94 CNOT positions?': (
        'Take the ordinary CNOT from wire 1 to wire 12. When both qubits are in their computational space, the model applies the intended CNOT and then a noise step: 99.9 percent identity, 0.1 percent shared across fifteen Pauli faults. At the two highlighted slots the pulse output replaces the ideal gates. The scheduled noise still acts once on the live qubits. Even the measurement has its own error probability: 0.005 here.',
        'SI1000 specifies noise at different circuit locations. Its parameter 0.001 is neither a universal error rate for every operation nor the final logical failure rate. A failed shot alone cannot identify the gate responsible.'),
    'The ancilla reads parity, not the two individual bits': (
        'Imagine the ancilla as a bit that toggles once for each one. For 00 it never toggles. For 11 it toggles twice and ends in the same place. For 01 or 10 it toggles once. It tells us even or odd, but cannot say which data bit was one.',
        'A check supplies partial information. Two changes can cancel in one parity, which is why the decoder needs a pattern of clues rather than a single alarm.'),
    'A detector is a change relative to an expected parity': (
        'Take the same check in rounds one and two. In this BB8 detector, the reference expects the two readings to agree. If the first reads zero and the next reads one, their parity is odd: detector 4 fires.',
        'A detector is a bit computed from measurements. A one says that this parity disagreed with its expected value; it is not yet a wrong logical bit.'),
    'What is a decoder? A rule for interpreting incomplete clues': (
        'An odd parity fits at least two stories: only A flipped, or only B flipped. Suppose only the first story changes a logical bit. The clue alone cannot settle which story happened. The decoder uses the full pattern of sixteen clues and a noise model to predict two logical flips.',
        'BP+OSD is the rule that makes that inference in this study. Its job is to predict the logical effect; it need not reconstruct every physical error. It never sees the answer used to score its prediction.'),
    'Score the shot once: did either logical prediction disagree?': (
        'Follow the fork. The same 32 measurements give the decoder sixteen detector bits and give the evaluator two observed logical bits. In this example the prediction is 00 and the observed result is 01. One disagreement adds one failed shot. If the result had been 11, that would still add only one.',
        'The score is per complete three-round shot, not per detector, bit or round. The record and prediction shown are illustrative; they are not a particular archived BP+OSD decision.'),
    'Why an independent control? Equal fault rates can change the clues': (
        'Look at either fault separately: it happens ten percent of the time in both pictures. When they always happen together, neither occurs alone, so parity never changes. When they are independent, only A flips nine percent of the time and only B flips another nine percent. That gives eighteen percent odd parity.',
        'The individual fault rates do not tell us how often faults coincide. That missing information can change the evidence available to a decoder. Eighteen percent is the toy parity probability, not BB8 logical failure.'),
    'Two different joint outputs enter the same memory test': (
        'The upper branch keeps the actual four-transmon output. For the lower branch, keep what each pair looks like on its own, including leakage, then take the product of those two pair states. Send each branch separately through the same remaining circuit and the same decoder.',
        'The matched control preserves more than a pair’s error percentage: it preserves its complete output for the prepared input. A difference in decoded risk then probes the dependence removed between pairs.'),
    'Read horizontally: turn up coupling without moving the metal': (
        'Pick one curve and follow it from left to right. The metal stays at 100 micrometers and the pulse stays fixed. Only the four cross-pair coefficients change. The vertical axis is the chance of at least one wrong logical prediction after three rounds. The shading spans six assumptions about leakage response.',
        'This reading asks what happens as coupling changes for one model. To test doubling, compare that curve with its own value at zero coupling. No tested point doubled it; the shaded range is not a confidence interval.'),
    'Read vertically: hold coupling fixed and compare the two arms': (
        'Now stop at nominal strength. In the X panel, compare the two ends of the green bracket: full risk is about 8.182 percent and matched risk about 8.132 percent. The gap is about 0.050 percentage points. In Z the ordering reverses. The retuned pulse also gives opposite signs in X and Z.',
        'The horizontal coordinate has not moved. This gap isolates pair dependence under the specified model and response. A positive difference in X does not imply that correlations always make memory worse.'),
    'The sample did not resolve the small modeled difference': (
        'Count failed records instead of adding their probability weights. The original full process failed 4,082 times in 50,000 attempts: 8.164 percent. Its match failed 4,158 times: 8.316 percent. The sample puts full below matched, although the exact model puts it slightly above. The interval on the slide contains zero.',
        'An exact model sum and a finite sample can give different orderings for a tiny effect. These shots did not establish the sign of the full-minus-matched difference.'),
    'Recalibration cuts gate leakage at every spacing': (
        'Q2 actually moves the metal. Each gap has its own matrix. At any one gap, compare the original and retuned bars: the retuned waveform leaves less population outside the qubit levels. Even the worst input is below the dashed leakage target at each gap.',
        'This is a gate-level result. The pulses were optimized for leakage and overlap; to find out whether the stored information is safer, the next slide runs each gate through the decoder.'),
    'Q2 | Retuning improves X memory and worsens Z memory': (
        'Choose 160 micrometers and compare the two pulses vertically. In X, failure falls from 8.014 to 7.773 percent. In Z, it rises from 7.948 to 8.338 percent. The same directions hold at all four gaps. The separate full/off comparison keeps the pulse but removes four physical coupling terms and recalculates the gate.',
        'Better gate leakage can accompany worse logical performance in one basis. Also keep the controls straight: switching off physical couplings can change each pair’s output, whereas matching preserves those outputs.'),
    'Evaluate the gate and layout by decoded memory failure': (
        'Q1 showed that matching each pair on its own did not guarantee the same decoded risk. Q2 showed that reducing leakage improved X memory but worsened Z memory at every tested gap. The lowest retuned Z rate at 80 micrometers barely differs from the one at 160. That is too little to recommend a fabrication spacing.',
        'Judge a proposed layout and pulse by the memory task in both bases. The conclusions hold for the simulated circuit; hardware guidance also needs uncertainty bounds on the electrical model, pulse delivery and readout.'),
    'Questions and discussion': (
        'Thank you. What would you like to look at more closely?',
        'Pause for questions. Use the following figures only when they help answer the question asked.'),
    'Palace extracts capacitance from four voltage solves': (
        'Raise the voltage on one conductor and ground the other three. Repeat with each conductor in turn. Together those solutions give the capacitance matrix. The gate calculation inverts the whole matrix.',
        'The electrical response belongs to a coupled four-island system. Taking the reciprocal of one entry would not give its charging interaction.'),
    'Q2 | D4–D5 coupling falls at the available gaps': (
        'Compare the two end points. As the rows move apart, the two data islands couple less strongly. Roughly halving this coupling does not mean the memory fails half as often.',
        'The electrical change is upstream of the pulses, syndrome measurements and decoder. Those steps determine whether a physical interaction becomes a logical error.'),
    'A Z check reads parity without reading the data': (
        'For 10, the ancilla toggles once. Now consider a superposition of 00 and 11: both components have even parity, so both leave the ancilla at zero. Reading zero does not reveal which even component the data occupy.',
        'The measurement can distinguish parity sectors while preserving a superposition within a sector. That is why an ancilla can extract a syndrome without reading out the encoded information.'),
    'Q1 | With retuning, dependence still has opposite signs': (
        'Take the pulse tuned at nominal coupling and hold it fixed through the sweep. Compare full with its own matched output at the rightmost point. The exact difference is +0.00142 percentage points in X and −0.03242 in Z under the reference response.',
        'Retuning makes the X contrast especially small. Read each pair of curves within its own panel: the two vertical scales differ, and neither plotted sign is a hardware measurement.'),
    'Returning to the qubit levels does not guarantee a correct gate': (
        'At 160 micrometers, split Z-memory failures into two groups: leakage present at the block endpoint, or absent. After retuning, the first group contributes 0.06855 percentage points less to total failure. The second contributes 0.45877 more. Adding the unrounded changes gives a net increase of 0.39021 points.',
        'Both contributions use all shots as their denominator, so they can be added. The split locates the increase among shots without endpoint leakage; it cannot identify a unique error or rule out temporary leakage.'),
}
