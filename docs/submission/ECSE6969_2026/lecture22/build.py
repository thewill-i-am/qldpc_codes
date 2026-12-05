"""Rebuild the Lecture 22 submission from the teaching lecture and the full report."""
from pathlib import Path
import sys, tempfile
from dataclasses import replace

HERE = Path(__file__).resolve().parent
LECTURE = HERE.parents[2] / 'presentations/BB8_RESEARCH_LECTURE'
sys.path.insert(0, str(LECTURE))
import build_lecture as b

# Source teaching slide, seconds, and speaker cue. The first and second blocks
# each total 480 seconds. The final page remains on screen for ten minutes of Q&A.
PLAN = [
 (1,55,'Ask whether separately characterized CNOTs predict a memory failure.'),
 (3,65,'Trace one shot: metal, driven gates, syndrome measurement, logical prediction.'),
 (12,75,'Course connection: a CNOT entangles data with an ancilla; measuring the ancilla reads parity without measuring each data qubit.'),
 (21,75,'Point out the inter-row spacing and distinguish it from the fixed intended-pair gap.'),
 (23,70,'Explain how four independent voltage solves give the matrix. A capacitance is not itself a probability.'),
 (53,75,'Use the four extracted gaps to show the drop in D4–D5 coupling; avoid interpolating a threshold.'),
 (25,65,'Distinguish a small linear residual from mesh accuracy. Hand off: what does this interaction do to the decoded memory?'),
 (29,60,'Replace only these two slots. Score either wrong logical prediction as one failed three-round shot.'),
 (42,60,'Use the parity example to explain why preserving local outputs does not preserve a joint outcome.'),
 (46,75,'Original pulse: compare full and matched at fixed strength, then follow each curve to test doubling. Its own zero is the denominator.'),
 (61,60,'For the retuned pulse the X and Z contrasts retain opposite signs. These are finite-model values, not experimentally resolved signs.'),
 (59,65,'Training targets endpoint leakage and overlap, not decoded risk. Explain the four frozen waveforms.'),
 (63,90,'At each gap compare the two policies vertically: X improves, Z worsens. Name the basis, decoder and response before interpreting a point.'),
 (65,70,'State contributions and extension: vary EM mesh/domain and pulse delivery, then propagate those uncertainties through both decoded memories.'),
]

def deck():
    slides=b.collect(); selected=[]; total=0
    for i,(n,sec,cue) in enumerate(PLAN):
        speaker='Dan Fiumara' if i<7 else 'William Aguilar Calvo'
        item=slides[n-1]
        selected.append(replace(item,notes=f'{speaker} | {total//60}:{total%60:02d}–{(total+sec)//60}:{(total+sec)%60:02d}. {cue}\n\n'+item.notes))
        total+=sec
        if i==6: assert total==480
    assert total==960
    b.SECTIONS=[(7,'Dan Fiumara / From layout to physical coupling'),(14,'William Aguilar Calvo / From gates to decoded failure')]
    b.make_pptx(selected,HERE/'Course_Presentation.pptx')
    with tempfile.TemporaryDirectory(dir='/tmp/opencode') as t:
        qa=Path(t); pdf=HERE/'Course_Presentation.pdf'; ppt=HERE/'Course_Presentation.pptx'
        renderer,metrics=b.qa_deck.export_pdf(ppt,pdf,qa,'powerpoint')
        b.verify(selected,ppt,pdf,qa,renderer,metrics)

def report():
    text=(HERE.parent/'report/Final_Report.tex').read_text()
    pages=text.split('\\newpage\n'); assert len(pages)==10
    keep=[pages[i] for i in (0,2,3,4,5,6,9)]
    keep[1]=keep[1].replace(r'\subsection{From two rows',r'\section{Method and assumptions}'+'\n'+r'\subsection{From two rows',1)
    keep[-1]=keep[-1].replace('memory, recalibration lowered', 'memory, let $F$ denote a failed shot and $L$ any transmon outside the qubit space at the block endpoint. Recalibration lowered')
    keep[-1]=keep[-1].replace('\\section{Contributions}', 'A next test would vary mesh and exterior boundaries at fixed geometry, then propagate the resulting matrices through the driven block and both decoded memories.\n\n\\section{Contributions}')
    (HERE/'Course_Report.tex').write_text('\\newpage\n'.join(keep))

if __name__=='__main__':
    report(); deck()
