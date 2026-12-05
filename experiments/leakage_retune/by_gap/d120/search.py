"""120 µm CZ proposals from spectator-resolved return, then full-screen joint ranking.

Run from the worktree with -m experiments.leakage_retune.by_gap.d120.search
BASE OUT. Inputs for one isolated symmetric CZ have support only on N<=4;
this identity is used ONLY for proposals, never to propagate either CNOT.
"""
import argparse
import resource
import time
from pathlib import Path
from unittest.mock import patch

from ...screen import joint
from ...screen.model import BITS, KEYS, RESULTS, Screen, load, np
from ...screen.train import Run, write
from scipy.ndimage import minimum_filter
from scipy.optimize import minimize


def batch(m, p, amp, ramps, shape, steps):
    i = p['node']; T = p['hold_ns'] + 2*p['ramp_ns']
    u = (np.arange(steps)+.5)/steps
    z = u**3*(10-15*u+6*u*u) if shape=='quintic' else np.sin(np.pi*u/2)**2
    A = amp*np.r_[z, 1.]; r = np.asarray(ramps)
    diag = np.empty((len(r), 16), complex); worst = np.zeros(len(r)); wrong = worst.copy()
    for n in range(5):
        cols = np.where(BITS.sum(axis=1)==n)[0]
        V = m.embed[m.blocks[n], :][:, cols]
        e,Q = np.linalg.eigh(m.flux_splines[i][n](A)); qt = Q.transpose(0,2,1)
        X = qt[0]@V; phase = np.exp((-2j*np.pi/steps)*r[None,:,None]*e[:-1,None,:])
        for rot, ph in zip(qt[1:]@Q[:-1], phase): X = rot@(ph[:,:,None]*X)
        G = X.transpose(0,2,1)@(np.exp(-2j*np.pi*(T-2*r)[:,None]*e[-1])[:,:,None]*X)
        d = G.diagonal(axis1=1,axis2=2); diag[:,cols] = d
        worst = np.maximum(worst,1-np.linalg.eigvalsh(G.conj().transpose(0,2,1)@G)[:,0])
        wrong = np.maximum(wrong,((abs(G)**2).sum(axis=1)-abs(d)**2).max(axis=1))
    d = diag.reshape((-1,4,4)) if i==0 else diag.reshape((-1,4,4)).swapaxes(1,2)
    err = np.max(abs(np.angle(-d[:,0]*d[:,3]*(d[:,1]*d[:,2]).conj())),axis=1)
    return np.stack((worst, wrong, err),axis=-1)


def library(m, p, dest, fine=False):
    node = p['node']; T = p['hold_ns'] + 2*p['ramp_ns']
    # Include both sides of the plateau crossing, with sub-10 ns flanks.
    amps = np.linspace(.19,.259,553)
    ramps = np.r_[np.arange(.9,16,1.),np.arange(16,100,2.),np.arange(100,.493*T,4.)]
    if fine and node==2:
        amps=np.r_[np.arange(.207,.2195,.000016),np.arange(.229,.2415,.000016)]
        ramps=np.r_[np.arange(.85,17,.18),np.arange(17,38,.4),np.arange(38,55,.7)]
    if fine and node==0:
        amps=np.r_[np.arange(.2145,.219,.000018),np.arange(.221,.224,.000025),np.arange(.2375,.244,.000025)]
        ramps=np.r_[np.arange(1.,20,.5),np.arange(20.,120.,.8),np.arange(120.,175.,1.)]
    output = []
    for shape in ('sin2','quintic'):
        arr = np.array([batch(m,p,a,ramps,shape,24 if fine and node==2 else 48 if fine else 32) for a in amps])
        np.savez_compressed(dest/f'slot{node}_{shape}.npz',amp=amps,ramp_ns=ramps,
                            metrics=arr,names=['worst','wrong','pi_error_rad'])
        selected = []
        for weight in (.012,.08,.3):
            sc = arr[:,:,0]+.12*arr[:,:,1]+weight*arr[:,:,2]**2
            good = (sc==minimum_filter(sc,(3,3),mode='nearest')) & (arr[:,:,2]<.85)
            ai,ri=np.where(good); count=0
            for k in np.argsort(sc[ai,ri]):
                a,r=amps[ai[k]],ramps[ri[k]]
                if any(abs(a-aa)<(.00020 if fine else .00042) and abs(r-rr)<(1.5 if fine else 5) for aa,rr in selected): continue
                selected.append((a,r)); count+=1
                def objective(x):
                    A,R = a+.0001*x[0], r+x[1]
                    if not .17<A<.26 or not .85<=R<.495*T: return 2+abs(x[1])*.001
                    le,wr,ph = batch(m,p,A,[R],shape,48)[0]
                    return le+.12*wr+weight*ph**2
                res=minimize(objective,[0.,0.],method='Nelder-Mead',options=dict(maxiter=30,
                    xatol=.015,fatol=1e-7,initial_simplex=[[0,0],[.5,0],[0,.5]]))
                output.append((float(a+.0001*res.x[0]),float(r+res.x[1]),shape))
                if count>=14: break
        print(f'Slot {node}, {shape}: {len(selected)} proposals',flush=True)
    write(dest/f'proposals{node}.json',output)
    return output


def cloud(root,fine,node,k):
    """Include deliberately imperfect isolated gates to allow two-slot cancellation."""
    points=[]
    for shape in ('sin2','quintic'):
        selected=[]
        for source,limit in [(root,k//(4 if node==2 else 2)), (fine,k//2)]:
            path=source/f'slot{node}_{shape}.npz'
            if not path.exists(): continue
            with np.load(path) as z:
                a,r,x=z['amp'],z['ramp_ns'],z['metrics']
            sc=x[:,:,0]+.12*x[:,:,1]+.015*x[:,:,2]**2
            for ix in np.argsort(sc.ravel()):
                i,j=np.unravel_index(ix,sc.shape); A,R=float(a[i]),float(r[j])
                if any(abs(A-aa)<.000040 and abs(R-rr)<.66 for aa,rr in selected): continue
                selected.append((A,R))
                if len(selected)>=limit: break
        points.extend([(a,r,shape) for a,r in selected])
    return points


def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('base',type=Path); ap.add_argument('out',type=Path)
    ap.add_argument('--reuse',type=Path); ap.add_argument('--fine-right',action='store_true'); ap.add_argument('--fine-left',action='store_true')
    ap.add_argument('--cloud',type=Path,help='also use dense raw proposals from this fine scan'); ap.add_argument('--k',type=int,default=100)
    args=ap.parse_args()
    assert args.out.resolve().parent==RESULTS.resolve() and args.out.name.startswith('d120_')
    assert load(args.base)['gap_um']==120
    resource.setrlimit(resource.RLIMIT_AS,(3*2**30,3*2**30))
    start=time.monotonic(); m=Screen(120,ramp_steps=128); base=load(args.base)['waveform']
    run=Run(m,args.out,1800,args.k**2+8); dest=run.path
    write(dest/'origin.json',{k:str(v) for k,v in vars(args).items()})
    fine={0:args.fine_left,2:args.fine_right}
    proposals={i:(cloud(args.reuse,args.cloud,i,args.k) if args.cloud else load(args.reuse/f'proposals{i}.json') if args.reuse and not fine[i] else library(m,base['flux'][i//2],dest,fine[i])) for i in (0,2)}
    with patch.object(joint,'proposals',lambda m,p:proposals[p['node']]), patch.object(joint,'polish',lambda m,p,*args:args):
        joint.joint(run,base,args.k**2+3)
    run.trace.close(); write(dest/'summary.json',dict(best=run.best,evaluations=run.count,wall_seconds=time.monotonic()-start,
          peak_RSS_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024))
    print(run.best,flush=True)


if __name__=='__main__': main()
