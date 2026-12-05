"""Select non-duplicate phase/CZ pairs including near-feasible ones; chronological trust fits."""
import argparse
import os
import resource
import time

from experiments.leakage_retune.screen.model import RESULTS, Screen, load, np, KEYS
from experiments.leakage_retune.screen.train import Run, write, BudgetStop
from .orbits import wave


def select(lib, mt, ang, count, floor, slope):
    cost=mt[:,:,2]+.025*mt[:,:,1]+slope*np.maximum(.9905-mt[:,:,0],0)
    cost=np.where(mt[:,:,0]>=floor,cost,np.inf); chosen=[]; tags=[]
    for ix in np.argsort(cost.ravel()):
        ind=np.unravel_index(ix,cost.shape); ids=ind[::-1]
        if not np.isfinite(cost[ind]): break
        parts=[lib['sides'][j][i] for j,i in enumerate(ids)]
        # Retain several orbit starts but spend the initial slots on different flanks.
        tag=tuple(r['k'] for r in parts); n=tags.count(tag)
        if n >= (1 if len(chosen)<count//2 else 2): continue
        if any(sum(x==y for x,y in zip(ids,c[0]))==2 for c in chosen): continue
        tags.append(tag); chosen.append((ids,wave(lib,ids,ang[ind]),mt[ind]))
        if len(chosen)==count: break
    return chosen


def from_joint(src,number,floor,slope):
    joint=load(src/'joint_library.json'); z=np.load(src/'joint_scores.npz'); mt=z['metrics']; ang=z['output_delta_rad']; base=joint['base']
    lib=dict(base=base,sides=[[dict(**r,phases=[p['phase_offset'] for p in base['microwave'][4*j:4*j+4]]) for r in joint[key]] for j,key in enumerate(['left','right'])],model=load(src/'settings.json')['model'])
    sc=np.where(mt[:,:,0]>=floor,mt[:,:,2]+slope*np.maximum(0,.9905-mt[:,:,0]),np.inf); order=np.argsort(sc.ravel()); chosen=[]; sig=[]
    for side in (1,0):
        tags=[]
        for ix in order:
            pos=np.unravel_index(ix,sc.shape); ids=pos[::-1]; p=lib['sides'][side][ids[side]]['pulse']; mark=(p['amplitude'],p['ramp_ns'],p.get('shape','sin2'))
            if ids==(0,0) or ids in sig or any(abs(a-mark[0])<.00028 and abs(b-mark[1])<4 and s==mark[2] for a,b,s in tags): continue
            tags.append(mark); sig.append(ids); chosen.append((ids,wave(lib,ids,ang[pos]),mt[pos]))
            if len(tags)>=number//2+(number%2 if side==0 else 0): break
    return lib,chosen


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('src'); p.add_argument('out'); p.add_argument('--num',type=int,default=6)
    p.add_argument('--floor',type=float,default=.959); p.add_argument('--slope',type=float,default=.018)
    p.add_argument('--steps',type=int,default=4); p.add_argument('--family',default='all'); p.add_argument('--goal',type=float,default=.9906)
    p.add_argument('--flanks',type=int,default=96); p.add_argument('--radius',type=float,default=1.8); p.add_argument('--seconds',type=float,default=640); p.add_argument('--joint',action='store_true'); a=p.parse_args()
    assert os.sched_getaffinity(0)=={8} and a.out.startswith('d160_') and '/' not in a.out
    resource.setrlimit(resource.RLIMIT_AS,(3*1024**3,3*1024**3)); t=time.monotonic()
    src=RESULTS/a.src
    if a.joint: lib,chosen=from_joint(src,a.num,a.floor,a.slope)
    else:
        lib=load(src/'library.json'); z=np.load(src/'grid.npz'); chosen=select(lib,z['metrics'],z['output_delta_rad'],a.num,a.floor,a.slope)
    m=Screen(160,ramp_steps=a.flanks)
    run=Run(m,RESULTS/a.out,a.seconds,20000,a.goal,5.); write(run.path/'plan.json',vars(a)); rows=[]
    try:
        for ids,w,score in chosen:
            before=run.count; ids=[int(i) for i in ids]; _,_,s=run.simulate(w,f'restart:{ids}')
            if lib['model']['ramp_steps']==a.flanks: assert max(abs(score[i]-s[k]) for i,k in enumerate(KEYS))<1e-9
            v=run.optimize(w,a.family,a.steps,a.radius); _,_,s=run.simulate(v,'restart:end')
            rows.append(dict(left_right=ids,first=before+1,last=run.count,metrics=s)); write(run.path/'ends.json',rows)
    except BudgetStop: pass
    finally:
        run.trace.close(); write(run.path/'summary.json',dict(evaluations=run.count,wall_s=time.monotonic()-t,best=run.best,peak_RSS_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024))
