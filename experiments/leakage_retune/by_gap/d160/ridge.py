"""Leakage-first CZ return basins at *relaxed* conditional phase, then full joint screen.

The inexpensive grid uses logical columns in N<=2 only. Final CZ-only screening
and local refinement include all 16 columns up through N=4 (CZ conserves N in
this model). Only the subsequent coherent 210-state endpoint qualifies a pair.
"""
import argparse
import os
import resource
import time
from functools import lru_cache

from experiments.leakage_retune.screen.model import Screen, RESULTS, BITS, TAU, np, load
from experiments.leakage_retune.screen.train import Run, write
from experiments.leakage_retune.screen import joint as J
from scipy.ndimage import minimum_filter
from scipy.optimize import minimize


class Returns:
    def __init__(self,m,p,shape,n):
        self.m=m; self.j=p['node']; self.T=2*p['ramp_ns']+p['hold_ns']; self.shape=shape
        u=(np.arange(n)+.5)/n; self.z=np.r_[np.sin(np.pi*u/2)**2 if shape=='sin2' else u**3*(10-15*u+6*u*u),1.]
        self.spec=lru_cache(4)(self.spec); self.cols=[np.where(BITS.sum(axis=1)==k)[0] for k in range(5)]

    def spec(self,k,a):
        h=self.m.flux_splines[self.j][k](a*self.z); e,q=np.linalg.eigh(h); qt=q.transpose(0,2,1)
        return e,qt[1:]@q[:-1],qt[0]@self.m.embed[self.m.blocks[k],:][:,self.cols[k]]

    def metrics(self,a,r,top):
        r=np.atleast_1d(r); n=len(self.z)-1; diag=np.zeros((len(r),16),complex); le=np.zeros(len(r)); trans=le.copy()
        for k in range(top+1):
            e,rot,X=self.spec(k,float(a)); exp=np.exp((-1j*TAU/n)*e[:-1,None,:]*r[None,:,None]); X=X[None,:,:]
            for S,f in zip(rot,exp): X=S@(X*f[:,:,None])
            G=X.transpose(0,2,1)@((np.exp(-1j*TAU*(self.T-2*r)[:,None]*e[-1]))[:,:,None]*X)
            d=G.diagonal(axis1=1,axis2=2); diag[:,self.cols[k]]=d; prob=(abs(G)**2).sum(axis=1)
            # Fast column proxy on the grid; final joint objective is spectral worst.
            le=np.maximum(le,1-prob.min(axis=1)); trans=np.maximum(trans,(prob-abs(d)**2).max(axis=1))
        d=diag.reshape(-1,4,4); d=d if self.j==0 else d.swapaxes(1,2)
        ph=abs(np.angle(-d[:,0]*d[:,3]*(d[:,1]*d[:,2]).conj())); pe=ph.max(axis=1) if top==4 else ph[:,0]
        return np.stack([le,trans,pe],axis=-1)

def merit(table,tol):
    le,tr,pe=table.T; return le+.08*tr+.09*np.maximum(0,pe-tol)**2+.0004*pe**2

def refine(obj,a,r,top,tol):
    def f(x):
        A=a+x[0]*.00010; R=r+x[1]
        if not .180<A<.258 or not .8<=R<=obj.T*.495: return 5+abs(x[1])*.00001
        return merit(obj.metrics(A,R,top),tol)[0]
    res=minimize(f,[0.,0.],method='Nelder-Mead',options=dict(maxiter=39,xatol=.008,fatol=1.e-9,initial_simplex=[[0,0],[.4,0],[0,.65]]))
    return a+res.x[0]*.00010,r+res.x[1]

def proposals(m,p,out):
    node=p['node']; pts=[]
    for shape in ('sin2','quintic'):
        obj=Returns(m,p,shape,36); amps=np.arange(.198,.252,.00009); rs=np.r_[np.arange(1,21,.75),np.arange(21,161,1.5),np.arange(161,301,3.)]
        tab=np.array([obj.metrics(a,rs,2) for a in amps]); np.savez_compressed(out/f'proxy_{node}_{shape}.npz',a=amps,r=rs,metrics=tab)
        seeds=[]; tagged=[]
        for tol in (.16,.40,.55):
            sc=merit(tab.reshape(-1,3),tol).reshape(tab.shape[:2]); mask=sc==minimum_filter(sc,(3,3),mode='nearest')
            ii,jj=np.where(mask); n=0
            for ix in np.argsort(sc[ii,jj]):
                a,r=amps[ii[ix]],rs[jj[ix]]
                if any(abs(a-b)<.00021 and abs(r-s)<4. for b,s in tagged): continue
                seeds.append((a,r,tol)); tagged.append((a,r)); n+=1
                if n==58: break
        polished=[]
        for a,r,tol in seeds:
            a,r=refine(obj,a,r,2,tol); tab1=obj.metrics(a,r,4)
            polished.append((float(merit(tab1,tol)[0]),float(a),float(r),float(tol),tab1[0].tolist()))
        # Prioritize the best absolute leakage; keep endpoints of different phase tolerances too.
        tight=Returns(m,p,shape,64); finals=[]
        for _,a,r,tol,_ in sorted(polished)[:36]:
            a,r=refine(tight,a,r,4,tol); mt=tight.metrics(a,r,4)
            finals.append((float(merit(mt,tol)[0]),float(a),float(r),float(tol),mt[0].tolist()))
        write(out/f'polish_{node}_{shape}.json',dict(columns=['proxy_merit','amplitude','flank_ns','phase_slack_rad','metrics: [max_column_leak,transfer,phase_err]'],initial=polished,final=finals))
        local=[]
        for sc,a,r,tol,mt in sorted(finals)+sorted(polished):
            if not any(abs(a-b)<.000035 and abs(r-s)<.55 for _,b,s,_ in local): local.append((sc,a,r,shape))
            if len(local)==78: break
        pts+=local
    return [(a,r,sh) for _,a,r,sh in sorted(pts)]


def lines(m,p,src,out):
    """Follow narrow returns in amplitude at EACH r, including between 2D minima."""
    pts=[]; node=p['node']
    for shape in ['sin2','quintic']:
        z=np.load(src/f'proxy_{node}_{shape}.npz'); tab=z['metrics']; aa=z['a']; rs=z['r']; da=aa[1]-aa[0]
        f=tab[:,:,0]; ii,jj=np.where((f[1:-1]<=f[:-2])&(f[1:-1]<=f[2:])&(tab[1:-1,:,2]<.73)&(f[1:-1]<.035)); ii+=1
        obj=Returns(m,p,shape,48); tmp=[]
        for i,j in zip(ii,jj):
            r=rs[j]; a=aa[i]; y1,y2,y3=f[i-1:i+2,j]; dx=np.clip(.5*(y1-y3)/(y1+y3-2*y2+1.e-14),-.75,.75)
            a+=dx*da
            for step in [da*.24,da*.065]:
                y1,y2,y3=[obj.metrics(A,r,2)[0,0] for A in [a-step,a,a+step]]
                if y1+y3>2*y2: a+=np.clip(.5*(y1-y3)/(y1+y3-2*y2+1.e-14),-1.5,1.5)*step
            row=obj.metrics(a,r,4)[0]; tmp.append([float(a),float(r),row.tolist()])
        write(out/f'lines_{node}_{shape}.json',dict(rows=tmp,columns=['amplitude','ramp_ns','[max_column_leak,transfer,max_abs_cond_err]']))
        # Both fast edges can scatter into the same spectator leakage states.
        # Include short first edges even if their isolated loss looks unfavorable.
        extra=sorted((x for x in tmp if x[1]<45 and x[2][2]<.65),key=lambda x:merit(np.array([x[2]]),.45)[0])[:90]
        pts.extend((a,r,shape) for a,r,_ in extra)
        # Balance low-leak and phase-compatible solutions. Own amplitude constraints
        # do not prevent the other CZ cancelling part of this pulse's leakage.
        for tol in [.2,.42,.6]:
            seen=[]
            for a,r,row in sorted(tmp,key=lambda rec:merit(np.array([rec[2]]),tol)[0]):
                pt=(a,r,shape)
                if any(abs(b-a)<.00008 and abs(s-r)<1.45 for b,s in seen): continue
                seen.append((a,r))
                if pt not in pts: pts.append(pt)
                if len(seen)>=190: break
    return pts


if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('seed'); ap.add_argument('out'); ap.add_argument('--lines'); args=ap.parse_args()
    assert os.sched_getaffinity(0)=={8} and args.out.startswith('d160_') and '/' not in args.out
    resource.setrlimit(resource.RLIMIT_AS,(3*1024**3,3*1024**3)); t=time.monotonic()
    m=Screen(160,ramp_steps=96); run=Run(m,RESULTS/args.out,1200,30000,.9906,5.)
    J.proposals=lambda model,p:(lines(model,p,RESULTS/args.lines,run.path) if args.lines else proposals(model,p,run.path)); J.polish=lambda m,p,a,r,s:(a,r,s)
    if args.lines: run.limit=620**2+4
    try: J.joint(run,load(args.seed)['waveform'],(620 if args.lines else 161)**2+3)
    finally:
        run.trace.close(); write(run.path/'summary.json',dict(best=run.best,evals=run.count,source=args.seed,wall_s=time.monotonic()-t,peak_RSS_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024))
