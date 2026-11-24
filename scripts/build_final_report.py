"""Build the Part 9 evidence-only package; never rerun an experiment."""

import argparse
import csv
import html
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from qldpc_study.final_evidence import ROOT, claim_ledger, load, sha, source_paths, summary, tokens


def save(path,value):
    Path(path).write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')


def render(template,values):
    def replace(match):
        return str(values[match.group(1)])
    return re.sub(r'\{\{(\w+)\}\}',replace,template)


def inline(text):
    text=html.escape(text)
    text=re.sub(r'!\[([^]]*)\]\(([^)]+)\)',r'<img alt="\1" src="\2">',text)
    text=re.sub(r'\[([^]]*)\]\(([^)]+)\)',r'<a href="\2">\1</a>',text)
    text=re.sub(r'\*\*(.+?)\*\*',r'<strong>\1</strong>',text)
    return re.sub(r'`([^`]+)`',r'<code>\1</code>',text)


def html_document(markdown,slides=False):
    blocks=[]
    for section in markdown.split('\n---\n') if slides else [markdown]:
        lines=[]; fence=False
        for line in section.splitlines():
            if line.startswith('```'):
                lines.append('</pre>' if fence else '<pre>'); fence=not fence
            elif fence: lines.append(html.escape(line)+'\n')
            elif line.startswith('#'):
                n=len(line)-len(line.lstrip('#')); lines.append(f'<h{n}>{inline(line[n:].strip())}</h{n}>')
            elif line.startswith('- '): lines.append('<p class="bullet">• '+inline(line[2:])+'</p>')
            elif not line.strip(): lines.append('<br>')
            else: lines.append(inline(line)+'\n')
        blocks.append('<section>'+''.join(lines)+'</section>')
    style='body{font:17px/1.5 system-ui;max-width:1100px;margin:2em auto;padding:0 1em;color:#172536}img{display:block;max-width:100%;max-height:550px;margin:1em auto}pre{white-space:pre-wrap;background:#eee;padding:1em}.bullet{margin:.5em 0}h1,h2{color:#163e65}'
    if slides: style+='section{min-height:90vh;border-bottom:2px solid #aaa;padding:1em;page-break-after:always}section img{max-height:45vh}@media print{section{min-height:0;height:90vh}}'
    return '<!doctype html><html lang="en"><meta charset="utf-8"><title>BB8 conditional evidence</title><style>'+style+'</style><body>'+''.join(blocks)+'</body></html>\n'


def upstream_seals(paths):
    seals={}; covered={}
    for key,path in paths.items():
        for parent in path.parents:
            if parent==ROOT or ROOT not in parent.parents: break
            for manifest in parent.glob('*MANIFEST.json'):
                entries=load(manifest).get('files',{})
                relative=path.relative_to(parent).as_posix()
                if relative in entries:
                    digest=entries[relative]
                    if isinstance(digest,dict): digest=digest['sha256']
                    if sha(path)!=digest: raise ValueError(f'Upstream seal mismatch: {key}, {manifest}')
                    name=manifest.relative_to(ROOT).as_posix()
                    seals[name]=sha(manifest); covered.setdefault(key,[]).append(name)
    return seals,covered


def inventory(config,paths):
    seals,covered=upstream_seals(paths)
    inputs=dict(paths)
    inputs['report_config']=ROOT/'configs/e9_final_report.json'
    for name in ('build_final_report.py','verify_final_report.py'):
        inputs[name]=ROOT/'scripts'/name
    inputs['synthesis_module']=ROOT/'src/qldpc_study/final_evidence.py'
    inputs['report_environment']=ROOT/'environment/requirements-report.txt'
    for p in (ROOT/config['output']/'templates').glob('*.md'): inputs['template_'+p.stem]=p
    return dict(sources={key:dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p),upstream_manifests=covered.get(key,[])) for key,p in inputs.items()},upstream_manifest_sha256=seals)


def tables(output,metrics,config):
    for name,rows in [('coupling_grid',metrics['coupling_grid']),('nominal_rates',metrics['nominal_MC_rows']),('paired_counts',metrics['paired_rows']),('claim_ledger',claim_ledger(config))]:
        with (output/(name+'.csv')).open('w',newline='') as file:
            writer=csv.DictWriter(file,fieldnames=list(rows[0])); writer.writeheader()
            writer.writerows({k:json.dumps(v,sort_keys=True) if isinstance(v,(dict,list)) else v for k,v in row.items()} for row in rows)


def figures(output,m):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    folder=output/'figures'; folder.mkdir()
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    def finish(fig,name):
        fig.savefig(folder/(name+'.png'),dpi=160,bbox_inches='tight'); plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,4))
    pairs=[(0,1),(2,3),(0,2),(0,3),(1,2),(1,3)]; labels=['X0–D4','X1–D5','X0–X1','X0–D5','D4–X1','D4–D5']
    c=np.array(m['nominal_C_F']); values=[-c[i,j]*1e15 for i,j in pairs]
    bars=ax.bar(labels,values,color=['#246a96']*2+['#b86525']*4)
    ax.bar_label(bars,fmt='%.4g'); ax.set_ylim(0,max(values)*1.2)
    ax.set_ylabel('Circuit mutual capacitance −Cij (fF)'); ax.set_title('Accepted nominal matrix: intended (blue), cross-pair (orange)')
    finish(fig,'nominal_capacitances')
    fig,axes=plt.subplots(1,2,figsize=(10,4),sharey=True)
    for basis,ax in zip(('x','z'),axes):
        rows=[m['baselines'][basis]]+[r for r in m['nominal_MC_rows'] if r['basis']==basis and r['bridge']=='dark' and r['leaked_one']==.5]
        for i,r in enumerate(rows):
            lo,hi=r['Wilson95']; ax.errorbar(i,100*r['estimate'],yerr=[[100*(r['estimate']-lo)],[100*(hi-r['estimate'])]],fmt='o',color='#246a96',capsize=3)
            ax.scatter(i,100*r['exact_finite_model_rate'],marker='x',color='#c25724',zorder=4)
        ax.set_xticks(range(len(rows)),['ideal' if r['bridge']=='baseline' else r['arm'].replace('independent','indep.') for r in rows],rotation=25,ha='right')
        ax.set_title(basis.upper()+' memory · dark, fair leaked bit'); ax.grid(axis='y',alpha=.2)
    axes[0].set_ylabel('Decoded failure (%)'); fig.suptitle('Dots/Wilson95: Monte Carlo; crosses: finite-model expectation')
    fig.tight_layout(); finish(fig,'nominal_risk')
    fig,axes=plt.subplots(1,2,figsize=(10,4))
    for basis,ax in zip(('x','z'),axes):
        for arm,color in [('correlated','#246a96'),('matched_independent','#b86525')]:
            rows=[r for r in m['coupling_grid'] if r['basis']==basis and r['arm']==arm]
            if not rows: raise ValueError('Missing grid arm '+arm)
            scales=sorted({r['scale'] for r in rows}); groups=[[100*r['exact_finite_model_rate'] for r in rows if r['scale']==s] for s in scales]
            low=[min(g) for g in groups]; high=[max(g) for g in groups]
            ax.fill_between(scales,low,high,color=color,alpha=.18); ax.plot(scales,low,'o-',color=color,label=arm.replace('_',' ')); ax.plot(scales,high,'o-',color=color)
        ax.set_xlabel('Cross-pair inverse-charge coefficient a'); ax.set_title(basis.upper()+' memory'); ax.grid(alpha=.2)
    axes[0].set_ylabel('Exact finite-model failure (%)'); axes[1].legend(fontsize=8)
    fig.suptitle('Envelopes across six response hypotheses, not confidence bands'); fig.tight_layout(); finish(fig,'coupling_risk')
    fig,ax=plt.subplots(figsize=(9,4))
    rows=[r for r in m['paired_rows'] if r['bridge']=='baseline' or (r['bridge']=='dark' and r['leaked_one']==.5)]
    for i,r in enumerate(rows):
        lo,hi=r['simultaneous95_paired_difference']; value=r['paired_difference']
        ax.errorbar(100*value,i,xerr=[[100*(value-lo)],[100*(hi-value)]],fmt='o',color='#246a96',capsize=3)
    ax.set_yticks(range(len(rows)),[r['basis'].upper()+' '+r['arm'] for r in rows]); ax.axvline(0,color='gray',linestyle='--')
    ax.set_xlabel('LSD minus OSD failure (percentage points)'); ax.set_title('Representative arms: simultaneous paired95 intervals; all include zero')
    fig.tight_layout(); finish(fig,'paired_decoders')
    fig,ax=plt.subplots(figsize=(10,3)); ax.axis('off')
    for i,label in enumerate(['Nominal C\nowner accepted','Full-H\nfinite references','Scoped codec\ncoherent + flags','Correct records\nmatched controls','Decoded risk\nconditional']):
        x=.09+i*.205; ax.text(x,.65,label,ha='center',va='center',bbox=dict(boxstyle='round,pad=.6',fc='#e7eff5',ec='#246a96'))
        if i<4: ax.annotate('',xy=(x+.135,.65),xytext=(x+.075,.65),arrowprops=dict(arrowstyle='->'))
    ax.text(.5,.15,'Missing validated geometry → C(distance) transfer: safe spacing NOT ESTABLISHED',ha='center',color='#9a4225')
    finish(fig,'evidence_chain')


def slide_pdf(output,markdown):
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    with PdfPages(output/'PRESENTATION.pdf',metadata={'Title':'Conditional BB8 logical-risk evidence'}) as pdf:
        for number,section in enumerate(markdown.split('\n---\n'),1):
            lines=[x for x in section.strip().splitlines() if x.strip()]; title=lines.pop(0).lstrip('# ')
            image=re.search(r'!\[[^]]*\]\(([^)]+)\)',section)
            fig=plt.figure(figsize=(12,6.75)); fig.text(.04,.94,textwrap.fill(title,85),fontsize=19,va='top',color='#163e65')
            y=.79
            for line in lines:
                if line.startswith('!['): continue
                line=re.sub(r'\*\*|`','',line)
                if line.startswith('- '): line='• '+line[2:]
                wrapped=textwrap.fill(line,55 if image else 110)
                fig.text(.04,y,wrapped,fontsize=12,va='top'); y-=.045*(wrapped.count('\n')+1)+.035
            if image:
                ax=fig.add_axes([.51,.13,.47,.64]); ax.imshow(plt.imread(output/image.group(1))); ax.axis('off')
            fig.text(.95,.03,str(number),ha='right',fontsize=10); pdf.savefig(fig); plt.close(fig)


def git(*args):
    return subprocess.check_output(['git','-c','core.filemode=false',*args],cwd=ROOT,text=True).strip()


def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--output',type=Path); args=parser.parse_args()
    config=load(ROOT/'configs/e9_final_report.json'); output=(args.output or ROOT/config['output']).resolve()
    if not output.parent.is_dir(): raise FileNotFoundError(output.parent)
    from verify_final_report import verify
    if (output/'EXPORT_MANIFEST.json').exists():
        print(json.dumps(verify(output),indent=2)); return
    allowed={'README.md','templates'}
    if output.exists() and any(p.name not in allowed for p in output.iterdir()): raise FileExistsError('Unsealed generated products already exist: '+str(output))
    paths=source_paths(config); metrics=summary(config,paths); inv=inventory(config,paths)
    origin=ROOT/config['output']; values=tokens(metrics); values['repo']=os.path.relpath(ROOT,output)
    with tempfile.TemporaryDirectory(prefix='bb8-report-',dir='/tmp/opencode') as temporary:
        stage=Path(temporary)
        shutil.copytree(origin/'templates',stage/'templates'); shutil.copy2(origin/'README.md',stage/'README.md')
        for name in ('REPORT','PRESENTATION','SPACING_ASSESSMENT','REPRODUCIBILITY'):
            text=render((origin/'templates'/(name+'.md')).read_text(),values); (stage/(name+'.md')).write_text(text)
            if name in ('REPORT','PRESENTATION'): (stage/(name+'.html')).write_text(html_document(text,name=='PRESENTATION'))
        save(stage/'metrics.json',metrics); save(stage/'spacing_assessment.json',metrics['spacing']); save(stage/'SOURCE_INVENTORY.json',inv)
        tables(stage,metrics,config); figures(stage,metrics); slide_pdf(stage,(stage/'PRESENTATION.md').read_text())
        save(stage/'BUILD_CONTEXT.json',dict(python=sys.version,executable=sys.executable,platform=platform.platform(),versions={n:importlib.metadata.version(n) for n in ('numpy','scipy','stim','matplotlib')},base_commit=git('rev-parse','HEAD'),branch=git('branch','--show-current'),pending_worktree=git('status','--short'),physical_or_sampling_jobs_launched=0))
        # Check links against the eventual published location before publishing.
        from verify_final_report import check_links
        save(stage/'VERIFICATION.json',dict(status='PENDING_LOCAL_LINK_CHECK'))
        link_count=check_links(stage,output)
        save(stage/'VERIFICATION.json',dict(status='PASS_REPORT_TRACEABILITY_ONLY',source_files=len(inv['sources']),upstream_seals=len(inv['upstream_manifest_sha256']),local_links=link_count,spacing_status=metrics['spacing']['status'],new_physics=False,new_sampling=False))
        save(stage/'EXPORT_MANIFEST.json',dict(scope='Part 9 report-only byte seal; not a physical or spacing gate',files={p.relative_to(stage).as_posix():sha(p) for p in sorted(stage.rglob('*')) if p.is_file()}))
        output.mkdir(exist_ok=True)
        for p in stage.iterdir():
            target=output/p.name
            if target.exists():
                if p.is_dir():
                    assert all(sha(q)==sha(target/q.relative_to(p)) for q in p.rglob('*') if q.is_file())
                else: assert sha(p)==sha(target)
            elif p.is_dir(): shutil.copytree(p,target)
            else: shutil.copy2(p,target)
    print(json.dumps(verify(output),indent=2))


if __name__=='__main__': main()
