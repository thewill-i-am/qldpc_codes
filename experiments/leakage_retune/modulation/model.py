"""Smooth flux holds on the four-island, full-chronology BB8 training screen."""
from ..screen.model import Screen, ROOT, KEYS, TAU, TARGET, BITS, np, check_wave, baseline, digest, load
from ..screen.train import metrics
from scipy.linalg import block_diag
from scipy.fft import dct
from numpy.polynomial.chebyshev import chebder, chebvander
from functools import lru_cache
from pathlib import Path
from copy import deepcopy

OUT=ROOT/'results/leakage_retune/modulation'
HERE=Path(__file__).resolve().parent
FIELD='plateau_correction_Phi0'
LIMIT=.015
_reference=lru_cache(1)(baseline)

def validate(w):
    old={**w,'flux':[{k:v for k,v in p.items() if k!=FIELD} for p in w['flux']]}
    check_wave(old,_reference())
    for p in w['flux']:
        if FIELD not in p: continue
        c=np.asarray(p[FIELD]); a=p['amplitude']
        if (not isinstance(p[FIELD],list) or c.ndim!=1 or c.dtype.kind not in 'fi' or not 3<=len(c)<=97 or
                c[0]!=0 or c[-1]!=0 or not np.isfinite(c).all() or np.max(abs(c))>LIMIT or np.min(c+a)<0 or np.max(c+a)>.3 or p['hold_ns']<=0):
            raise ValueError('invalid plateau_correction_Phi0')

def offsets(c,u):
    """Physical offset and derivative with respect to normalized hold time (0..1)."""
    c=np.asarray(c); x=np.clip(u,0,1)*(len(c)-1); j=np.minimum(x.astype(int),len(c)-2); v=x-j
    return c[j]+(c[j+1]-c[j])*.5*(1-np.cos(np.pi*v)), (c[j+1]-c[j])*.5*np.pi*(len(c)-1)*np.sin(np.pi*v)

def seed(w,n):
    """Add zero offsets, or explicitly resample an existing freeze onto a new grid."""
    w=deepcopy(w); validate(w)
    for p in w['flux']:
        c=p.get(FIELD,[0.,0.,0.])
        if len(c)!=n:
            c=offsets(c,np.linspace(0,1,n))[0].tolist(); c[0]=c[-1]=0.
        p[FIELD]=c
    validate(w); return w

def with_zeros(w,n=33):
    """Make only *absent* constant holds explicit. Never resample a supplied list."""
    w=deepcopy(w)
    for p in w['flux']: p.setdefault(FIELD,[0.]*n)
    validate(w); return w

def exact_gates(sp,flux,dt,deriv):
    E,V=np.linalg.eigh(sp(flux)); VT=V.transpose(0,2,1); k=TAU*dt; ph=np.exp(-1j*k*E)
    gates=(V*ph[:,None,:])@VT
    if not deriv: return gates,None
    dH=VT@sp(flux,1)@V
    # Exact divided difference of exp(-i*k*H), including degenerate levels.
    avg=(E[:,:,None]+E[:,None,:])*.5; diff=(E[:,:,None]-E[:,None,:])*.5
    dd=-1j*k*np.exp(-1j*k*avg)*np.sinc(k/np.pi*diff)
    return gates,V@(dd*dH)@VT

class GateTable:
    """Panel Chebyshev interpolants of step matrices (not eigenvectors).

    Panel boundaries include the C2 Hamiltonian-spline knots. The adjoint is
    taken on the same differentiable interpolant. Exact spectral mode bypasses
    the table for convergence/gradient checks.
    """
    def __init__(self,m,node,A,dt):
        lo=max(0.,A-LIMIT); hi=min(.3,A+LIMIT); mid=m.grid[(m.grid>lo)&(m.grid<hi)]
        cuts=np.r_[lo,mid,hi]; step=min(.008,1.6/(TAU*24*dt)); self.edges=np.r_[lo,np.concatenate([np.linspace(l,r,int(np.ceil((r-l)/step))+1)[1:] for l,r in zip(cuts,cuts[1:])])]
        n=13; t=np.cos(np.pi*(np.arange(n)+.5)/n); self.coeffs=[]; self.n=n
        fs=(self.edges[:-1,None]+self.edges[1:,None])*.5+np.diff(self.edges)[:,None]*.5*t
        for sp in m.flux_splines[node]:
            G=exact_gates(sp,fs.ravel(),dt,False)[0]; b=G.shape[-1]; co=dct(G.reshape(len(fs),n,b*b),type=2,axis=1)/n; co[:,0]*=.5
            deriv=chebder(co,axis=1)*(2/np.diff(self.edges))[:,None,None]
            self.coeffs.append((co,deriv,b))

    def sample(self,j,fs,deriv):
        co,dc,b=self.coeffs[j]; ids=np.clip(np.searchsorted(self.edges,fs,side='right')-1,0,len(co)-1)
        z=2*(fs-self.edges[ids])/np.diff(self.edges)[ids]-1
        G=np.empty((len(fs),b*b),complex); dG=np.empty_like(G) if deriv else None
        for i in np.unique(ids):
            mask=(ids==i); v=chebvander(z[mask],self.n-1).astype(complex); G[mask]=v@co[i]
            if deriv: dG[mask]=v[:,:-1]@dc[i]
        return G.reshape(-1,b,b),dG.reshape(-1,b,b) if deriv else None

class Modulated:
    def __init__(self,gap,*,substeps=4,ramp_steps=128,iq_dt=.5,knots=25,exact=False,local_levels=9):
        if not 1<=substeps<=64: raise ValueError('substeps out of range')
        self.m=Screen(gap,cap=6,ramp_steps=ramp_steps,iq_dt=iq_dt,knots=knots,local_levels=local_levels)
        self.sub=substeps; self.exact=exact
        self.table=lru_cache(2)(lambda node,A,dt: GateTable(self.m,node,A,dt))
        self.ramp=lru_cache(4)(self._ramp); self.ref=baseline()
        self.dramp=lru_cache(4)(self._dramp)
        self.spec={**self.m.spec,'substeps':substeps,'exact_exp':exact,'modulation_model_sha256':digest(Path(__file__))}

    def _ramp(self,node,A,r,shape):
        out=[]; m=self.m
        for e,v in m.spectra(node,A,shape):
            G=(v[:-1]*np.exp(-1j*TAU*r/m.steps*e[:-1])[:,None,:])@v[:-1].transpose(0,2,1)
            U=G[0]
            for g in G[1:]: U=g@U
            out.append(U)
        return out

    def _dramp(self,n,A,r,shape):
        m=self.m; u=(np.arange(m.steps)+.5)/m.steps; z=np.sin(np.pi*u/2)**2 if shape=='sin2' else u**3*(10-15*u+6*u*u)
        out=[]
        for sp,b in zip(m.flux_splines[n],m.blocks):
            G,D=exact_gates(sp,A*z,r/m.steps,True); H=sp(A*z); P=np.eye(b.stop-b.start,dtype=complex); da=0*P; dr=0*P
            for g,d,h,v in zip(G,D,H,z):
                da=g@da+v*d@P; P=g@P; dr=g@dr-1j*TAU/m.steps*(h@P)
            out.append((da,dr))
        return out

    def flux(self,p,W,grad=False,edges=False,adjoint=False):
        m=self.m; n=p['node']; A=p['amplitude']; r=p['ramp_ns']; T=p['hold_ns']; c=np.array(p.get(FIELD,[0.,0.,0.]))
        flank=self.ramp(n,A,r,p.get('shape','sin2')); intervals=len(c)-1; steps=intervals*self.sub; dt=T/steps
        ix=np.repeat(np.arange(intervals),self.sub); pos=(np.arange(self.sub)+.5)/self.sub
        t=np.tile(.5*(1-np.cos(np.pi*pos)),intervals); fs=A+(1-t)*c[ix]+t*c[ix+1]
        table=self.table(n,A,dt) if not self.exact else None
        X=np.empty_like(W); gates=[]; J=np.zeros((len(c),m.dim,16),complex) if grad else None
        E=np.empty((2,*W.shape),complex) if grad and edges else None
        dR=self.dramp(n,A,r,p.get('shape','sin2')) if grad and edges else None
        for j,(b,R,sp) in enumerate(zip(m.blocks,flank,m.flux_splines[n])):
            if grad:
                P=R; Win=W[b]; Y=J[:,b]; sr=np.zeros_like(Win)
            else: Y=(R.conj() if adjoint else R)@W[b]
            starts=range(0,steps,192)
            for first in (reversed(starts) if adjoint else starts):
                sl=slice(first,first+192); vfs=fs[sl]; G,D=(table.sample(j,vfs,grad) if table else exact_gates(sp,vfs,dt,grad))
                if not grad:
                    if adjoint:
                        for g in reversed(G): Y=g.conj().T@Y
                    else:
                        for g in G: Y=g@Y
                    continue
                h=sp(vfs) if edges else None
                # Translate each step derivative to the common input coordinates
                # with the prefix adjoint; accumulate only the two active anchors.
                for l,(g,d,i,v) in enumerate(zip(G,D,ix[sl],t[sl])):
                    V=P@Win; dX=d@V
                    if edges: sr+=(2j*TAU/steps)*(P.conj().T@(h[l]@V))
                    P=g@P; K=P.conj().T@dX
                    Y[i]+=(1-v)*K; Y[i+1]+=v*K
            if grad:
                U=R.T@P; J[:,b]=U@Y; X[b]=U@Win; gates.append(U)
                if edges:
                    # dt_hold/dr = -2/steps. R is the up ramp and R.T the down ramp.
                    init=U@R.conj().T; tmp=P@Win
                    for i,inside in enumerate((J[:,b].sum(axis=0),U@sr)):
                        d=dR[j][i]; E[i,b]=inside+d.T@tmp+init@(d@Win)
            else:
                X[b]=(R.conj().T if adjoint else R.T)@Y
        return X,block_diag(*gates) if grad else None,(np.concatenate([J[1:-1],E]) if edges else J[1:-1]) if grad else None

    def iq(self,p,w,*,Win=None):
        m=self.m; t=p['start_ns']; n=p['node']; f=p['carrier_GHz']+p['detuning_MHz']/1000; T=p['duration_ns']
        frame=sum(a[n] for time,a in w['frames'] if time<=t+1e-10)
        phi=TAU*(p['carrier_GHz']*(t-p['origin_ns'])-p['detuning_MHz']/1000*T/2)+p['phase']+p['phase_offset']-frame
        left=np.exp(-1j*(TAU*f*T+phi)*m.number); right=np.exp(1j*phi*m.number)
        args=(n,f,T,p['angle']*p['scale']/(np.pi*T),p['drag_ns'])
        if Win is not None: return left[:,None]*m._iq_base(*args,initial=right[:,None]*Win)
        return left[:,None]*m.iq_base(*args)*right

    def iq_tangent(self,p,w,Win):
        """Differentiate the calibrated screen's actual drift/kick polynomial.

        Four RHS banks (base, scale, DRAG, centered detuning) share all 160 ticks;
        detuning derivatives include the two absolute-clock rotating-frame factors.
        """
        m=self.m; i=p['node']; n=m.number; t=p['start_ns']; T=p['duration_ns']; sc=p['scale']; dr=p['drag_ns']; df=p['detuning_MHz']/1000; f=p['carrier_GHz']+df
        frame=sum(a[i] for when,a in w['frames'] if when<=t+1e-10)
        phi=TAU*(p['carrier_GHz']*(t-p['origin_ns'])-df*T/2)+p['phase']+p['phase_offset']-frame; dphi=-TAU*T*.0005
        eta=np.exp(1j*phi*n); X=np.zeros((m.dim,4*16),complex); X[:,:16]=eta[:,None]*Win; X[:,48:]=1j*dphi*n[:,None]*X[:,:16]
        N=int(np.ceil(T/m.dt)); dt=T/N; E=m.idle_e-f*n; bs=m.bs[i]; I,S,S2,S3,S4,S5,S6=m.powers[i]; strength=p['angle']*sc/(np.pi*T)
        for j in range(N):
            u=(j+.5)/N; g=np.sin(np.pi*u)**2; deriv=np.pi/T*np.sin(TAU*u); shape=g+1j*dr*deriv; z=strength*shape/2; zz=abs(z)**2
            dd=1j*deriv/shape; b=-TAU*dt*abs(z); b2=b*b; ph=np.exp(1j*n*np.angle(z)); h=np.exp(-1j*np.pi*dt*(E+zz/(2*f)*bs))
            l=h*ph; r=h*ph.conj(); hs=-1j*np.pi*dt*(zz/(sc*f))*bs; hd=-1j*np.pi*dt*(zz/f*dd.real)*bs; hf=1j*np.pi*dt*(n+zz/(2*f*f)*bs)*.001
            base=X[:,:16]; X[:,16:32]+=hs[:,None]*base; X[:,32:48]+=(hd-1j*n*dd.imag)[:,None]*base; X[:,48:]+=hf[:,None]*base
            X*=r[:,None]; dG=(-2*b*(S2-b2*(2*S4-3*b2*S6)))+1j*(S-b2*(3*S3-5*b2*S5)); Y=dG@X[:,:16]
            G=(I-b2*(S2-b2*(S4-b2*S6)))+1j*b*(S-b2*(S3-b2*S5)); X=G@X; X[:,16:32]+=(b/sc)*Y; X[:,32:48]+=(b*dd.real)*Y
            X*=l[:,None]; base=X[:,:16]; X[:,16:32]+=hs[:,None]*base; X[:,32:48]+=(hd+1j*n*dd.imag)[:,None]*base; X[:,48:]+=hf[:,None]*base
        X[:,48:]+=-1j*(TAU*T*.001+dphi)*n[:,None]*X[:,:16]; X*=np.exp(-1j*(TAU*f*T+phi)*n)[:,None]
        return X[:,:16],[X[:,j:j+16] for j in (16,32,48)]

    def phase_tag(self,p,grad=False,edges=False):
        """Local singleton phase coordinates for *explicit* frame updates only."""
        m=self.m; n=p['node']; A=p['amplitude']; c=np.array(p.get(FIELD,[0.,0.,0.])); count=(len(c)-1)*self.sub; dt=p['hold_ns']/count
        ix=np.arange(count)//self.sub; v=.5*(1-np.cos(np.pi*((np.arange(count)%self.sub)+.5)/self.sub)); fs=A+(1-v)*c[ix]+v*c[ix+1]
        flank=self.ramp(n,A,p['ramp_ns'],p.get('shape','sin2'))
        dramp=self.dramp(n,A,p['ramp_ns'],p.get('shape','sin2')) if edges else None
        phases=[]; jac=[]
        for j,ids in enumerate(([0],[1<<(3-n),1<<(2-n)])):
            V=m.embed[m.blocks[j],:][:,ids]; R=flank[j]; P=R; Z=np.zeros((len(c),*V.shape),complex)
            G,D=exact_gates(m.flux_splines[n][j],fs,dt,grad); sr=np.zeros_like(V,dtype=complex); h=m.flux_splines[n][j](fs) if edges else None
            for k,g in enumerate(G):
                P1=g@P
                if grad:
                    kx=P1.conj().T@(D[k]@(P@V)); Z[ix[k]]+=(1-v[k])*kx; Z[ix[k]+1]+=v[k]*kx
                    if edges: sr+=(2j*TAU/count)*P.conj().T@(h[k]@(P@V))
                P=P1
            Y=V.T@R.T@P; z=(Y@V).diagonal(); phases.extend(np.angle(z))
            if np.min(abs(z))<.1: raise ArithmeticError('singular singleton phase coordinate; omit --phase-track')
            if grad:
                arr=(Y@Z[1:-1]).diagonal(axis1=1,axis2=2)
                if edges:
                    parts=[]
                    for k,inner in enumerate((Z.sum(axis=0),sr)):
                        d=dramp[j][k]; parts.append((Y@inner+V.T@d.T@(P@V)+Y@R.conj().T@(d@V)).diagonal())
                    arr=np.concatenate([arr,parts])
                jac.extend(np.imag(arr/z[None,:]).T)
        return np.array(phases[1:])-phases[0],np.array(jac)[1:]-jac[0][None,:] if grad else None

    def endpoint(self,w,grad=False,iq_controls=False,direct=(),edges=False):
        """Return W, framed M, derivative arrays, and parameter labels. No phase fit."""
        # Reuse the reference already loaded at setup; check optional field separately.
        m=self.m; validate(w); W=m.embed.astype(complex); now=w['start_ns']; ops=[]; num=m.number
        pulses=sorted([(p['start_ns'],typ,j,p) for typ in ('microwave','flux') for j,p in enumerate(w[typ])]); names=[]
        for t,typ,j,p in pulses:
            if t-now>1e-10:
                phase=np.exp(-1j*TAU*(t-now)*m.idle_e); W*=phase[:,None]
                if grad: ops.append((np.diag(phase),[]))
            part=[]
            if typ=='microwave':
                if j in direct and not grad: W=self.iq(p,w,Win=W)
                else:
                    U=self.iq(p,w); old=W; W=U@W
                    if grad:
                        part.append(1j*(U@(num[:,None]*old)-num[:,None]*W)); names.append(('phase',j))
                        if iq_controls:
                            Y,tang=self.iq_tangent(p,w,old)
                            if np.linalg.norm(Y-W)>1e-9: raise ArithmeticError('IQ tangent primal differs from cached segment')
                            part.extend(tang); names.extend((key,j) for key in ('scale','drag_ns','detuning_MHz'))
                now=t+p['duration_ns']
            else:
                W,U,J=self.flux(p,W,grad,edges)
                if grad:
                    part.extend(J); names.extend(('anchor',j,k) for k in range(1,len(p.get(FIELD,[0.,0.,0.]))-1))
                    if edges: names.extend([('amplitude',j),('ramp_ns',j)])
                now=t+2*p['ramp_ns']+p['hold_ns']
            if grad: ops.append((U,part))
        idle=np.exp(-1j*TAU*(w['end_ns']-now)*m.idle_e); W*=idle[:,None]
        offs=np.sum([r[1] for r in w['frames']],axis=0)+w['output_calibration_angles_rad']
        demod=np.exp(1j*(BITS@(TAU*w['physical_duration_ns']*np.array(m.freq)-offs)))
        M=demod[:,None]*(m.embed.T@W)
        if not grad: return W,M,None,None,[]
        suffix=np.diag(idle); stack=[]
        for U,part in reversed(ops):
            if len(part): stack.append(suffix@np.array(part))
            suffix=suffix@U
        dW=np.concatenate(stack[::-1]); dM=demod[None,:,None]*(m.embed.T@dW)
        dW=np.concatenate([dW,np.zeros((4,*W.shape),complex)]); dM=np.concatenate([dM,-1j*BITS.T[:,:,None]*M]); names.extend(('out',j) for j in range(4))
        return W,M,dW,dM,names

    def evaluate(self,w):
        W,M,*_=self.endpoint(w); return metrics(W,M)
