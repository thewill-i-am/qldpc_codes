"""Exact three-round BB8 risks for the frozen gap-specific waveforms; read-only parent archives."""
import argparse
import csv
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode=True
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[k]='1'
HERE=Path(__file__).resolve().parent; EXP=HERE.parent; ROOT=EXP.parents[1]
sys.path[:0]=[str(ROOT/'src'),str(EXP)]
import numpy as np
from final_grid import PINS, ROLES, OUT as FULL, sha
from qldpc_study.geometry_risk_archive import History, restore_endpoints
from qldpc_study.geometry_risk_exact import circuit, decoder_tables, exact_context, joint_rate, rate, probe_native_decoders
from qldpc_study.geometry_risk_physics import process_states
from qldpc_study.geometry_risk_pipeline import signature
from qldpc_study.e7_sampler import compile_sector, exact_distribution, noise_characteristic, sample_mixture, convert_masks
from qldpc_study.window_context import SectorContext
from qldpc_study.window_interface import FLAGS

OFF=ROOT/'results/leakage_retune/logical/off-v1'
BASE=ROOT/'Final_Report_Q2_four_gap_rates.csv'
BASE_PIN='8c9ec40433d85b40afd78405fb08952c5ef86c59c8914e893b0f5284b02f7b04'
DEC=('BP_OSD','BP_LSD')

def load(p): return json.loads(p.read_bytes())
def write_csv(p,rows):
    with p.open('w',newline='',encoding='utf-8') as f:
        wr=csv.DictWriter(f,list(rows[0]),lineterminator='\n'); wr.writeheader(); wr.writerows(rows)

def states_for(gap,role,arm,nomC,prep,refs):
    name,pin=PINS[gap]; cp=EXP/'modulation/pilots'/(name+'.json'); assert sha(cp)==pin
    wave=load(cp)['waveform']; parent=FULL/f'd{gap}-{role}'; pr=load(parent/'result.json'); pl=load(parent/'plan.json')
    assert (pr['gap_um'],pr['role'],pr['gate']['passed'],pl['candidate_source']['sha256'])==(gap,role,True,pin)
    assert pl['waveform_sha256']==signature(wave) and sha(parent/'plan.json')==pr['files']['plan.json']
    root=parent if arm=='full' else OFF/parent.name; result=load(root/'result.json'); path=root/'endpoint.npz'
    digest=pr['files']['endpoint.npz'] if arm=='full' else result['endpoint_sha256']
    assert sha(path)==digest
    if arm=='off':
        assert result['arm']=='no_parasitic' and result['parent_sha256']==sha(parent/'result.json') and result['waveform_sha256']==signature(wave)
        with np.load(parent/'endpoint.npz',allow_pickle=False) as a,np.load(path,allow_pickle=False) as b:
            assert all(np.array_equal(a[k],b[k]) for k in ('embedding','frame_offsets_rad','nominal_f01_GHz','waveform_sha256','target'))
    key=arm,role
    port,choi,_,M=restore_endpoints({key:path},wave,nomC)[key]; bundles={}; residual=0.
    for basis,sg in prep.items():
        bundle,audit=process_states(port,choi,ROLES[role][0],sg)
        assert np.linalg.norm(bundle[0][0]-M@np.kron(*sg)@M.conj().T,2)<1e-10
        residual=max(residual,audit['marginal_error'],audit['physical_choi_error']); bundles[basis]=bundle
    refs[str(path.relative_to(ROOT))]=digest
    return bundles,residual

def calculate(archive,folder,include_off):
    folder.mkdir(parents=True,exist_ok=True)
    h=History(archive); ctxs=h.context_sources(); decisions=h.decoder_sources(); refs={}
    ctx={}; rates=[]; sample=[]; sectors=[]; arrays={}; prep={}; compiled={}; maxjoint=0.; maxmarg=0.
    assert sha(BASE)==BASE_PIN
    with BASE.open() as f: old={(int(r['gap_um']),r['role'],r['memory_basis'],r['leaked_gate_rule'],float(r['prob_one_if_leaked']),r['decoder']):r for r in csv.DictReader(f)}
    assert len(old)==288
    contract=load(ROOT/'reference/bb8-baseline/qualification/decoders.json')
    for b in ('x','z'):
        c=circuit(ROOT,b); tables,reach,_=decoder_tables(c,decisions[b]);probe_native_decoders(c,contract,tables,reach)
        for k,(kern,eff) in ctxs.items():
            if k[0]!=b: continue
            sg,ideal,E=exact_context(c,*k[1:],tables,reach,kern,eff)
            if b in prep: assert all(np.allclose(a,v,atol=1e-14,rtol=0) for a,v in zip(prep[b],sg))
            prep[b]=sg; ctx[k]=(ideal,E)
            for dc in DEC:
                for i,e in enumerate(E[dc]): arrays[f'e_{b}_{k[1]}_{k[2]}_{dc}_{i}']=e
            for p in (kern,eff,decisions[b]): refs['archive/'+str(p.relative_to(archive))]=sha(p)
            if k[1:]==('dark',.5):
                # Independent kernel from circuit, not the stored failure effect.
                ks=[compile_sector(SectorContext(c,f,'dark',.5)) for f in FLAGS]
                chis=[noise_characteristic(q,q['converter_masks']) for q in ks]
                compiled[b]=(ks,chis,tables,reach)
    for g in PINS:
        for role in ROLES:
            states={}
            for arm in (['full','off'] if include_off else ['full']):
                bundles,res=states_for(g,role,arm,h.C,prep,refs); maxmarg=max(maxmarg,res)
                for b,(actual,matched) in bundles.items():
                    states[b,arm]=actual;states[b,arm+'_matched']=matched
                    for key,rr in [(arm,actual),(arm+'_matched',matched)]:
                        for i,rho in enumerate(rr): arrays[f'r_{g}_{role}_{b}_{key}_{i}']=rho
            for (b,bridge,p),(ideal,E) in ctx.items():
                for dc in DEC:
                    armnames=['full','full_matched']+(['off','off_matched'] if include_off else [])
                    v={a:rate(states[b,a],E[dc]) for a in armnames}; orig=old[g,role,b,bridge,p,dc]
                    o=float(orig['p_full']); f=v['full']; matched=v['full_matched']; pi=rate(ideal,E[dc]); diff=o-f
                    row=dict(gap_um=g,role=role,basis=b,bridge=bridge,leaked_one=p,decoder=dc,p_fixed=o,p_retuned=f,
                             reduction_pp=100*diff,relative_reduction_percent=100*diff/o,p_fixed_matched=float(orig['p_matched_to_full']),
                             p_retuned_matched=matched,full_minus_matched_pp=100*(f-matched),p_ideal=pi)
                    if include_off: row.update(p_fixed_off=float(orig['p_off']),p_retuned_off=v['off'],p_retuned_off_matched=v['off_matched'],
                                              ratio_full_off=f/v['off'],ratio_matched_to_own_zero=matched/v['off_matched'])
                    rates.append(row)
                    if role!='reference' or (bridge,p)!=('dark',.5): continue
                    blocks=states[b,'full']; mass=sum(np.trace(r).real for r in blocks)
                    ww=[np.trace(r).real/mass for r in blocks]; jj=[np.trace(r@e).real/mass for r,e in zip(blocks,E[dc])]
                    assert abs(sum(jj)-f)<1e-12
                    sectors.append(dict(gap_um=g,basis=b,decoder=dc,p_any_leak=sum(ww[1:]),p_fail_and_leak=sum(jj[1:]),
                                        p_fail_and_no_leak=jj[0],p_leak_given_fail=sum(jj[1:])/f,p_fail_given_leak=sum(jj[1:])/sum(ww[1:]),p_fail_given_no_leak=jj[0]/ww[0]))
                if role=='reference' and (bridge,p)==('dark',.5):
                    ks,chis,tabs,reach=compiled[b]
                    for i,a in enumerate(armnames):
                        # Same simulated shots for the two decoders, distinct seeds across physical arms and gaps.
                        blocks=states[b,a]; mass=sum(np.trace(r).real for r in blocks); joint=np.zeros(1<<18)
                        for k,r,chi in zip(ks,blocks,chis):
                            wt=np.trace(r).real
                            if wt>0: joint+=(wt/mass)*exact_distribution(k,r/wt,chi)
                        for dc in DEC:
                            err=abs(joint_rate(joint,tabs[dc],reach)-rate(blocks,E[dc])); maxjoint=max(err,maxjoint)
                        seed=202612010000+g*100+(10 if b=='z' else 0)+i; n=50000
                        records,_,_=sample_mixture(ks,blocks,n,seed); word=convert_masks(records,ks[0]['converter_masks'])
                        synd=(word&65535).astype(int); obs=word>>16; assert reach[synd].all()
                        from scipy.stats import binomtest
                        for dc in DEC:
                            nf=int(np.count_nonzero(tabs[dc][synd]!=obs)); ci=binomtest(nf,n).proportion_ci(method='wilson')
                            sample.append(dict(gap_um=g,basis=b,bridge=bridge,leaked_one=p,arm=a,decoder=dc,seed=seed,shots=n,failures=nf,
                                               mc=nf/n,wilson95_lo=ci.low,wilson95_hi=ci.high,exact=rate(blocks,E[dc])))
    assert len(rates)==288 and maxjoint<1e-11 and maxmarg<1e-9
    write_csv(folder/'rates.csv',rates);write_csv(folder/'mc.csv',sample);write_csv(folder/'reference_sectors.csv',sectors)
    np.savez_compressed(folder/'sector_pack.npz',**arrays)
    receipt=dict(kind='bb8-retuned-exact-three-round-v1',arms=armnames,archive_root_hint='Same-project historical Q2 working copy (read-only)',
                 sources=refs,baseline_sha256=BASE_PIN,scorer_sha256=sha(Path(__file__)),waveform_pins=PINS,
                 contexts=len(ctx),rows=len(rates),max_joint_abs_difference=maxjoint,max_marginal_operator_error=maxmarg,
                 unique_mc_shots=len(sample)*50000//len(DEC),seed_scheme='202612010000 + 100*gap_um + 10*(basis==z) + arm_index; full, full_matched, off, off_matched',
                 results={p.name:sha(p) for p in [folder/'rates.csv',folder/'mc.csv',folder/'reference_sectors.csv',folder/'sector_pack.npz']})
    (folder/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print('Rows',len(rates),'joint check',maxjoint,'marginals',maxmarg)
    for r in rates:
        if (r['role'],r['decoder'],r['bridge'],r['leaked_one'])==('reference','BP_OSD','dark',.5):
            print(r['gap_um'],r['basis'],*(f'{100*r[q]:.7f}%' for q in ['p_fixed','p_retuned','p_retuned_matched','p_ideal']),f"{r['reduction_pp']:+.7f} pp")

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--archive-root',type=Path,default=ROOT.parent/'qldpc-correlated-noise')
    p.add_argument('--full-only',action='store_true'); p.add_argument('--out',type=Path,default=HERE/'four-gap-v1'); a=p.parse_args()
    assert a.out.resolve().is_relative_to(ROOT) and a.out.resolve()!=ROOT
    if a.out.exists(): p.error('Use a fresh output folder to keep previous evidence intact.')
    calculate(a.archive_root.resolve(),a.out.resolve(),not a.full_only)
