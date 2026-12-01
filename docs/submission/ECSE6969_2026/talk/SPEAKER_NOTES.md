# Two neighboring gates in a BB8 quantum memory

ECSE 6969 · December 8, 2026 · William Aguilar Calvo and Dan Fiumara

**Rehearsal target: 11:00** of prepared remarks, before questions. No official time limit was found in the local course/project materials. The times include pointing at figures and short pauses. The script does not assign speakers. The same timed remarks and backup cues are in PowerPoint's Notes pane.

**Running outline:** question and layout 0:00–1:50 · controlled experiment and Pauli test 1:50–3:55 · central coupling curves and sign uncertainty 3:55–6:55 · four gaps and gate qualification 6:55–9:10 · leakage, reset and conclusion 9:10–11:00.

**For questions:** open the [56-slide backup PPTX](../../../presentations/BB8_RESEARCH_LECTURE/final-four-gaps/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pptx) separately. In its slide show, type a slide number and press Enter. The links below jump to the corresponding page of the **final-four-gaps** PDF. The backup is outside the timed talk.

## 01 · Two neighboring gates in a BB8 quantum memory · 0:00–0:55

Two gates in a quantum circuit can use entirely different qubits and still interact on a chip. If we know what happens to each gate pair separately, do we know enough to predict a memory failure? That is the question behind this talk.

Di Bella already showed that rerouting a BB memory can change decoded failure. Changing a route can change the faults on each pair as well as which faults occur together. We ask a narrower question: keep one physical site, and keep the output of each pair the same. Does it matter to the decoder which outputs occur together? In our eight-data-qubit example the answer depends on which logical observable we read. Let me show you the two pairs.

Backup: [47](../../../presentations/BB8_RESEARCH_LECTURE/final-four-gaps/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pdf#page=47) for Di Bella's six-cycle BB72 X-sector routing study; 48 for the BB8 contribution. Those are different comparisons.

## 02 · Two intended gates share four other interactions · 0:55–1:50

On the left, each cross is a superconducting island. Follow the top row from the green check ancilla X1 to the blue data qubit D5. The lower row gives a second gate from X0 to D4. The facing metal tips within either gate pair are twenty micrometers apart. The hundred micrometers marked vertically is the gap between the rows, measured at their tips.

Now look at the dashed links on the right. The circuit requests neither a vertical gate nor a diagonal gate, but all four cross-pair interactions enter the electrical model. We extract the capacitance matrix, invert it to obtain the charge couplings, and propagate the four driven transmons together. This gives a local gate process, not a simulation of an entire chip.

Backup: [19](../../../presentations/BB8_RESEARCH_LECTURE/final-four-gaps/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pdf#page=19) for SQuADDS island geometry; 20–25 for stack, Palace, numerical limits and inverse capacitance; 28–30 for the flux-CZ and target rotations.

## 03 · Replace two CNOTs once, then score the whole shot · 1:50–3:00

Our bivariate bicycle code, BB8, encodes two logical qubits in eight data qubits; another eight qubits measure the checks. One shot runs three rounds. Out of ninety-six CNOT slots, we replace just these two, in the first layer of the first round. The other ninety-four stay on the circuit schedule. The original noise is applied once at its scheduled locations.

Now fork that one insertion. One branch keeps the joint output. For the other, take the output of each pair on the actual prepared input, including its internal quantum state and its leakage. Multiply those two marginals. Each pair on its own looks exactly the same; what has changed is the dependence between pairs. Rebuild this control at every coupling setting. Both branches go through the same remaining circuit and the same decoder. If either logical prediction is wrong, count one failed shot, even if both bits are wrong. We never divide by three to call this a per-cycle rate.

Backup: [27](../../../presentations/BB8_RESEARCH_LECTURE/final-four-gaps/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pdf#page=27) for the two highlighted slots; 8 and 13–18 for code, memory bases, schedule, decoder and corrected baseline; 38–40 for product construction and exact scoring.

## 04 · The Pauli approximation failed its event test · 3:00–3:55

Why bother carrying a quantum state at the insertion? A much cheaper option would be to draw a random Pauli fault and add an erasure with an average probability. But a random draw loses information about phase, and leakage can depend on the input. We tested that shortcut on the same preparations and the same observable events as the coherent model, keeping leaked trials in the denominator.

Our absolute tolerance was one thousandth in event probability. The worst discrepancy was about 0.086 locally and about 0.0098 in the BB8 test. Even the smaller misses by almost a factor of ten. So we keep a leakage label for each transmon and the joint state of the survivors within each sector. The decoder sees detectors, not those labels. The ordinary scheduled noise is unchanged.

Backup: [35](../../../presentations/BB8_RESEARCH_LECTURE/final-four-gaps/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pdf#page=35) for Pauli weights, absolute and relative guards; 34 for the residual gate and 36–37 for coherent return and the scope of the flag reduction.

## 05 · Coupling changes the two memories differently · 3:55–5:40

This is the main result. The horizontal axis is a multiplier on just the four dashed couplings. Zero turns them off; one restores their nominal strengths. No island moves, the intended gates are still driven, and the pulses do not change. Both panels use the same vertical scale: the percent of three-round shots that fail. The circles keep the full process. Each open square is its own matched product, rebuilt at that precise setting. The five markers are the calculations; the connecting lines just guide the eye.

Start on the left with X memory, which prepares and reads in the X basis. Follow the blue circles across: turning on the coupling actually lowers the full rate, from about 8.24 to 8.18 percent. Now stay at the rightmost point and look down to the square. Its rate is about 8.13 percent. At that same coupling, keeping dependence raises failure by 0.050 percentage points.

Now read the rightmost points in Z memory. The blue circle is below the open square. Keeping dependence lowers failure by 0.113 percentage points. Same site, same controls, opposite signs. These are exact probabilities under a particular response: a gate touching a leaked qubit does nothing, and a leaked measurement gives a fair bit. They are not measurements of hardware.

Backup: [42](../../../presentations/BB8_RESEARCH_LECTURE/final-four-gaps/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pdf#page=42) for the six-response bands (model ranges, not confidence intervals); 4 and 26 for the coupling multiplier; 44–45 for decoder and readout sensitivity.

## 06 · No doubling; the sample did not resolve the sign · 5:40–6:55

There are two quite different ways to read those curves. To test for doubling, follow one curve horizontally and divide its value by that same curve's zero value. Full over full at zero; matched over matched at zero. Zero is still a driven multilevel gate. Across both bases, both curves and all six leakage responses, the largest rise was 2.15 percent. Doubling would require a hundred percent rise. None of the five settings doubled risk.

The vertical separation at nominal coupling asks about dependence. Can we resolve its sign by sampling? In X memory there were 4,082 failures for the full process against 4,158 for its match, out of fifty thousand shots each. The sample points the other way. Its simultaneous interval spans both zero and the exact positive difference. In fact all forty-eight nominal contrast intervals cover zero. Summing probabilities exactly removes sampling error inside the model. It cannot remove uncertainty about which model describes a chip.

Backup: [41](../../../presentations/BB8_RESEARCH_LECTURE/final-four-gaps/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pdf#page=41) for the fixed cohort, component intervals and simultaneous contrasts; 43 for own-zero ratios; 48 for the contrast between switching couplings off and removing dependence. Cohort: master seed 2026111007, two streams, 50,000 per configuration, fixed stopping; the 5,000 checkpoint is included, not additional.

## 07 · Four physical gaps give a separate spacing test · 6:55–8:10

Now we actually move the rows. The horizontal axis is a metal-edge distance. Each of the four points has its own electrostatic extraction. The coupling between the data islands roughly halves from eighty to one hundred sixty micrometers, but moving metal can also change the intended gates. That is why we cannot just relabel the previous axis in micrometers.

The chart shows the full process with the same hundred-micrometer pulses at all four gaps. Compare the last two points: in X the failure rate falls from about 8.062 to 8.014 percent; in Z it falls from 7.992 to 7.948. The widest gap ranks lowest in each basis under each of the six response rules, even when we refine the propagation.

For spatial doubling the reference changes. At each gap divide full risk by the risk with the four cross couplings switched off at that very gap. The largest of ninety-six reference ratios was 1.01943. That ranks tested models; it does not yet qualify a spacing.

Backup: [51](../../../presentations/BB8_RESEARCH_LECTURE/final-four-gaps/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pdf#page=51) for full, own-matched and off arms across all four gaps; 5 for the moving metal tips, 49 for coupling, 52 for basis/time refinement and 56 for the same-gap ratio.

## 08 · The widest gap still misses the gate targets · 8:10–9:10

Why not recommend one hundred sixty micrometers? These rows measure a different outcome: the driven two-CNOT block itself. At one hundred twenty micrometers the gate clears the overlap target, but its worst input loses almost one percent of its population from the computational space. The allowed loss is a tenth of a percent.

Moving to one hundred sixty reduces that worst loss to 0.589 percent. That is better, but still nearly six times the limit. The mean loss also exceeds its limit, and overlap now falls just below ninety-nine percent. A separate bounded retuning search there did not produce a pulse ready for independent testing. Numerical refinement supported the decoded ranking with fixed pulses; it did not repair the gates or establish an electromagnetic uncertainty margin.

Backup: [50](../../../presentations/BB8_RESEARCH_LECTURE/final-four-gaps/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pdf#page=50) for overlap and both leakage metrics across all four gaps; 32 for worst coherent input; 55 for remaining pulse, readout and EM checks.

## 09 · Leakage in a failed shot is not a reset benefit · 9:10–10:15

Stay at one hundred sixty micrometers. Suppose we look only at the shots with endpoint leakage. Roughly half of them fail. That sounds serious until we change the denominator: very few shots had a leaked transmon at the end of the physical block. Among all the failed shots, only about nine in a thousand had that endpoint flag, in either memory. That is a coincidence calculation; it cannot tell us which failures could be prevented.

For that we tried an intervention. Set only the flagged transmons to zero, keep the other qubits' joint state and each branch's original weight, then run the same remaining circuit. We give the decoder no flags and charge the reset no time or error. Failure per shot falls by about five thousandths of a percentage point in X and eight and a half thousandths in Z. Reset returns population to the qubit space. It cannot reconstruct the information that left.

Backup: [53](../../../presentations/BB8_RESEARCH_LECTURE/final-four-gaps/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pdf#page=53) for the conditional denominators; 54 for the selective reset, including the separate 120 µm result.

## 10 · Pair dependence matters; safe spacing remains open · 10:15–11:00

The useful control is the one that keeps each pair's output intact. It shows something that a coupling strength alone cannot tell us: in this BB8 model, keeping the dependence raises nominal X failure and lowers nominal Z failure. The sampled records could not resolve those signs. Moving the rows is a separate experiment. One hundred sixty micrometers is the lowest-risk layout we tested with these pulses, but the gates still fail qualification.

Dan Fiumara ran the spacing electrostatics and extracted the three additional capacitance matrices. William Aguilar Calvo modeled the driven gates, integrated them into BB8 and compared decoded failure. The next decision needs qualified pulses and checked readout and electromagnetic margins. Thank you.

Backup: [56](../../../presentations/BB8_RESEARCH_LECTURE/final-four-gaps/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pdf#page=56) for the conclusions and roles. **Only if asked about Bravyi:** jump to [46](../../../presentations/BB8_RESEARCH_LECTURE/final-four-gaps/BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture.pdf#page=46). This separate BB72 benchmark converts a block failure fraction q over six noisy cycles to a per-cycle rate of 1 − (1 − q)^(1/6). Only the secondary p = 0.004 physical-noise marker was consistent, with the primary 0.003 and secondary 0.005 inconclusive. It neither calibrates BB8 nor shares its per-three-round-shot metric. Return to short slide 10 after questions.
