# BB8 defense · presenter notes

## 1. From Physical Layout to Logical Errors

Dan · 0:00–0:13. If each neighboring gate looks identical in isolation, can their dependence still change the chance of losing a stored bit? Start with the four islands.

## 2. Four Xmon islands model two BB8 links

Dan · 0:13–0:28. Each cross is one transmon island. Follow the top pair, then the bottom pair. Those are the two intended CNOTs. The dashed links cross between pairs: these motivate both questions.

## 3. Q1: Turn up the parasitic coupling without moving the transmons

Dan · 0:28–0:46. Nothing moves. Watch only the orange links: the multiplier scales four cross-pair Hamiltonian coefficients from off to nominal. The intended links and the pulse stay fixed. At each setting compare the full process to a control with the same prepared pair outputs.

## 4. Q2: Move the rows to change the physical gap

Dan · 0:46–1:04. Now the metal moves. Compare the facing blue tips in the bottom insets: their gap grows from 80 to 160 micrometers. Each geometry needs its own electrostatic extraction. Later we score both the transferred pulse and a pulse retuned for each gap.

## 5. How a chip layout becomes a logical failure rate

Dan · 1:04–1:20. Trace the arrows: geometry gives a matrix; the driven solver gives a joint gate output; the memory produces measurements. Decoding gives the failure probability.

## 6. X and Z memory label what is prepared and read out

Dan · 1:20–1:55. Start with Z: reset each data qubit to zero. For X, prepare plus on each data qubit, equivalent to a Hadamard after reset. The check rounds establish the stabilizer information. Read the data in the same basis and use the checks to predict both logical flips. Y is a useful comparison: on one qubit, Hadamard then S prepares plus-i. That single-qubit recipe is not an encoded BB8 Y experiment.

## 7. From the Maxwell matrix to two CNOT slots in BB8

Dan · 1:55–2:19. Palace supplies capacitances. The inverse matrix, junction terms and pulses determine the Hamiltonian. Its evolution gives the output that replaces both named slots together.

## 8. The residual is what remains after removing the intended gate

Dan · 2:19–2:54. Follow the blue rotation to 190 degrees. The desired turn was 180. Compare with the ideal by composing with its inverse: the remaining ten degrees are the residual. This is a one-qubit illustration, not a fitted angle for the CNOTs.

## 9. Return and a correct gate are different questions

Dan · 2:54–3:28. Draw a bracket around the bottom two levels with your pointer. Both are valid qubit levels. The four percent on zero returned but did not reach the target. Return alone also says nothing about whether a relative phase is correct.

## 10. Two error models pass different information to the next gate

Dan · 3:28–4:08. A coherent rotation leaves a superposition. Its phase affects what the next gate does. In the alternative model a classical draw chooses an operator. XX, for example, can flip two qubits together. This is not the matched independent control introduced later.

## 11. One matching measurement does not validate the next one

Dan · 4:08–4:48. Start at zero. After one step match the flip probability. After three coherent steps the angles add; for three independent I/X draws the outcome flips only after an odd number of X draws. That gives 6.70 versus 2.24 percent. These are toy repetitions, not three BB8 insertions.

## 12. The tested Pauli-plus-erasure shortcut missed the tolerance

Dan · 4:48–5:35. Subtract the two event probabilities and take the largest absolute difference. The smaller observed maximum already exceeds the limit nearly tenfold. So the two-CNOT block keeps each sector’s joint state with its original weight. This rejects this candidate, not all Pauli models. The field solver also does not establish mesh or exterior-domain convergence.

## 13. Only two of 96 CNOT slots change in BB8

Dan · 5:35–6:05. Each round has four layers of eight CNOTs, making 96 positions in three rounds. Zoom into the first column: two slots, X0 to D4 and X1 to D5, are replaced simultaneously by one four-transmon process. The other six slots in that layer remain circuit gates.

## 14. What is simulated at the other 94 CNOT positions?

Dan · 6:05–7:13. Trace the ordinary pair: Stim CX 1 to 12 then DEPOLARIZE2 at 0.001 if both wires are live. That is the total weight of fifteen nonidentity Paulis, not the logical error rate. The two selected ideal CX instructions alone are removed: scheduled layer noise still acts once. With one leaked participant, only its live partner gets the reduced single-qubit channel; with neither live there is no target. Other scheduled reset, idle and readout errors remain. For example the ancilla measurement bit flips with probability 0.005.

## 15. The ancilla reads parity, not the two individual bits

Dan · 7:13–8:00. Point at the two controls feeding one ancilla. Starting at zero, it toggles once per one. The strings 00 and 11 both give even, while 01 and 10 give odd. Two flips can take 00 to 11 without changing the check. William will show what the decoder can do with clues like this.

## 16. A detector is a change relative to an expected parity

William · 8:00–8:30. Recall the ancilla. Now compare two of its readings. The expected parity of this comparison is zero. Here zero followed by one gives detector 4 equal to one. This is one clue among sixteen, not an announcement that a logical bit was lost.

## 17. What is a decoder? A rule for interpreting incomplete clues

William · 8:30–9:12. Think of an inference problem, not a machine that sees the error. Both explanations fit the same clue, but only one changes the logical bit in this toy. BP exchanges likelihood information under baseline priors. OSD uses the reliability ordering to obtain a consistent candidate. Its logical effect gives the prediction. BB8 needs two predicted bits. Only the evaluator can check them.

## 18. Score the shot once: did either logical prediction disagree?

William · 9:12–10:00. The vertical bar is just a separator. Follow the left branch: only detectors go to the decoder. Follow the right: final logical parities, relative to the reference, go to the evaluator. One disagreement is one failed shot. Two disagreements still count once. Having active detectors does not prevent a correct prediction.

## 19. Why an independent control? Equal fault rates can change the clues

William · 10:00–10:32. Each pair still has a ten percent fault chance. If they always coincide there is no odd result. Independently, A alone and B alone contribute nine percent each; both flip one percent of the time and cancel in this parity. The decoder consumes clues like these. Eighteen percent is a toy parity rate, not a BB8 logical failure rate.

## 20. Two different joint outputs enter the same memory test

William · 10:32–11:05. In the toy, only two scalar fault rates were matched. Here each full pair state, including its flags, is preserved. The arrows mean separate evaluations, not a mixture. With the decoder fixed, a difference in risk tests what dependence between the pairs contributes.

## 21. Read horizontally: turn up coupling without moving the metal

William · 11:05–11:45. Trace the green arrow over X. It scales four parasitic charge terms from off to nominal; the waveform stays fixed. Read one curve at a time. The plotted height is the probability that at least one logical prediction was wrong. The bands span six modeled leakage responses. No tested strength doubled its own curve’s zero-coupling rate.

## 22. Read vertically: hold coupling fixed and compare the two arms

William · 11:45–12:20. Point to the green bracket at the right of X. These are the full and matched probabilities at the same nominal strength. In Z the ordering reverses. Under the recalibrated nominal pulse the differences are +0.00142 and −0.03242 percentage points. Those are model signs.

## 23. The sample did not resolve the small modeled difference

William · 12:20–12:58. Each of those 4,082 is a record scored exactly as on the earlier fork. The graph takes a different route: sum model probabilities for all disagreements. The original sampled interval covers both zero and the exact positive contrast. Do not interpret a small exact sign as an experimentally resolved sign.

## 24. Recalibration cuts gate leakage at every spacing

William · 12:58–13:41. Now change the experiment: move the metal and extract a new capacitance matrix at each gap. Within each column compare full processes before and after recalibration. The target is endpoint leakage and overlap, not the decoded memory. The worst input now passes the leakage limit at all four gaps.

## 25. Q2 | Retuning improves X memory and worsens Z memory

William · 13:41–14:59. Read vertically at a fixed gap. At 160 micrometers X falls from 8.01443 to 7.77298 percent, while Z rises from 7.94806 to 8.33827 percent. This direction holds at every gap. Across retuned points both layout and waveform change. The full/off test disables four physical cross terms and recomputes evolution; it does not preserve pair outputs like matching does. Neither policy reached a factor of two in this test.

## 26. Evaluate the gate and layout by decoded memory failure

William · 14:59–16:00. First answer Q1: keeping the same prepared pair marginals did not guarantee the same decoded risk. Then answer Q2: less leakage at all four gaps did not improve both memories. The slight Z lead of 80 over 160 micrometers is not a spacing recommendation. Dan extracted the spacing electrostatics; William modeled gates and scored the memory. A device claim requires EM, flux delivery and readout margins.

## 27. Questions and discussion

Untimed. Pause here. The following pages are available only if asked.

## 28. Palace extracts capacitance from four voltage solves

Untimed. Excite one conductor at a time. Invert the whole extracted matrix, not individual entries.

## 29. Q2 | D4–D5 coupling falls at the available gaps

Untimed. Compare the end points: a lower coefficient is not a proportionally lower failure rate.

## 30. A Z check reads parity without reading the data

Untimed. Use the ket examples to explain why an ancilla can reveal a parity without reading both data values.

## 31. Q1 | With retuning, dependence still has opposite signs

Untimed. Read retuned full against its own matched product at each fixed strength.

## 32. Returning to the qubit levels does not guarantee a correct gate

Untimed. Split failed shots by endpoint leakage; the nonleaked contribution rose more than the leaked contribution fell.
