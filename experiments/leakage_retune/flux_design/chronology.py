"""Carry amplitudes through eight IQ pulses, two CZs and idles in the exchange/RWA model."""
from scatter import *
from fixed import breakdown, metrics, TARGET
from scipy.linalg import block_diag
from scipy.integrate import solve_ivp
from scipy.sparse import csr_matrix
from qldpc_study.pulse_calibration import IQPulse

class Replay:
    def __init__(self,gap,K=5,n=192):
        self.s,_=model(gap);self.nom,_=model(100);self.n=n
        self.sc={i:Scatter(self.s,i,maxN=K) for i in (0,2)};sc=self.sc[0];self.blocks=sc.blocks
        self.states=np.concatenate([b[0] for b in sc.blocks]);self.N=self.states.sum(axis=1)
        h0=block_diag(*(x[0] for x in sc.H([0.])))
        self.E,self.Q=np.linalg.eigh(h0); self.Nd=np.rint(self.N@(self.Q**2))
        self.V=np.zeros((len(self.N),16));start=0
        for b,v in zip(sc.blocks,sc.idle):
            self.V[start:start+len(v),b[1]]=v;start+=len(v)
        self.Vd=self.Q.T@self.V
        self.f=np.array([m.energies[1] for m in self.nom.modes]); self.bound={};self.drives={}

    def flux(self,p):
        key=json.dumps(p,sort_keys=True)
        if key not in self.bound:
            a,r,h=p['amplitude'],p['ramp_ns'],p['hold_ns'];sc=self.sc[p['node']]
            amps=a*np.r_[edge((np.arange(self.n)+.5)/self.n,p.get('shape','sin2')),1.];blocks=[]
            for H in sc.H(amps):
                e,q=np.linalg.eigh(H);qt=q.transpose(0,2,1); X=qt[0]
                for S,f in zip(qt[1:]@q[:-1],np.exp((-2j*np.pi*r/self.n)*e[:-1])):X=S@(f[:,None]*X)
                blocks.append(X.T@(np.exp(-2j*np.pi*h*e[-1])[:,None]*X))
            self.bound[key]=self.Q.T@block_diag(*blocks)@self.Q
        return self.bound[key]

    def mw(self,p,offset):
        # R(t)=exp(+2πif N(t-t0)). In this frame a raising transition
        # has coefficient (g+i*drag*g') exp(-i*phase(t0))/2. The common
        # phase is a total-N conjugation, so the expensive kernel is reusable.
        key=(p.node,p.duration_ns,p.angle,p.scale,p.carrier_GHz,p.drag_ns,p.detuning_MHz)
        f=p.carrier_GHz+p.detuning_MHz/1000;T=p.duration_ns
        if key not in self.drives:
            s=self.states;i=p.node
            ii,jj=np.where((s[:,None,:]==s[None,:,:]+np.eye(4,dtype=int)[i]).all(axis=-1))
            q=np.zeros((len(s),len(s)));q[ii,jj]=self.s.modes[i].charge[s[ii,i],s[jj,i]]/self.nom.modes[i].charge[0,1]
            A=self.Q.T@q@self.Q;A[abs(A)<1e-12]=0;A=csr_matrix(A);B=A.T.tocsr()
            E=self.E-f*self.Nd;k=p.scale*p.angle/(4*np.pi*p.area());N=len(s)
            def rhs(t,y):
                g,d=p.shape(p.start_ns+t);z=k*(g+1j*p.drag_ns*d);u=np.exp(-2j*np.pi*t*E)
                x=u[:,None]*y.reshape(N,N)
                return ((-2j*np.pi*u.conj()[:,None])*(z*(A@x)+z.conjugate()*(B@x))).ravel()
            sol=solve_ivp(rhs,(0,T),np.eye(N,dtype=complex).ravel(),method='DOP853',rtol=2e-8,atol=2e-10,t_eval=[T]);assert sol.success
            self.drives[key]=np.exp(-2j*np.pi*self.E*T)[:,None]*sol.y[:,-1].reshape(N,N)
        phi=2*np.pi*p.carrier_GHz*(p.start_ns-p.origin_ns)-2*np.pi*p.detuning_MHz/1000*T/2+p.phase+p.phase_offset-offset
        u=np.exp(-1j*self.Nd*phi);return u[:,None]*self.drives[key]*u.conj()

    def evolve(self,w):
        W=self.Vd.copy();ofs=np.zeros(4);last=w['start_ns']
        pulses=sorted([*w['flux'],*w['microwave']],key=lambda p:p['start_ns']);frames=iter(w['frames']);event=next(frames,None)
        for p in pulses:
            t=p['start_ns'];assert t>=last-1e-11
            while event and event[0]<=t+1e-11:ofs+=event[1];event=next(frames,None)
            W=np.exp(-2j*np.pi*self.E*(t-last))[:,None]*W
            if 'hold_ns' in p: W=self.flux(p)@W;last=t+param(p)
            else: W=self.mw(IQPulse(**p),ofs[p['node']])@W;last=t+p['duration_ns']
        W=np.exp(-2j*np.pi*self.E*(w['end_ns']-last))[:,None]*W
        while event:ofs+=event[1];event=next(frames,None)
        ofs+=w['output_calibration_angles_rad'];phase=np.exp(1j*BITS@(2*np.pi*w['physical_duration_ns']*self.f-ofs))
        return phase[:,None]*(self.Vd.T@W),self.Q@W

def fit(M):
    d=(M*TARGET).sum(axis=1);angles=np.zeros(4)
    for _ in range(12):
        for j in range(4):
            b=BITS[:,j]>0;dx=np.angle(d[b].sum()*d[~b].sum().conj());angles[j]+=dx;d[b]*=np.exp(-1j*dx)
    return np.angle(np.exp(1j*angles))

def extra(sc,p):
    # Resolve the short second-CZ edge fringes (spectator X0/X1 crossing).
    T=param(p); rows=[]
    for shape in ('sin2','quintic'):
        for d in np.arange(-12.,9.01,.1):
            a=brentq(lambda x:sc.detune(x)-d,.17,.25);rs=np.arange(10.,61.,.5)
            m=sc.metrics(sc.maps(a,rs,T,shape,40));i=np.argmin(m[:,0]);rows.append((m[i,0],d,rs[i],shape,a))
    keep=[]
    for _,d,r,s,a in sorted(rows):
        if any(abs(d-dd)<1 and abs(r-rr)<6 and s==ss for dd,rr,ss in keep):continue
        keep.append((d,r,s))
        if len(keep)==5:break
    best=[]
    for d,r,s in keep:
        scan=[]
        for dd in d+np.arange(-.15,.151,.025):
            a=brentq(lambda x:sc.detune(x)-dd,.17,.25);rs=r+np.arange(-1.,1.01,.2)
            m=sc.metrics(sc.maps(a,rs,T,s,144));i=np.argmin(m[:,0]);scan.append((m[i,0],a,float(rs[i])))
        _,a,r=min(scan); best.append(dict(node=2,start_ns=p['start_ns'],amplitude=a,ramp_ns=r,hold_ns=T-2*r,**({'shape':s} if s!='sin2' else {})))
    return best

def select(gap):
    sim=Replay(gap);w0=waveform();base,W0=sim.evolve(w0);s=load(OUT/f'search_{gap}.json');sets=[];ofs={}
    for k,slot in enumerate(s['slots']):
        p0=w0['flux'][k];n=p0['node'];T=param(p0);sc=Scatter(sim.s,n);ref=Scatter(sim.nom,n)
        old=single_angles(ref.maps(p0['amplitude'],[20],T,'sin2',384)[0]);lst=[]
        for p in [p0]+[f['pulse'] for f in slot['finalists']]+(extra(sc,p0) if k else []):
            m=sc.maps(p['amplitude'],[p['ramp_ns']],T,p.get('shape','sin2'),384)[0]
            err=signed_pi(phases(m[None],n))[0]; lst.append(dict(pulse=p,local_20_minus_11_MHz=sc.detune(p['amplitude']),
                signed_pi_error_rad_by_spectator=err.tolist(),cz_surrogate_metrics=sc.metrics(m[None])[0].tolist()))
            ofs[json.dumps(p,sort_keys=True)]=np.angle(np.exp(1j*(single_angles(m)-old)))
        sets.append(lst)
    rows=[];best=None
    for i,j in itertools.product(range(len(sets[0])),range(len(sets[1]))):
        w=deepcopy(w0);w['flux']=[sets[0][i]['pulse'],sets[1][j]['pulse']]
        for k,p in enumerate(w['flux']):w['frames'][2*k][1]=(w['frames'][2*k][1]+ofs[json.dumps(p,sort_keys=True)]).tolist()
        M,W=sim.evolve(w);angle=fit(M);Mf=np.exp(-1j*(BITS@angle))[:,None]*M
        met=metrics(Mf);L=met['worst_final_leakage'];loss=1-met['average_target_overlap'];avg=met['average_final_leakage']
        # Reward return AND trace overlap with both archived CNOTs, not survival of identity.
        score=L+avg+loss+2*max(loss-.01,0)
        rows.append(dict(slot_indices=[i,j],score=score,**met,overlap_before_output_Z=metrics(M)['average_target_overlap'],output_delta_rad=angle.tolist()))
        if best is None or score<best[0]:
            w['output_calibration_angles_rad']=(w['output_calibration_angles_rad']+angle).tolist()
            best=(score,w,len(rows)-1,breakdown(W,sim.V,Mf,sim.states))
    _,w,index,diag=best
    check,W=sim.evolve(w);assert abs(metrics(check)['average_target_overlap']-diag['average_target_overlap'])<1e-10
    dump(f'selected_{gap}.json',dict(gap_um=gap,waveform=w));dump(f'chronology_{gap}.json',dict(gap_um=gap,
        model='number-conserving exchange/drive-RWA entire motif surrogate, N<=5; unrenormalized',archive=metrics(base),
        selected=rows[index],selected_diagnostics=diag,slots=sets,combinations=rows))
    print(gap,'fixed',metrics(base),'selected',rows[index],flush=True)

if __name__=='__main__':
    for g in (map(int,sys.argv[1:]) if len(sys.argv)>1 else [80,100,120,160]):select(g)
