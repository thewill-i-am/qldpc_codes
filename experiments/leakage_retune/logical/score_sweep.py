"""Score the retuned 100 µm five-point, fixed-waveform Q1 sweep at reference resolution."""
import argparse
import sys
from pathlib import Path
sys.dont_write_bytecode=True; sys.path.insert(0,str(Path(__file__).resolve().parent))
from score import (ROOT,HERE,EXP,PINS,FULL,OFF,History,DEC,sha,load,signature,restore_endpoints,
                   process_states,rate,exact_context,decoder_tables,circuit,csv,np,write_csv,json)

def run(archive,dst):
    four=HERE/'four-gap-v1'; receipt=load(four/'receipt.json'); assert sha(four/'rates.csv')==receipt['results']['rates.csv']
    with (four/'rates.csv').open() as f: old=[r for r in csv.DictReader(f) if (r['gap_um'],r['role'])==('100','reference')]
    assert len(old)==24
    h=History(archive); ds=h.decoder_sources(); files=h.context_sources(); contexts={}; preps={}; paths={}
    for b in ('x','z'):
        c=circuit(ROOT,b); t,reach,_=decoder_tables(c,ds[b]);
        for k,(kp,ep) in files.items():
            if k[0]!=b: continue
            sg,_,eff=exact_context(c,*k[1:],t,reach,kp,ep); preps[b]=sg; contexts[k]=eff
    name,pin=PINS[100]; path=EXP/'modulation/pilots'/(name+'.json'); assert sha(path)==pin; wave=load(path)['waveform']
    rows=[]; arrays={}
    for a in (0.,.25,.5,.75,1.):
        if a in (0,1):
            for r in old:
                rows.append(dict(scale=a,basis=r['basis'],bridge=r['bridge'],leaked_one=float(r['leaked_one']),decoder=r['decoder'],
                            p_full=float(r['p_retuned' if a else 'p_retuned_off']),p_matched=float(r['p_retuned_matched' if a else 'p_retuned_off_matched'])))
            continue
        folder=ROOT/'results/leakage_retune/logical/q1-v1'/f'a{a:.2f}'; result=load(folder/'result.json'); ep=folder/'endpoint.npz'
        assert result['waveform_sha256']==signature(wave) and sha(ep)==result['endpoint_sha256'] and result['scale']==a and result['role']=='reference' and result['gap_um']==100
        paths[str(ep.relative_to(ROOT))]=sha(ep)
        port,choi,_,_=restore_endpoints({('full','reference'):ep},wave,h.C)['full','reference']
        for b,sg in preps.items():
            (joint,match),check=process_states(port,choi,9,sg); assert check['marginal_error']<1e-9
            for label,blocks in [('full',joint),('matched',match)]:
                for i,T in enumerate(blocks): arrays[f'r_{int(100*a)}_{b}_{label}_{i}']=T
            for k,eff in contexts.items():
                if k[0]!=b: continue
                for dc in DEC:
                    rows.append(dict(scale=a,basis=b,bridge=k[1],leaked_one=k[2],decoder=dc,p_full=rate(joint,eff[dc]),p_matched=rate(match,eff[dc])))
    assert len(rows)==120
    key=lambda r:(r['basis'],r['bridge'],r['leaked_one'],r['decoder'])
    zero={key(r):r for r in rows if r['scale']==0.}
    for r in rows:
        z=zero[key(r)]; r.update(ratio_full_to_own_zero=r['p_full']/z['p_full'],ratio_matched_to_own_zero=r['p_matched']/z['p_matched'],
                                 full_minus_matched_pp=100*(r['p_full']-r['p_matched']))
    dst.mkdir(exist_ok=False,parents=True); write_csv(dst/'rates.csv',rows); np.savez_compressed(dst/'interior_states.npz',**arrays)
    (dst/'receipt.json').write_text(json.dumps(dict(gap_um=100,role='reference',scales=[0,.25,.5,.75,1],waveform_sha256=signature(wave),
        full_off_scorer_receipt_sha256=sha(four/'receipt.json'),interior_raw_inputs=paths,rows=len(rows),
        files={k:sha(dst/k) for k in ('rates.csv','interior_states.npz')}),indent=2)+'\n')
    print([(r['scale'],r['basis'],100*r['p_full'],100*r['p_matched']) for r in rows if (r['bridge'],r['leaked_one'],r['decoder'])==('dark',.5,'BP_OSD')])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--archive-root',type=Path,default=ROOT.parent/'qldpc-correlated-noise');p.add_argument('--out',type=Path,default=HERE/'q1-v1')
    a=p.parse_args(); assert a.out.resolve().is_relative_to(ROOT);run(a.archive_root.resolve(),a.out.resolve())
