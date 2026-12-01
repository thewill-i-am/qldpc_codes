"""Create the readable plain-text edition of the LaTeX report."""

import re
import sys
from pathlib import Path
import pypandoc

src, dest = map(Path, sys.argv[1:])
tex = src.read_text(encoding='utf-8')
datasets = {name:[line.split() for line in rows.strip().splitlines()[1:]] for rows, name in
            re.findall(r'\\pgfplotstableread\{([^{}]+)\}\\(\w+)', tex)}
refs = re.findall(r'\\bibitem\{([^}]+)\}',tex)
body = tex.split(r'\paragraph{Abstract.}',1)[1].split(r'\begin{thebibliography}',1)[0].removesuffix('\n').removesuffix(r'\newpage')
body = 'Abstract.\n\n' + body
body = re.sub(r'^%</?d160:[^>]+>\s*$', '', body, flags=re.M)
body = re.sub(r'\\section\{([^}]+)\}',lambda m:'\n'+m.group(1)+'\n\n',body)
body = re.sub(r'\\paragraph\{([^}]+)\}',lambda m:'\n'+m.group(1)+'\n\n',body)
body = re.sub(r'\\cite\{([^}]+)\}',lambda m:'['+str(refs.index(m.group(1))+1)+']',body)
fig_numbers = {label:str(i) for i,label in enumerate(re.findall(r'\\label\{(fig:[^}]+)\}',body),1)}
body = re.sub(r'\\ref\{(fig:[^}]+)\}', lambda m:fig_numbers[m[1]], body)
body = body.replace(r'\ref{tab:q2}', '1').replace(r'\ref{tab:sectors}', '2').replace(r'\eqref{eq:ham}', '(1)')
body = body.replace(r'\ref{tab:bb72}', '3')
equations = iter(('H(t;s) = (2e)² nᵀ C(s)⁻¹ n / 2 − Σᵢ Eⱼ,ᵢ(Φᵢ(t)) cos(φᵢ) + H_drive(t).  (1)',
                  'p_L = Σ_{d,o} P(d,o) 1[f(d) ≠ o],   P(d,o) = Σ_u w_u P(d,o | u).  (2)'))
body = re.sub(r'\\begin\{equation\}.*?\\end\{equation\}',lambda _: '\n\n'+next(equations).replace('_',r'\_')+'\n\n',body,flags=re.S)
def replace_fig(m):
    caption, label = re.search(r'\\caption\{(.*?)\}\s*\\label\{(fig:[^}]+)\}', m[0], re.S).groups()
    tag = {'fig:pipeline':'FLOWPLAIN', 'fig:site':'SITEPLAIN', 'fig:validation':'TESTPLAIN',
           'fig:q1':'FIGURETABLE', 'fig:spacing':'GAPPLAIN', 'fig:leakage':'LEAKPLAIN'}[label]
    return '\n\nFigure '+fig_numbers[label]+': '+caption+'\n\n'+tag+'\n\n'
body = re.sub(r'\\begin\{figure\}.*?\\end\{figure\}',replace_fig,body,flags=re.S)
q2 = re.search(r'\\begin\{table\}.*?\\caption\{(.*?)\}\s*\\label\{tab:q2\}(.*?)\\end\{table\}',body,re.S)
assert q2
q2data = [line.strip()[:-2].strip().split(' & ') for line in q2[2].splitlines() if re.match(r'^\s*\d+\s*&',line)]
assert len(q2data) in (3,4) and all(len(r)==7 for r in q2data)
q2text = ['Gap (µm)   Mutual (aF)   Overlap (%)   Mean leak (%)   Worst leak (%)   X failure (%)     Z failure (%)']
for g,c,o,avg,worst,x,z in q2data:
    q2text.append(f'{g:>8}   {c:>11}   {o:>11}   {avg:>13}   {worst:>14}   {x.replace("--","–"):>14}    {z.replace("--","–"):>14}')
body = body[:q2.start()]+'\n\nTable 1: '+q2[1]+'\n\nSPACINGTABLE\n\n'+body[q2.end():]
sectors = re.search(r'\\begin\{table\}.*?\\caption\{(.*?)\}\s*\\label\{tab:sectors\}(.*?)\\end\{table\}',body,re.S)
assert sectors
sector_rows = [line.strip()[:-2].strip().replace('$','').split(' & ') for line in sectors[2].splitlines() if re.match(r'^\s*\d+\s*&',line)]
assert len(sector_rows) in (6,8) and all(len(row)==9 for row in sector_rows)
columns = [('Gap (µm)', 'Basis', 'P(L)', 'P(F|L)', 'P(F|¬L)', 'P(F∩L)', 'P(F∩¬L)', 'P(F)', 'P(L|F)'), *sector_rows]
widths = [max(map(len,col)) for col in zip(*columns)]
sectortext = '\n'.join('  '.join(v.rjust(w) for v,w in zip(row,widths)) for row in columns)
body = body[:sectors.start()]+'\n\nTable 2: '+sectors[1]+'\n\nSECTORTABLE\n\n'+body[sectors.end():]
bb72 = re.search(r'\\begin\{table\}.*?\\caption\{(.*?)\}\s*\\label\{tab:bb72\}(.*?)\\end\{table\}', body, re.S)
bbrows = [line.strip()[:-2].strip().replace('$','').split(' & ') for line in bb72[2].splitlines() if re.match(r'^\s*0\.\d+\s*&', line)]
assert len(bbrows)==3 and all(len(row)==6 for row in bbrows)
bbtext = '\n'.join('  '.join(row) for row in [('p', 'Local rate', 'Fig. 3a marker', 'Ratio', 'Conditional bounds', 'Verdict'), *bbrows])
body = body[:bb72.start()]+'\n\nTable 3: '+bb72[1]+'\n\nBENCHMARKTABLE\n\n'+body[bb72.end():]
bib = re.search(r'\\begin\{thebibliography\}\{\d+\}(.*?)\\end\{thebibliography\}',tex,re.S)[1].replace(r'\raggedright','')
bib = re.sub(r'\\bibitem\{([^}]+)\}',lambda m:'\n\n['+str(refs.index(m.group(1))+1)+'] ',bib)
def plain(source):
    source = source.replace(r'\pL',r'p_{\mathrm{L}}').replace(r'\um', r'\,\mu\mathrm{m}')
    source = re.sub(r'\\path\{([^}]+)\}',lambda m:r'\verb|'+m[1]+'|',source)
    source = re.sub(r'\\href\{([^{}]+)\}\{([^{}]+)\}',lambda m:m[2] if m[2].startswith(('doi:', 'arXiv:')) else m[2]+' ('+r'\verb|'+m[1]+'|)',source)
    return pypandoc.convert_text(source,'plain',format='latex',extra_args=['--wrap=none']).strip()
table = ['Legend (both panels): solid blue line with filled circles = full four-transmon process;',
         'dashed orange line with open squares = matched-independent control.', '',
         'a     X full (%)  X matched (%)  Z full (%)  Z matched (%)']
for a,xf,xm,zf,zm in datasets['couplingdata']:
    table.append(f'{a:<5} {xf:>10}  {xm:>13}  {zf:>10}  {zm:>13}')
site = ('Metal rows and intended gates (top to bottom): X1 → D5; X0 → D4.\n'
        'Cross-pair charge terms: X1–X0, X1–D4, D5–X0 and D5–D4.\n'
        'Insertion: round 1, layer 1 of the 3 × 4 layer schedule, two of the eight slots in that layer.')
flow = ('1. Metal layout: four islands form two rows separated by the edge gap s (Q2).\n'
        '2. Capacitance extraction: four electrostatic solves in Palace give the Maxwell matrix C(s).\n'
        '3. Driven transmons: C⁻¹ sets the charge terms in the Hamiltonian; Q1 scales four cross terms.\n'
        '4. Joint gate insertion: two CNOT slots in round 1, layer 1 retain all 16 leakage sectors.\n'
        '5. Circuit readout: 32 measurement bits map to 16 detectors and two logical bits.\n'
        '6. BP+OSD decoding: only the detectors are visible. Either wrong logical bit counts as a failed shot.')
test = ('(a) Maximum absolute event-probability error: local 0.086357; BB8 0.009784. Acceptance limit: 0.001.\n'
        '(b) At the same input and coupling, the full flagged output R_AB and its matched product R_A ⊗ R_B '
        'pass separately through the same circuit, readout and decoder.')
gaptext = ['D4–D5 charge coefficient (MHz): '+', '.join(g+' µm: '+v for g,v in datasets['chargedata'])+'.',
           '', 'Memory  Gap (µm)  Model                 Dark/fair (%)   Range over six responses (%)']
for basis in ('X','Z'):
    for gap,*data in datasets['spacing'+basis]:
        for i,arm in enumerate(('Full','Matched independent','Cross-pair terms off')):
            value, low, high = data[i*3:i*3+3]
            gaptext.append(f'{basis:<6}  {gap:>8}  {arm:<20}  {value:>13}   {low}–{high}')
leaktext = ['Gap (µm)   Full process (%)   Cross-pair terms off (%)',
            *(f'{s:>8}   {f:>16}   {off:>24}' for s,f,off in datasets['leakagedata'])]
text = ('From Physical Layout to Logical Errors: Modeling Correlated Noise in Superconducting qLDPC Codes\n'
        'William Aguilar Calvo and Dan Fiumara\nECSE 6969 · Final project report · December 11, 2026\n\n'
        +plain(body).replace('FIGURETABLE','\n'.join(table)).replace('SPACINGTABLE','\n'.join(q2text))
        .replace('SITEPLAIN',site).replace('FLOWPLAIN',flow).replace('TESTPLAIN',test).replace('SECTORTABLE',sectortext)
        .replace('GAPPLAIN','\n'.join(gaptext)).replace('LEAKPLAIN','\n'.join(leaktext)).replace('BENCHMARKTABLE',bbtext)+'\n\nReferences\n\n'+plain(bib)+'\n')
dest.write_text(text,encoding='utf-8')
