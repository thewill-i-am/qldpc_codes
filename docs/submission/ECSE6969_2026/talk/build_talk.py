"""Build the ECSE 6969 short oral from archived evidence; export with desktop PowerPoint."""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
from zipfile import ZipFile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
LECTURE = ROOT / 'docs/presentations/BB8_RESEARCH_LECTURE'
BACKUP = LECTURE / 'final-four-gaps'
WALK = LECTURE.parent / 'BB8_RESEARCH_WALKTHROUGH'
sys.path[:0] = [str(LECTURE), str(WALK)]

import pymupdf
from pptx import Presentation
from pptx.chart.data import CategoryChartData, XyChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_MARKER_STYLE, XL_TICK_LABEL_POSITION, XL_TICK_MARK
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.util import Pt
import hardware, noise, q2_update as q2, qa_deck, results
from visual import (Scene, add_scene, text_width, rgb, FONT, BLUE, GREEN, PURPLE,
                    ORANGE, GRAY, NAVY, RED, WHITE, LIGHT, LINE)

STEM = 'BB8_ECSE6969_Dec08_Oral'
TEAL = '#8CDACA'
PALE = '#E6F3EF'
DEPEND = '#F9EEE2'
BACKUP_STEM = 'BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture'
DIM = (960, 540)


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def csv_rows(path):
    with (ROOT / path).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def seconds(clock):
    m, s = map(int, clock.split(':'))
    return 60*m+s


def get_notes():
    source = (HERE / 'SPEAKER_NOTES.md').read_text()
    blocks = re.split(r'^## ', source, flags=re.M)[1:]
    out, end = [], 0
    for i, block in enumerate(blocks, 1):
        heading, body = block.strip().split('\n\n', 1)
        num, title, clock = heading.split(' · ')
        begin, stop = map(seconds, clock.split('–'))
        check(int(num) == i and begin == end and stop > begin, 'Invalid timing or sequence in notes')
        end = stop
        body = re.sub(r'\[([^]]+)\]\([^)]+\)', r'\1', body).replace('**', '')
        paragraphs = body.split('\n\n')
        check(paragraphs[-1].startswith('Backup:'), f'Missing backup cue on {i}')
        out.append((title, [f'Rehearsal {clock} ({stop-begin} seconds) · {title}', *paragraphs]))
    check(len(out) == 10 and end == 660, 'Expected ten slides, eleven minutes')
    return out


def bar(s, y, text, fill=LIGHT, color=NAVY, size=24):
    s.rect(38, y, 1124, 57, fill)
    s.text(600, y+(57-size*1.2)/2, text, size, color, True, 'center')


def legend(s, x, y, label, color, square=False):
    s.line(x, y+13, x+49, y+13, color, 3, square)
    if square:
        s.rect(x+19, y+7, 12, 12, WHITE, color, 2.5)
    else:
        s.circle(x+25, y+13, 6, color)
    s.text(x+60, y, label, 22, color, True)


def header(s, section, title, source, i):
    s.text(40, 18, section.upper(), 18, GREEN, True)
    fs = min(40, 1108/text_width(title, 1, True))
    s.text(38, 51, title, fs, NAVY, True)
    s.line(38, 113, 1162, 113, LINE, 1.5)
    s.line(38, 618, 1162, 618, LINE, 1)
    s.text(40, 632, source, 16, GRAY)
    s.text(1159, 630, f'{i:02d} / 10', 18, GRAY, True, 'right')


def pt(x):
    return Pt(.8*x)


def native_plot(slide, box, labels, series, limits, *, xy=False):
    """Data are actual percent values (8 = 8%); both basis panels share axes."""
    if xy:
        data = XyChartData()
        for name, vals, *_ in series:
            item = data.add_series(name)
            for x,y in zip(labels, vals, strict=True):
                item.add_data_point(x, y)
    else:
        data = CategoryChartData()
        data.categories = labels
        for name, vals, *_ in series:
            data.add_series(name, vals)
    typ = XL_CHART_TYPE.XY_SCATTER_LINES if xy else XL_CHART_TYPE.LINE_MARKERS
    ch = slide.shapes.add_chart(typ, *map(pt, box), data).chart
    ch.has_legend = ch.has_title = False
    ch.font.name = FONT
    ch.font.size = Pt(16)
    for ax in (ch.category_axis, ch.value_axis):
        ax.visible = True
        ax.tick_label_position = XL_TICK_LABEL_POSITION.LOW
        ax.tick_labels.font.name = FONT
        ax.tick_labels.font.size = Pt(15)
        ax.tick_labels.font.color.rgb = rgb(GRAY)
        ax.major_tick_mark = XL_TICK_MARK.NONE
        ax.minor_tick_mark = XL_TICK_MARK.NONE
        ax.format.line.color.rgb = rgb(LINE)
        ax.has_major_gridlines = False
    y = ch.value_axis
    y.minimum_scale, y.maximum_scale, y.major_unit = limits
    y.tick_labels.number_format = '0.0'
    y.has_major_gridlines = True
    y.major_gridlines.format.line.color.rgb = rgb(LINE)
    y.major_gridlines.format.line.width = Pt(.65)
    if xy:
        x = ch.category_axis
        x.minimum_scale, x.maximum_scale, x.major_unit = 80, 160, 20
        x.tick_labels.number_format = '0'
    for ser, (_, _, color, square) in zip(ch.series, series, strict=True):
        ser.format.line.color.rgb = rgb(color)
        ser.format.line.width = Pt(2.5)
        if square:
            ser.format.line.dash_style = MSO_LINE_DASH_STYLE.DASH
        ser.marker.style = XL_MARKER_STYLE.SQUARE if square else XL_MARKER_STYLE.CIRCLE
        ser.marker.size = 8
        ser.marker.format.line.color.rgb = rgb(color)
        ser.marker.format.line.width = Pt(1.8)
        ser.marker.format.fill.solid()
        ser.marker.format.fill.fore_color.rgb = rgb(WHITE if square else color)
        ser.smooth = False


def art(slide, i, title):
    s = Scene()
    sections = ['','Physical layout','Controlled experiment','Model check','Q1   /   Coupling sweep',
                'Q1   /   Size and uncertainty','Q2   /   Physical spacing','Q2   /   Gate qualification',
                'Q2   /   Leakage and intervention','Conclusion']
    sources = ['', 'Nominal four-island model · Palace electrostatic extraction',
               'Corrected BB [[8,2,2]] baseline · three rounds · SI1000 at p = 0.001',
               'Frozen-controls local screen (VC) and BB8 context screen (ML)',
               'Exact model · 100 µm · BP+OSD · dark continuation, fair leaked bit · pp = percentage points',
               'Coupling grid: exact finite model · sampled contrasts: fixed nominal cohort',
               'Four-gap reference grid · BP+OSD curves · dark continuation, fair leaked bit',
               'Two-CNOT gate metrics · full process · transferred 100 µm pulses',
               '160 µm · full process · reference step · BP+OSD · dark continuation, fair leaked bit',
               'ECSE 6969 · December 8, 2026']
    if i > 1:
        header(s, sections[i-1], title, sources[i-1], i)
    charts = []
    if i == 1:
        s.rect(0, 0, 1200, 372, NAVY)
        s.rect(40, 43, 58, 5, TEAL)
        s.text(40, 70, 'ECSE 6969    /    DECEMBER 8, 2026', 22, TEAL, True)
        s.text(40, 122, 'Two neighboring gates\nin a BB8 quantum memory', 48, WHITE, True)
        s.text(42, 282, 'William Aguilar Calvo  ·  Dan Fiumara', 25, WHITE)
        # CNOT symbols from the full lecture's editable circuit scene (slide 1).
        import qec
        for y in (133,190,235,292):
            s.line(848,y,1130,y,'#B4C8D2',3)
        for cy,ty in ((133,190),(235,292)):
            qec._cnot(s,990,cy,ty)
        s.text(42,410,'PRIOR WORK  /  DI BELLA',20,GRAY,True)
        s.text(42,460,'Change the routing.',31,NAVY,True)
        s.text(42,516,'How does the layout change\ndecoded failure?',25,GRAY)
        s.line(580,407,580,588,LINE,2)
        s.text(621,410,'THIS STUDY  /  BB8',20,GREEN,True)
        s.text(621,460,'Keep the pair outputs fixed.',31,NAVY,True)
        s.text(621,516,'Does dependence between two\ngate pairs change decoded failure?',25,NAVY)
        s.line(38,618,1162,618,LINE)
        s.text(40,632,'Di Bella, arXiv:2604.01040v2 (2026) · BB8 evidence through November 30, 2026',16,GRAY)
        s.text(1159,630,'01 / 10',18,GRAY,True,'right')
    elif i == 2:
        add_scene(slide,s,0)
        add_scene(slide,hardware._motif().scene,118)
        return charts
    elif i == 3:
        s.text(40,144,'Three rounds  ×  four layers  ×  eight CNOTs  =  96 slots',30,NAVY,True)
        s.rect(40,205,1120,75,LIGHT)
        s.text(59,226,'Round 1, layer 1:',24,GRAY,True)
        s.text(310,223,'X0 → D4   +   X1 → D5',27,BLUE,True)
        s.text(734,225,'One four-transmon process',24,NAVY)
        s.text(42,316,'AT THE SAME PREPARED INPUT',18,GREEN,True)
        s.line(594,359,594,483,LINE,2)
        for x, name, desc, col in ((42,'Full process','Keep the joint state of both pairs,\nincluding their leakage flags.',BLUE),
                                  (626,'Matched product','Keep each pair’s flagged state;\nremove dependence between pairs.',ORANGE)):
            s.text(x,352,name,31,col,True)
            s.text(x,411,desc,24,NAVY)
        bar(s,536,'Same remaining circuit and BP+OSD decoder. Either wrong bit = one failed shot.',size=23)
    elif i == 4:
        vc = noise._json(noise._VC_SCREEN)['arms']['full']['maximum_outcome_difference']
        ml = max(r['maximum_event_difference'] for r in noise._json(noise._ML_SCREEN)['contexts'])
        s.text(40,139,'Can random Pauli faults plus uniform erasure replace the driven block?',28,NAVY,True)
        s.text(40,198,'Compare the same event probabilities against coherent dynamics.',25,GRAY)
        s.rect(40,271,1120,189,LIGHT)
        for x,l,v,c in ((65,'Acceptance limit','0.001',NAVY),(433,'Local discrepancy',f'{vc:.6f}',RED),
                        (803,'BB8 discrepancy',f'{ml:.6f}',RED)):
            s.text(x,298,l,23,c,True)
            s.text(x,350,v,44,c,True)
        s.text(42,470,'Values are maximum absolute probability differences, not logical failure rates.',21,GRAY)
        bar(s,540,'Keep the joint live state within each leakage sector. Count every sector.',PALE,GREEN)
    elif i == 5:
        grid = csv_rows(results.GRID)
        vals = {(r['basis'],r['arm'],float(r['scale'])):100*float(r['exact_finite_model_rate']) for r in grid
                if r['bridge']=='dark' and float(r['leaked_one'])==.5}
        s.text(40,129,'Failure per three-round shot (%)',22,NAVY,True)
        legend(s,546,128,'Full process',BLUE)
        legend(s,819,128,'Matched product',ORANGE,True)
        for j,b in enumerate(('x','z')):
            x = 40+573*j
            s.text(x+273,176,f'{b.upper()} memory',27,NAVY,True,'center')
            series = [(name, [vals[b,arm,a] for a in results.SCALES], color, sq) for arm,name,color,sq in
                      zip(results.ARMS,('Full process','Matched product'),(BLUE,ORANGE),(False,True),strict=True)]
            charts.append(((x,216,551,234),results.SCALE_LABELS,series,(7.9,8.3,.1),False))
            delta = series[0][1][-1]-series[1][1][-1]
            txt = f'{delta:+.3f}'.replace('-','−')+' pp'
            s.rect(x,519,551,76,LIGHT)
            s.text(x+20,543,'Full − matched at 1:',22,NAVY)
            s.text(x+527,531,txt,35,BLUE,True,'right')
        s.text(600,465,'Multiplier on the four cross-pair couplings:  0 = off,  1 = nominal',24,GRAY,False,'center')
    elif i == 6:
        grid = csv_rows(results.GRID)
        ratios = [float(r['ratio_to_physical_zero']) for r in grid]
        diffs = csv_rows(results.DIFFERENCES)
        samp = next(r for r in diffs if r['basis']=='x' and r['bridge']=='dark' and float(r['leaked_one'])==.5 and r['comparison']=='full_minus_independent')
        cover = sum(float(r['low'])<=0<=float(r['high']) for r in diffs)
        s.line(598,145,598,487,LINE,2)
        s.text(41,151,'DOES ONE CURVE DOUBLE?',20,GREEN,True)
        s.text(41,210,'Divide each curve by its own zero.',26,NAVY,True)
        s.text(41,267,'Full / full at 0\nMatched / matched at 0',25,GRAY)
        s.text(41,364,f'{max(ratios):.4f}×',49,BLUE,True)
        s.text(42,443,f'Largest ratio among {len(ratios)}; doubling = 2×.',21,GRAY)
        s.text(627,151,'CAN SAMPLED SHOTS RESOLVE THE SIGN?',20,GREEN,True)
        s.text(627,211,'Nominal X: failures / 50,000 shots',24,NAVY,True)
        s.text(627,265,'Full: 4,082     Matched: 4,158',25,GRAY)
        d,lo,hi = [100*float(samp[k]) for k in ('estimate','low','high')]
        s.text(627,331,f'{d:+.3f} pp'.replace('-','−'),44,ORANGE,True)
        s.text(627,414,f'Simultaneous 95% interval:\n[{lo:+.3f}, {hi:+.3f}] percentage points'.replace('-','−'),23,NAVY)
        check(cover==len(diffs),'Revisit sampling conclusion')
        bar(s,537,f'All {cover} nominal contrast intervals include zero. Neither sign is resolved.',size=24)
    elif i == 7:
        data = list(csv.DictReader(q2.verified_bytes(q2.REPORT_RATES).decode().splitlines()))
        ref = [r for r in data if r['role']=='reference']
        mx = max(float(r['p_full'])/float(r['p_off']) for r in ref)
        rates = {(int(r['gap_um']),r['memory_basis']):100*float(r['p_full']) for r in ref
                 if r['decoder']=='BP_OSD' and r['leaked_gate_rule']=='dark' and float(r['prob_one_if_leaked'])==.5}
        series = [(b.upper()+' memory',[rates[d,b] for d in q2.GAPS],c,sq) for b,c,sq in [('x',GREEN,False),('z',PURPLE,True)]]
        s.text(40,137,'Full-process failure per three-round shot (%)',23,NAVY,True)
        legend(s,75,187,'X memory',GREEN)
        legend(s,331,187,'Z memory',PURPLE,True)
        charts.append(((40,232,598,269),q2.GAPS,series,(7.9,8.3,.1),True))
        s.text(338,515,'Row-edge gap (µm)',24,GRAY,False,'center')
        s.line(662,148,662,564,LINE,2)
        s.text(698,155,'120 → 160 µm',32,NAVY,True)
        for n,(b,c) in enumerate((('x',GREEN),('z',PURPLE))):
            s.text(698,224+48*n,f'{b.upper()}:  {rates[120,b]:.4f}%  →  {rates[160,b]:.4f}%',25,c,True)
        s.line(698,340,1155,340,LINE)
        s.text(698,366,'Spatial doubling test',24,NAVY,True)
        s.text(698,415,'Full / cross terms off at the same gap',21,GRAY)
        s.text(698,466,f'{mx:.5f}×',40,BLUE,True)
        s.text(698,527,f'Maximum of {len(ref)} reference comparisons',21,GRAY)
    elif i == 8:
        s.text(40,142,'Full two-CNOT process, using the same pulses at both gaps',26,GRAY)
        s.rect(40,220,1120,62,NAVY)
        cols = (63,642,831,1050)
        for j,t in enumerate(('Gate metric','Target','120 µm','160 µm')):
            s.text(cols[j],234,t,24,WHITE,True,'left' if j==0 else 'center')
        metrics = {d:q2.load(q2.GRIDS[d])['gates']['full/reference']['metrics'] for d in (120,160)}
        rows = [('Mean target overlap','≥ 99%', 'average_target_overlap'),('Mean final leakage','≤ 0.10%', 'average_final_leakage'),
                ('Worst-input final leakage','≤ 0.10%', 'worst_final_leakage')]
        for k,(label,goal,key) in enumerate(rows):
            yy = 297+69*k
            s.text(63,yy,label,25,NAVY,True)
            s.text(cols[1],yy,goal,25,GRAY,False,'center')
            for j,d in enumerate((120,160),2):
                s.text(cols[j],yy,f'{100*metrics[d][key]:.3f}%',25,GREEN if d==120 and k==0 else RED,True,'center')
            s.line(40,yy+46,1160,yy+46,LINE)
        bar(s,539,'120 µm passes overlap only. At 160 µm all three gate metrics miss.',DEPEND,ORANGE)
    elif i == 9:
        rows = {r['basis']:r for r in csv.DictReader(q2.verified_bytes(q2.SECTORS160).decode().splitlines())}
        s.text(40,138,'160 µm  ·  a flag means leakage at the end of the two-CNOT block.',26,GRAY)
        s.line(595,212,595,477,LINE,2)
        for x,heading,desc,col,key,scale,fmt,unit in (
            (41,'Coincidence','Among failed shots, what share\nhad an endpoint flag?',BLUE,'p_L_given_F',100,'.3f','%'),
            (628,'Ideal selective reset','How much does resetting flagged\ntransmons reduce all-shot failure?',GREEN,'delta_pp',1,'+.6f',' pp')):
            s.text(x,212,heading,31,col,True)
            s.text(x,280,desc,23,NAVY)
            for n,b in enumerate(('X','Z')):
                s.text(x,368+53*n,f'{b}    {float(rows[b][key])*scale:{fmt}}{unit}',29,col,True)
        bar(s,535,'A reset to |0⟩ clears the flag; it does not restore lost quantum information.',size=24)
    elif i == 10:
        s.rect(40,143,1120,218,NAVY)
        s.text(65,164,'At one nominal site',22,TEAL,True)
        s.text(65,208,'Dependence raises X risk and lowers Z risk in the model.',29,WHITE,True)
        s.text(65,283,'The sampled contrasts do not resolve either sign.',25,WHITE)
        s.text(42,393,'160 µm ranks lowest with fixed pulses, but it does not qualify.',29,NAVY,True)
        s.text(42,449,'Next: qualify retuned pulses, validate readout and propagate EM uncertainty.',23,GRAY)
        s.line(40,508,1160,508,LINE)
        s.text(41,530,'Dan Fiumara',23,GREEN,True)
        s.text(41,570,'Spacing electrostatics and capacitance matrices',20,NAVY)
        s.text(620,530,'William Aguilar Calvo',23,GREEN,True)
        s.text(620,570,'Driven gates, circuit integration and QEC analysis',20,NAVY)
    add_scene(slide,s,0)
    for box, labels, series, limits, xy in charts:
        native_plot(slide,box,labels,series,limits,xy=xy)
    return charts


def make(path, notes):
    pres = Presentation()
    pres.slide_width,pres.slide_height = map(Pt,DIM)
    props = pres.core_properties
    props.author = 'William Aguilar Calvo and Dan Fiumara'
    props.title, props.subject = notes[0][0], 'ECSE 6969 · December 8, 2026 · short oral'
    props.created = props.modified = datetime(2026,11,30,tzinfo=timezone.utc)
    expected = []
    for i,(title,lines) in enumerate(notes,1):
        slide = pres.slides.add_slide(pres.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = rgb(WHITE)
        expected.append(art(slide,i,title))
        for shape in slide.shapes:
            if not shape.has_chart:
                shape.shadow.inherit = False  # no Office theme shadows on scientific artwork
        tf = slide.notes_slide.notes_text_frame
        tf.clear()
        for j,line in enumerate(lines):
            p = tf.add_paragraph() if j else tf.paragraphs[0]
            p.text = line
    pres.save(path)
    return expected


def verify(pptx,pdf,qa,metrics,notes,expected):
    pres = Presentation(pptx)
    check(len(pres.slides)==len(notes)==len(metrics['slides']), 'Missing slides or COM bounds')
    inventory, previews = [], []
    with ZipFile(pptx) as z:
        check(z.testzip() is None, 'Corrupt PPTX')
        check(sum(name.endswith('.xlsx') for name in z.namelist())==3,'Missing editable chart workbooks')
    with pymupdf.open(pdf) as doc:
        check(len(doc)==len(notes),'PDF page count')
        for i,(page,slide,(_,lines),plots,row) in enumerate(zip(doc,pres.slides,notes,expected,metrics['slides'],strict=True),1):
            check(tuple(page.rect)==(0,0,*DIM),'PDF dimensions')
            check([p.text for p in slide.notes_slide.notes_text_frame.paragraphs]==lines,f'Notes mismatch on {i}')
            text = qa_deck.norm(page.get_text())
            check('\ufffd' not in text,f'Bad glyph on {i}')
            native = [s for s in slide.shapes if s.has_text_frame and s.text.strip()]
            for s in native:
                # A wrapped/double-line shape can interleave vertically with a neighbor in PDF reading order.
                for ln in s.text.splitlines():
                    check(qa_deck.norm(ln) in text,f'PDF lost text on {i}: {ln}')
            check(len(row['text'])==len(native),'PowerPoint text shape inventory')
            for t in row['text']:
                check(qa_deck.inside(t['bounds'],[0,0,*DIM],.7),f'PowerPoint text outside slide {i}: {t}')
            for a,t in enumerate(row['text']):
                for u in row['text'][:a]:
                    check(not qa_deck.intersects(t['bounds'],u['bounds'],1.8),f'Text collision {i}: {t["name"]} / {u["name"]}')
            actual_ch = [s for s in slide.shapes if s.has_chart]
            check(len(actual_ch)==len(plots),'Native chart count')
            for shape,(box,labels,series,_,xy) in zip(actual_ch,plots,strict=True):
                ch = shape.chart
                for ser,(name,values,*_) in zip(ch.series,series,strict=True):
                    check(ser.name==name and all(abs(a-b)<1e-10 for a,b in zip(ser.values,values,strict=True)),f'Chart y-data mismatch {i}')
                # Check the chart region itself rendered as a graph with readable tick labels.
                x,y,w,h = box
                clip = pymupdf.Rect(*(v*.8 for v in (x,y,x+w,y+h)))
                ticks = qa_deck.norm(page.get_text(clip=clip))
                for tick in (('80','100','120','160') if xy else results.SCALE_LABELS):
                    check(tick in ticks,f'PDF chart missing horizontal tick {tick}: {ticks}')
                check('8.0' in ticks and '8.3' in ticks,f'PDF chart missing risk-axis ticks: {ticks}')
            check(not page.get_images(),f'Unexpected raster on page {i}')
            p = qa/f'slide-{i:02}.png'
            page.get_pixmap(matrix=pymupdf.Matrix(1.5,1.5),alpha=False).save(p)
            previews.append(p)
            inventory.append({'slide':i,'native_text_shapes':len(native),'native_charts':len(actual_ch),
                              'spoken_words':sum(len(p.split()) for p in lines[1:-1])})
    qa_deck.make_sheets(previews,qa)
    return inventory


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--keep-proofs',action='store_true',help='Retain uniquely named scratch with PNGs and COM metrics.')
    args = ap.parse_args()
    notes = get_notes()
    stage = Path(tempfile.mkdtemp(prefix='ecse6969-short-',dir='/tmp/opencode'))
    try:
        qa = stage/'proofs'
        qa.mkdir()
        pptx,pdf = (stage/(STEM+s) for s in ('.pptx','.pdf'))
        expected = make(pptx,notes)
        engine,metrics = qa_deck.export_pdf(pptx,pdf,qa,'powerpoint')
        check(engine.startswith('Microsoft PowerPoint') and metrics,'Desktop PowerPoint is required')
        inventory = verify(pptx,pdf,qa,metrics,notes,expected)
        manifest = {'renderer':engine,'dimensions_pt':DIM,'rehearsal_seconds':660,'pages':inventory,
                    'checks':['PPTX notes and chart data round-trip','PowerPoint text bounds and text collisions',
                              'PDF widescreen pages, visible text and chart ticks','No raster images in PDF'],
                    'sha256':{p.name:sha(p) for p in (pptx,pdf,HERE/'SPEAKER_NOTES.md',Path(__file__))},
                    'backup_pptx_sha256':sha(BACKUP/(BACKUP_STEM+'.pptx'))}
        record = stage/'BUILD_QA.json'
        record.write_text(json.dumps(manifest,indent=2)+'\n')
        for p in (pptx,pdf,record):
            shutil.copyfile(p,HERE/p.name)
            check(sha(HERE/p.name)==sha(p),'Published bytes differ')
        print(f'{engine}: 10 slides/pages, notes, native chart data and PDF verified. {HERE}')
    finally:
        if args.keep_proofs:
            print(f'Proofs: {stage}')
        else:
            shutil.rmtree(stage)


if __name__ == '__main__':
    main()
