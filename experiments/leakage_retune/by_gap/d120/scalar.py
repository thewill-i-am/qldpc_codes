"""Direct constrained minimax polish with FD gradients of the propagated metrics."""
import argparse
import resource
import time
from pathlib import Path

from ...screen.model import KEYS, RESULTS, Screen, load, np
from ...screen.train import Run, coords, perturb, write
from scipy.optimize import minimize


def main():
    ap=argparse.ArgumentParser(); ap.add_argument('base',type=Path); ap.add_argument('out',type=Path)
    ap.add_argument('--goal',type=float,default=.9903); ap.add_argument('--iterations',type=int,default=28)
    a=ap.parse_args(); assert a.out.resolve().parent==RESULTS.resolve() and a.out.name.startswith('d120_')
    resource.setrlimit(resource.RLIMIT_AS,(3*2**30,3*2**30)); start=time.monotonic(); rec=load(a.base); assert rec['gap_um']==120
    w=rec['waveform']; m=Screen(120,ramp_steps=128); run=Run(m,a.out,1200,4500,goal=a.goal)
    scales={'amplitude':.000012,'ramp_ns':.17,'scale':.12,'detuning_MHz':1.4,'drag_ns':3.,'phase_offset':.32,'angle':.4}
    box={'amplitude':(.17,.26),'scale':(.6,1.4),'detuning_MHz':(-5,5),'drag_ns':(-10,12)}
    cs=[(typ,j,key,scales[key]) for typ,j,key,_ in coords('all')]; bounds=[]
    for typ,j,key,s in cs:
        lo,hi=-3.,3.
        if key in box or key=='ramp_ns':
            p=w['flux' if typ=='flux' else 'microwave'][j]; L,H=box[key] if key in box else (.75,p[key]+.5*p['hold_ns']-.01)
            lo=max(lo,(L-p[key])/s); hi=min(hi,(H-p[key])/s)
        bounds.append((lo,hi))
    prev=None; values=None; grad=None
    def evaluate(x,fd=None):
        W,_=perturb(m,w,cs,x)
        direct=[w['microwave'][fd[1]]['start_ns']] if fd and fd[0]=='mw' and fd[2]!='phase_offset' else ()
        _,_,d=run.simulate(W,'scalar:center' if not fd else 'scalar:fd:'+str(fd[:3]),direct)
        return np.array([1000*(d[KEYS[2]]+.01*d[KEYS[1]]),1000*(d[KEYS[0]]-a.goal)])
    def calc(x):
        nonlocal prev,values,grad
        if not np.array_equal(prev,x): prev=x.copy(); values=evaluate(x); grad=None
        return values
    def jac(x):
        nonlocal grad
        y=calc(x)
        if grad is None:
            grad=np.empty((2,len(x)))
            for j,(lo,hi) in enumerate(bounds):
                dx=.001 if hi-x[j]>.001 else -.001
                t=x.copy(); t[j]+=dx; grad[:,j]=(evaluate(t,cs[j])-y)/dx
        return grad
    res=minimize(lambda x:calc(x)[0],np.zeros(len(cs)),jac=lambda x:jac(x)[0],method='SLSQP',bounds=bounds,
            constraints=[dict(type='ineq',fun=lambda x:calc(x)[1],jac=lambda x:jac(x)[1])],options=dict(maxiter=a.iterations,ftol=1e-9))
    run.trace.close(); write(run.path/'summary.json',dict(base=str(a.base),slsqp=res.message,iterations=int(res.nit),evaluations=run.count,best=run.best,
            wall_seconds=time.monotonic()-start,peak_RSS_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024))


if __name__=='__main__': main()
