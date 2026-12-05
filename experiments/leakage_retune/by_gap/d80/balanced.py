"""Refine low-leakage finalists with unit weights on mean and coherent worst loss."""
from . import search
from .search import Screen, KEYS, folder, record, load, write
from experiments.leakage_retune.screen import train
from experiments.leakage_retune.screen.model import np
from scipy.optimize import minimize
import argparse


def objective(m,goal,penalty):
    return m[KEYS[2]]+m[KEYS[1]]+penalty*max(0.,goal-m[KEYS[0]])


def step(y,J,lo,hi,goal,penalty):
    # Soft maximum only in the local subproblem. Acceptance uses actual spectrum.
    prev=None;cache=None;tau=2.e-5
    def at(x):
        nonlocal prev,cache
        z=x[:-1]
        if np.array_equal(z,prev):return cache
        v=y+z@J; L=v[:-256].reshape(-1,16); P=v[-256:]; ev,Q=np.linalg.eigh(L.conj().T@L); mean=ev.mean()
        w=np.exp((ev-ev[-1])/tau); sm=ev[-1]+tau*np.log(w.sum());w/=w.sum()
        der=(L@Q*w)@Q.conj().T+L/16
        grad=2*(J.conj()@np.stack([np.r_[der.ravel(),np.zeros(256)],np.r_[L.ravel()/16,P/17]],axis=1)).real
        prev=z.copy();cache=(1000*(sm+mean),1000*(1-goal-mean-np.vdot(P,P).real/17),1000*grad);return cache
    x=np.zeros(len(J)+1);x[-1]=max(0.,-at(x)[1]);
    def fun(x):
        f,g,grad=at(x);return f+penalty*x[-1]+.0002*(x[:-1]@x[:-1]),np.r_[grad[:,0]+.0004*x[:-1],penalty]
    con=dict(type='ineq',fun=lambda x:at(x)[1]+x[-1],jac=lambda x:np.r_[-at(x)[2][:,1],1.])
    return minimize(fun,x,jac=True,bounds=[*zip(lo,hi),(0,None)],constraints=[con],method='SLSQP',options=dict(maxiter=48,ftol=1.e-8)).x[:-1]


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('tags',nargs='+');p.add_argument('--iters',type=int,default=10);p.add_argument('--goal',type=float,default=.99070);a=p.parse_args()
    # Process-local objective adapter; the Hamiltonian and all shared files are unchanged.
    search.loss=train.loss=objective;train.subproblem=step;m=Screen(80,6,128,.5,25)
    for t in a.tags:
        src=record(t);tag=t.replace(':','_')+'_bal'
        search.local(m,tag,load(src)['waveform'],str(src),0,a.iters,'all',1.35,6.,a.goal,0)
        f=folder(tag)/'settings.json';write(f,{**load(f),'objective':'worst+mean+penalty*max(goal-overlap,0)','training_subproblem_spectral_temperature':2.e-5})
