"""Time sampling, Fréchet/filter Jacobian readback, and optional independent lab-IQ crosscheck."""
import sys
sys.dont_write_bytecode=True
from .model import Modulated,FIELD,ROOT,OUT,KEYS,np,load,digest,validate,baseline,with_zeros,metrics,deepcopy
from .train import changed,value,write,compensate,tracked_jac
import argparse
import resource
import signal
import time
from pathlib import Path

def convergence(g,w,subs,out,ref,high=False):
    m=Modulated(g,ramp_steps=256 if high else 128,iq_dt=.25 if high else .5,knots=41 if high else 25)
    write(out/'method.json',dict(model=m.spec,substeps=subs,high=high,audit_sha256=digest(Path(__file__))))
    records=[]; arrays=[]; plain=deepcopy(w); source=None
    if ref:
        for p in plain['flux']:
            if np.any(p.pop(FIELD)): raise ValueError('reference must be unmodulated')
        source=m.m.propagate(plain)
    for i,sub in enumerate(subs):
        for ex in ([False,True] if i==0 else [True]):
            m.sub=sub; m.exact=ex; t=time.monotonic(); W,M,*_=m.endpoint(w); mt=metrics(W,M)
            arrays.append((W,M)); row=dict(substeps=sub,exact_spectral=ex,metrics=mt,seconds=time.monotonic()-t)
            if source is not None:
                row.update(unmodulated_screen_W_error=float(np.linalg.norm(W-source[0],2)),unmodulated_screen_M_error=float(np.linalg.norm(M-source[1],2)))
                if row['unmodulated_screen_M_error']>2e-8: raise ArithmeticError('zero-correction anchor mismatch')
            records.append(row)
    Wf,Mf=arrays[-1]; Qf=np.eye(16)-Mf.conj().T@Mf; ef,vf=np.linalg.eigh(Qf)
    for row,(W,M) in zip(records,arrays):
        Q=np.eye(16)-M.conj().T@M; e,v=np.linalg.eigh(Q)
        row.update(phase_aligned_M_difference_to_finest=float(np.linalg.norm(M*np.exp(-1j*np.angle(np.vdot(Mf,M)))-Mf,2)),
                   leakage_gram_difference_to_finest=float(np.linalg.norm(Q-Qf,2)),witness_overlap_sq=float(abs(np.vdot(vf[:,-1],v[:,-1]))**2))
    if plain==baseline() and ref:
        from ..screen.compare import compare
        write(out/'full_archive.json',compare(g,Mf))
    write(out/'convergence.json',records); np.savez_compressed(out/'finest.npz',W=Wf,M=Mf,embedding=m.m.embed,Q=Qf)
    print(records,flush=True)

def gradient(g,w,out):
    m=Modulated(g,substeps=4); W,M,dW,dM,names=m.endpoint(w,True,iq_controls=True,edges=True); tags=tracked_jac(m,w,dW,dM,names)
    rng=np.random.default_rng(420); vec=rng.standard_normal(len(names))*[{'anchor':.00025,'amplitude':.0001,'ramp_ns':1.2,'phase':.09,'out':.09,'scale':.035,'drag_ns':.8,'detuning_MHz':.6}[k[0]] for k in names]
    for i,n in enumerate(names):
        if n[0] in ('anchor','detuning_MHz','scale'):
            lo,hi={'anchor':(-.015,.015),'detuning_MHz':(-5.,5.),'scale':(.5,1.5)}[n[0]]
            if min(value(w,n)-lo,hi-value(w,n))<=abs(vec[i])*.003: vec[i]=0.
    DW=np.einsum('i,ijk->jk',vec,dW); DM=np.einsum('i,ijk->jk',vec,dM); checks=[]
    for h in (.003,.001,.0003):
        sides=[]
        for s in (-1.,1.):
            test=changed(w,names,s*h*vec); compensate(m,test,tags); sides.append(m.endpoint(test)[:2])
        fdW=(sides[1][0]-sides[0][0])/(2*h); fdM=(sides[1][1]-sides[0][1])/(2*h)
        checks.append(dict(delta=h,W_relative_Fro=float(np.linalg.norm(DW-fdW)/np.linalg.norm(DW)),M_relative_Fro=float(np.linalg.norm(DM-fdM)/np.linalg.norm(DM))))
    write(out/'jacobian.json',checks); print(checks,flush=True)
    if min(q['W_relative_Fro'] for q in checks)>3e-5: raise ArithmeticError('analytic vs FD Jacobian disagreement')

def lab(g,w,K,dt,fluxdt,out):
    # Use a separately written interaction-picture lab-IQ code and its moving
    # local Hamiltonian. Only the new physical hold evaluator lives here.
    other=ROOT/'experiments/leakage_retune/flux_design'; sys.path.insert(0,str(other)); from audit import Pruned
    class Lab(Pruned):
        def flux(self,p,W):
            n=p['node']; a=p['amplitude']; r=p['ramp_ns']; h=p['hold_ns']; c=p[FIELD]; shape=p.get('shape','sin2')
            count=int(np.ceil(r/self.fluxdt)); dr=r/count; flank=[np.eye(len(b),dtype=complex) for b in self.sectors]
            for u in (np.arange(count)+.5)/count:
                f,slope=(np.sin(np.pi*u/2)**2,np.pi/2*np.sin(np.pi*u)) if shape=='sin2' else (u**3*(10-15*u+6*u*u),30*u**2*(1-u)**2)
                H=self.H(n,a*f,a/r*slope)
                for j,b in enumerate(self.sectors):
                    e,v=np.linalg.eigh(H[np.ix_(b,b)]); flank[j]=v@(np.exp(-2j*np.pi*dr*e)[:,None]*(v.conj().T@flank[j]))
            Y=self.Q@W
            for b,R in zip(self.sectors,flank): Y[b]=R@Y[b]
            interval=h/(len(c)-1); S=max(1,int(np.ceil(interval/self.fluxdt))); dh=interval/S
            for ca,cb in zip(c,c[1:]):
                for v0 in (np.arange(S)+.5)/S:
                    amp=a+ca+(cb-ca)*(1-np.cos(np.pi*v0))/2; slope=(cb-ca)*np.pi*np.sin(np.pi*v0)/(2*interval)
                    H=self.H(n,amp,slope)
                    for b in self.sectors:
                        e,v=np.linalg.eigh(H[np.ix_(b,b)]); Y[b]=v@(np.exp(-2j*np.pi*dh*e)[:,None]*(v.conj().T@Y[b]))
            for b,R in zip(self.sectors,flank): Y[b]=R.T@Y[b]
            return self.Q.T@Y
    t=time.monotonic(); m=Lab(g,K,dt,fluxdt); stats,M=m.evolve(w)
    np.save(out/'map.npy',M,allow_pickle=False); write(out/'lab.json',dict(gap_um=g,K=K,dt_iq_ns=dt,max_dt_flux_ns=fluxdt,
              seconds=time.monotonic()-t,model='independent pruned moving local basis with connection and lab IQ; not full tensor',
              sources={n:digest(other/n) for n in ('audit.py','fixed.py','scatter.py')},implementation_sha256=digest(Path(__file__)),diagnostics=stats))
    print({k:stats[k] for k in KEYS},flush=True)
    if stats['isometry_defect']>1e-7: raise ArithmeticError('lab norm defect')

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('action',choices=('convergence','baseline','gradient','lab'))
    ap.add_argument('--gap',required=True,type=int,choices=(80,100,120,160)); ap.add_argument('--candidate',type=Path); ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--substeps',nargs='+',type=int,default=[4,8,16]); ap.add_argument('--high',action='store_true'); ap.add_argument('--K',type=int,choices=(5,6,7,8),default=6)
    ap.add_argument('--dt',type=float,default=.04); ap.add_argument('--fluxdt',type=float,default=.25); ap.add_argument('--seconds',type=int,default=600)
    a=ap.parse_args(); out=a.out.resolve()
    if not out.is_relative_to(OUT.resolve()) or not 0<a.seconds<=5400 or not .0125<=a.dt<=.06 or not .05<=a.fluxdt<=.6 or not all(1<=n<=64 for n in a.substeps): ap.error('outside budget')
    soft,hard=resource.getrlimit(resource.RLIMIT_AS); cap=min(x for x in (3*1024**3,soft,hard) if x>0); resource.setrlimit(resource.RLIMIT_AS,(cap,hard)); signal.alarm(a.seconds)
    w=baseline()
    if a.candidate:
        rec=load(a.candidate); assert rec['gap_um']==a.gap; w=rec['waveform']
    if any(FIELD not in p for p in w['flux']): w=with_zeros(w)
    validate(w); out.mkdir(parents=True,exist_ok=False); write(out/'input.json',dict(gap_um=a.gap,waveform=w))
    if a.action=='gradient': gradient(a.gap,w,out)
    elif a.action=='lab': lab(a.gap,w,a.K,a.dt,a.fluxdt,out)
    else: convergence(a.gap,w,a.substeps,out,a.action=='baseline',a.high)

if __name__=='__main__': main()
