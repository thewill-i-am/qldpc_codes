"""Lecture 22: a visual research narrative and eight-page course paper."""
from pathlib import Path
from tempfile import TemporaryDirectory
from dataclasses import replace
import build as course
from visual import Scene, BLUE, NAVY, ORANGE, GREEN, GRAY, LIGHT, LINE, WHITE
from retuned_defense import rows, GATE, Q1, REPORT

b=course.b
out=course.HERE
stem=out/'Course_Defense_18'

def card(s,x,y,w,h,label,body):
    s.rect(x,y,w,h,LIGHT); s.text(x+18,y+14,label,22,BLUE,True); s.text(x+18,y+59,body,22,NAVY)

def bookend(s):
    s.rect(12,8,1176,475,NAVY)
    teal='#8CDACA'
    s.rect(54,60,66,5,teal)
    for y in (156,291):
        s.line(871,y,1048,y,teal,3)
    for x in (871,1048):
        s.line(x,156,x,291,'#7593A4',2,True)
        for y in (156,291):
            color=teal if x==871 else '#F3AF73'
            s.rect(x-45,y-7,90,14,color);s.rect(x-7,y-45,14,90,color)
    s.line(55,375,1140,375,'#567487',1)
    s.text(55,402,'Dan Fiumara   ·   William Aguilar Calvo',26,WHITE,True)
    s.text(1140,407,'RPI   /   ECSE 6969',21,teal,True,'right')

def artwork(n,item):
    s=Scene()
    if n==1:
        bookend(s)
        s.text(54,84,'Modeling Correlated Noise in\nSuperconducting qLDPC Codes',38,WHITE,True)
        s.text(54,243,'If two gates look the same separately, can their\ndependence change the risk of losing a logical bit?',24,'#CFE1E8')
        return replace(item,scene=s,caption='Conceptual — one four-transmon site in a simulated three-round BB8 memory.')
    if n==3:
        s.text(44,5,'Di Bella showed that rerouting a BB circuit can change decoded failure.',25,NAVY,True)
        s.text(44,54,'Open question: does dependence matter if each pair keeps the same output?',24,BLUE,True)
        card(s,45,115,515,168,'Q1   •   Keep the metal fixed','Scale four cross-pair couplings.\nCompare full vs. matched outputs.')
        card(s,635,115,515,168,'Q2   •   Move the two rows','Extract four layouts. Compare original\nand retuned pulses at each gap.')
        for x in (296,888):s.arrow(x,295,x,340,BLUE,3)
        s.rect(45,352,1105,66,LIGHT);s.text(597,372,'Shared outcome: probability of either logical bit being decoded incorrectly.',23,NAVY,True,'center')
        return replace(item,title='What does matching reveal beyond a routing comparison?',scene=s,caption='Conceptual — Di Bella, arXiv:2604.01040v2; BB8 matches the pair outputs for the prepared input.',notes='Di Bella already connected routing to decoded risk. Changing a route can also change the error on either pair. BB8 keeps one site and asks whether replacing the joint output with its own product of pair marginals changes logical failure. Q2 separately moves the metal.',sources=[*item.sources,'https://arxiv.org/abs/2604.01040v2'])
    if n==25:
        s.text(40,22,'Measure the largest absolute difference in event probability.',28,NAVY,True)
        s.text(40,78,'Same input, circuit context and event; include leakage in the denominator.',23,GRAY)
        for j,(label,val,col) in enumerate([('Acceptance limit','0.001',NAVY),('Local gate test','0.086357',ORANGE),('BB8 circuit test','0.009784',ORANGE)]):
            x=40+j*380;s.rect(x,157,355,125,LIGHT);s.text(x+177,175,label,23,NAVY,True,'center');s.text(x+177,219,val,36,col,True,'center')
        s.text(40,324,'Both exceeded the limit. Keep the joint quantum state within each leakage sector.',23,BLUE,True)
        s.text(40,408,'Separate EM limitation: the field solves converged; mesh accuracy is still unresolved.',21,GRAY)
        return replace(item,title='Can random Pauli faults replace coherent gate dynamics?',scene=s,caption='Reconstructed — original-pulse Pauli-plus-erasure screen; values are discrepancies, not logical failure rates.',notes='Compare the Pauli and coherent probability of each registered event. Every absolute error had to be at most 0.001. For coherent full-minus-off contrasts above 0.0004 in magnitude there was also a 20% relative criterion. The absolute guard alone failed both locally and in BB8, so the tested Pauli surrogate was not injected. The registered circuit noise outside the replacement remains unchanged. Hand off to William: how does that joint state enter the memory?',question='Does this exclude all Pauli models?',answer='No. It rejects the specific reduction tested on these gates and events.',sources=[REPORT])
    if n==46:
        return replace(item,title='Q1 | Follow one curve, then compare the two at one strength',caption='Original pulse: along a curve, change coupling; at the same strength, full minus matched isolates pair dependence.')
    if n==61:
        data=[r for r in rows(Q1) if r['decoder']=='BP_OSD' and r['bridge']=='dark' and float(r['leaked_one'])==.5]
        s.text(42,14,'Decoded failure per three-round shot (%)',24,NAVY,True)
        for j,(name,col) in enumerate([('Full',BLUE),('Matched',ORANGE)]):
            x=720+175*j;s.line(x,33,x+40,33,col,3,bool(j));s.text(x+49,16,name,21,col,True)
        for j,(basis,lo,hi) in enumerate([('x',7.75,7.83),('z',8.38,8.50)]):
            left=95+j*580; w=430
            s.text(left+w/2,72,basis.upper()+' memory',23,NAVY,True,'center')
            sub=sorted((r for r in data if r['basis']==basis),key=lambda r:float(r['scale'])); assert len(sub)==5
            for k in range(5):
                y=315-45*k;s.line(left,y,left+w,y,LINE,1);s.text(left-7,y-10,f'{lo+(hi-lo)*k/4:.2f}',16,GRAY,False,'right')
            for key,col in [('p_matched',ORANGE),('p_full',BLUE)]:
                pts=[(left+w*float(r['scale']),315-180*(100*float(r[key])-lo)/(hi-lo)) for r in sub]; dashed=key=='p_matched'
                for p,q in zip(pts,pts[1:]):s.line(*p,*q,col,3,dashed)
                for x,y in pts:
                    if dashed:s.rect(x-6,y-6,12,12,WHITE,col,2)
                    else:s.circle(x,y,4,col)
            for r in sub:s.text(left+w*float(r['scale']),324,r['scale'].rstrip('0').rstrip('.') or '0',17,GRAY,False,'center')
        s.text(600,366,'Coupling multiplier: 0 = cross terms off; 1 = nominal strength',20,NAVY,False,'center')
        s.text(45,421,'At nominal strength: full − matched = +0.00142 pp (X), −0.03242 pp (Z).',25,BLUE,True)
        return replace(item,title='Q1 | With retuning, dependence still has opposite signs',scene=s,caption='Reference BP+OSD, dark/fair response. Panel scales differ; compare curves within each panel. Points are exact model values.')
    if n==42:
        s.text(40,15,'Both pairs have a 10% fault rate. How often does their parity change?',26,NAVY,True)
        for j,(lab,counts) in enumerate([('Faults always together',(90,0,10)),('Independent faults',(81,18,1))]):
            x=62+j*575;s.text(x,82,lab,25,NAVY,True)
            for k in range(100):
                color=LINE if k<counts[0] else ORANGE if k<sum(counts[:2]) else BLUE
                s.rect(x+(k%10)*18,143+(k//10)*18,15,15,color)
            for i,(meaning,color) in enumerate([('Neither',LINE),('Exactly one',ORANGE),('Both',BLUE)]):
                yy=157+i*52;s.rect(x+213,yy,18,18,color);s.text(x+244,yy-6,f'{meaning}: {counts[i]}%',20,NAVY)
            s.text(x,355,f'Odd parity: {counts[1]}%',30,ORANGE,True)
        s.text(42,438,'Each square = 1% probability. Only orange outcomes flip the parity.',21,GRAY)
        return replace(item,scene=s,caption='Pedagogical — illustrative probability distributions, not BB8 experimental counts.')
    if n==59:
        g={int(r['gap_um']):r for r in rows(GATE) if r['role']=='reference'}
        s.text(45,18,'Worst-input endpoint leakage (%)',29,NAVY,True)
        for j,(name,c) in enumerate([('Original',BLUE),('Retuned',ORANGE)]):
            x=700+190*j;s.rect(x,33,25,9,c);s.text(x+36,19,name,22,NAVY)
        x0=180; scale=470; xt=x0+.1*scale
        for j,(d,r) in enumerate(sorted(g.items())):
            yy=99+73*j;s.text(45,yy+5,f'{d} µm',23,NAVY,True)
            for k,(key,c) in enumerate([('original',BLUE),('retuned',ORANGE)]):
                v=100*float(r[key+'_worst_leakage_fraction']); y=yy+24*k
                s.rect(x0,y,v*scale,13,c);s.text(x0+v*scale+8,y-6,f'{v:.3f}%',16,NAVY)
        s.line(xt,78,xt,377,GRAY,1.5,True);s.text(46,404,'Dashed line: 0.10% target. All four retuned gates pass in the model.',24,BLUE,True)
        return replace(item,title='Recalibration cuts gate leakage at every spacing',scene=s,caption='Reconstructed — frozen full-gate readbacks; identical duration before and after retuning.')
    return item

def report():
    text=(course.HERE.parent/'report/Final_Report.tex').read_text(); pages=text.split('\\newpage\n')
    prior=(out/'Course_Report.tex').read_text().split('\\newpage\n');assert len(prior)==7
    prior[0]=prior[0].replace('William Aguilar Calvo and Dan Fiumara\\\\',r'{\large\bfseries Dan Fiumara}\qquad {\large\bfseries William Aguilar Calvo}\\')
    prior[1]=prior[1].replace(r'\section{Method and assumptions}'+'\n','',1)
    prior.insert(1,pages[1].replace('The companion README links the original and recalibrated data for each figure.', r'The original and recalibrated data underlying each figure are indexed in the project repository.\footnote{Code, data, and instructions for reproducing the figures: \url{https://github.com/thewill-i-am/qldpc_codes/tree/main}.}'));(out/'Visual_Report.tex').write_text('\\newpage\n'.join(prior))
def pipeline(source):
    s=Scene(); s.text(42,16,'Follow one block of two neighboring CNOTs through four steps.',26,NAVY,True)
    for i,(title,tool,output) in enumerate([
        ('Draw the layout','Quantum Metal','Four island shapes'),
        ('Solve the fields','Gmsh + Palace','Capacitance matrix'),
        ('Drive the gates','Multilevel solver','Joint gate output'),
        ('Decode the shot','Stim + BP+OSD','Logical failure rate')]):
        x=36+294*i;c=x+122
        s.rect(x,95,245,260,LIGHT);s.text(c,108,f'{i+1}   {title}',21,NAVY,True,'center')
        if i in (0,1,3):
            logo={0:'metal_logo.png',1:'palace_logo.png',3:'stim_logo.png'}[i]
            s.image(c-85,156,170,86,out/logo)
        elif i==2:
            pts=[(-47,225),(-34,225),(-25,219),(-16,188),(-8,177),(8,177),(16,188),(25,219),(34,225),(47,225)]
            for (a,y),(d,v) in zip(pts,pts[1:]):s.line(c+a,y,c+d,v,BLUE,3)
        else:
            for dy in (-19,0,19):
                s.circle(c-30,204+dy,5,BLUE);s.line(c-24,204+dy,c+13,204,BLUE,2)
            s.rect(c+13,190,27,28,BLUE);s.text(c+26,191,'?',17,WHITE,True,'center')
        s.text(c,259,tool,21,BLUE,True,'center');s.text(c,310,output,19,NAVY,False,'center')
        if i<3:s.arrow(x+248,214,x+286,214,GRAY,3)
    s.text(600,400,'Score one failure if either logical bit is predicted incorrectly.',26,NAVY,True,'center')
    return replace(source,title='How a chip layout becomes a logical failure rate',scene=s,
        caption='Conceptual — project logos: Quantum Metal, Palace and Stim. Waveform: project multilevel solver.',
        sources=[*source.sources,'https://github.com/qiskit-community/qiskit-metal/blob/main/src/qiskit_metal/_gui/_imgs/metal_logo.png','https://github.com/awslabs/palace/blob/main/docs/src/assets/logo.png','https://github.com/quantumlib/Stim/blob/main/doc/logo_128x128.svg'],
        notes='Read left to right. Quantum Metal defines the islands. Gmsh meshes the geometry and Palace extracts a capacitance matrix. Its inverse supplies charge couplings to the project’s multilevel solver. That solver applies the pulses to four transmons and retains their joint state, including endpoint leakage. The state enters one block of the three-round memory. Stim supplies the detector and observable mapping; BP+OSD predicts the logical flips from the detectors. Comparing predictions to the actual flips gives the failure rate. Point to the first tile for the spacing study and the third tile for the pulse comparison.',
        question='Which tool turns capacitance directly into a failure probability?',answer='None. The intervening driven gate, syndrome circuit and decoder determine that probability.')

def hamiltonian_bridge(source):
    s=Scene()
    for x,w,title in [(25,342,'1   Extract capacitance'),(402,386,'2   Drive four transmons'),(824,350,'3   Insert the joint gate')]:
        s.rect(x,55,w,315,LIGHT);s.text(x+w/2,75,title,22,NAVY,True,'center')
    for x in (369,790):s.arrow(x,211,x+30,211,BLUE,3)
    s.text(196,127,'Palace · nominal gap 100 µm',18,GRAY,False,'center')
    s.text(196,203,'Nominal Maxwell matrix in fF',22,BLUE,False,'center')
    s.text(196,288,'Rows and columns:',18,GRAY,False,'center')
    s.text(196,317,'X0, D4, X1, D5',20,NAVY,True,'center')
    s.text(595,129,'Invert the full matrix',20,GRAY,False,'center')
    s.text(595,170,'Charging energy from inverse capacitance',28,BLUE,False,'center')
    s.text(595,245,'Add Josephson and drive terms',21,NAVY,False,'center')
    s.text(595,303,'Evolve over the pulse sequence.',21,GRAY,False,'center')
    s.text(999,121,'BB8 · round 1, layer 1',20,GRAY,False,'center')
    for y,wire in [(182,'X0'),(212,'D4'),(244,'X1'),(274,'D5')]:
        s.text(862,y-11,wire,17,NAVY,True);s.line(903,y,1140,y,GRAY,2)
    s.rect(952,158,125,140,BLUE);s.text(1014,193,'Joint gate\n+ leakage',21,WHITE,True,'center')
    s.text(999,318,'Two CNOT slots, one block',19,NAVY,True,'center')
    s.text(600,415,'The circuit receives the simulated gate output. The other 94 CNOT slots keep their baseline noise.',21,NAVY,True,'center')
    return replace(source,title='From the Maxwell matrix to two CNOT slots in BB8',scene=s,
        caption='Reconstructed — nominal capacitance matrix (fF, rounded for display); the model inverts the unrounded matrix.',
        notes='Palace gives the Maxwell capacitance matrix for the four metal islands, in the wire order shown. Inverting the entire matrix sets the charging energy; its off-diagonal entries couple the transmons. The junction model and applied flux and microwave pulses supply the remaining terms. The solver evolves the prepared state over the complete driven block. BB8 uses the resulting joint output, retaining the computational state and endpoint leakage sectors, once in round one, layer one. It replaces the two scheduled CNOTs X0 to D4 and X1 to D5. The remaining circuit then runs to decoded failure.',
        question='Does Palace supply the complete Hamiltonian?',answer='It supplies the capacitance matrix. Junction parameters and applied controls are also required to obtain the driven Hamiltonian.',sources=['data/em/bb8_glass_h2_p3_final.json',REPORT])

def sparse_checks(source):
    s=Scene();s.text(40,7,'Quantum low-density parity-check (qLDPC) codes',25,NAVY,True)
    s.text(40,52,'As the code grows, each check touches only a bounded number of qubits, and vice versa.',22,GRAY)
    for left,name,is_bb in [(35,'Square-lattice surface code',False),(615,'Published 144-qubit BB example',True)]:
        s.rect(left,110,550,248,LIGHT);s.text(left+275,123,name,23,NAVY,True,'center')
        x=left+275;y=238
        near=[(x-47,y),(x+47,y),(x,y-43),(x,y+43)]
        far=[(x-192,y-30),(x+190,y+33)] if is_bb else []
        for a,c in near:s.line(x,y,a,c,BLUE,2)
        for a,c in far:s.line(x,y,a,c,ORANGE,2,True)
        for a,c in near+far:s.circle(a,c,8,BLUE)
        s.rect(x-11,y-11,22,22,GREEN)
        s.text(x,312,'One bulk check: 4 nearby data qubits' if not is_bb else 'One check: 4 short links + 2 longer links',20,NAVY,False,'center')
    s.text(40,380,'Both are qLDPC. Sparse checks need not be geometrically local.',25,BLUE,True)
    s.text(40,434,'This study: BB8 stores two logical qubits in eight data qubits on a 2 × 2 torus.',21,NAVY)
    return replace(source,title='A surface code is one example of a qLDPC code',scene=s,
        caption='Pedagogical — one check per diagram. Visual references: Bravyi et al., Fig. 1 (2023 preprint); Fowler et al., Fig. 1 (2012).',
        notes='A square is a parity check and the dots are data qubits. In a square-lattice surface code a bulk check touches four neighbors. In the published 144-qubit bivariate bicycle example one check touches six qubits: four short links and two longer links in the authors’ layout. Both have bounded check weight and bounded participation per qubit as the corresponding families grow. Sparse describes how many connections there are; it does not specify their lengths on a chip. The published 144-qubit example motivates the geometry question. The simulation here uses BB8, a small distance-two toric realization with four-body checks.',
        question='Is the surface code outside the qLDPC class?',answer='No. The square-lattice surface code is a familiar qLDPC family with geometrically local checks.',sources=['https://arxiv.org/pdf/2308.07915#page=4','https://arxiv.org/pdf/1208.0928#page=6','https://errorcorrectionzoo.org/c/qldpc',REPORT])

def deck():
    slides=b.collect(); selected=[]; time=0
    b.SECTIONS=[(1,'Research question'),(3,'Study design / Workflow'),(4,'Measurement / Course connection'),(6,'Physical model / Layout to coupling'),(7,'Physical evidence'),(8,'Model selection / Pauli agreement test'),(10,'Circuit experiment / Control and observable'),(12,'Q1 results / Dependence at fixed layout'),(14,'Q2 results / Gate and memory performance'),(15,'Interpretation / Scope and next test')]
    b.SECTIONS=[(last+(last>=6),label) for last,label in b.SECTIONS]
    b.SECTIONS=[(last+(last>=4),label) for last,label in b.SECTIONS]
    for i,(n,seconds,cue) in enumerate(course.PLAN):
        item=artwork(n,slides[n-1]);name='Dan Fiumara' if i<7 else 'William Aguilar Calvo'
        seconds+={23:-15,25:15,29:-15,46:15}.get(n,0)
        if n==25:cue='State the event-probability test and why the candidate failed.'
        if n==46:cue='Trace the full curve horizontally, then compare nominal full and matched vertically. Fixed code, schedule, noise and decoder. No strength doubled its own zero; sampled contrast intervals included zero.'
        pieces=[(item,seconds,cue)] if n!=3 else [(item,32,'Explain what Di Bella showed and what matching holds fixed.'),(pipeline(item),seconds-32,'Trace the four tools and their outputs.')]
        if n==23:pieces=[(item,seconds-25,cue),(hamiltonian_bridge(item),40,'Trace the matrix through the Hamiltonian to the four-wire block.')]
        if n==53:pieces=[(item,seconds-15,cue)]
        if n==12:pieces=[(sparse_checks(item),35,'Compare the number of links with their physical length.'),(item,seconds-35,cue)]
        for part,sec,guide in pieces:
            selected.append(replace(part,notes=f'{name} | {time//60}:{time%60:02d}–{(time+sec)//60}:{(time+sec)%60:02d}. {guide}\n\n'+part.notes));time+=sec
        if i==6:assert time==480
    assert time==960
    b.SECTIONS.append((18,'Discussion'))
    s=Scene(); bookend(s);s.text(53,120,'Thank you',72,WHITE,True);s.text(57,259,'Questions?',30,'#8CDACA')
    selected.append(replace(selected[-1],title='Questions and discussion',scene=s,caption='Conceptual — two neighboring gate pairs in the BB8 memory.',notes='Team Q&A: ten minutes. Invite questions from the audience.'))
    from formula_art import typeset
    print('LaTeX PNG placements:',typeset(selected,out/'formula_art'))
    b.make_pptx(selected,stem.with_suffix('.pptx'))
    with TemporaryDirectory(dir='/tmp/opencode') as tmp:
        renderer,metrics=b.qa_deck.export_pdf(stem.with_suffix('.pptx'),stem.with_suffix('.pdf'),Path(tmp),'powerpoint')
        b.verify(selected,stem.with_suffix('.pptx'),stem.with_suffix('.pdf'),Path(tmp),renderer,metrics)

if __name__=='__main__':
    import sys
    if '--deck-only' not in sys.argv: report()
    deck()
