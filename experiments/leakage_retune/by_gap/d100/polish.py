"""Select disjoint midpoint seeds for short chronological fits, then polish survivors."""
import argparse
import copy
import os
import resource
import time
from pathlib import Path

resource.setrlimit(resource.RLIMIT_AS,(3*2**30,3*2**30))
from experiments.leakage_retune.screen.model import Screen,RESULTS,KEYS,load,np
from experiments.leakage_retune.screen.train import Run,write,rank,BudgetStop
from experiments.leakage_retune.screen.joint import apply_row


def pick(path, count):
    rows=[]
    for g in sorted(path.glob('g*')):
        lib=load(g/'joint_library.json')
        with np.load(g/'joint_scores.npz') as z:
            mt=z['metrics']; delta=z['output_delta_rad']
        for pen in (.12,1.,5.,.02):
            obj=mt[:,:,2]+.15*mt[:,:,1]+pen*np.maximum(0.,.99025-mt[:,:,0]); obj[mt[:,:,0]<.956]=3.
            # Pull multiple distinct basins, not just jitter around the best pair.
            used=[]
            for k in np.argsort(obj,axis=None):
                b,a=np.unravel_index(k,obj.shape); l,r=lib['left'][a],lib['right'][b]
                sig=np.array([[p['amplitude']/.00035,p['ramp_ns']/5.5,3*(p.get('shape','sin2')=='quintic')] for p in (l['pulse'],r['pulse'])])
                if any(np.max(abs(sig-v))<1 for v in used): continue
                used.append(sig); w=copy.deepcopy(lib['base']); apply_row(w,l,0); apply_row(w,r,1)
                w['output_calibration_angles_rad']=(w['output_calibration_angles_rad']+delta[b,a]).tolist()
                rows.append((mt[b,a],f'{g.name}:{b}:{a}',sig,w))
                if len(used)>=count*2: break
    chosen=[]; tags=[]
    for k in range(count):
        pen=(.22,.04,2.,.12)[k%4]
        group=sorted(rows,key=lambda row:row[0][2]+.1*row[0][1]+pen*max(0.,.9903-row[0][0]))
        for mt,label,sig,w in group:
            if any(np.max(abs(sig-v))<1 for v in tags):continue
            tags.append(sig); chosen.append((label,w)); break
    return chosen


def main(a):
    assert os.sched_getaffinity(0)=={4} and a.name.isidentifier()
    out=RESULTS/('d100_'+a.name); out.mkdir(); write(out/'parameters.json',vars(a)); m=Screen(100,6,a.steps,a.dt,a.knots)
    seeds=pick(Path(a.lib),a.count) if a.lib else [(p,load(p)['waveform']) for p in a.starts]; res=[]
    for k,(label,w) in enumerate(seeds):
        print('start',k,label,flush=True); run=Run(m,out/f's{k}',a.seconds,6000,a.goal,a.penalty)
        try:
            run.simulate(w,'seed:'+label); run.optimize(w,a.family,a.it,a.radius)
        except BudgetStop: pass
        finally: run.trace.close()
        res.append(dict(seed=label,run=k,trials=run.count,seconds=time.monotonic()-run.t,best=run.best))
        write(out/'receipt.json',res); ix=min(res,key=lambda r:rank(r['best']))['run']
        write(out/'candidate.json',load(out/f's{ix}'/'candidate.json'))


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--lib'); p.add_argument('--starts',nargs='+'); p.add_argument('--name',required=True); p.add_argument('--family',default='all')
    for k,v in [('steps',96),('knots',25),('count',6),('it',10),('seconds',160)]: p.add_argument('--'+k,type=int,default=v)
    for k,v in [('dt',.5),('radius',1.),('goal',.9903),('penalty',12.)]: p.add_argument('--'+k,type=float,default=v)
    main(p.parse_args())
