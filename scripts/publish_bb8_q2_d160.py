#!/usr/bin/env python3
"""Join the verified 160 µm grid, check readout and sectors, and publish the four-gap report."""
import csv
import io
import math
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from run_bb8_q2_d160 import ROOT, OUT, MATRIX, PIN, ARMS, ROLES, WAVEFORM, job, read, setup
import numpy as np
from qldpc_study.geometry_risk_pipeline import checked, immutable_json, load, require, sha
from qldpc_study.geometry_risk_archive import restore_endpoints
from qldpc_study.geometry_risk_exact import circuit, decoder_tables, exact_context, joint_rate
from qldpc_study.geometry_risk_physics import process_states
from qldpc_study.window_interface import FLAGS
from qldpc_study.window_context import SectorContext
from qldpc_study.e7_sampler import compile_sector, exact_distribution, noise_characteristic
from check_bb8_q2_readout_diagnostic import evaluate_readouts
from analyze_bb8_q2_leakage_reset import insert_zeros

EXP=ROOT/'docs/experiments/E9S_2026-11-30_d160'
NEW_CSV='Final_Report_Q2_four_gap_rates.csv'
GRID=OUT/'d160-three-role-exact-diagnostic.json'
OLD=ROOT/'Final_Report_Q2_rates.csv'
OLD_PIN='49dca871cc453f8368f1d64156a4c2fe8034886cccae4ee196ec605883925894'


def csv_text(rows):
    s=io.StringIO(); w=csv.DictWriter(s,fieldnames=list(rows[0]),lineterminator='\n'); w.writeheader(); w.writerows(rows)
    return s.getvalue()


def join(grid):
    with checked(OLD,OLD_PIN).open(newline='') as f: rows=list(csv.DictReader(f))
    for role in ROLES:
        levels,dt={'time':(9,.0125),'basis':(11,.0125),'reference':(9,.00625)}[role]
        for r in grid['rates'][role]:
            rows.append(dict(gap_um=160,role=role,levels_per_transmon=levels,time_step_ns=dt,memory_basis=r['basis'],
                             leaked_gate_rule=r['bridge'],prob_one_if_leaked=r['leaked_one'],decoder=r['decoder'],
                             p_full=r['full'],p_matched_to_full=r['independent_full'],p_off=r['no_parasitic']))
    ix={(int(r['gap_um']),r['role'],r['decoder'],r['memory_basis'],r['leaked_gate_rule'],float(r['prob_one_if_leaked'])):r for r in rows}
    require(len(ix)==len(rows)==288,'Incomplete four-gap join')
    return rows,ix


def followups(grid):
    _,_,h,w,_,dec,kernels,_=setup(); paths={}; refs={}
    for role in ROLES:
        for a in ARMS:
            root=job(a,role); checked(root/'checkpoint.json',grid['endpoint_checkpoints'][f'{a}/{role}'])
            result=read(a,role); paths[a,role]=root/result['endpoint']
            if role=='time': refs[a]={'endpoint':{'path':str(paths[a,role].relative_to(ROOT)),'sha256':sha(paths[a,role])}}
    ep=restore_endpoints({k:p for k,p in paths.items() if k[1]=='time' or k==('full','reference')},w,h.C)
    ro=evaluate_readouts(GRID,{'rates':{'160':grid['rates']['time']}},h,{160:ep},{160:refs},dec,kernels)
    immutable_json(OUT/'d160-time-readout.json',ro)
    leak=[]; blocks={}; details=[]; port,choi,_,M=ep['full','reference']
    for b in ('x','z'):
        c=circuit(ROOT,b); tab,reach,_=decoder_tables(c,dec[b]); ctx=b,'dark',.5
        prep,_,eff=exact_context(c,'dark',.5,tab,reach,*kernels[ctx][:2]); E=eff['BP_OSD']
        (rho,_),_=process_states(port,choi,9,prep)
        np.testing.assert_allclose(rho[0],M@np.kron(*prep)@M.conj().T,atol=1e-10,rtol=0)
        norm=sum(np.trace(t).real for t in rho); require(abs(norm-1)<1e-9,'Lost sector mass')
        ws=[]; js=[]; rs=[]; repaired=np.zeros((16,16),complex)
        for i,(f,T,F) in enumerate(zip(FLAGS,rho,E,strict=True)):
            blocks[f'rho_160_{b}_{i}']=T; blocks[f'E_{b}_{i}']=F
            R=insert_zeros(T/norm,f); repaired+=R
            ws.append(float(np.trace(T).real/norm)); js.append(float(np.trace(T@F).real/norm)); rs.append(float(np.trace(R@E[0]).real))
            details.append(dict(gap_um=160,basis=b.upper(),flag=''.join(map(str,f)),p_sector=ws[-1],p_fail_and_sector=js[-1],p_reset_fail_and_sector=rs[-1]))
        ref=next(r['full'] for r in grid['rates']['reference'] if (r['basis'],r['bridge'],r['leaked_one'],r['decoder'])==(*ctx,'BP_OSD'))
        tot=sum(js); L=sum(ws[1:]); FL=sum(js[1:]); reset=sum(rs)
        k=compile_sector(SectorContext(c,FLAGS[0],'dark',.5)); chi=noise_characteristic(k,k['converter_masks'])
        direct=joint_rate(exact_distribution(k,repaired,chi),tab['BP_OSD'],reach)
        require(abs(tot-ref)<1e-12 and abs(reset-direct)<1e-12 and abs(js[0]-rs[0])<1e-14,'Sector/decoder reset replay mismatch')
        leak.append(dict(gap_um=160,basis=b.upper(),p_L=L,p_F_given_L=FL/L,p_F_given_no_L=js[0]/ws[0],p_F_and_L=FL,
                         p_F_and_no_L=js[0],p_L_given_F=FL/tot,p_F=tot,archived_p_F=ref,residual=tot-ref,
                         p_F_reset=reset,delta_pp=100*(tot-reset)))
    return ro,leak,details,blocks


def patch_report(tex, grid, rows, ix, ro, leak):
    def section(name,content):
        nonlocal tex
        pat=rf'(^%<d160:{name}>\n).*?(^%</d160:{name}>$)'
        tex,n=re.subn(pat,lambda m:m[1]+content+'\n'+m[2],tex,flags=re.S|re.M); require(n==1,'Missing report region: '+name)
    def table(name,line):
        nonlocal tex
        pat=r'(\\pgfplotstableread\{\n)([^{}]+)(\}\\'+name+r'\b)'
        tex,n=re.subn(pat,lambda m:m[1]+'\n'.join(s for s in m[2].strip().splitlines() if not s.startswith('160 '))+'\n'+line+'\n'+m[3],tex)
        require(n==1,'Missing plot table: '+name)
    def latexrow(label, lines):
        nonlocal tex
        pre,sep,rest=tex.partition('\\label{tab:'+label+'}'); require(bool(sep),'Missing table '+label)
        body,end,post=rest.partition('\\end{tabular}'); cut=body.rfind('\\hline'); require(cut>=0 and bool(end),'Missing table end')
        body=re.sub(r'(?m)^\s*160\s*&[^\n]*\n','\n',body[:cut]).rstrip()+'\n'+'\n'.join(lines)+'\n    '+body[cut:]
        tex=pre+sep+body+end+post
    fine=[r for r in rows if r['role']=='reference']; require(len(fine)==96,'Wrong comparison count')
    ratio=max(float(r['p_full'])/float(r['p_off']) for r in fine)
    gaps=(80,100,120,160); wins={}; leads=[]; shifts=[]
    for role in ROLES:
        wins[role]={d:0 for d in gaps}
        for b in ('x','z'):
            for response in ('dark','randomize'):
                for p in (0,.5,1):
                    key='BP_OSD',b,response,p
                    values=sorted((float(ix[d,role,*key]['p_full']),d) for d in gaps)
                    wins[role][values[0][1]]+=1; leads.append(100*(values[1][0]-values[0][0]))
                    shifts.extend(100*abs(float(ix[d,role,*key]['p_full'])-float(ix[d,'time',*key]['p_full'])) for d in gaps)
    uniform=next((d for d in gaps if all(wins[r][d]==12 for r in ROLES)),None)
    rank=(rf'${uniform}\um$ had the lowest full-process BP+OSD failure in all 12 matched comparisons at each of the three resolutions.' if uniform
          else 'No gap ranked lowest in every response, memory basis and numerical setting. At the reference setting the counts of lowest full-process BP+OSD failure across the 12 contexts were '+', '.join(rf'{wins["reference"][d]} at ${d}\um$' for d in gaps)+'.')
    decision=('None of the 96 same-gap comparisons reached a twofold penalty.' if ratio<2 else 'At least one same-gap diagnostic reached the twofold criterion.')
    full=grid['gates']['full/reference']['metrics']; off=grid['gates']['no_parasitic/reference']['metrics']
    gg=[100*full[k] for k in ('average_target_overlap','average_final_leakage','worst_final_leakage')]
    passed=grid['gates']['full/reference']['passed']; bounds={}; maxy=8.35; miny=7.90
    for b in ('x','z'):
        values=[r for r in grid['rates']['reference'] if r['basis']==b and r['decoder']=='BP_OSD']; require(len(values)==6,'Missing contexts')
        ex=next(r for r in values if r['bridge']=='dark' and r['leaked_one']==.5); points=[]
        for a in ('full','independent_full','no_parasitic'):
            v=[100*r[a] for r in values]; points.extend([100*ex[a],min(v),max(v)]); miny=min(miny,min(v)-.016); maxy=max(maxy,max(v)+.016)
        table('spacing'+b.upper(),'160 '+' '.join(f'{v:.6f}' for v in points)); bounds[b]=(points[1],points[2])
    tex=re.sub(r'gaprisk/\.style=\{gapaxis,ymin=[^,]+,ymax=[^,]+,ytick=\{[^}]+\}',
               'gaprisk/.style={gapaxis,ymin=%.2f,ymax=%.2f,ytick distance=.1'%(math.floor(100*miny)/100, math.ceil(100*maxy)/100),tex)
    table('leakagedata',f"160 {gg[2]:.6f} {100*off['worst_final_leakage']:.6f}")
    # Extend gate figure to the new gap, with room for data labels on the right.
    gy=math.ceil(max(2,gg[2]+.18,100*off['worst_final_leakage']+.18)*2)/2
    tex=tex.replace('xmin=74,xmax=130,ymin=0,ymax=2,','xmin=72,xmax=177,ymin=0,ymax='+str(gy)+',').replace('xtick={80,100,120},ytick={0,.5,1,1.5,2}', 'xtick={80,100,120,160},ytick={0,.5,1,1.5,2}').replace('axis cs:130,.10','axis cs:177,.10').replace('axis cs:74,.10','axis cs:72,.10')
    c=-load(MATRIX)['C_F'][1][3]*1e18
    latexrow('q2',[f'     160 & {c:.2f} & {gg[0]:.3f} & {gg[1]:.3f} & {gg[2]:.3f} & %.4f--%.4f & %.4f--%.4f '%(*bounds['x'],*bounds['z'])+r'\\'])
    sector=[]
    for r in leak:
        cols=['160','$'+r['basis']+'$']+[f'{100*r[k]:.{n}f}' for k,n in [('p_L',6),('p_F_given_L',3),('p_F_given_no_L',3),('p_F_and_L',6),('p_F_and_no_L',6),('p_F',6),('p_L_given_F',5)]]
        sector.append('    '+' & '.join(cols)+r' \\')
    latexrow('sectors',sector)
    # All prose here uses measured values, including when the earlier ranking does not survive.
    section('abstract',r'The fixed-pulse spacing test covered $80$, $100$, $120$ and $160\um$. '+rank+rf' The largest same-gap full/no-parasitic failure ratio was {ratio:.5f}; no safe spacing is established.')
    section('ranking',rank+rf' The smallest first-to-second gap in failure was {min(leads):.5f} percentage points. Halving the step or increasing the retained levels changed a full-process BP+OSD rate by at most {math.ceil(max(shifts)*1e6)/1e6:.6f} percentage points. These comparisons quantify observed numerical sensitivity, not EM uncertainty.')
    earlier=load(checked(ROOT/'docs/experiments/E9S_2026-11-29_q2-intake/lecture-data/single-role-readout-sensitivity-80-100-120.json',
                         '76f02f9f33d4b4b15b59b12e4ffb4fccfd6bfbc85c7d97f4becafe42097d4dfd'))
    def riski(rr):
        return {(variant,r['basis'],r['bridge'],r['leaked_one']):r['full'] for row in rr for variant,r in row.items() if r['decoder']=='BP_OSD'}
    old_readouts=[riski(earlier['rates'][str(d)]) for d in (80,100,120)]; new_readout=riski(ro['rates'][160])
    require(len(new_readout)==36 and all(row.keys()==new_readout.keys() for row in old_readouts),'Readout comparison needs 36 like-for-like contexts')
    wins_ro=sum(v<min(row[k] for row in old_readouts) for k,v in new_readout.items())
    flips=sum(np.sign(x['dressed']['full']-x['dressed']['no_parasitic'])!=np.sign(x['occupation_framed']['full']-x['occupation_framed']['no_parasitic']) for x in ro['rates'][160])
    section('outcome',rf'At $160\um$, full-process target overlap was {gg[0]:.3f}\%, mean final leakage {gg[1]:.3f}\%, and worst-input leakage {gg[2]:.3f}\%. '
        +rf'With cross terms off, worst leakage was {100*off["worst_final_leakage"]:.3f}\%. The full fixed pulse '+('met' if passed else 'did not meet')
        +r' the three gate targets at the reference step. '+decision+rf' The four-gap maximum was {ratio:.5f}. At the original step, $160\um$ ranked lowest in {wins_ro} of 36 matched BP+OSD comparisons over three readout variants. Switching from dressed to framed occupation readout reversed the sign of the full-minus-off contrast in {flips} of 24 cases at $160\um$ (both decoders).')
    section('conclusion',rank+rf' At the same gap and reference readout the largest full/no-parasitic ratio was {ratio:.5f}. '+decision+r' A qualified safe spacing still requires control, interface and EM uncertainty evidence.')
    section('fig5',r'  \caption{\textbf{Fixed-pulse comparison at four simulated geometries.} (a) Charge coefficients $4e^2(C^{-1})_{D4,D5}/h$ from the four electrostatic extractions. (b,c) BP+OSD failure per three-round shot at $0.00625$ ns. Markers show dark continuation with a fair leaked bit; bars span six response hypotheses and are not confidence intervals. Points are offset within each gap for visibility.}')
    section('csv',r'The four-gap companion \path{Final_Report_Q2_four_gap_rates.csv} gives full, own-matched and cross-terms-off probabilities at all three resolutions. The same-gap test divides \texttt{p\_full} by \texttt{p\_off} on each of its 96 \texttt{reference} rows. The earlier three-gap export is preserved for replay.')
    section('sector160',r'At $160\um$, endpoint leakage coincided with '+rf"{100*leak[0]['p_L_given_F']:.3f}\% of $X$ failures and {100*leak[1]['p_L_given_F']:.3f}\% of $Z$ failures. The analogous ideal selective reset gave signed reductions (reference minus reset) of ${leak[0]['delta_pp']:+.6f}$ and ${leak[1]['delta_pp']:+.6f}$ percentage points, respectively.")
    return tex,dict(rank_counts=wins,maximum_full_off_reference=ratio,minimum_lead_pp=min(leads),maximum_full_shift_pp=max(shifts),
                    d160_lowest_readout_comparisons=int(wins_ro),d160_full_off_readout_sign_changes=int(flips))


def main():
    EXP.mkdir(exist_ok=True); grid=load(GRID); checked(MATRIX,PIN)
    require(grid['spacing_um']==160 and grid['matrix_sha256']==PIN and grid['evidence']=='DIAGNOSTIC_ONLY' and grid['gate_numerical_checks']['passed'],'Wrong numerical grid')
    rows,ix=join(grid); ro,leak,per_sector,arrays=followups(grid)
    # This is a separate waveform policy, after all fixed-control resources have been released.
    # A failed or unaffordable retuning screen must not suppress independently verified fixed-pulse results.
    import train_bb8_q2_d160
    try:
        train=train_bb8_q2_d160.screen()
        if train['status']=='REVIEW_REQUIRED_SELECTION':
            msg='A separate bounded retuning search at $160\\um$ yielded a training candidate requiring independent replay.'
        elif train.get('stop',{}).get('status')=='TRAINING_FREEZE_GATES_FAILED':
            msg='At $160\\um$, the separate bounded retuning search also failed its training freeze criteria.'
        else:
            msg='At $160\\um$, the separate retuning screen did not produce a qualified waveform.'
    except (ValueError,KeyError,OSError,subprocess.SubprocessError) as exc:
        train={'status':'STOPPED_TRAINING_OR_TIMING','detail':str(exc)}
        msg='The separate retuning workflow at $160\\um$ did not complete; no optimized rate is available.'
    original=(ROOT/'Final_Report_Template.tex').read_bytes(); tex,stats=patch_report(original.decode(),grid,rows,ix,ro,leak)
    tex=tex.replace('\n%</d160:outcome>', ' '+msg+'\n%</d160:outcome>'); immutable_json(EXP/'separate-training-status.json',train)
    with tempfile.TemporaryDirectory(dir='/tmp/opencode',prefix='q2-d160-publish-') as tmp:
        stage=Path(tmp); src=stage/'Final_Report_Template.tex'; src.write_text(tex)
        subprocess.run([str(Path.home()/'.local/bin/tectonic'),'--only-cached','--untrusted','--keep-logs','--outdir',str(stage),str(src)],check=True)
        subprocess.run(['uv','run','--offline','--no-project','--with','pypandoc-binary','python',str(ROOT/'scripts/export_final_report_text.py'),str(src),str(stage/'Final_Report_Template.txt')],cwd=ROOT,check=True)
        text=(stage/'Final_Report_Template.txt').read_text(); log=(stage/'Final_Report_Template.log').read_text()
        require(not re.search('undefined|Missing character:|Overfull',log,re.I) and all(a in text for a in ('144.84','Table 3:','Contributions.',NEW_CSV,f"{stats['maximum_full_off_reference']:.5f}")),'Document check failed')
        require((ROOT/'Final_Report_Template.tex').read_bytes()==original,'Report changed during rendering')
        for n in ('Final_Report_Template.tex','Final_Report_Template.txt','Final_Report_Template.pdf'):
            replacement=ROOT/(n+'.d160-tmp'); shutil.copyfile(stage/n,replacement); replacement.replace(ROOT/n)
    (ROOT/NEW_CSV).write_text(csv_text(rows)); (EXP/'sectors.csv').write_text(csv_text(per_sector)); (EXP/'leakage_reset.csv').write_text(csv_text(leak))
    np.savez_compressed(EXP/'reference-sector-states-effects.npz',**arrays)
    for p in (GRID,OUT/'d160-time-readout.json'): shutil.copyfile(p,EXP/p.name)
    immutable_json(EXP/'four-gap-summary.json',dict(**stats,status='DIAGNOSTIC_ONLY',grid_sha256=sha(GRID),matrix_sha256=PIN,
                   fixed_waveform_sha256=WAVEFORM,numerics=ROLES,total_rows=len(rows),baseline_csv_sha256=OLD_PIN,
                   csv_sha256=sha(ROOT/NEW_CSV),references=grid['endpoint_checkpoints'],readout_checks=ro['errors'],sector_summary=leak))
    print(stats,flush=True)


if __name__=='__main__': main()
