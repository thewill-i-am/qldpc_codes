"""Polish the two-CNOT fringe, rather than either isolated CZ return.

Propose in (A,r) on the chronological endpoint for each selected pair. During
the fast 2D fits hold the N>4 CZ blocks at their starting pulse; restore every
block to the commissioned propagator for the final Cartesian product and replay.
"""
import argparse
import copy
import os
import resource
import time
from functools import lru_cache

from experiments.leakage_retune.screen.model import np, RESULTS, BITS, TAU, TARGET, Screen, load
from experiments.leakage_retune.screen.train import Run, write, cz_phases
from experiments.leakage_retune.screen import joint as J
from scipy.optimize import minimize


def scored(M):
    d=(M*TARGET).sum(axis=1); fro=np.vdot(M,M).real
    for _ in range(3):
        for sel in BITS.T.astype(bool): d[sel]*=np.exp(-1j*np.angle(d[sel].sum()*d[~sel].sum().conj()))
    return (fro+abs(d.sum())**2)/272,1-np.linalg.eigvalsh(M.conj().T@M)[0]

def optimize(m,lib,mt,ix,slope,side,ledger):
    base=lib['base']; w=copy.deepcopy(base)
    for j,key in enumerate(['left','right']): J.apply_row(w,lib[key][ix[1-j]],j)
    other=J.halves(m,w,1-side); q=w['flux'][side]; node=q['node']; shape=q.get('shape','sin2'); a0=q['amplitude']; r0=q['ramp_ns']; T=2*r0+q['hold_ns']
    gate=m.flux_gate; aphase=cz_phases(m,q); frame=w['frames'][2*side][1].copy(); kept=gate(node,a0,r0,T-2*r0,shape)[5:]; steps=48 if r0<95 else 80
    u=(np.arange(steps)+.5)/steps; z=np.r_[u**3*(10-15*u+6*u*u) if shape=='quintic' else np.sin(np.pi*u/2)**2,1.]
    @lru_cache(6)
    def specs(a): return [np.linalg.eigh(s(a*z)) for s in m.flux_splines[node][:5]]
    @lru_cache(8)
    def quick(i,a,r,h,sh):
        ans=[]
        for e,Q in specs(a):
            s=(Q[:-1]*np.exp(-1j*TAU*r/steps*e[:-1])[:,None,:])@Q[:-1].transpose(0,2,1); U=s[0]
            for k in s[1:]: U=k@U
            A=Q[-1].T@U; ans.append(A.T@(np.exp(-1j*TAU*h*e[-1])[:,None]*A))
        return ans+kept
    def merit(x):
        a=a0+.0001*x[0]; r=r0+x[1]
        if not .8<=r<=T/2-.01 or not .18<=a<=.26: return 3+abs(x[1])*.00001
        q.update(amplitude=a,ramp_ns=r,hold_ns=T-2*r)
        delta=np.angle(np.exp(1j*(cz_phases(m,q)-aphase))); frame2=frame.copy(); frame2[node:node+2]=(frame2[node:node+2]+delta).tolist(); w['frames'][2*side][1]=frame2
        X=J.halves(m,w,side); F,B=(other,X) if side else (X,other)
        clock=TAU*w['physical_duration_ns']*np.array(m.freq)-np.sum([p[1] for p in w['frames']],axis=0)-w['output_calibration_angles_rad']
        ol,worst=scored((B.conj().T@F)*np.exp(1j*BITS@clock)[:,None]); ledger.append([*ix,side,slope,a,r,ol,worst]); return worst+slope*max(0,.99065-ol)
    m.flux_gate=quick
    try:
        res=minimize(merit,[0.,0.],method='Nelder-Mead',options=dict(maxiter=44,xatol=.006,fatol=3.e-9,initial_simplex=[[0,0],[.25,0],[0,.7]]))
        return float(a0+.0001*res.x[0]),float(r0+res.x[1]),shape
    finally: m.flux_gate=gate


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('src'); p.add_argument('out'); p.add_argument('--num',type=int,default=22); a=p.parse_args()
    assert os.sched_getaffinity(0)=={8} and a.out.startswith('d160_') and '/' not in a.out
    resource.setrlimit(resource.RLIMIT_AS,(3*1024**3,3*1024**3)); t=time.monotonic(); m=Screen(160,ramp_steps=96)
    run=Run(m,RESULTS/a.out,1150,40000,.99065); src=RESULTS/a.src; lib=load(src/'joint_library.json'); mt=np.load(src/'joint_scores.npz')['metrics']
    sides=[[],[]]; ledger=[]; chosen=[]
    for slope in (.012,.09,.8):
        sc=mt[:,:,2]+slope*np.maximum(0,.99065-mt[:,:,0]); seen=[{},{}]; n=0
        for idx in np.argsort(sc.ravel()):
            ix=tuple(map(int,np.unravel_index(idx,sc.shape))); tags=ix[::-1]
            if max(seen[j].get(k,0) for j,k in enumerate(tags))>=5: continue
            chosen.append((ix,slope)); n+=1
            for j,k in enumerate(tags): seen[j][k]=seen[j].get(k,0)+1
            if n==a.num: break
    try:
        for ix,slope in chosen:
            for j in (0,1): sides[j].append(optimize(m,lib,mt,ix,slope,j,ledger))
        np.savez_compressed(run.path/'proposals.npz',rows=ledger,columns=['right','left','side','penalty','amplitude','ramp_ns','fitted_overlap','worst']); write(run.path/'starts.json',dict(source=a.src,chosen=chosen))
        J.proposals=lambda m,p:sides[p['node']//2]; J.polish=lambda m,p,a,r,s:(a,r,s)
        J.joint(run,lib['base'],(len(chosen)+1)**2+3)
    finally:
        run.trace.close(); write(run.path/'summary.json',dict(source=a.src,proxy_evals=len(ledger),actual_evals=run.count,best=run.best,wall_s=time.monotonic()-t,peak_RSS_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024))
