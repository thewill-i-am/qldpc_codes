"""English course defense, revised from Course_Defense_17. Build with the pinned lecture environment."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import csv, math
import visual_edition as v
from visual import Scene, Slide, NAVY, BLUE, GREEN, ORANGE, GRAY, PURPLE, LIGHT, LINE, WHITE, ROOT
from formula_art import MATH, typeset
import noise, pymupdf

b=v.b; OUT=v.out; REPORT=v.REPORT
CIR='reference/bb8-baseline/qualification/primary_circuit.stim'; IMPL='src/qldpc_study/window_context.py'
COUNTS='docs/final/BB8_FINAL_2026-11-10/nominal_rates.csv'; GRID='docs/final/BB8_FINAL_2026-11-10/coupling_grid.csv'
slides=[]; notes=[]; elapsed=0; sec=[]

def add(slide,seconds,say,part):
    global elapsed
    if seconds and part in ('Question','Physical site / two intended gates','Q1 / coupling strength','Q2 / physical spacing','Method / ideal versus actual','Method / leakage','Hybrid circuit / location'): seconds-=5
    who=('Dan' if elapsed<480 else 'William') if seconds else 'Q&A'
    stamp=lambda t:f'{t//60}:{t%60:02}'
    text=(f'{who} · {stamp(elapsed)}–{stamp(elapsed+seconds)}. ' if seconds else 'Untimed. ')+say
    elapsed+=seconds; notes.append(text); slides.append(replace(slide,notes=text));sec.append((len(slides),part))

def panel(s,x,y,w,h,head,body,c=BLUE):
    s.rect(x,y,w,h,LIGHT);s.text(x+17,y+13,head,22,c,True);s.text(x+17,y+59,body,22,NAVY)
def bottom(s,text):
    s.rect(35,389,1130,69,LIGHT);s.text(600,407,text,23,NAVY,True,'center')
def own(title,s,caption,refs,question,answer):return Slide(title,s,caption,'',question,answer,refs)
def original(i):return v.artwork(i,source[i-1])
def cloned(x):return SceneCopy(x.scene)
def SceneCopy(scene):
    s=Scene();s.ops=list(scene.ops);return s

source=b.collect()
add(original(1),18,'If each neighboring gate looks identical in isolation, can their dependence still change the chance of losing a stored bit? Start with the four islands.','Question')
add(original(21),20,'Each cross is one transmon island. Follow the top pair, then the bottom pair. Those are the two intended CNOTs. The dashed links cross between pairs: these motivate both questions.','Physical site / two intended gates')
add(replace(original(5),caption='Di Bella varied routing. Here the site stays fixed: compare the full output with its own matched pair outputs.'),23,'Nothing moves. Watch only the orange links: the multiplier scales four cross-pair Hamiltonian coefficients from off to nominal. The intended links and the pulse stay fixed. At each setting compare the full process to a control with the same prepared pair outputs.','Q1 / coupling strength')
t=original(6);s=cloned(t);s.ops=[(k,(a[0],a[1],'Within-pair gap stays at 20 µm. Each row separation has its own Maxwell matrix.',*a[3:]) if k=='text' and a[2].startswith('Same scale across scenarios.') else a) for k,a in s.ops]
add(replace(t,scene=s),23,'Now the metal moves. Compare the facing blue tips in the bottom insets: their gap grows from 80 to 160 micrometers. Each geometry needs its own electrostatic extraction. Later we score both the transferred pulse and a pulse retuned for each gap.','Q2 / physical spacing')
add(v.pipeline(original(3)),16,'Trace the arrows: geometry gives a matrix; the driven solver gives a joint gate output; the memory produces measurements. Decoding gives the failure probability.','Method / workflow')
s=Scene();s.text(40,6,'Each arrow shows the prepared state of one data qubit.',23,GRAY)
for i,(basis,gate,ket,color) in enumerate([('X','Reset → H','basis plus ket',BLUE),('Z','Reset','basis zero ket',GREEN),('Y','Reset → H → S','basis plus i ket',PURPLE)]):
    x=36+383*i;cx=x+178;cy=177;r=69
    s.rect(x,55,360,292,'#F6F4F9' if i==2 else LIGHT);s.text(cx,68,basis+('  ·  reference only' if i==2 else ' memory'),24,color,True,'center')
    s.circle(cx,cy,r,WHITE,LINE,2)
    s.poly([(cx+r*math.cos(k*math.pi/32),cy+18*math.sin(k*math.pi/32)) for k in range(65)],stroke=LINE,width=1.4)
    vectors={'X':(64,7),'Y':(-38,17),'Z':(0,-67)}
    for axis,(dx,dy) in vectors.items():
        s.arrow(cx,cy,cx+dx,cy+dy,color if axis==basis else LINE,5 if axis==basis else 1.5)
        s.text(cx+dx+({'X':13,'Y':-13,'Z':12}[axis]),cy+dy-11,axis,16,color if axis==basis else GRAY,axis==basis,'center')
    s.circle(cx,cy,3,NAVY);s.text(cx,254,gate,22,color,True,'center');s.text(cx,291,ket,27,NAVY,False,'center')
s.rect(36,363,1126,91,NAVY)
for x,t in [(221,'Prepare 8 in X or Z'),(594,'3 syndrome rounds'),(975,'Read in the same basis')]:s.text(x,393,t,23,WHITE,True,'center')
for x in (389,765):s.arrow(x,410,x+42,410,'#8CDACA',3)
add(own('X and Z memory label what is prepared and read out',s,'X and Z: verified BB8 circuit preparations and final measurements. H is Hadamard; S is the phase gate.',[CIR,'reference/bb8-baseline/qualification/z_basis_circuit.stim',REPORT],'Do X and Z label the two logical bits?','No. Each basis is a separate memory experiment that evaluates both encoded bits.'),35,'Start with Z: reset each data qubit to zero. For X, prepare plus on each data qubit, equivalent to a Hadamard after reset. The check rounds establish the stabilizer information. Read the data in the same basis and use the checks to predict both logical flips. Y is a useful comparison: on one qubit, Hadamard then S prepares plus-i. That single-qubit recipe is not an encoded BB8 Y experiment.','Method / memory basis')
add(v.hamiltonian_bridge(original(23)),24,'Palace supplies capacitances. The inverse matrix, junction terms and pulses determine the Hamiltonian. Its evolution gives the output that replaces both named slots together.','Method / physical gate')

# Preserve the native arc artwork from the teaching defense without its formal W/M/N panel.
t=noise._residual();s=Scene();s.ops=t.scene.ops[:next(i for i,(k,a) in enumerate(t.scene.ops) if k=='text' and a[2].startswith('Rₓ('))];
s.text(600,275,'Target: a half turn. Actual pulse: ten degrees past the target.',28,NAVY,True,'center');bottom(s,'Undoing the ideal is a calculation. No inverse pulse is applied in BB8.')
add(replace(t,scene=s,title='The residual is what remains after removing the intended gate',caption='Illustration — a one-qubit X rotation, not a measured angle for either BB8 CNOT.'),40,'Follow the blue rotation to 190 degrees. The desired turn was 180. Compare with the ideal by composing with its inverse: the remaining ten degrees are the residual. This is a one-qubit illustration, not a fitted angle for the CNOTs.','Method / ideal versus actual')

s=Scene();s.text(45,15,'Toy X gate: start at level 0; the ideal destination is level 1.',26,NAVY,True)
for y,level,pct,desc,c in [(108,'2','1%','Leakage at the endpoint',ORANGE),(208,'1','95%','Return, intended outcome',GREEN),(291,'0','4%','Return, wrong outcome',BLUE)]:
    s.text(114,y-19,'Level '+level,24,c,True);s.line(238,y,538,y,c,4);s.text(575,y-20,pct,28,c,True);s.text(693,y-17,desc,24,NAVY)
bottom(s,'99% returned to the qubit levels. Only 95% reached the intended level.')
add(own('Return and a correct gate are different questions',s,'Illustration — hypothetical final level populations, not BB8 gate data.',[REPORT],'Can leakage disappear before readout?','Yes. Endpoint leakage need not count transient excursions.'),39,'Draw a bracket around the bottom two levels with your pointer. Both are valid qubit levels. The four percent on zero returned but did not reach the target. Return alone also says nothing about whether a relative phase is correct.','Method / leakage')

s=Scene();panel(s,38,65,546,235,'Coherent residual','Keep amplitudes and relative phases.\nThe next gate acts on this state.');panel(s,616,65,546,235,'Stochastic Pauli approximation','Draw one Pauli pattern with a weight.\nThe draw can act on several qubits.',PURPLE)
s.text(61,234,'One small rotation',24,BLUE,True);s.text(642,234,'Example patterns: II, IX, XX',24,PURPLE,True);bottom(s,'A random joint Pauli pattern can be correlated across the two pairs.')
add(own('Two error models pass different information to the next gate',s,'Conceptual — Pauli approximation and pair independence are separate choices.',[REPORT],'Does Pauli imply independent?','No. The pattern weights can correlate errors on multiple qubits.'),40,'A coherent rotation leaves a superposition. Its phase affects what the next gate does. In the alternative model a classical draw chooses an operator. XX, for example, can flip two qubits together. This is not the matched independent control introduced later.','Method / competing models')

t=noise._twirl();s=Scene();s.ops=t.scene.ops[:next(i for i,(k,a) in enumerate(t.scene.ops) if k=='text' and a[2].startswith('ARCHIVE TEST'))];s.text(600,285,'After one step both predict a flip about 0.76% of the time.',25,NAVY,True,'center');bottom(s,'Three steps illustrate accumulation. The BB8 physical block is inserted only once.')
add(replace(t,scene=s,title='One matching measurement does not validate the next one',caption='Illustration — repeated one-qubit residuals, no intermediate measurement; I means identity.'),40,'Start at zero. After one step match the flip probability. After three coherent steps the angles add; for three independent I/X draws the outcome flips only after an odd number of X draws. That gives 6.70 versus 2.24 percent. These are toy repetitions, not three BB8 insertions.','Method / why test agreement?')

s=Scene();s.text(40,22,'Same input, same context, same event: compare the two predicted probabilities.',25,NAVY,True)
for i,(label,num,detail) in enumerate([('Acceptance limit','0.10 pp','0.001 probability'),('Worst local discrepancy','8.64 pp','0.086357 probability'),('Worst BB8 discrepancy','0.98 pp','0.009784 probability')]):
    x=38+381*i;s.rect(x,118,360,168,LIGHT);s.text(x+180,134,label,21,NAVY,True,'center');s.text(x+180,176,num,33,BLUE if not i else ORANGE,True,'center');s.text(x+180,234,detail,19,GRAY,False,'center')
s.text(600,314,'Decision: keep the joint state within each leakage sector; weight sectors by probability.',23,BLUE,True,'center');bottom(s,'These are event-probability discrepancies, not logical failure rates.')
add(own('The tested Pauli-plus-erasure shortcut missed the tolerance',s,'Original pulses · maximum absolute event error · pp = percentage points · all trials included.',[REPORT],'What exactly failed?','The registered surrogate failed its event tests. This does not invalidate all Pauli twirls or scheduled baseline noise.'),47,'Subtract the two event probabilities and take the largest absolute difference. The smaller observed maximum already exceeds the limit nearly tenfold. So the two-CNOT block keeps each sector’s joint state with its original weight. This rejects this candidate, not all Pauli models. The field solver also does not establish mesh or exterior-domain convergence.','Decision / validation')

add(original(29),35,'Each round has four layers of eight CNOTs, making 96 positions in three rounds. Zoom into the first column: two slots, X0 to D4 and X1 to D5, are replaced simultaneously by one four-transmon process. The other six slots in that layer remain circuit gates.','Hybrid circuit / location')
s=Scene();panel(s,35,34,550,220,'94 slots: circuit-level gates','Example: wire 1 controls wire 12.\nIdeal CNOT, then two-qubit noise.\nNo pulse evolution is solved here.');panel(s,614,34,550,220,'2 slots: one driven block','The joint output replaces both ideal CNOTs.\nThe next scheduled noise instruction stays,\napplied according to which qubits are live.',GREEN)
s.text(42,285,'SI1000 is the superconducting circuit-noise model. Its reference parameter is 0.001.',23,NAVY,True);s.text(42,335,'For two live wires here: 99.9% identity; 0.1% shared equally among 15 Pauli faults.',23,BLUE);bottom(s,'A failed shot belongs to the entire hybrid circuit; it does not identify a guilty gate.')
add(own('What is simulated at the other 94 CNOT positions?',s,'Verified example: primary_circuit.stim lines 29–30; sector continuation in window_context.py lines 39–44 and 75–91.',[CIR,IMPL],'Does p apply unchanged everywhere?','No. The X circuit also has measurement flips at 0.005. After a CX, one live partner gets single-qubit depolarization at 4p/5; two leaked partners have no live target.'),68,'Trace the ordinary pair: Stim CX 1 to 12 then DEPOLARIZE2 at 0.001 if both wires are live. That is the total weight of fifteen nonidentity Paulis, not the logical error rate. The two selected ideal CX instructions alone are removed: scheduled layer noise still acts once. With one leaked participant, only its live partner gets the reduced single-qubit channel; with neither live there is no target. Other scheduled reset, idle and readout errors remain. For example the ancilla measurement bit flips with probability 0.005.','Hybrid circuit / noise')

# End Dan on a familiar ancilla; resume with the classical detector, not with the toy parity statistic.
s=cloned(original(12));bottom_text='Even: 00 or 11. Odd: 01 or 10. Two flips can leave the ancilla unchanged.'
s.ops=[(k,(a[0],a[1],bottom_text,*a[3:]) if k=='text' and a[2].startswith('The ancilla reveals') else a) for k,a in s.ops]
add(replace(original(12),scene=s,title='The ancilla reads parity, not the two individual bits'),47,'Point at the two controls feeding one ancilla. Starting at zero, it toggles once per one. The strings 00 and 11 both give even, while 01 and 10 give odd. Two flips can take 00 to 11 without changing the check. William will show what the decoder can do with clues like this.','Course connection / syndrome')
assert elapsed==480,elapsed

s=Scene();s.text(45,15,'X-memory example: compare the same check in rounds 1 and 2.',27,NAVY,True)
panel(s,38,113,292,142,'Round 1 · record 0','Check reads 0');panel(s,375,113,292,142,'Round 2 · record 8','Check reads 1');panel(s,727,113,432,142,'Detector 4 · active','Readings disagree: bit 1.',GREEN);s.arrow(670,180,718,180,GRAY,3);bottom(s,'An active detector flags unexpected parity. It does not say which fault happened.')
add(own('A detector is a change relative to an expected parity',s,'Real mask; illustrative bits. primary_circuit.stim, first repeated round, DETECTOR rec[-8] rec[-16].',[CIR],'Which indices are used?','Absolute record indices 8 and 0, counted from zero. The reference XOR is zero in this X-memory circuit.'),30,'Recall the ancilla. Now compare two of its readings. The expected parity of this comparison is zero. Here zero followed by one gives detector 4 equal to one. This is one clue among sixteen, not an announcement that a logical bit was lost.','Measurement / detector')

s=Scene();panel(s,35,55,540,204,'What the decoder receives','16 detector bits from one shot.\nSeveral fault histories can fit them.');panel(s,625,55,540,204,'What the decoder returns','Two predicted logical flips.\nOne decision for each detector pattern.',PURPLE);s.arrow(579,156,618,156,GRAY,3)
s.text(49,292,'Toy clue: odd parity. “Only A flipped” and “only B flipped” both fit.',24,NAVY,True);s.text(49,337,'If only A flips a logical bit, the same clue has two possible logical outcomes.',22,GRAY);bottom(s,'A decoder uses the check evidence and a noise model to predict logical flips.')
add(own('What is a decoder? A rule for interpreting incomplete clues',s,'Illustrative ambiguity. BB8 uses belief propagation plus ordered statistics decoding (BP+OSD).',[REPORT],'Does the decoder see the logical readout or leakage flags?','Neither. Its decision function takes the detector pattern only.'),42,'Think of an inference problem, not a machine that sees the error. Both explanations fit the same clue, but only one changes the logical bit in this toy. BP exchanges likelihood information under baseline priors. OSD uses the reliability ordering to obtain a consistent candidate. Its logical effect gives the prediction. BB8 needs two predicted bits. Only the evaluator can check them.','Decoding / inference')

s=Scene();s.text(40,8,'One illustrative 32-bit record, in measurement order',25,NAVY,True);s.text(40,55,'00000000   00000000   00000000    |    00000100',27,BLUE,True);s.text(40,102,'Three rounds × 8 ancilla readings                         8 final data readings',20,GRAY)
panel(s,38,183,543,153,'Decoder branch: 16 detector bits','0000 0000 0000 1100\nIllustrative prediction: 00',PURPLE);panel(s,618,183,543,153,'Evaluator branch: 2 observed flips','01 from the final data parities.\nCompare 00 with 01: one failed shot.',ORANGE)
s.arrow(380,143,324,177,GRAY,2);s.arrow(788,143,847,177,GRAY,2);bottom(s,'00 vs 11 also adds one. 00 vs 00 adds zero, even if some detectors fired.')
add(own('Score the shot once: did either logical prediction disagree?',s,'Synthetic record with verified X-memory conversion. The example prediction is illustrative, not an archived BP+OSD output.',[CIR,REPORT],'Who knows the observed flips?','The evaluator derives them separately from the record relative to the ideal reference.'),48,'The vertical bar is just a separator. Follow the left branch: only detectors go to the decoder. Follow the right: final logical parities, relative to the reference, go to the evaluator. One disagreement is one failed shot. Two disagreements still count once. Having active detectors does not prevent a correct prediction.','Scoring / one shot')

t=original(42);s=cloned(t);s.ops=[(k,(a[0],a[1],'Independent column: A alone 9%, B alone 9%; both 1%. Only an unpaired flip changes parity.',19,*a[4:]) if k=='text' and a[2].startswith('Each square') else a) for k,a in s.ops]
add(replace(t,scene=s,title='Why an independent control? Equal fault rates can change the clues'),32,'Each pair still has a ten percent fault chance. If they always coincide there is no odd result. Independently, A alone and B alone contribute nine percent each; both flip one percent of the time and cancel in this parity. The decoder consumes clues like these. Eighteen percent is a toy parity rate, not a BB8 logical failure rate.','Control / intuition')

s=Scene();panel(s,30,65,445,115,'Full: joint pair output','Keep both pairs together.');panel(s,30,225,445,120,'Matched: product of pair outputs','Remove only inter-pair dependence.',ORANGE);s.arrow(482,123,634,197,BLUE,3);s.arrow(482,281,634,205,ORANGE,3);panel(s,645,120,510,178,'Same continuation in each run','Same BB8 circuit and baseline noise.\nSame BP+OSD decision rule.')
bottom(s,'Each pair keeps its prepared output, including leakage and internal coherence.')
s.text(250,20,'R_AB versus R_A tensor R_B',25,NAVY,True,'center')
add(own('Two different joint outputs enter the same memory test',s,'At each strength, construct the independent arm from that full output’s own two marginals.',[REPORT],'Are the final detector marginals also fixed?','No. Matching is at the insertion for the prepared input; the common continuation can expose dependence.'),33,'In the toy, only two scalar fault rates were matched. Here each full pair state, including its flags, is preserved. The arrows mean separate evaluations, not a mixture. With the decoder fixed, a difference in risk tests what dependence between the pairs contributes.','Control / experiment')

grid=list(csv.DictReader((ROOT/GRID).open())); nominal={r['arm']:100*float(r['exact_finite_model_rate']) for r in grid if r['basis']=='x' and r['bridge']=='dark' and float(r['leaked_one'])==.5 and float(r['scale'])==1}
for vertical in (False,True):
    t=original(46);s=cloned(t);s.ops=[(k,(a[0],a[1],('At nominal X: full 8.182%, matched 8.132%. Difference: +0.050 percentage points.' if vertical else 'Y axis: chance that either predicted logical bit is wrong after three rounds.'),20,*a[4:]) if k=='text' and a[2].startswith('Shading:') else a) for k,a in s.ops]
    if vertical:
        y=lambda z:361-(z-7.92)*237/.38
        a,c=y(nominal['correlated']),y(nominal['matched_independent']);s.line(552,a,552,c,GREEN,4);s.line(545,a,559,a,GREEN,3);s.line(545,c,559,c,GREEN,3)
    else:s.arrow(111,111,552,111,GREEN,3)
    add(replace(t,scene=s,title=('Read vertically: hold coupling fixed and compare the two arms' if vertical else 'Read horizontally: turn up coupling without moving the metal'),caption='Original pulse · fixed 100 µm layout · markers: dark/fair · shading: range across six leakage responses, not a confidence interval.'),35 if vertical else 40,'Point to the green bracket at the right of X. These are the full and matched probabilities at the same nominal strength. In Z the ordering reverses. Under the recalibrated nominal pulse the differences are +0.00142 and −0.03242 percentage points. Those are model signs.' if vertical else 'Trace the green arrow over X. It scales four parasitic charge terms from off to nominal; the waveform stays fixed. Read one curve at a time. The plotted height is the probability that at least one logical prediction was wrong. The bands span six modeled leakage responses. No tested strength doubled its own curve’s zero-coupling rate.','Q1 / reading exact model curves')

s=Scene();panel(s,35,63,552,205,'Sampled: count whole-shot failures','Full: 4,082 of 50,000 → 8.164%\nMatched: 4,158 of 50,000 → 8.316%',BLUE);panel(s,614,63,552,205,'Exact: sum the weights of failures','Full: 8.182%\nMatched: 8.132%',GREEN)
s.text(40,300,'Sampled full minus matched: −0.152 pp. Exact model: +0.050 pp.',25,NAVY,True);bottom(s,'The simultaneous 95% interval spans zero: −0.966 to +0.662 percentage points.')
add(own('The sample did not resolve the small modeled difference',s,'Original pulse · nominal coupling · X memory · dark continuation, fair leaked bit · BP+OSD.',[COUNTS,REPORT],'Why can the signs disagree?','Finite sampling fluctuates. All 48 original registered contrast intervals include zero.'),38,'Each of those 4,082 is a record scored exactly as on the earlier fork. The graph takes a different route: sum model probabilities for all disagreements. The original sampled interval covers both zero and the exact positive contrast. Do not interpret a small exact sign as an experimentally resolved sign.','Q1 / sampled versus exact')

q2gate=original(59);q2gate.scene.text(600,468,'Q2 moves the metal: each gap has its own capacitance matrix.',18,GRAY,False,'center')
add(q2gate,43,'Now change the experiment: move the metal and extract a new capacitance matrix at each gap. Within each column compare full processes before and after recalibration. The target is endpoint leakage and overlap, not the decoded memory. The worst input now passes the leakage limit at all four gaps.','Q2 / change the layout and pulse')
add(original(63),78,'Read vertically at a fixed gap. At 160 micrometers X falls from 8.01443 to 7.77298 percent, while Z rises from 7.94806 to 8.33827 percent. This direction holds at every gap. Across retuned points both layout and waveform change. The full/off test disables four physical cross terms and recomputes evolution; it does not preserve pair outputs like matching does. Neither policy reached a factor of two in this test.','Q2 / decoded failure')
add(original(65),61,'First answer Q1: keeping the same prepared pair marginals did not guarantee the same decoded risk. Then answer Q2: less leakage at all four gaps did not improve both memories. The slight Z lead of 80 over 160 micrometers is not a spacing recommendation. Dan extracted the spacing electrostatics; William modeled gates and scored the memory. A device claim requires EM, flux delivery and readout margins.','Conclusions / conditions and contributions')
assert elapsed==960,elapsed
s=Scene();v.bookend(s);s.text(54,119,'Thank you',72,WHITE,True);s.text(57,258,'Questions?',30,'#8CDACA')
add(own('Questions and discussion',s,'Ten minutes for team Q&A. Supporting figures follow.',[REPORT],'What is the central control?','Preserve each prepared pair marginal and remove dependence between pairs.'),0,'Pause here. The following pages are available only if asked.','Discussion')
for n,cue in [(23,'Excite one conductor at a time. Invert the whole extracted matrix, not individual entries.'),(53,'Compare the end points: a lower coefficient is not a proportionally lower failure rate.'),(12,'Use the ket examples to explain why an ancilla can reveal a parity without reading both data values.'),(61,'Read retuned full against its own matched product at each fixed strength.'),(64,'Split failed shots by endpoint leakage; the nonleaked contribution rose more than the leaked contribution fell.')]:
    add(original(n),0,cue,'Appendix / optional detail')

def write_public_notes(path):
    from public_notes import SCRIPT
    assert set(SCRIPT)=={s.title for s in slides}, 'Check that the rehearsal guide matches the current deck'
    parts=['# BB8 defense · presenter notes', 'Use **What to say** as the timed script. **What this means** is a rehearsal cue: the idea the audience should take away.']
    for i,(sl,n) in enumerate(zip(slides,notes,strict=True),1):
        clock=n.partition('. ')[0].split(' · ')[-1]
        spoken,meaning=SCRIPT[sl.title]
        parts.extend([f'## {i}. {sl.title}',f'*{clock}*',f'**What to say:** {spoken}',f'**What this means:** {meaning}'])
    path.write_text('\n\n'.join(parts)+'\n',encoding='utf-8')

if __name__=='__main__':
    b.SECTIONS=sec
    MATH.update({'R_AB versus R_A tensor R_B':r'R_{AB}\quad\mathrm{vs.}\quad R_A\otimes R_B','Rₓ(180°)† Rₓ(190°) = Rₓ(10°)':r'R_x(180^\circ)^\dagger R_x(190^\circ)=R_x(10^\circ)','X drawn with p = sin²(5°) each step':r'\text{Draw }X\text{ with }p=\sin^2(5^\circ)\text{ per step.}'})
    used={a[2] for slide in slides for k,a in slide.scene.ops if k=='text'}
    MATH.update({'basis plus ket':r'\lvert+\rangle','basis zero ket':r'\lvert0\rangle','basis plus i ket':r'\lvert+i\rangle'})
    MATH.update({'X preparation from zero':r'\lvert0\rangle\;\xrightarrow{H}\;\lvert+\rangle=\frac{\lvert0\rangle+\lvert1\rangle}{\sqrt{2}}','Z preparation from reset':r'\mathrm{reset}\;\longrightarrow\;\lvert0\rangle','Y preparation from zero':r'\lvert0\rangle\;\xrightarrow{H}\;\lvert+\rangle\;\xrightarrow{S}\;\frac{\lvert0\rangle+i\lvert1\rangle}{\sqrt{2}}'})
    for label in list(MATH):
        if label not in used:del MATH[label]
    for value in ('0','0.25','0.5','0.75','1'): MATH['a = '+value]='a='+value
    typeset(slides,OUT/'walkthrough_formulas');stem=OUT/'BB8_Defense_Q1_Q2_Bloch';ppt=stem.with_suffix('.pptx');pdf=stem.with_suffix('.pdf');b.make_pptx(slides,ppt)
    with TemporaryDirectory(dir='/tmp/opencode') as tmp:
        qa=Path(tmp);engine,metrics=b.qa_deck.export_pdf(ppt,pdf,qa,'powerpoint');b.verify(slides,ppt,pdf,qa,engine,metrics)
    write_public_notes(stem.with_suffix('.md'))
