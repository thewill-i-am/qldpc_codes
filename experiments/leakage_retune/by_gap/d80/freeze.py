"""Rescore explicit finalist records, select on the fine screen, and bind bytes before holdout."""
from .search import folder, record, Search, Screen, ROOT, RESULTS, EXP, KEYS, load, write
from experiments.leakage_retune.screen.model import digest, np, TARGET
from pathlib import Path
import argparse
import hashlib
import json
import resource
import subprocess
import time


def main():
    p=argparse.ArgumentParser();p.add_argument('tag');p.add_argument('records',nargs='+');a=p.parse_args()
    dest=Path(__file__).resolve().parent
    assert not any((dest/f).exists() for f in ('candidate.json','metrics.json'))
    m=Screen(80,6,256,.25,41);r=Search(m,folder(a.tag),1200,500,.9905,5.)
    ranked=[];seen=set()
    for tag in a.records:
        f={'pilot':EXP/'screen/pilots/gap80.json','shortpilot':EXP/'screen/pilots/gap80_short_screen.json','fluxwarm':EXP/'flux_design/candidates/warm_start_80.json'}.get(tag,record(tag)); rec=load(f);w=rec['waveform'];h=hashlib.sha256(json.dumps(w,sort_keys=True).encode()).hexdigest()
        if h in seen:continue
        # The same IQ kick may act directly on all 16 columns for one-off reads.
        # Below we also replay the winner with the stock cached dense products.
        seen.add(h);_,_,fine=r.simulate(w,'fixed:'+str(f.relative_to(ROOT)),[p['start_ns'] for p in w['microwave']])
        ranked.append(dict(source=str(f.relative_to(ROOT)),record_sha256=digest(f),coarse=rec.get('screen_metrics'),fine=fine))
    ranked.sort(key=lambda z:(max(0.,.9905-z['fine'][KEYS[0]]),z['fine'][KEYS[1]]+z['fine'][KEYS[2]],z['fine'][KEYS[2]]))
    winner=ranked[0];w=load(ROOT/winner['source'])['waveform'];W,M=m.propagate(w)
    # Cross-check independently from unrepaired endpoint columns, no projection in flight.
    C=W-m.embed@(m.embed.T@W);g=C.conj().T@C;ev,U=np.linalg.eigh(g);prob=abs(C@U[:,-1])**2
    gram=dict(average=float(ev.mean()),worst=float(ev[-1]),gram_error=float(np.linalg.norm(g-(np.eye(16)-M.conj().T@M),2)),
              overlap=float((np.vdot(M,M).real+abs(np.vdot(TARGET,M))**2)/(16*17)))
    assert max(abs(gram[k]-winner['fine'][v]) for k,v in zip(('overlap','average','worst'),KEYS))<1.e-8
    levels=[]
    for idx in np.argsort(-prob)[:5]:
        n=m.number[idx];b=m.blocks[n];q=m.V[n][:,idx-b.start];l=q.dot(q);i=np.argmax(abs(q))
        levels.append(dict(total_excitation=int(n),dominant_product_label=m.labels[b.start+i].tolist(),label_weight=float(q[i]**2/l),worst_leakage_contribution=float(prob[idx])))
    write(dest/'candidate.json',dict(gap_um=80,waveform=w)); r.trace.close()
    write(r.path/'summary.json',dict(evaluations=r.count,wall_seconds=time.monotonic()-r.t,peak_RSS_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,ranked=ranked))
    counts={str(f.parent.relative_to(ROOT)):load(f)['evaluations'] for f in RESULTS.glob('d80_*/summary.json')}
    write(dest/'metrics.json',dict(status='FROZEN_BEFORE_INDEPENDENT_HOLDOUT',gap_um=80,stage='reduced_endpoint_screen',candidate=str((dest/'candidate.json').relative_to(ROOT)),
          candidate_file_sha256=digest(dest/'candidate.json'),git_base=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
          explicit_fixed_controls=True,postselection=False,model=m.spec,screen_metrics=winner['fine'],source=winner,independent_column_readback=gram,
          dominant_dressed_leakage_rows=levels,fine_finalist_comparison=str((r.path/'summary.json').relative_to(ROOT)),
          selection='Prefer overlap >= .9905 then minimize mean + worst leakage, frames fixed during readback.',
          evaluations_including_cartesian_maps_and_replays=sum(counts.values()),evaluations_by_trace_directory=counts,
          resources=dict(logical_cpu=2,blas_threads=1,RLIMIT_AS_GiB=3)))
    print(winner,flush=True)


if __name__=='__main__': main()
