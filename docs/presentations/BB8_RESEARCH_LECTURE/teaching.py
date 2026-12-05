"""Worked examples for the long teaching edition. Keys refer to original slide numbers."""
from visual import Scene, Slide, NAVY, BLUE, ORANGE, GRAY, LINE
from retuned_defense import REPORT, Q2, rows


def panel(title, prompt, headings, cells, takeaway, notes, question, answer, source=REPORT, toy=True):
    s = Scene()
    s.text(40, 20, prompt, 26, NAVY, True)
    width = 1120 / len(headings)
    for j,(heading, lines) in enumerate(zip(headings,cells,strict=True)):
        x = 40+j*width
        s.rect(x,108,width-12,220,'#F1F5F8')
        s.text(x+17,124,heading,23,BLUE if j==0 else NAVY,True)
        for k, line in enumerate(lines):
            s.text(x+17,185+48*k,line,23,NAVY)
    s.line(40,364,1160,364,LINE,2)
    s.text(40,395,takeaway,24,BLUE,True)
    return Slide(title,s,('Pedagogical — illustrative example; ' if toy else 'Reconstructed — ')+source.split('/')[-1],notes,question,answer,[source])


def inserts():
    bridge={}
    bridge[2]=panel('Follow one shot from metal to memory','What has to happen before a chip layout can affect a logical bit?',
        ['1  Layout','2  Driven gates','3  Memory'],[['Move the two rows.','Their capacitances change.'],['Drive four transmons','with the chosen pulses.'],['Measure check parities.','Decode two logical bits.']],
        'The final score is the chance that either logical prediction is wrong.',
        'Begin at the right edge: the observable is a wrong logical prediction after three rounds. It cannot be read from a capacitance matrix alone. Follow the chain from left to right. Geometry changes electrical interactions. The waveform determines how those interactions act while two gates are being driven. That joint output enters the rest of the circuit, whose measured parities determine what a decoder can infer. Only one gate block is simulated at this physical level; the surrounding circuit and decoder provide a common test. Ask the audience to keep one distinction in mind throughout the lecture: leakage describes the gate endpoint, while logical failure describes the completed shot.',
        'Why not plot capacitance directly as an error probability?','Capacitance sets an interaction in the Hamiltonian. Gate dynamics, circuit propagation and decoding determine failure.')
    bridge[15]=panel('Score a shot: two wrong bits still count as one failure','Suppose the actual logical flips are (1, 0). What does each prediction score?',
        ['Prediction (1, 0)','Prediction (1, 1)','Prediction (0, 1)'],[['Both bits correct.','Shot succeeds.'],['One bit wrong.','Shot fails once.'],['Both bits wrong.','Shot fails once.']],
        'Count failed shots and divide by attempted shots, including those with leakage.',
        'The two entries are the two encoded logical bits in a single memory basis. They do not stand for the X and Z experiments, which are run separately. Imagine scoring the same completed shot against three hypothetical predictions. In the first case the prediction agrees with the actual flips. In the second, one logical bit disagrees. In the third, both disagree. The last two predictions have different numbers of wrong bits but the same block-failure score. The scoring procedure knows the true observable flips for evaluation; that truth is not an input to the decoder. During prediction the decoder receives only the detectors.',
        'Do three rounds give three independent failure observations?','No. All three rounds produce one detector record and one block-failure score.')
    bridge[29]=panel('Zero leakage can coexist with a completely wrong state','Suppose the target is the identity and the input is |+⟩.',
        ['Intended output','A phase error','Readout'],[['Identity leaves |+⟩.','Population in |2⟩: zero.'],['Z maps |+⟩ to |−⟩.','Population in |2⟩: zero.'],['An X measurement tells','the two outputs apart.']],
        'Leakage tests whether the state left the qubit space. It does not test its phase.',
        'Both states in this example live entirely in the computational subspace. Even their populations in the zero and one levels are identical. The difference is a relative phase, and measuring in the X basis turns that phase into a deterministic change of outcome. Ask what a leakage monitor would report before revealing what an X measurement would report. In the simulation the no-leakage sector likewise carries the actual returned state into the remaining noisy circuit. This toy phase flip explains why a leakage metric cannot certify gate correctness. It does not identify a phase flip as the cause of the observed change in BB8 Z memory.',
        'Does an endpoint measurement reveal whether the state visited a higher level earlier?','No. Population may leave the qubit space and return during a pulse.')
    bridge[38]=panel('Same individual error rates, different joint outcomes','Two binary faults A and B each occur with probability 10%.',
        ['Always together','Independent','Parity probe: A XOR B'],[['Both: 10%','Exactly one: 0%'],['Both: 1%','Exactly one: 18%'],['Together: 0% odd','Independent: 18% odd']],
        'Matching what happens to each pair does not fix what happens to their parity.',
        'Consider only the marginal fault rate at first. Looking at A alone gives ten percent in both columns, and looking at B alone gives the same answer. A parity probe instead asks whether exactly one fault occurred. In the independent case that probability is twice ten percent times ninety percent. In the always-together case it vanishes. This example is classical and the parity probe is not the BB8 decoder. Its purpose is to expose which information disappears when a joint law is replaced by the product of its marginals. The real control preserves each complete prepared pair output, including quantum coherence within the pair and leakage flags.',
        'Does independence mean that two faults cannot occur together?','No. With independent 10% faults the joint probability is 1%.')
    bridge[55]=panel('Three controls answer three different questions','Choose the comparison before interpreting a change in failure.',
        ['Full vs. matched','Full vs. coupling off','Original vs. retuned'],[['Same prepared pair','outputs; remove their','dependence.'],['Same gap and waveform;','remove four cross-pair','Hamiltonian terms.'],['Same gap and circuit;','change the waveform','and control frame.']],
        'A full/matched difference is about dependence. It is not a full/off penalty.',
        'Start with one physical gap, memory basis and leakage-response rule. For the first comparison, keep the output of each pair at the prepared input but remove dependence between the pairs. For the second, keep the pulse and remove four Hamiltonian coefficients. That intervention can change the pair outputs themselves, so it is a different control. For the third, keep the physical layout and compare the original full process with the recalibrated full process. The chart that follows later uses this third comparison vertically at a fixed gap. Comparing recalibrated points at different gaps changes both the layout and the waveform together.',
        'Which comparison isolates the effect of changing the waveform at a given layout?','Compare original full against retuned full at that same gap.',toy=False)
    rr={r['basis']:r for r in rows(Q2) if r['gap_um']=='160' and r['role']=='reference' and r['decoder']=='BP_OSD' and r['bridge']=='dark' and float(r['leaked_one'])==.5}
    def numbers(b):
        old,new=[100*float(rr[b][k]) for k in ('p_fixed','p_retuned')]
        return [f'Original: {old:.5f}%',f'Retuned: {new:.5f}%',f'Change: {new-old:+.5f} pp']
    bridge[56]=panel('Read one spacing before comparing four','At 160 µm, how does retuning change full-process failure?',
        ['X memory','Z memory'],[numbers('x'),numbers('z')],
        'Negative means fewer failed shots. Compare the same two markers at each gap.',
        'Read the original and retuned percentages within the X column first. The new rate is lower, so retuned minus original is negative. In the Z column the same subtraction is positive. Percentage points measure an absolute difference between rates: these numbers are neither relative percent reductions nor counts from a fresh sample. These are exact finite-model probabilities at the reference resolution with BP plus OSD, dark continuation and a fair leaked measurement bit. On the next plot, the two numbers in each column are the blue and orange markers at the rightmost spacing. Comparing those markers vertically repeats precisely this calculation.',
        'Are the two columns two logical bits in the same shot?','No. They describe separate X- and Z-basis memory experiments.',source=Q2,toy=False)
    return bridge
