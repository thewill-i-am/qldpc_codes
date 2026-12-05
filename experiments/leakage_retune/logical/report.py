"""Verify the compact QEC scoring pack and present the two retuned-control comparisons."""
import csv
import hashlib
import json
import os
from pathlib import Path
for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS'):os.environ[name]='1'
import numpy as np

HERE=Path(__file__).resolve().parent; ROOT=HERE.parents[2]
Q2=HERE/'four-gap-v1'; Q1=HERE/'q1-v1'; DS=(80,100,120,160); DECS=('BP_OSD','BP_LSD')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):
    with p.open(newline='',encoding='utf8') as f:return list(csv.DictReader(f))
def out(p,rows):
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n'); w.writeheader();w.writerows(rows)
def expect(states,effects):
    z=sum(np.trace(a@b) for a,b in zip(states,effects,strict=True)); mass=sum(np.trace(a) for a in states)
    assert abs(mass-1)<1e-9 and abs(z.imag)<1e-10;return z.real/mass.real
def check(a,b,t=2e-12):
    if abs(float(a)-float(b))>t:raise ValueError((a,b))

def verify():
    r2=json.loads((Q2/'receipt.json').read_text()); r1=json.loads((Q1/'receipt.json').read_text())
    assert all(sha(Q2/n)==h for n,h in r2['results'].items()) and all(sha(Q1/n)==h for n,h in r1['files'].items())
    assert r1['full_off_scorer_receipt_sha256']==sha(Q2/'receipt.json') and r2['baseline_sha256']==sha(ROOT/'Final_Report_Q2_four_gap_rates.csv')
    a=read(Q2/'rates.csv'); b=read(Q1/'rates.csv'); assert len(a)==288 and len(b)==120
    k=lambda r:(r['gap_um'],r['role'],r['basis'],r['bridge'],r['leaked_one'],r['decoder'])
    table={k(r):r for r in a}; assert len(table)==288
    with np.load(Q2/'sector_pack.npz',allow_pickle=False) as pack,np.load(Q1/'interior_states.npz',allow_pickle=False) as interior:
        effect=lambda r:[pack[f"e_{r['basis']}_{r['bridge']}_{r['leaked_one']}_{r['decoder']}_{i}"] for i in range(16)]
        for r in a:
            E=effect(r)
            for name,field in [('full','p_retuned'),('full_matched','p_retuned_matched'),('off','p_retuned_off'),('off_matched','p_retuned_off_matched')]:
                check(expect([pack[f"r_{r['gap_um']}_{r['role']}_{r['basis']}_{name}_{i}"] for i in range(16)],E),r[field])
            check(r['ratio_full_off'],float(r['p_retuned'])/float(r['p_retuned_off']))
            check(r['reduction_pp'],100*(float(r['p_fixed'])-float(r['p_retuned'])))
        for r in b:
            scale=float(r['scale']); E=effect(r); t=table['100','reference',r['basis'],r['bridge'],r['leaked_one'],r['decoder']]
            for name,key in [('full','p_full'),('matched','p_matched')]:
                if scale in (0,1): val=t['p_retuned'+('' if scale else '_off')+('' if name=='full' else '_matched')]
                else: val=expect([interior[f"r_{int(100*scale)}_{r['basis']}_{name}_{i}"] for i in range(16)],E)
                check(val,r[key]);check(r['ratio_'+name+'_to_own_zero'],float(r[key])/float(t['p_retuned_off'+('_matched' if name=='matched' else '')]))
    return a,b,r2


def report():
    a,b,receipt=verify(); fine=[r for r in a if r['role']=='reference']; assert len(fine)==96
    marked=lambda r:r['decoder']=='BP_OSD' and r['bridge']=='dark' and float(r['leaked_one'])==.5
    refrows=[r for r in fine if marked(r)]; assert len(refrows)==8
    c=read(Q2/'reference_sectors.csv'); old=read(ROOT/'docs/experiments/E9L_2026-11-30_leakage-reset/summary.csv')+read(ROOT/'docs/experiments/E9S_2026-11-30_d160/leakage_reset.csv')
    decomp=[]
    for r in refrows:
        d=r['gap_um']; bas=r['basis']; n,=[u for u in c if (u['gap_um'],u['basis'],u['decoder'])==(d,bas,'BP_OSD')]; o,=[u for u in old if (u['gap_um'],u['basis'].lower())==(d,bas)]
        redL=100*(float(o['p_F_and_L'])-float(n['p_fail_and_leak'])); red0=100*(float(o['p_F_and_no_L'])-float(n['p_fail_and_no_leak']));check(redL+red0,r['reduction_pp'])
        decomp.append(dict(gap_um=d,basis=bas,old_joint_leak=float(o['p_F_and_L']),new_joint_leak=float(n['p_fail_and_leak']),old_joint_no_leak=float(o['p_F_and_no_L']),new_joint_no_leak=float(n['p_fail_and_no_leak']),drop_from_leaked_pp=redL,drop_from_no_leak_pp=red0,total_drop_pp=float(r['reduction_pp'])))
    out(Q2/'reference_decomposition.csv',decomp)
    maxrat=max(fine,key=lambda r:float(r['ratio_full_off'])); minrat=min(fine,key=lambda r:float(r['ratio_full_off']))
    lookup={(r['gap_um'],r['role'],r['basis'],r['bridge'],r['leaked_one'],r['decoder']):r for r in a}
    changes={}; ranks={}
    for dc in DECS:
        for basis in 'xz':
            rr=[r for r in fine if r['decoder']==dc and r['basis']==basis]; v=[float(r['reduction_pp']) for r in rr]; changes[dc+'_'+basis]=[min(v),max(v)]
            assert (min(v)>0 if basis=='x' else max(v)<0)
            winners={}
            for r in a:
                if r['decoder']!=dc or r['basis']!=basis or r['gap_um']!='80':continue
                d=min(DS,key=lambda d:float(lookup[str(d),r['role'],basis,r['bridge'],r['leaked_one'],dc]['p_retuned'])); key=f"{r['role']}/{d}"; winners[key]=winners.get(key,0)+1
            ranks[dc+'_'+basis]=winners
    assert ranks['BP_OSD_x']=={r+'/160':6 for r in ('time','reference','basis')}
    assert ranks['BP_OSD_z']=={r+'/80':6 for r in ('time','reference','basis')}
    zdiff=100*(float(lookup['160','reference','z','dark','0.5','BP_OSD']['p_retuned'])-float(lookup['80','reference','z','dark','0.5','BP_OSD']['p_retuned']))
    numerical={arm:max(100*abs(float(r[arm])-float(lookup[r['gap_um'],'time',r['basis'],r['bridge'],r['leaked_one'],r['decoder']][arm])) for r in a) for arm in ('p_retuned','p_retuned_matched','p_retuned_off','p_retuned_off_matched')}
    q1=[float(r[k]) for r in b if r['decoder']=='BP_OSD' for k in ('ratio_full_to_own_zero','ratio_matched_to_own_zero')];assert len(q1)==120
    stats=dict(full_drop_pp_reference_range=changes,rank_counts=ranks,full_off_reference_min=minrat,full_off_reference_max=maxrat,
               nominal_own_zero_ratios_BP_OSD=[min(q1),max(q1)],max_numerical_shift_pp=numerical,reference_rows=len(fine),
               dark_fair_reference_rows=refrows,unique_sampling_shots=receipt['unique_mc_shots'],max_joint_abs_difference=receipt['max_joint_abs_difference'])
    (HERE/'summary.json').write_text(json.dumps(stats,indent=2)+'\n')
    text=['# Logical failure after leakage retuning', '', 'Full process versus the published 100 µm pulse policy at the **same gap**. One complete three-round BB8 shot fails if either logical prediction is wrong. Rates are **percent**; Δ in the following table is **old minus new** in percentage points (pp). Positive is a reduction. Reference L9/N22/0.00625 ns, dressed flags, dark continuation, fair leaked bit, SI1000 0.001, frozen BP+OSD. Only the first-layer two-CNOT insertion is replaced; no reset intervention.', '',
          '| Gap (µm) | Memory | Original full (%) | Retuned full (%) | Δ (pp) | Retuned own-matched (%) | Retuned cross terms off (%) |','|---:|:---:|---:|---:|---:|---:|---:|']
    for r in refrows:text.append('| '+ ' | '.join([r['gap_um'],r['basis'].upper(),f"{100*float(r['p_fixed']):.6f}",f"{100*float(r['p_retuned']):.6f}",f"{float(r['reduction_pp']):+.6f}",f"{100*float(r['p_retuned_matched']):.6f}",f"{100*float(r['p_retuned_off']):.6f}"] )+' |')
    text.extend(['', f'Retuning lowers the full-process failure rate in X and raises it in Z for every matched reference context, under both decoders. With these pulses, 160 µm has the lowest BP+OSD X rate and 80 µm the lowest Z rate in all six response rules at each resolution. The dark/fair Z advantage of 80 over 160 µm is only {zdiff:.6f} pp. Each geometry has its own pulse here; this is a ranking of layout–pulse combinations. The two gate policies differ in their whole coherent output, not solely in how much they leak.', '',
                 f"Across 96 same-gap reference comparisons, retuned full/off ranges from {float(minrat['ratio_full_off']):.8f} to {float(maxrat['ratio_full_off']):.8f}. The largest is at {maxrat['gap_um']} µm, {maxrat['basis'].upper()}, {maxrat['bridge']}/{maxrat['leaked_one']}, {maxrat['decoder']}. Across the five nominal Q1 settings, BP+OSD full and own-matched ratios to each curve’s own zero range from {min(q1):.8f} to {max(q1):.8f}. Q1 uses the pulse trained at 100 µm and a=1, not retrained at each strength.", '',
                 '## Where did the Z change occur?', '',
                 'The contributions below are unconditional pieces of the total failure probability. They use the preexisting endpoint leakage convention and are not the effect of an intervention. The difference in the no-endpoint-leak branch includes changes in branch weight and surviving state; it does not uniquely identify a Pauli fault or exclude a transient excursion.', '',
                 '| Gap (µm) | Basis | Δ joint failure with leakage (pp) | Δ joint failure without leakage (pp) | Net Δ (pp) |','|---:|:---:|---:|---:|---:|'])
    for r in decomp:text.append(f"| {r['gap_um']} | {r['basis'].upper()} | {r['drop_from_leaked_pp']:+.6f} | {r['drop_from_no_leak_pp']:+.6f} | {r['total_drop_pp']:+.6f} |")
    text.extend(['','## Reproduction','',
        '[One-page plots](logical_failure.pdf) · [288 four-gap rows](four-gap-v1/rates.csv) · [five-strength Q1 rows](q1-v1/rates.csv) · [nominal sector diagnostics](four-gap-v1/reference_sectors.csv) · [Monte Carlo](four-gap-v1/mc.csv) · [input hashes](four-gap-v1/receipt.json).', '',
        'The physical arms share identical drives, frames and full-derived coordinates at a given gap; the off arm removes only the four cross-pair terms after inversion. Each arm has its own matched product of the actual flagged pair marginals. The full/off arms cover the three original numerical roles. Interior Q1 points are reference-step only. Upper-level and time-step comparisons do not establish physical device calibration.', '',
        f"The scorer used the unchanged archived circuit measurement mapping and frozen reachable-domain decisions (16 detectors, two logical bits). It built all 16 subnormalized flagged states, integrated the unchanged suffix exactly, and cross-checked the 8 reference dark/fair cells for each arm/decoder with independent full joint laws (max absolute discrepancy {receipt['max_joint_abs_difference']:.3g}). A separate fixed-N sample used 50,000 shots per gap/basis/arm for dark/fair, {receipt['unique_mc_shots']:,} unique records, shared across decoders. Wilson intervals are marginal 95%, not simultaneous tests. Six-response ranges are modeling assumptions, not statistical intervals.",'',
        'From the isolated worktree root: `py=/home/aguilw/quantum-metal/.venv/bin/python; "$py" -I -B experiments/leakage_retune/logical/report.py` verifies both compact archives and regenerates these tables/figure. See [workflow and raw replay](README.md). No new pulse optimization or robustness study was used.'])
    (HERE/'RESULTS.md').write_text('\n'.join(text)+'\n')
    plot(refrows,[r for r in b if marked(r)])
    print(json.dumps({k:v for k,v in stats.items() if k not in ('dark_fair_reference_rows','rank_counts')},indent=2))

def plot(rows,q1):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FormatStrFormatter
    fig,axes=plt.subplots(2,2,figsize=(10,7)); fig.subplots_adjust(left=.095,right=.955,bottom=.11,top=.82,hspace=.6,wspace=.16)
    fig.suptitle('Pulse recalibration improves X memory and worsens Z memory',fontsize=18,fontweight='bold',y=.965)
    fig.text(.5,.899,'Exact failure per three-round shot  ·  BP+OSD  ·  dark continuation, fair leaked readout',ha='center',fontsize=10.5)
    for col,bas in enumerate('xz'):
        dx=[r for r in rows if r['basis']==bas]; a=axes[0,col];
        for field,label,style,color in [('p_fixed','Original pulses','s--','#99603c'),('p_retuned','Retuned per gap','o-','#176971')]:
            a.plot([int(r['gap_um']) for r in dx],[100*float(r[field]) for r in dx],style,color=color,label=label)
        a.set(xticks=DS,xlabel='Metal-edge gap (µm)',ylim=(7.70,8.51),title=f'{bas.upper()} memory · four physical gaps');a.legend(fontsize=8)
        q=sorted([r for r in q1 if r['basis']==bas],key=lambda r:float(r['scale'])); a=axes[1,col]
        for field,label,style,color in [('p_full','Retuned full','o-','#176971'),('p_matched','Own matched','s--','#845588')]:
            a.plot([float(r['scale']) for r in q],[100*float(r[field]) for r in q],style,color=color,label=label)
        a.set(xlabel='Cross-pair multiplier a',xticks=[0,.25,.5,.75,1],title=f'{bas.upper()} memory · fixed 100 µm layout');a.legend(fontsize=8)
        a.yaxis.set_major_formatter(FormatStrFormatter('%.3f'))
    for i,aa in enumerate(axes):
        aa[0].set_ylabel('Failure per shot (%)');
        for a in aa:a.grid(axis='y',alpha=.23);a.spines[['top','right']].set_visible(False)
    fig.text(.5,.024,'Different y-axis scales in the bottom row. Lines connect the evaluated settings only.',ha='center',fontsize=9)
    fig.savefig(HERE/'logical_failure.pdf',metadata={'Title':'BB8 retuned logical risk','CreationDate':None,'ModDate':None});plt.close(fig)

if __name__=='__main__':report()
