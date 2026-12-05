"""Cross Sobol phase orbits on distinct CZ basins; exact cap-6 midpoint contraction.

Run as a module at the worktree root. Each scored waveform is reconstructible
from library.json and the [right,left] row of grid.npz (including output Z).
"""
import argparse
import copy
import os
import resource
import time
from pathlib import Path

from experiments.leakage_retune.screen.model import Screen, RESULTS, KEYS, BITS, TARGET, TAU, np, load, baseline
from experiments.leakage_retune.screen.train import phase_orbit, write, cz_phases
from experiments.leakage_retune.screen.joint import halves, apply_row
from scipy.stats import qmc


def wave(lib, indices, angles):
    w = copy.deepcopy(lib['base'])
    for j, ix in enumerate(indices):
        row = lib['sides'][j][ix]
        apply_row(w, row, j)
        if 'microwave' in row: w['microwave'][4*j:4*j+4]=copy.deepcopy(row['microwave'])
        else:
            for p, phase in zip(w['microwave'][4*j:4*j+4], row['phases']): p['phase_offset'] = phase
    w['output_calibration_angles_rad'] = (angles + w['output_calibration_angles_rad']).tolist()
    return w


def diverse(mt, lib, low=.96, number=9):
    score = mt[:,:,2] + .05*mt[:,:,1] + .016*np.maximum(.9905-mt[:,:,0],0)
    score = np.where(mt[:,:,0]>=low, score, np.inf)
    chosen = [[0],[0]]
    for ix in np.argsort(score.ravel()):
        right, left = np.unravel_index(ix, score.shape)
        if not np.isfinite(score[right,left]): break
        for rows, ids, k in zip((lib['left'],lib['right']),chosen,(left,right)):
            p = rows[k]['pulse']
            if len(ids)<number and not any(abs(p['amplitude']-rows[i]['pulse']['amplitude'])<.00012 and
                                           abs(p['ramp_ns']-rows[i]['pulse']['ramp_ns'])<2 and
                                           p.get('shape')==rows[i]['pulse'].get('shape') for i in ids):
                ids.append(int(k))
        if all(len(ids)==number for ids in chosen): break
    return chosen


def cross(m, src, picks, cnt, seed, out):
    base = src['base']; sides=[]; waves=[]; rng=np.random.default_rng(seed)
    for j, ids in enumerate(picks):
        data=[]; X=[]
        for k in ids:
            row = src[['left','right'][j]][k]; w = copy.deepcopy(base); apply_row(w,row,j)
            sampler=qmc.Sobol(2,scramble=True,seed=int(rng.integers(2**31)))
            for h, z in enumerate(np.r_[[[0.,0.]],TAU*sampler.random_base2(int(np.log2(cnt))) ]):
                x=np.zeros(4); x[2*j:2*j+2]=z; b=[0,0]; b[j]=max(h-1,0)%2
                v=phase_orbit(w,x,b); X.append(halves(m,v,j)); data.append({**row,'k':k,'h':h,
                         'phases':[p['phase_offset'] for p in v['microwave'][4*j:4*j+4]]})
        sides.append(data); waves.append(np.array(X)); del X
    lib=dict(base=base,sides=sides,seed=seed,count=cnt,model=m.spec,keys=KEYS); write(out/'library.json',lib)
    return score(m,lib,waves,out)


def score(m,lib,waves,out):
    base=lib['base']; sides=lib['sides']; F,B=waves; tf=np.sum([r[1] for r in base['frames']],axis=0)+base['output_calibration_angles_rad']
    clock=TAU*base['physical_duration_ns']*np.array(m.freq)-tf
    f1=np.array([r['frame'] for r in sides[0]])-base['frames'][0][1]; scores=[]; angles=[]
    for row,G in zip(sides[1],B):
        offset=clock-f1-(np.array(row['frame'])-base['frames'][2][1]); M=(G.conj().T@F)*np.exp(1j*offset@BITS.T)[:,:,None]
        d=(M*TARGET).sum(axis=2); delta=np.zeros((len(F),4))
        for _ in range(7):
            for h in range(4):
                s=BITS[:,h].astype(bool); a=np.angle(d[:,s].sum(axis=1)*d[:,~s].sum(axis=1).conj())
                delta[:,h]+=a; d[:,s]*=np.exp(-1j*a)[:,None]
        fro=(abs(M)**2).sum(axis=(1,2)); ol=(fro+abs(d.sum(axis=1))**2)/272; avg=1-fro/16
        worst=1-np.linalg.eigvalsh(M.conj().transpose(0,2,1)@M)[:,0]
        scores.append(np.stack((ol,avg,worst),axis=1)); angles.append(delta)
    mt=np.asarray(scores); angles=np.asarray(angles); np.savez_compressed(out/'grid.npz',metrics=mt,output_delta_rad=angles)
    costs=mt[:,:,2]+.02*np.maximum(0,.9905-mt[:,:,0]); ij=np.unravel_index(np.argmin(costs),costs.shape)
    w=wave(lib,ij[::-1],angles[ij]); check=m.evaluate(w)
    assert max(abs(mt[ij][h]-check[key]) for h,key in enumerate(KEYS))<1e-9
    feasible=mt[:,:,2][mt[:,:,0]>=.99]
    idx=np.lexsort((mt[:,:,2].ravel(),np.maximum(0,.99-mt[:,:,0].ravel())))[0]; j,i=np.unravel_index(idx,mt.shape[:2]); w=wave(lib,(i,j),angles[j,i]); actual=m.evaluate(w)
    assert max(abs(mt[j,i,h]-actual[key]) for h,key in enumerate(KEYS))<1e-9
    write(out/'candidate.json',dict(gap_um=160,waveform=w,model=m.spec,screen_metrics=actual,status='REDUCED_ENDPOINT_SCREEN_ONLY',left_right=[int(i),int(j)]))
    return {'min_worst_above_99':float(feasible.min()) if feasible.size else None,'shape':list(mt.shape[:2]),'checked':check}


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('src'); p.add_argument('out'); p.add_argument('--seed',type=int,default=16031)
    p.add_argument('--number',type=int,default=9); p.add_argument('--count',type=int,default=32); p.add_argument('--baseline-iq',action='store_true'); a=p.parse_args()
    assert os.sched_getaffinity(0)=={8} and a.out.startswith('d160_') and Path(a.out).name==a.out
    resource.setrlimit(resource.RLIMIT_AS,(3*1024**3,3*1024**3)); t=time.monotonic()
    src=RESULTS/a.src; lib=load(src/'joint_library.json'); mt=np.load(src/'joint_scores.npz')['metrics']
    out=RESULTS/a.out; out.mkdir(); picks=diverse(mt,lib,number=a.number)
    m=Screen(160,ramp_steps=96)
    if a.baseline_iq:
        b=baseline(); w=lib['base']; w['microwave']=b['microwave']; w['output_calibration_angles_rad']=b['output_calibration_angles_rad']
        for j,key in enumerate(['left','right']):
            old=np.array(w['frames'][2*j][1]); frame=np.array(b['frames'][2*j][1]); d=cz_phases(m,w['flux'][j])-cz_phases(m,b['flux'][j]); frame[2*j:2*j+2]+=np.angle(np.exp(1j*d))
            w['frames'][2*j][1]=frame.tolist(); w['frames'][2*j+1]=b['frames'][2*j+1]
            for row in lib[key]: row['frame']=(np.array(row['frame'])+frame-old).tolist()
    summary=cross(m,lib,picks,a.count,a.seed,out)
    write(out/'summary.json',dict(**summary,source=a.src,baseline_iq=a.baseline_iq,selected=picks,wall_s=time.monotonic()-t,peak_RSS_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024))
