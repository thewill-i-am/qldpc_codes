"""Alternative local route: emphasize mean loss as well as the largest eigenvalue."""
import argparse
import json
import os
import resource
from pathlib import Path

resource.setrlimit(resource.RLIMIT_AS,(3*2**30,3*2**30))
from experiments.leakage_retune.screen import train as t
from experiments.leakage_retune.screen.model import Screen, RESULTS, KEYS, load, np
from scipy.optimize import minimize


def sub(y,J,lo,hi,goal,penalty):
    # Epigraph relaxation of overlap, the same exact mean/target quadratic
    # identity as screen.train, but much more weight on all sixteen inputs.
    prev=val=None
    def get(x):
        nonlocal prev,val
        if not np.array_equal(prev,x[:-1]):
            prev=x[:-1].copy(); v=y+prev@J; L=v[:-256].reshape(-1,16); p=v[-256:]
            s,Q=np.linalg.eigh(L.conj().T@L); a=np.outer(L@Q[:,-1],Q[:,-1].conj()); mean=s.sum()/16
            ds=2*(J.conj()@np.stack([np.r_[(a+beta/16*L).ravel(),np.zeros_like(p)],np.r_[L.ravel()/16,p/17]],axis=1)).real
            val=s[-1]+beta*mean,mean+np.vdot(p,p).real/17,ds[:,0],ds[:,1]
        return val
    x=np.zeros(len(J)+1); x[-1]=max(0.,(get(x)[1]+goal-1)*1000)
    fun=lambda x:(1000*get(x)[0]+penalty*x[-1]+.0002*x[:-1]@x[:-1],np.r_[1000*get(x)[2]+.0004*x[:-1],penalty])
    con=dict(type='ineq',fun=lambda x:1000*(1-goal-get(x)[1])+x[-1],jac=lambda x:np.r_[-1000*get(x)[3],1.])
    return minimize(fun,x,jac=True,bounds=[*zip(lo,hi),(0,None)],constraints=[con],method='SLSQP',options=dict(maxiter=60,ftol=1e-8)).x[:-1]


def main(a):
    global beta
    assert os.sched_getaffinity(0)=={4} and a.name.isidentifier(); beta=a.weight
    m=Screen(100,6,a.steps,.5,25); out=RESULTS/('d100_'+a.name)
    t.loss=lambda met,goal,penalty:met[KEYS[2]]+beta*met[KEYS[1]]+penalty*max(0,goal-met[KEYS[0]])
    t.subproblem=sub; run=t.Run(m,out,a.seconds,4000,a.goal,a.penalty); t.write(out/'parameters.json',vars(a))
    spec=load(out/'settings.json'); spec['objective']=f'worst+{beta}*mean+penalty*max(goal-overlap,0)'; t.write(out/'settings.json',spec)
    try: run.optimize(load(a.start)['waveform'],'all',a.iterations,a.radius)
    except t.BudgetStop: pass
    run.trace.close(); rows=(json.loads(l) for l in (out/'trials.jsonl').open())
    best=min(rows,key=lambda r:(max(0,.99-r['screen_metrics'][KEYS[0]]),r['screen_metrics'][KEYS[1]],r['screen_metrics'][KEYS[2]]))
    t.write(out/'bestmean.json',best); t.write(out/'receipt.json',dict(trials=run.count,bestworst=run.best,bestmean=best['screen_metrics']))


if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('--start',required=True); ap.add_argument('--name',required=True)
    for k,v in [('steps',128),('iterations',24),('seconds',360)]: ap.add_argument('--'+k,type=int,default=v)
    for k,v in [('radius',1.25),('goal',.9901),('penalty',5.),('weight',8.)]: ap.add_argument('--'+k,type=float,default=v)
    main(ap.parse_args())
