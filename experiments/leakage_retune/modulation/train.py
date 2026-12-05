"""Bounded whole-motif GRAPE / trust-region training of cosine-interpolated holds."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import resource
import signal
import sys
import os
import time
sys.dont_write_bytecode=True
from .model import (Modulated,OUT,HERE,ROOT,KEYS,BITS,TARGET,FIELD,LIMIT,np,seed,with_zeros,validate,
                    load,digest,metrics)
from scipy.optimize import minimize

def write(path,x):
    tmp=path.with_suffix('.temp'); tmp.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n'); tmp.replace(path)

def get_residual(m,W,M,dW,dM,quotient=0.):
    leak=~m.embed.any(axis=1); L=W[leak]; dL=dW[:,leak].copy(); tr=np.vdot(TARGET,M); p=M-TARGET*(tr/16)
    dtr=(dM*TARGET.conj()).sum(axis=(1,2)); dp=dM-dtr[:,None,None]*TARGET/16
    # Derivative of a choice of row phase for L and common global phase for p.
    # These choices preserve the singular values and the target-overlap residual.
    beta=np.imag((L.conj()*dL).sum(axis=2))/np.maximum((abs(L)**2).sum(axis=1),1e-24)
    dL-=1j*beta[:,:,None]*L; dp-=1j*np.imag(dtr/tr)[:,None,None]*p
    if quotient:
        # The PSD square root is a coordinate on input leakage, invariant to ALL
        # rotations among final leak levels. It has exactly the same Gram as L.
        # Blend to retain some curvature for directions creating fresh leakage.
        e,U=np.linalg.eigh(L.conj().T@L); s=np.sqrt(np.maximum(0.,e)); R=(U*s)@U.conj().T
        A=L.conj().T@dL; dQ=A+A.conj().transpose(0,2,1); denom=s[:,None]+s[None,:]
        dR=U@((U.conj().T@dQ@U)/np.maximum(denom,1e-12))@U.conj().T
        if quotient==1: L,dL=R,dR
        else:
            L=np.concatenate([np.sqrt(1-quotient)*L,np.sqrt(quotient)*R]); dL=np.concatenate([np.sqrt(1-quotient)*dL,np.sqrt(quotient)*dR],axis=1)
    return L,p,dL,dp

def substep(L,p,dL,dp,lo,hi,h0,h1,*,goal,penalty,meanweight,damping):
    # 1-F_Haar = ||L||_F^2/16 + ||M - T tr(T†M)/16||_F^2/17.
    # Cache small quadratic Gram forms for trace loss, infidelity and roughness;
    # only the spectral-norm part requires an eigenproblem at each inner step.
    k=len(dL); JL=dL.reshape(k,-1); JP=dp.reshape(k,-1)
    def quadratic(y,A):
        return np.vdot(y,y).real,(A.conj()@y.ravel()).real,(A.conj()@A.T).real
    lm,lg,lh=quadratic(L/4,JL/4); pm,pg,ph=quadratic(p/np.sqrt(17),JP/np.sqrt(17));
    sm,sg,sh=quadratic(h0,h1); H=lh+ph; g=lg+pg; f0=lm+pm; scale=1000.
    JC=JL.conj().copy(); ew=1e-9
    def obj(z):
        x=z[:-1]; K=L+(x@JL).reshape(L.shape); e,v=np.linalg.eigh(K.conj().T@K)
        # Tiny smooth max for nearly degenerate worst directions in the QP.
        a=np.exp((e-e[-1])/ew); s=e[-1]+ew*np.log(a.sum()); a/=a.sum(); mask=a>1e-11
        dK=(K@v[:,mask]*a[mask])@v[:,mask].conj().T
        f=scale*(s+meanweight*(lm+2*lg@x+x@lh@x)+sm+2*sg@x+x@sh@x+damping*(x@x)/k)+penalty*z[-1]
        grad=2*scale*((JC@dK.ravel()).real+meanweight*(lg+lh@x)+sg+sh@x+damping*x/k)
        return f,np.r_[grad,penalty]
    def con(z):
        x=z[:-1]; return scale*(1-goal-f0-2*g@x-x@H@x)+z[-1]
    def cg(z): return np.r_[-2*scale*(g+H@z[:-1]),1.]
    x0=np.zeros(k+1); x0[-1]=max(0.,(f0+goal-1)*scale)
    res=minimize(obj,x0,jac=True,method='SLSQP',bounds=[*zip(lo,hi),(0,None)],constraints=[dict(type='ineq',fun=con,jac=cg)],
                 options=dict(maxiter=55,ftol=1e-8))
    return res.x[:-1],str(res.message)

def value(w,n):
    kind,j,*extra=n
    if kind=='anchor': return w['flux'][j][FIELD][extra[0]]
    if kind=='out': return w['output_calibration_angles_rad'][j]
    if kind in ('ramp_ns','amplitude'): return w['flux'][j][kind]
    return w['microwave'][j]['phase_offset' if kind=='phase' else kind]

def changed(w,names,dx):
    w=deepcopy(w)
    for n,d in zip(names,dx):
        kind,j,*extra=n
        if kind=='anchor': w['flux'][j][FIELD][extra[0]]+=float(d)
        elif kind in ('ramp_ns','amplitude'):
            f=w['flux'][j]; T=2*f['ramp_ns']+f['hold_ns']; f[kind]+=float(d)
            if kind=='ramp_ns': f['hold_ns']=T-2*f[kind]
        elif kind=='out': w['output_calibration_angles_rad'][j]+=float(d)
        else: w['microwave'][j]['phase_offset' if kind=='phase' else kind]+=float(d)
    return w

def compensate(model,w,base_tags,js=(0,1)):
    for j in js:
        f=w['flux'][j]; n=f['node']; new,_=model.phase_tag(f)
        for k,delta in enumerate(np.angle(np.exp(1j*(new-base_tags[j])))):
            w['frames'][2*j][1][n+k]+=float(delta)

def tracked_jac(model,w,dW,dM,names):
    tags=[]
    for j,f in enumerate(w['flux']):
        edges=('amplitude',j) in names; tag,jac=model.phase_tag(f,True,edges); tags.append(tag); n=f['node'];
        anc=[i for i,v in enumerate(names) if v[:2]==('anchor',j)]
        if edges: anc += [names.index((k,j)) for k in ('amplitude','ramp_ns')]
        ph=[names.index(('phase',4*j+k)) for k in (2,3)]; a,b=(names.index(('out',n+k)) for k in (0,1))
        dW[anc]-=jac[1,:,None,None]*dW[ph].sum(axis=0)
        dM[anc]+=jac[0,:,None,None]*dM[a]+jac[1,:,None,None]*(dM[b]-dM[ph].sum(axis=0))
    return tags

def rough_vector(w,weight):
    # Dimensionless curvature cost. Physical anchor slopes always vanish.
    return np.concatenate([np.diff(p[FIELD],2)/.003*np.sqrt(weight/(len(p[FIELD])-2)) for p in w['flux']])

class Search:
    def __init__(self,model,path,*,goal=.9905,floor=None,penalty=8.,meanweight=.3,rough=1e-6,seconds=600,evals=500,meta=None):
        self.model=model; self.path=Path(path).resolve(); self.t=time.monotonic(); self.seconds=seconds; self.evals=evals; self.count=0
        self.goal=goal; self.floor=min(.9903,goal) if floor is None else floor; self.penalty=penalty; self.meanweight=meanweight; self.rough=rough; self.best_key=(np.inf,); self.best=None
        if not self.path.is_relative_to(OUT.resolve()): raise ValueError('use new results/leakage_retune/modulation/ directory')
        self.path.mkdir(parents=True,exist_ok=False); self.log=(self.path/'trials.jsonl').open('x',buffering=1)
        write(self.path/'settings.json',dict(model=model.spec,optimizer_sha256=digest(Path(__file__)),goal=goal,floor=self.floor,penalty=penalty,
                    meanweight=meanweight,rough=rough,seconds=seconds,evals=evals,args=meta,affinity=sorted(os.sched_getaffinity(0))))

    def trial(self,w,label,grad=False,iq=False,direct=(),edges=False):
        if self.count>=self.evals or time.monotonic()-self.t>=self.seconds: raise TimeoutError
        v=self.model.endpoint(w,grad,iq,direct,edges); W,M=v[:2]; mt=metrics(W,M); self.count+=1
        rr=rough_vector(w,self.rough); obj=mt[KEYS[2]]+self.meanweight*mt[KEYS[1]]+self.penalty*max(0.,self.goal-mt[KEYS[0]])+rr@rr
        row=dict(gap_um=self.model.m.gap,waveform=w,screen_metrics=mt,objective=obj,label=label,evaluation=self.count,
                 elapsed_s=time.monotonic()-self.t,status='MODULATED_REDUCED_SCREEN_ONLY')
        self.log.write(json.dumps(row,separators=(',',':'),allow_nan=False)+'\n')
        key=(max(0.,self.floor-mt[KEYS[0]]),mt[KEYS[2]],mt[KEYS[1]])
        if key<self.best_key:
            self.best=row; self.best_key=key; write(self.path/'candidate.json',{**row,'model':self.model.spec})
        return obj,v

    def fit(self,w,iterations,*,iq=False,iq_every=1,anchor_step=.00045,radius=1.,damping=2e-6,track=False,edges=False,conic=False,quotient=0.):
        history=[]
        solve=substep
        if conic:
            from .conic import step as solve
        for it in range(iterations):
            use_iq=iq and it%iq_every==0
            obj,(W,M,dW,dM,names)=self.trial(w,f'center:{it}',True,use_iq,edges=edges); tags=tracked_jac(self.model,w,dW,dM,names) if track else None
            L,p,dL,dp=get_residual(self.model.m,W,M,dW,dM,quotient); del dW,dM
            scales=np.array([dict(anchor=anchor_step,phase=.16,out=.25,scale=.045,drag_ns=1.4,detuning_MHz=.75,ramp_ns=1.25,amplitude=.00018)[n[0]] for n in names]);
            lo=np.full(len(names),-radius); hi=-lo
            for i,(n,s) in enumerate(zip(names,scales)):
                kind,j=n[:2]; low,high=dict(anchor=(-LIMIT,LIMIT),phase=(-np.inf,np.inf),out=(-np.inf,np.inf),
                      scale=(.5,1.5),detuning_MHz=(-5.,5.),drag_ns=(-10.,14.),amplitude=(.16,.28),ramp_ns=(2.5,(2*w['flux'][j%2]['ramp_ns']+w['flux'][j%2]['hold_ns'])/2-1))[kind]
                if kind=='anchor': A=w['flux'][j]['amplitude']; low=max(low,-A); high=min(high,.3-A)
                lo[i]=max(lo[i],(low-value(w,n))/s); hi[i]=min(hi[i],(high-value(w,n))/s)
            h0=rough_vector(w,self.rough); h1=np.zeros((len(names),len(h0))); n0=len(w['flux'][0][FIELD])-2
            for i,n in enumerate(names):
                if n[0]=='anchor':
                    j,k=n[1:]; count=len(w['flux'][j][FIELD]); col=np.zeros(count); col[k]=scales[i]
                    h1[i,j*n0:j*n0+count-2]=np.diff(col,2)*np.sqrt(self.rough/(count-2))/.003
            dx,msg=solve(L,p,dL*scales[:,None,None],dp*scales[:,None,None],lo,hi,h0,h1,goal=self.goal,
                           penalty=self.penalty,meanweight=self.meanweight,damping=damping)
            accepted=0.
            for a in (1.,.5,.25,.1,.04):
                trial=changed(w,names,a*scales*dx)
                # Roundoff-only bound snapping, never repair states or maps.
                for f in trial['flux']: f[FIELD]=np.clip(f[FIELD],max(-LIMIT,-f['amplitude']),min(LIMIT,.3-f['amplitude'])).tolist()
                for pulse in trial['microwave']: pulse['detuning_MHz']=float(np.clip(pulse['detuning_MHz'],-5,5)); pulse['scale']=float(np.clip(pulse['scale'],.5,1.5))
                if track: compensate(self.model,trial,tags)
                o,_=self.trial(trial,f'step:{it}:{a}',direct=range(8) if use_iq else ())
                if o<obj-1e-12: w=trial; accepted=a; break
            radius=np.clip(radius*(1.3 if accepted==1 else 1. if accepted==.5 else .55),.03,5.)
            history.append(dict(iteration=it,accepted=accepted,radius=radius,subproblem=msg,center_objective=obj)); write(self.path/'iterations.json',history)
            print(it,self.count,'best',self.best['screen_metrics'],'a',accepted,'rad',radius,flush=True)
            if radius<=.03 and not accepted: break
        return w

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('action',choices=['train','score','benchmark'])
    ap.add_argument('--gap',required=True,type=int,choices=(80,100,120,160)); ap.add_argument('--candidate',type=Path)
    ap.add_argument('--transfer-from',type=Path); ap.add_argument('--anchors',type=int,help='explicitly resample to this anchor count, default 33 for unmodulated')
    ap.add_argument('--substeps',default=4,type=int); ap.add_argument('--ramp-steps',default=128,type=int); ap.add_argument('--knots',default=25,type=int)
    ap.add_argument('--iq-dt',default=.5,type=float); ap.add_argument('--exact',action='store_true'); ap.add_argument('--iq',action='store_true')
    ap.add_argument('--iq-every',type=int,default=1,help='unlock the expensive 24 IQ envelope parameters every N iterations')
    ap.add_argument('--conic',action='store_true',help='convex QCQP witness-bundle solver (Clarabel) for almost degenerate worst states')
    ap.add_argument('--quotient',type=float,default=0.,help='0..1 blend of Gram-square-root leakage coordinates in the local model')
    ap.add_argument('--phase-track',action='store_true',help='use singleton phase coordinates for explicit post-CZ frame controls'); ap.add_argument('--edges',action='store_true',help='also tune base amplitude and symmetric flank duration at fixed CZ slot')
    ap.add_argument('--iterations',default=20,type=int); ap.add_argument('--seconds',default=600.,type=float); ap.add_argument('--evals',default=200,type=int)
    ap.add_argument('--goal',default=.9905,type=float); ap.add_argument('--penalty',default=8.,type=float); ap.add_argument('--meanweight',default=.3,type=float)
    ap.add_argument('--floor',type=float,help='incumbent ranking overlap floor; default min(.9903,goal)')
    ap.add_argument('--rough',default=1e-6,type=float); ap.add_argument('--damping',default=2e-6,type=float); ap.add_argument('--anchor-step',default=.00045,type=float)
    ap.add_argument('--radius',default=1.,type=float); ap.add_argument('--out',type=Path,required=True); a=ap.parse_args()
    if not(0<a.seconds<=5400 and 1<=a.evals<=10000 and 1<=a.iterations<=500 and 1<=a.iq_every<=100 and 0<=a.quotient<=1 and .99<=a.goal<=1 and 0<a.penalty<=200 and
           0<=a.meanweight<=10 and 0<=a.rough<=.01 and 0<=a.damping<=.01 and 0<a.radius<=5 and 0<a.anchor_step<=.01): ap.error('invalid budget/optimizer settings')
    if a.candidate and a.transfer_from: ap.error('use one seed')
    if a.floor is not None and not .99<=a.floor<=a.goal: ap.error('floor must lie in [.99, goal]')
    dir=a.out.resolve()
    if not dir.is_relative_to(OUT.resolve()) or dir.exists(): ap.error('out must be new and under '+str(OUT))
    soft,hard=resource.getrlimit(resource.RLIMIT_AS); lim=min(x for x in (3*1024**3,soft,hard) if x>0); resource.setrlimit(resource.RLIMIT_AS,(lim,hard))
    path=a.candidate or a.transfer_from or ROOT/f'experiments/leakage_retune/screen/pilots/gap{a.gap}.json'; rec=load(path)
    if not a.transfer_from and rec['gap_um']!=a.gap: ap.error('wrong gap for candidate')
    w=rec['waveform']; t=time.monotonic(); run=None; status='COMPLETE'
    def deadline(*_): raise TimeoutError('wall budget')
    signal.signal(signal.SIGALRM,deadline); signal.setitimer(signal.ITIMER_REAL,a.seconds)
    try:
        if a.anchors is not None:
            k=a.anchors
            if not 3<=k<=97: ap.error('invalid anchor count')
            w=seed(w,k)
        else: w=with_zeros(w)
        m=Modulated(a.gap,substeps=a.substeps,ramp_steps=a.ramp_steps,iq_dt=a.iq_dt,knots=a.knots,exact=a.exact)
        run=Search(m,dir,goal=a.goal,floor=a.floor,penalty=a.penalty,meanweight=a.meanweight,rough=a.rough,seconds=a.seconds,evals=a.evals,
                   meta={**{k:str(v) if isinstance(v,Path) else v for k,v in vars(a).items()},'seed_digest':digest(path)})
        if a.action=='train': run.fit(w,a.iterations,iq=a.iq,iq_every=a.iq_every,anchor_step=a.anchor_step,radius=a.radius,damping=a.damping,track=a.phase_track,edges=a.edges,conic=a.conic,quotient=a.quotient)
        else:
            _,v=run.trial(w,'freeze'); W,M=v[:2]; np.savez_compressed(dir/'endpoint.npz',W=W,M=M,embedding=m.m.embed)
            if a.action=='benchmark':
                from ..screen.compare import compare
                plain=deepcopy(w)
                for p in plain['flux']:
                    if np.any(p.pop(FIELD)): raise ValueError('benchmark requires unmodulated reference')
                W1,M1=m.m.propagate(plain); data=dict(map_difference=float(np.linalg.norm(M-M1,2)),states_difference=float(np.linalg.norm(W-W1,2)))
                if plain==baseline(): data['full_anchor']=compare(a.gap,M)
                write(dir/'baseline.json',data)
    except TimeoutError: status='BUDGET_REACHED'
    except BaseException: status='FAILED'; raise
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        if run:
            run.log.close(); info=dict(status=status,wall_seconds=time.monotonic()-t,evals=run.count,best=run.best['screen_metrics'] if run.best else None,
                                peak_RSS_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024)
            write(dir/'summary.json',info); print(info,flush=True)

if __name__=='__main__': main()
