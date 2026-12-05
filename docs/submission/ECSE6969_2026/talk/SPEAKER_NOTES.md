# Two neighboring gates in a BB8 quantum memory

Rehearsal target: 11:00, including time to read the plots. Page cues refer to the [current simulation report](../report/Final_Report.pdf).

## 01 · Two neighboring gates in a BB8 quantum memory · 0:00–0:55

Two gates can act on different qubits and still interact through the chip. Di Bella showed that changing the routing can change decoded failure. This study asks a narrower question: if each gate pair gives exactly the same output on its own, can dependence between the pairs still change the outcome of a memory experiment? A second experiment asks whether moving the pairs apart or recalibrating their pulses helps. The answer depends on which memory basis is being protected.

Backup: [Report p. 1](../report/Final_Report.pdf#page=1), research questions and relation to prior work.

## 02 · Two intended gates share four other interactions · 0:55–1:50

Trace the top pair from X1 to D5, then the bottom pair from X0 to D4. The gap between tips within a row is twenty micrometers. The nominal hundred-micrometer gap is vertical, measured between facing metal edges. The two rows carry intended gates, but each island also interacts with each island in the other row. Those four dashed links enter the same capacitance matrix. Inverting the matrix gives charge coefficients for the joint four-transmon simulation. A single capacitance value is not a gate error probability.

Backup: [Report p. 3](../report/Final_Report.pdf#page=3), metal layout, links and insertion slots.

## 03 · Replace two CNOTs once, then score the whole shot · 1:50–3:00

BB8 stores two logical qubits in eight data qubits. A shot runs three syndrome rounds. Only two of the ninety-six CNOT slots are replaced, together, in the first layer of round one. The remaining ninety-four follow the original noisy circuit. Point first to the full process and then to its control. The control takes the two complete pair outputs for the actual preparation and forms their product. This preserves each pair’s internal state and leakage while removing dependence between pairs. Both arms use the same decoder. If either logical bit is predicted incorrectly, the entire shot counts as a failure. The rate is per shot, not per round.

Backup: [Report p. 4](../report/Final_Report.pdf#page=4), matching and scoring.

## 04 · The Pauli approximation failed its event test · 3:00–3:55

Could random Pauli faults and an average erasure replace the simulated gate? The original screening test allowed an absolute error of one thousandth in each event probability. The local discrepancy reached 0.086, and the BB8 discrepancy reached 0.0098. This is why the joint state is retained within each leakage sector. In particular, if all four transmons end inside the qubit levels, the actual gate output continues through the circuit. Phase or rotation errors can remain. There is no automatic reset or replacement with a perfect gate. Scheduled SI1000 noise still applies and the decoder sees detectors, not flags.

Backup: [Report p. 4](../report/Final_Report.pdf#page=4), coherent return and flagged continuation.

## 05 · Coupling changes the two memories differently · 3:55–5:40

Start with the original pulses. Point along the horizontal axis: zero removes the four cross-pair coefficients and one restores them. Nothing moves and the pulse stays fixed. A circle gives full-process failure; the square is its own matched control, rebuilt at that coupling. The five markers are the evaluated strengths. The lines are visual guides.

Now compare vertically at strength one. In X memory the circle is above the square: dependence raises failure by about 0.050 percentage points. In Z the circle is below it: dependence lowers failure by about 0.113 points. These are exact probabilities in a finite model, for a specified leakage response. The comparison tests dependence, whereas moving along one curve tests a change in physical coupling. Those questions need different controls.

Backup: [Report p. 5](../report/Final_Report.pdf#page=5), both pulse policies and all coupling curves.

## 06 · No doubling; the original sample did not resolve the sign · 5:40–6:55

For doubling, divide each curve by its own zero-coupling value. Zero is still a driven gate. The largest original BP+OSD ratio was 1.02155; the recalibrated maximum was 1.00546. Neither sweep reached two. For the recalibrated sweep, the pulse was tuned at nominal strength and then frozen.

The counts on the right are from the original cohort. Fifty thousand shots per arm produced an X difference of minus 0.152 percentage points; the simultaneous interval contains zero and the positive model result. All forty-eight original contrast intervals include zero. The bottom strip gives the separate recalibrated model comparison: full minus matched is slightly positive in X and negative in Z. An exact model sign is not a sign resolved experimentally.

Backup: [Report pp. 5–6](../report/Final_Report.pdf#page=5), own-zero ratios and sampled records.

## 07 · Retuning lowers X failure and raises Z failure at every gap · 6:55–8:10

Now the horizontal axis is a physical distance, with a separate electrostatic extraction at each point. Blue transfers the original hundred-micrometer pulse to all four gaps. Orange calibrates a waveform for each gap at the same duration. Compare the markers vertically at any gap: orange is lower for X and higher for Z. This pattern holds across the tested response rules, decoders and numerical resolutions. Comparing orange points across gaps ranks layout–pulse combinations rather than isolating spacing alone.

The bottom strip asks a different question. At each gap, switch off only the four parasitic terms while retaining that pulse. Even the largest full-to-off ratio was close to one under either policy. This does not establish a safe spacing.

Backup: [Report pp. 7–8](../report/Final_Report.pdf#page=7), recalibration and same-gap controls.

## 08 · Recalibrated gates meet the modeled leakage targets · 8:10–9:10

Read down a column. At eighty micrometers the worst endpoint leakage dropped from about 1.80 percent to 0.069 percent. Even the largest retuned value is below the 0.10 percent limit. Each full gate also meets the separate mean leakage and target-overlap requirements. The same frozen waveforms passed the time-step and basis refinements. These are numerical gate targets. They are not evidence that a fabricated device can deliver the waveforms with the assumed accuracy. Notice too that leakage did not vanish, and passing all gate targets did not make both logical memories better.

Backup: [Report p. 7](../report/Final_Report.pdf#page=7), mean, worst and overlap values at all four gaps.

## 09 · Why can Z failure rise when leakage falls? · 9:10–10:15

Take the Z memory at one hundred sixty micrometers. Split failed shots into two mutually exclusive groups according to leakage at the block endpoint. The denominator in both rows is all shots. After recalibration the contribution from failures with leakage dropped by 0.06855 percentage points. The contribution from failures without endpoint leakage rose by 0.45877 points. Adding the unrounded changes gives the observed increase of 0.39021 points. This locates the increase but does not identify a unique physical error. A transmon can temporarily leave the qubit levels and return; even on return the state need not be correct.

Backup: [Report p. 10](../report/Final_Report.pdf#page=10), joint failure contributions; p. 9 for the separate original-pulse reset experiment.

## 10 · Choose pulses by decoded failure, not leakage alone · 10:15–11:00

Two conclusions answer the opening questions. Dependence changed decoded failure at the same pair marginals, with opposite signs in X and Z. And reducing endpoint leakage at every physical gap improved X but worsened Z. With recalibration, the lowest X failure was at one hundred sixty micrometers. The lowest Z failure was at eighty, but its lead over one hundred sixty was only 0.000315 percentage points in the reference comparison. The simulation therefore does not select a device spacing. Dan Fiumara carried out the spacing electrostatics. William Aguilar Calvo modeled the driven gates and compared their decoded outcomes.

Backup: [Report p. 10](../report/Final_Report.pdf#page=10), limitations and contributions; p. 9 for the separate BB72 software benchmark.
