"""Polish near-feasible seeds, retaining one separate CLI-compatible trace per basin."""
import argparse
from copy import deepcopy
import resource
import time
from pathlib import Path
from ...screen.model import RESULTS, Screen, load, np
from ...screen.joint import restart_seeds, apply_row
from ...screen.train import Run, write


def left_seeds(path,number,cutoff):
    lib=load(path/'joint_library.json'); table=np.load(path/'joint_scores.npz'); v=table['metrics']
    # Hold the good short-flank right-hand basin simply for seed selection.
    # Include both shapes; during the trust optimization both CZs are free.
    short=np.array([abs(row['pulse']['amplitude']-.2105)<.00004 and abs(row['pulse']['ramp_ns']-4.86)<.4 for row in lib['right']])
    costs=np.where(short[:,None] & (v[:,:,0]>=cutoff),v[:,:,2]+.30*np.maximum(0,.985-v[:,:,0]),np.inf)
    chosen=[]; seeds=[]
    for l in np.argsort(costs.min(axis=0)):
        r=int(costs[:,l].argmin()); p=lib['left'][l]['pulse']; sig=np.array([p['amplitude']/.0002,p['ramp_ns']/2.8,2*(p.get('shape')=='quintic')]);
        if not np.isfinite(costs[r,l]) or any(max(abs(sig-s))<1 for s in chosen): continue
        w=deepcopy(lib['base']); apply_row(w,lib['left'][l],0); apply_row(w,lib['right'][r],1)
        w['output_calibration_angles_rad']=(w['output_calibration_angles_rad']+table['output_delta_rad'][r,l]).tolist(); seeds.append(w); chosen.append(sig)
        if len(seeds)>=number: break
    return seeds


def main():
    ap=argparse.ArgumentParser(); ap.add_argument('library',type=Path); ap.add_argument('out',type=Path)
    ap.add_argument('--number',type=int,default=8); ap.add_argument('--cutoff',type=float,default=.96)
    ap.add_argument('--family',default='core'); ap.add_argument('--iterations',type=int,default=9)
    ap.add_argument('--fixed-right',action='store_true'); ap.add_argument('--goal',type=float,default=.99045)
    a=ap.parse_args(); assert a.out.resolve().parent==RESULTS.resolve() and a.out.name.startswith('d120_')
    assert load(a.library/'settings.json')['model']['gap_um']==120
    resource.setrlimit(resource.RLIMIT_AS,(3*2**30,3*2**30)); start=time.monotonic()
    m=Screen(120,ramp_steps=128); a.out.mkdir(); summary=[]
    seeds=(left_seeds if a.fixed_right else restart_seeds)(a.library,a.number,a.cutoff)
    for k,w in enumerate(seeds):
        run=Run(m,a.out/f'seed{k}',600,1200,goal=a.goal,penalty=12.)
        run.optimize(w,a.family,a.iterations,1.3); run.trace.close()
        summary.append(dict(seed=k,metrics=run.best,count=run.count,flux=w['flux']))
        write(a.out/'summary.json',dict(library=str(a.library),args={k:str(v) for k,v in vars(a).items()},seeds=summary,
                wall_seconds=time.monotonic()-start,peak_RSS_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024))


if __name__=='__main__': main()
