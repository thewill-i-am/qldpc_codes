"""Bounded trust-region optimizer of the complete coherent two-CNOT endpoint."""
import sys
sys.dont_write_bytecode = True
if __package__:
    from .model import (ROOT, RESULTS, KEYS, Screen, baseline, reference, load, digest, map_metrics, TARGET, np)
else:
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
    from experiments.leakage_retune.screen.model import (ROOT, RESULTS, KEYS, Screen, baseline, reference, load, digest, map_metrics, TARGET, np)
import argparse
import copy
import json
import time
import resource
import signal
from pathlib import Path
from scipy.optimize import minimize
from scipy.stats import qmc

def metrics(W,M):
    m=map_metrics(M,TARGET); iso=float(np.linalg.norm(W.conj().T@W-np.eye(16),2))
    if not np.isfinite(M).all() or iso>1e-7: raise ArithmeticError(f'bad isometry {iso}')
    return {**{k:m[k] for k in KEYS},'isometry_defect':iso}

def loss(m, goal=.9902, penalty=5.):
    return m[KEYS[2]]+.025*m[KEYS[1]]+penalty*max(0.,goal-m[KEYS[0]])

def rank(m):
    return (max(.99-m[KEYS[0]],0.),m[KEYS[2]],m[KEYS[1]])

def coords(family):
    # One unit is a trust-box width, not a discrete search increment.
    out=[]
    if family not in ('phase','iq','iqonly'):
        for j in range(2): out += [('flux',j,'amplitude',.00012),('flux',j,'ramp_ns',2.)]
    if family not in ('flux','iqonly'):
        out += [('mw',j,'phase_offset',.16) for j in range(8)]
        out += [('out',j,'angle',.22) for j in range(4)]
    if family in ('all','iq','iqonly','shared'):
        for j in (range(4) if family=='shared' else range(8)):
            out += [('shared' if family=='shared' else 'mw',j,k,s) for k,s in
                    [('scale',.04),('detuning_MHz',.9),('drag_ns',1.2)]]
    return out

def cz_phases(model,p):
    gs=model.flux_gate(p['node'],p['amplitude'],p['ramp_ns'],p['hold_ns'],p.get('shape','sin2'))
    # |10> and |01> in the four-island embedding, spectator bits zero. Used only
    # to parameterize explicit frame changes, not to score or replace any gate.
    b=model.blocks[1]; E=model.embed[b,:]; cols=[1<<(3-i) for i in (p['node'],p['node']+1)]
    return np.angle(np.diag(E[:,cols].T @ gs[1] @ E[:,cols])/gs[0][0,0])

def perturb(model,base,coordinates,dx):
    w=copy.deepcopy(base); direct=set(); fl=set()
    for (typ,j,key,step),d in zip(coordinates,dx):
        if not d: continue
        delta=float(d*step)
        if typ=='out': w['output_calibration_angles_rad'][j]+=delta
        elif typ=='flux':
            fl.add(j); p=w['flux'][j]; p[key]+=delta
            if key=='ramp_ns':
                ref=model.ref['flux'][j]; p['hold_ns']=2*ref['ramp_ns']+ref['hold_ns']-2*p[key]
        else:
            for ix in ([j] if typ=='mw' else ([0,2],[1,3],[4,6],[5,7])[j]):
                p=w['microwave'][ix]; p[key]+=delta
                if key!='phase_offset': direct.add(p['start_ns'])
    for j in fl:
        p=w['flux'][j]; a=cz_phases(model,p)-cz_phases(model,base['flux'][j]); i=p['node']
        for k in (0,1): w['frames'][2*j][1][i+k]+=float(np.angle(np.exp(1j*a[k])))
    return w,direct

def residual(model,W,M,align=None):
    # Removing occupied computational rows is exact in the idle dressed basis.
    L=W[~model.embed.any(axis=1)].copy(); P=M-TARGET*(np.vdot(TARGET,M)/16)
    if align is not None:
        L*=np.exp(-1j*np.angle((align[0].conj()*L).sum(axis=1)))[:,None]
        P*=np.exp(-1j*np.angle(align[1].conjugate()*np.vdot(TARGET,M)))
    return np.r_[L.ravel(),P.ravel()]

def subproblem(y,J,lo,hi,goal,penalty=5.):
    # Epigraph slack keeps the overlap inequality feasible even far from target;
    # unlike a hinge in a quasi-Newton line search this can move along the boundary.
    def quantities(x):
        v=y+x@J; L=v[:-256].reshape(-1,16); p=v[-256:]; s,Q=np.linalg.eigh(L.conj().T@L)
        a=np.outer(L@Q[:,-1],Q[:,-1].conj()); mean=np.vdot(L,L).real/16
        infid=mean+np.vdot(p,p).real/17
        grads=2*(J.conj()@np.stack([np.r_[(a+.025/16*L).ravel(),np.zeros_like(p)],
                                      np.r_[L.ravel()/16,p/17]],axis=1)).real
        return s[-1]+.025*mean, infid,grads[:,0],grads[:,1]
    prev=None; val=None
    def get(x):
        nonlocal prev,val
        if not np.array_equal(x[:-1],prev): prev=x[:-1].copy(); val=quantities(prev)
        return val
    scale=1000.; x0=np.zeros(len(J)+1); x0[-1]=max(0.,(get(x0)[1]+goal-1)*scale)
    fun=lambda x: (scale*get(x)[0]+penalty*x[-1]+.0002*np.dot(x[:-1],x[:-1]),np.r_[scale*get(x)[2]+.0004*x[:-1],penalty])
    con=dict(type='ineq',fun=lambda x:scale*(1-goal-get(x)[1])+x[-1],jac=lambda x:np.r_[-scale*get(x)[3],1.])
    res=minimize(fun,x0,jac=True,bounds=[*zip(lo,hi),(0.,None)],constraints=[con],method='SLSQP',
                 options=dict(maxiter=45,ftol=1e-8))
    return res.x[:-1]

def phase_orbit(w,x,bits):
    """Pre and post half/pi controls equivalent up to local Z on ideal qubits."""
    out=copy.deepcopy(w)
    for j in range(2):
        u=np.pi*bits[j]; v,s=x[2*j:2*j+2]; r=2*v-u
        for k,offset in enumerate([u,v,r,s]): out['microwave'][4*j+k]['phase_offset']+=float(offset)
        out['output_calibration_angles_rad'][2*j]+=float(u)
        out['output_calibration_angles_rad'][2*j+1]+=float(2*(v-s))
    return out

def write(path,data):
    tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n'); tmp.replace(path)

class BudgetStop(TimeoutError): pass

class Run:
    def __init__(self,m,destination,seconds,evaluations,goal=.9902,penalty=5.):
        self.m=m; self.path=Path(destination).resolve(); self.goal=goal; self.penalty=penalty
        if not self.path.is_relative_to(RESULTS.resolve()): raise ValueError('output must be under '+str(RESULTS))
        self.path.mkdir(parents=True,exist_ok=False)
        self.t=time.monotonic(); self.deadline=self.t+seconds; self.limit=evaluations
        self.count=0; self.best=None; self.best_wave=None; self.trace=(self.path/'trials.jsonl').open('x',buffering=1)
        write(self.path/'settings.json',dict(model=m.spec,seconds=seconds,evaluations=evaluations,goal=goal,
              optimizer_sha256=digest(Path(__file__)),penalty=penalty,objective='worst+.025*mean+penalty*max(goal-overlap,0)'))

    def simulate(self,w,label,direct=()):
        if self.count>=self.limit or time.monotonic()>=self.deadline: raise BudgetStop
        W,M=self.m.propagate(w,direct_iq=direct); m=metrics(W,M); self.count+=1
        row=dict(gap_um=self.m.gap,waveform=w,screen_metrics=m,objective=loss(m,self.goal,self.penalty),trial=self.count,
                 label=label,elapsed_s=time.monotonic()-self.t)
        self.trace.write(json.dumps(row,separators=(',',':'),allow_nan=False)+'\n')
        if self.best is None or rank(m)<rank(self.best):
            self.best=m; self.best_wave=w
            write(self.path/'candidate.json',{**row,'model':self.m.spec,'status':'REDUCED_ENDPOINT_SCREEN_ONLY'})
        return W,M,m

    def optimize(self,w,family,iterations,radius=1.):
        coords_=coords(family); n=len(coords_); eye=np.eye(n); accepted=0
        for it in range(iterations):
            W,M,m=self.simulate(w,f'{family}:{it}:center'); y=residual(self.m,W,M)
            align=(y[:-256].reshape(-1,16),np.vdot(TARGET,M)); J=[]
            lo=np.full(n,-radius); hi=np.full(n,radius)
            for k,(typ,j,key,step) in enumerate(coords_):
                if typ=='flux':
                    p=w['flux'][j]; low,high= ((.17,.26) if key=='amplitude' else (.75,(2*p['ramp_ns']+p['hold_ns'])/2-.01))
                    centers=[p[key]]
                elif key in ('drag_ns','scale','detuning_MHz'):
                    inds=([0,2],[1,3],[4,6],[5,7])[j] if typ=='shared' else [j]
                    centers=[w['microwave'][ix][key] for ix in inds]
                    low,high={'scale':(.6,1.4),'drag_ns':(-10,12),'detuning_MHz':(-5,5)}[key]
                else: continue
                lo[k]=max(lo[k],(low-min(centers))/step); hi[k]=min(hi[k],(high-max(centers))/step)
            for c,unit,h,l in zip(coords_,eye,hi,lo):
                delta=min(.012,h) if h>=.006 else max(-.012,l)
                if abs(delta)<1e-9: J.append(np.zeros_like(y)); continue
                test,direct=perturb(self.m,w,coords_,delta*unit)
                A,B,_=self.simulate(test,f'{family}:{it}:fd:{c}',direct)
                J.append((residual(self.m,A,B,align)-y)/delta)
            dx=subproblem(y,np.asarray(J),lo,hi,self.goal,self.penalty); improved=False
            for a in (1.,.5,.25,.1):
                test,direct=perturb(self.m,w,coords_,a*dx); _,_,m2=self.simulate(test,f'{family}:{it}:step:{a}',direct)
                if loss(m2,self.goal,self.penalty)<loss(m,self.goal,self.penalty)-1e-10:
                    w=test; improved=True; accepted+=1; break
            radius=float(np.clip(radius*(1.35 if improved and a==1 else .6),.03,3.))
            print(f'{family} {it+1}: {self.count} simulations, {accepted} steps; best',self.best,flush=True)
        return w

    def orbit(self,w,samples,seed):
        self.simulate(w,'orbit:center'); rng=qmc.Sobol(4,scramble=True,seed=seed)
        for k,x in enumerate(2*np.pi*rng.random_base2(int(np.ceil(np.log2(samples))))[:samples]):
            self.simulate(phase_orbit(w,x,[(k>>1)&1,k&1]),f'orbit:{seed}:{k}')

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('action',choices=['benchmark','score','train','orbit','basins','joint','restarts'])
    ap.add_argument('--gap',required=True,type=int,choices=[80,100,120,160]); src=ap.add_mutually_exclusive_group(); src.add_argument('--candidate',type=Path)
    src.add_argument('--transfer-from',type=Path,help='explicit controls-only warm start from another gap; scores are always recomputed')
    ap.add_argument('--cap',type=int,default=6); ap.add_argument('--ramp-steps',type=int,default=32)
    ap.add_argument('--iq-dt',type=float,default=.5); ap.add_argument('--knots',type=int,default=25)
    ap.add_argument('--seconds',type=float,default=600); ap.add_argument('--evals',type=int,default=250)
    ap.add_argument('--iterations',type=int,default=8); ap.add_argument('--family',choices=['core','phase','flux','iq','iqonly','all','shared'],default='core')
    ap.add_argument('--radius',type=float,default=1.); ap.add_argument('--goal',type=float,default=.9902)
    ap.add_argument('--penalty',type=float,default=5.,help='increase to restore overlap on a low-leakage restart')
    ap.add_argument('--seed',type=int,default=51)
    ap.add_argument('--node',type=int,choices=(0,2),default=2)
    ap.add_argument('--archive',type=Path,help='optional read-only project root with Q2 endpoint arrays, for benchmark')
    ap.add_argument('--library',type=Path,help='complete joint run directory for near-feasible restarts')
    ap.add_argument('--out',required=True,type=Path); a=ap.parse_args()
    if not 0<a.seconds<=2700 or not 0<a.evals<=10000 or not 0<a.iterations<=100 or not .99<=a.goal<=1 or not .03<=a.radius<=3 or not 1<=a.penalty<=200:
        ap.error('outside commissioned run budget')
    if a.action=='joint' and a.evals<4: ap.error('joint needs at least four evaluations')
    if a.out.resolve().exists() or not a.out.resolve().is_relative_to(RESULTS.resolve()): ap.error('use a new destination under '+str(RESULTS))
    cap=3*1024**3; old=resource.getrlimit(resource.RLIMIT_AS); cap=min(cap,old[0]) if old[0]>=0 else cap
    resource.setrlimit(resource.RLIMIT_AS,(cap,old[1]))
    def timed_out(*_): raise TimeoutError('wall budget')
    t=time.monotonic(); old_handler=signal.signal(signal.SIGALRM,timed_out); signal.setitimer(signal.ITIMER_REAL,a.seconds); run=None
    status='COMPLETE'
    try:
        model=Screen(a.gap,a.cap,a.ramp_steps,a.iq_dt,a.knots); w=baseline()
        if a.candidate or a.transfer_from:
            rec=load(a.candidate or a.transfer_from)
            if a.candidate and rec['gap_um']!=a.gap: ap.error('wrong candidate gap')
            w=rec['waveform']
        run=Run(model,a.out,max(.001,a.seconds-(time.monotonic()-t)),a.evals,a.goal,a.penalty)
        write(run.path/'cli.json',{k:str(v) if isinstance(v,Path) else v for k,v in vars(a).items()})
        if a.action=='benchmark':
            if a.candidate or a.transfer_from: ap.error('benchmark is for archived controls')
            from experiments.leakage_retune.screen.compare import compare
            _,M,m=run.simulate(w,'frozen'); write(run.path/'benchmark.json',dict(screen=m,model=model.spec,
                  **compare(a.gap,M,a.archive)))
        elif a.action=='train': run.optimize(w,a.family,a.iterations,a.radius)
        elif a.action=='orbit': run.orbit(w,max(1,a.evals-1),a.seed)
        elif a.action=='basins':
            from experiments.leakage_retune.screen.basins import scan
            scan(run,w,a.node,a.evals-1)
        elif a.action=='joint':
            from experiments.leakage_retune.screen.joint import joint
            joint(run,w,max(4,a.evals))
        elif a.action=='restarts':
            from experiments.leakage_retune.screen.joint import restart_seeds
            if not a.library or load(a.library/'settings.json')['model']['gap_um']!=a.gap: ap.error('need a joint library for this gap')
            for seed in restart_seeds(a.library): run.optimize(seed,a.family,a.iterations,a.radius)
        else: run.simulate(w,'score')
    except TimeoutError: status='BUDGET_REACHED'
    except BaseException:
        status='FAILED'; raise
    finally:
        signal.setitimer(signal.ITIMER_REAL,0); signal.signal(signal.SIGALRM,old_handler)
        summary=dict(status=status,gap_um=a.gap,evaluations=run.count if run else 0,wall_seconds=time.monotonic()-t,
                peak_RSS_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,best=run.best if run else None)
        if run:
            run.trace.close(); write(run.path/'summary.json',summary)
        print(json.dumps(summary),flush=True)

if __name__=='__main__': main()
