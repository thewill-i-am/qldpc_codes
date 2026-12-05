"""Trust fit with soft spectral max and damped leakage-Gram curvature.

A smooth max lets nearly degenerate leakage eigenvectors exchange order; damping
is proposal-only. Every step/backtrack uses the actual 210-state propagation.
"""
import argparse
import os
import resource
import time
from experiments.leakage_retune.screen import train as tr
from experiments.leakage_retune.screen.model import RESULTS, KEYS, Screen, np, load
from scipy.optimize import minimize
from scipy.special import logsumexp,softmax


def install(tau,alpha):
    original=tr.metrics
    def metrics(W,M):
        mt=original(W,M); s=1-np.linalg.eigvalsh(M.conj().T@M)
        return {**mt,'soft':float(tau*(logsumexp(s/tau)-np.log(16)))}
    def loss(m,goal=.9905,penalty=5.): return m['soft']+.12*m[KEYS[1]]+penalty*max(goal-m[KEYS[0]],0)
    def sub(y,J,lo,hi,goal,penalty):
        L=y[:-256].reshape(-1,16); p=y[-256:]; Jc=J.conj(); prev=None; value=None
        def get(xx):
            nonlocal prev,value
            x=xx[:-1]
            if not np.array_equal(x,prev):
                prev=x.copy(); d=x@J; D=d[:-256].reshape(-1,16); U=L+D; P=p+d[-256:]; G=U.conj().T@U-(1-alpha)*(D.conj().T@D)
                e,V=np.linalg.eigh(G); weighted=(V*(softmax(e/tau)+.12/16))@V.conj().T; A=(L+alpha*D)@weighted
                f=tau*(logsumexp(e/tau)-np.log(16))+.12*np.mean(e); inf=np.vdot(U,U).real/16+np.vdot(P,P).real/17
                grad=2*(Jc@np.stack([np.r_[A.ravel(),np.zeros(256)],np.r_[U.ravel()/16,P/17]],axis=1)).real
                value=(f,inf,grad[:,0],grad[:,1])
            return value
        x0=np.zeros(len(J)+1); x0[-1]=max(0,(get(x0)[1]+goal-1)*1000)
        fun=lambda x:(1000*get(x)[0]+penalty*x[-1]+.0001*(x[:-1]@x[:-1]),np.r_[1000*get(x)[2]+.0002*x[:-1],penalty])
        con=dict(type='ineq',fun=lambda x:1000*(1-goal-get(x)[1])+x[-1],jac=lambda x:np.r_[-1000*get(x)[3],1.])
        return minimize(fun,x0,jac=True,bounds=[*zip(lo,hi),(0,None)],constraints=[con],method='SLSQP',options=dict(maxiter=50,ftol=1e-8)).x[:-1]
    tr.subproblem=sub; tr.metrics=metrics; tr.loss=loss


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('src'); p.add_argument('out'); p.add_argument('--tau',type=float,default=.00014); p.add_argument('--alpha',type=float,default=.25); p.add_argument('--goal',type=float,default=.99065); p.add_argument('--iterations',type=int,default=13); p.add_argument('--radius',type=float,default=1.55); a=p.parse_args()
    assert os.sched_getaffinity(0)=={8} and a.out.startswith('d160_') and '/' not in a.out
    resource.setrlimit(resource.RLIMIT_AS,(3*1024**3,3*1024**3)); t=time.monotonic(); install(a.tau,a.alpha); m=Screen(160,ramp_steps=96)
    run=tr.Run(m,RESULTS/a.out,430,2500,a.goal); tr.write(run.path/'soft_merit.json',dict(**vars(a),objective='logmeanexp(lambda_i/tau)*tau+.12*mean+penalty*max(goal-ol,0)'))
    try: run.optimize(load(a.src)['waveform'],'all',a.iterations,a.radius)
    except tr.BudgetStop: pass
    finally:
        run.trace.close(); tr.write(run.path/'summary.json',dict(evaluations=run.count,best=run.best,wall_s=time.monotonic()-t,peak_RSS_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024))
