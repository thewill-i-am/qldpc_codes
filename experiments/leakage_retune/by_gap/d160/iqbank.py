"""Pair-matched alternate realizations of the eight fixed-clock IQ pulses.

An isolated 2x2 polar factor suggests phases for composite-pulse proposals ONLY.
All ranking and both selected-map replays use the unmodified coherent screen.
"""
import argparse
import copy
import os
import resource
import time
import json
from functools import lru_cache
from experiments.leakage_retune.screen.model import Screen, RESULTS, np, load, KEYS, TAU
from experiments.leakage_retune.screen.train import write
from experiments.leakage_retune.screen.joint import halves
from scipy.stats import qmc
from .orbits import score


def projected(m,w,p):
    i=p['node']; f=p['carrier_GHz']+p['detuning_MHz']*.001; T=p['duration_ns']; t=p['start_ns']
    phi=TAU*(p['carrier_GHz']*(t-p['origin_ns'])-.0005*p['detuning_MHz']*T)+p['phase']+p['phase_offset']-sum(a[i] for s,a in w['frames'] if s<=t)
    P=m.iq_base(i,f,T,p['angle']*p['scale']/(np.pi*T),p['drag_ns']); E=m.embed[:,[0,1<<(3-i)]]
    A=(E.T@P@E)*np.exp(-1j*np.array([0,1])*(TAU*f*T+phi))[:,None]*np.exp(1j*phi*np.array([0,1]))
    U,_,V=np.linalg.svd(A); A=U@V; return A/np.sqrt(np.linalg.det(A))

def pair(m,w,k,seed,n):
    banks=[]; mats=[]
    for j in [k,k+1]:
        p=w['microwave'][j]; bank=[p.copy()]; sob=qmc.Sobol(3,scramble=True,seed=seed+j).random_base2(n)
        for h,x in enumerate(sob):
            lo=np.array([.605,-4.98,-9.9]); hi=np.array([1.395,4.98,11.9]); keys=['scale','detuning_MHz','drag_ns']; vals=lo+x*(hi-lo)
            if h%3==1: vals=np.clip([p[key] for key in keys]+(x-.5)*[.30,3.,11.],lo,hi)
            bank.append(p|dict(zip(keys,vals.tolist())))
        banks.append(bank); mats.append([projected(m,w,q) for q in bank])
    target=mats[1][0]@mats[0][0]; ranked=[]
    for i,A in enumerate(mats[0]):
        for j,B in enumerate(mats[1]):
            if i==j==0: continue
            for s in [1.,-1.]:
                v=s*target[0,0]-B[0,0]*A[0,0]; b=B[0,1]*A[1,0]; delta=np.angle(v*b.conjugate()); cost=abs(abs(v)-abs(b))
                phi=np.angle(s*target[0,1]*(B[0,0]*A[0,1]+np.exp(1j*delta)*B[0,1]*A[1,1]).conjugate())
                ranked.append((cost,i,j,phi,phi+delta))
    out=[w['microwave'][k:k+2]]; seen={}; ids=set()
    for err,i,j,u,v in sorted(ranked):
        if (i,j) in ids or max(seen.get((0,i),0),seen.get((1,j),0))>=6: continue
        ids.add((i,j)); seen[0,i]=1+seen.get((0,i),0); seen[1,j]=1+seen.get((1,j),0)
        a=banks[0][i].copy(); b=banks[1][j].copy(); a['phase_offset']+=u; b['phase_offset']+=v; out.append([a,b])
        if len(out)==65: break
    return out


def splices(m,base,seed,count):
    """Recombine fitted CZs and IQ pairs with explicit drive phases in one frame schedule."""
    donors=[base]; rng=np.random.default_rng(seed)
    for name in ['d160_start','d160_polish','d160_bankfit','d160_branchfit','d160_soft','d160_otherreturn']:
        src=RESULTS/name; donors.append(load(src/'candidate.json')['waveform'])
        if (src/'ends.json').exists():
            ids={r['last'] for r in load(src/'ends.json') if r['metrics'][KEYS[0]]>.982}
            donors.extend(r['waveform'] for r in map(json.loads,(src/'trials.jsonl').open()) if r['trial'] in ids)
    sides=[]; matrices=[]
    for j in (0,1):
        rows=[]; X=[]; n=len(donors); picks=list(dict.fromkeys([*((k,k,k) for k in range(n)),*((k,0,0) for k in range(n)),*((0,k,k) for k in range(n)),*map(tuple,rng.integers(n,size=(count,3)))]))
        for flux,pre,post in picks:
            w=copy.deepcopy(base); q=donors[flux]; w['flux'][j]=q['flux'][j]
            for k in range(4*j,4*j+4):
                donor=donors[pre if k%4<2 else post]; p=donor['microwave'][k].copy(); i=p['node']; t=p['start_ns']
                # Keep the IQ's explicit lab phase shift relative to its active
                # CZ frame; use the selected flux donor's frame when mixing.
                p['phase_offset']+=sum(b[1][i]-a[1][i] for a,b in zip(q['frames'],base['frames']) if b[0]<=t); w['microwave'][k]=p
            rows.append(dict(k=int(flux),pre=int(pre),post=int(post),pulse=w['flux'][j],frame=w['frames'][2*j][1],microwave=w['microwave'][4*j:4*j+4])); X.append(halves(m,w,j))
        sides.append(rows); matrices.append(np.array(X)); del X
    return sides,matrices


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('src'); p.add_argument('out'); p.add_argument('--seed',type=int,default=16072); p.add_argument('--n',type=int,default=5); p.add_argument('--side',type=int,default=420); p.add_argument('--splice',action='store_true'); a=p.parse_args()
    assert os.sched_getaffinity(0)=={8} and a.out.startswith('d160_') and '/' not in a.out
    resource.setrlimit(resource.RLIMIT_AS,(3*1024**3,3*1024**3)); t=time.monotonic(); m=Screen(160,ramp_steps=96)
    m.iq_base=lru_cache(550)(m._iq_base); base=load(a.src)['waveform']; rng=np.random.default_rng(a.seed); dest=RESULTS/a.out; dest.mkdir(); sides=[]; matrices=[]
    if a.splice: sides,matrices=splices(m,base,a.seed,a.side)
    for j in ([] if a.splice else [0,1]):
        pre,post=[pair(m,base,k,a.seed,a.n) for k in [4*j,4*j+2]]; rows=[]; X=[]; sampled=rng.choice(len(pre)*len(post),a.side,replace=False)
        for h,ind in enumerate(dict.fromkeys([0,*sampled,*range(len(post)),*[i*len(post) for i in range(len(pre))]])):
            i,k=divmod(ind,len(post)); w=copy.deepcopy(base); w['microwave'][4*j:4*j+4]=pre[i]+post[k]; X.append(halves(m,w,j)); rows.append(dict(
                k=int(i),h=int(k),pulse=w['flux'][j],frame=w['frames'][2*j][1],microwave=w['microwave'][4*j:4*j+4]))
        sides.append(rows); matrices.append(np.array(X)); del X
    lib=dict(base=base,sides=sides,model=m.spec,seed=a.seed,keys=KEYS); write(dest/'library.json',lib); summary=score(m,lib,matrices,dest)
    write(dest/'summary.json',dict(**summary,source=a.src,args=vars(a),wall_s=time.monotonic()-t,peak_RSS_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024))
