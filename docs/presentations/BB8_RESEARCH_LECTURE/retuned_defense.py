"""Final defense panels from the frozen per-gap waveform and decoder records."""
import csv
from visual import Scene, Slide, ROOT, BLUE, NAVY, ORANGE, GRAY, LINE
from q2_update import axes, mark, GAPS

BASE='experiments/leakage_retune/'
GATE=BASE+'report/frozen-grid-v1/roles.csv'
Q1=BASE+'logical/q1-v1/rates.csv'
Q2=BASE+'logical/four-gap-v1/rates.csv'
DEC=BASE+'logical/four-gap-v1/reference_decomposition.csv'
REPORT='docs/submission/ECSE6969_2026/report/Final_Report.tex'

def rows(path):
    with (ROOT/path).open() as f:
        return list(csv.DictReader(f))

def table(s,headers,values):
    widths=[300]+[820/(len(headers)-1)]*(len(headers)-1)
    for i,row in enumerate([headers,*values]):
        y=84+i*50
        x=40
        for j,(val,w) in enumerate(zip(row,widths,strict=True)):
            s.text(x+(w/2 if j else 6),y,val,21,BLUE if i==0 else NAVY,i==0,'center' if j else 'left')
            x+=w
        s.line(40,y+35,1160,y+35,LINE,1)

def slides():
    out=[]
    g={int(r['gap_um']):r for r in rows(GATE) if r['role']=='reference'}
    s=Scene(); s.text(40,15,'Full two-CNOT block · fixed duration · four independently calibrated waveforms',25,NAVY,True)
    table(s,['Reference metric',*[f'{d} µm' for d in GAPS]],[[label,*[f'{100*float(g[d][key]):.4f}%' for d in GAPS]] for label,key in [('Worst leakage: original','original_worst_leakage_fraction'),('Worst leakage: retuned','retuned_worst_leakage_fraction'),('Mean leakage: retuned','retuned_mean_leakage_fraction'),('Target overlap: retuned','retuned_target_overlap_fraction')]])
    s.text(40,373,'4/4 met all gate targets; all eight time-step and basis refinements passed.',25,BLUE,True)
    out.append(Slide('One waveform per gap meets the modeled gate targets',s,'Reconstructed — frozen full-gate readbacks; percentages include loss.',
        'The original study transferred a single waveform to all four layouts. The recalibration instead adjusts the flux holds, microwave rotations and frames separately for each gap, keeping the total duration fixed. Each resulting waveform is frozen before evaluation. Read down the first column: the worst endpoint leakage drops from about 1.80 percent to 0.069 percent. Read across the second row: all four worst-input values now lie below the 0.10 percent limit. The separate mean leakage and target overlap requirements also pass. Numerical refinement checks the same waveforms without training them again. These results qualify the modeled full gates under the stated checks; they do not measure an experimental pulse or establish robustness to flux offsets.',
        'Did retuning eliminate leakage?','No. The population outside the computational space decreased but stayed nonzero.',[GATE,REPORT]))
    q=[r for r in rows(Q1) if r['decoder']=='BP_OSD' and r['bridge']=='dark' and float(r['leaked_one'])==.5]; s=Scene()
    s.text(40,12,'Nominal layout · failure per three-round shot (%) · reference leakage response',24,NAVY,True)
    lookup={(r['basis'],float(r['scale'])):r for r in q}; scales=(0,.25,.5,.75,1)
    table(s,['Coupling multiplier',*[f'{a:g}' for a in scales]],[[b.upper()+' '+label,*[f'{100*float(lookup[b,a][k]):.4f}' for a in scales]] for b in ('x','z') for label,k in [('full','p_full'),('matched','p_matched')]])
    s.text(40,370,'At nominal strength: full − matched = +0.00142 pp (X), −0.03242 pp (Z).',25,BLUE,True)
    out.append(Slide('Q1 | Dependence after pulse recalibration',s,'Reconstructed — retuned coefficient sweep; BP+OSD, dark continuation, fair leaked bit.',
        'Hold the metal fixed and vary the four cross-pair terms. The pulse is tuned at nominal strength, then frozen at the other four points. At each point the independent control matches the flagged output of both pairs for the prepared input. Compare rows at the same column to isolate dependence. At nominal coupling the full process raises X failure slightly and lowers Z failure relative to its own match. To test doubling, move across a single row and divide by that row’s zero value. No tested setting doubles risk. The exact signs describe a specified finite model; they are not measurements of the signs on a device.',
        'Is a matched control equivalent to switching off coupling?','No. Matching keeps each prepared pair output. Switching off coupling changes the Hamiltonian.',[Q1,REPORT]))
    ref=[r for r in rows(Q2) if r['role']=='reference']; risk={(int(r['gap_um']),r['basis']):r for r in ref if r['decoder']=='BP_OSD' and r['bridge']=='dark' and float(r['leaked_one'])==.5}
    s=Scene(); s.text(45,5,'Full-process failure (%)',24,NAVY,True)
    for xx,col,lab,sym in [(560,BLUE,'Original pulse','o'),(827,ORANGE,'Retuned per gap','s')]:
        mark(s,xx,20,col,sym);s.text(xx+14,5,lab,22,col,True)
    for j,b in enumerate(('x','z')):
        left=85+j*584;s.text(left+182,66,b.upper()+' memory',24,NAVY,True)
        x,y=axes(s,(left,left+460,130,324),(7.6,8.6),[(v,f'{v:.1f}') for v in (7.6,7.8,8,8.2,8.4,8.6)])
        for key,col,sym in [('p_fixed',BLUE,'o'),('p_retuned',ORANGE,'s')]:
            pts=[(x(d),y(100*float(risk[d,b][key]))) for d in GAPS]
            for a,c in zip(pts,pts[1:]):s.line(*a,*c,col,3,key=='p_retuned')
            for p in pts:mark(s,*p,col,sym)
    s.text(38,439,'Maximum same-gap full/off ratio: original 1.01943×; retuned 1.00235×.',23,BLUE,True)
    out.append(Slide('Q2 | Retuning improves X memory and worsens Z memory',s,'Reconstructed — exact full-process risk; reference BP+OSD and dark/fair response.',
        'Compare the two markers at a single gap before moving horizontally. In X the recalibrated point is always lower; in Z it is always higher. The same direction holds for the full set of tested decoders, leakage responses and numerical resolutions. The vertical comparison changes the pulse at fixed geometry. Moving across the recalibrated points instead changes both geometry and waveform, so it ranks combinations rather than isolating a spacing effect. The same-gap physical off test removes only cross-pair coefficients and keeps the waveform fixed. Its largest ratio is far from two under both policies. No interpolation or untested spacing follows from these four calculations.',
        'Which spacing wins after recalibration?','160 µm for X and 80 µm for Z. Under the plotted response the Z lead over 160 µm is only 0.000315 pp.',[Q2,REPORT]))
    d=next(r for r in rows(DEC) if r['basis']=='z' and r['gap_um']=='160');s=Scene()
    s.text(40,18,'160 µm · Z memory · retuned minus original · denominator: all shots',25,NAVY,True)
    for i,(label,key) in enumerate([('Failure with endpoint leakage','drop_from_leaked_pp'),('Failure without endpoint leakage','drop_from_no_leak_pp'),('Net change in logical failure','total_drop_pp')]):
        yy=110+i*78;s.text(60,yy,label,30,NAVY,i==2);s.text(1110,yy,f'{-float(d[key]):+.5f} pp',32,BLUE,True,'right');s.line(55,yy+49,1120,yy+49,LINE,1)
    s.text(45,389,'No endpoint leakage: keep the actual joint state and continue the noisy circuit.',24,NAVY,True)
    out.append(Slide('Returning to the qubit levels does not guarantee a correct gate',s,'Reconstructed — joint probabilities of failure with and without endpoint leakage.',
        'The endpoint flag partitions the failed shots into two disjoint groups. Every percentage point in this slide refers to all attempted shots, so the signed contributions can be added. After pulse recalibration the leaked contribution decreases. The increase among failures without endpoint leakage is larger and gives the net increase in Z failure. The computational-return sector is not replaced with a perfect gate, a fresh qubit or a random Pauli. Its joint quantum state retains coherent gate errors, then continues through the scheduled SI1000 circuit. Flags are not sent to the decoder and no outcomes are discarded. This decomposition locates the increase without identifying a unique physical mechanism.',
        'Can a transient excursion contribute to the no-leakage sector?','Yes. The partition measures leakage at the block endpoint only.',[DEC,REPORT]))
    s=Scene()
    for i,(label,statement) in enumerate([('Pair dependence','At nominal coupling, dependence raises X failure and lowers Z failure.'),('Gate versus memory','Less endpoint leakage at every gap; better X memory but worse Z memory.'),('Engineering decision','The best layout–pulse pair depends on the basis. No safe spacing is established.')]):
        yy=18+124*i;s.text(40,yy,label,23,BLUE,True);s.text(40,yy+42,statement,25,NAVY);s.line(40,yy+93,1155,yy+93,LINE,1)
    s.text(40,408,'Dan Fiumara: spacing electrostatics. William Aguilar Calvo: gate model and QEC comparisons.',21,GRAY)
    out.append(Slide('Evaluate the gate and layout by decoded memory failure',s,'Mixed — synthesis of finite-model gate, coupling and decoder results.',
        'The project connects one physical four-transmon site to a three-round decoded memory. The matched control answers whether dependence matters at fixed prepared pair outputs. The pulse comparison answers a different question: whether a waveform with less endpoint leakage protects the memory better. Both answers depend on the basis. None of the tested settings meets the twofold risk criterion, but that does not locate a crossover between points or establish a device design rule. The external BB72 benchmark is a separate software check and only one of three graph coordinates met its agreement band. Readout, delivered flux and electromagnetic uncertainties remain open before any spacing recommendation for hardware.',
        'What should a follow-up optimize?','Evaluate both decoded memory bases under credible delivery and readout uncertainties, alongside gate metrics.',[REPORT,Q1,Q2,GATE]))
    return out
