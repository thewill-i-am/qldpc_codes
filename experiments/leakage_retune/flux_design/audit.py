"""Independent pruned four-mode replay. Real lab IQ, no exchange/drive RWA.

Projection onto total instantaneous isolated-mode excitation <=K, NOT a
full tensor simulation. Includes time derivative of the moving local basis.
"""
from scatter import *
from fixed import breakdown, metrics
from scipy.sparse import csr_matrix
from scipy.integrate import DOP853
from qldpc_study.pulse_calibration import IQPulse

class Pruned:
    def __init__(self,gap,K,dt,fluxdt):
        self.s,_=model(gap);self.nom,_=model(100);self.dt=dt;self.fluxdt=fluxdt
        self.st=np.array([s for s in itertools.product(range(K+1),repeat=4) if sum(s)<=K]);D=len(self.st)
        self.idx=np.arange(D);self.sectors=[np.where(self.st.sum(axis=1)%2==p)[0] for p in (0,1)]
        self.links={}
        for axes in [(i,) for i in range(4)]+list(itertools.combinations(range(4),2)):
            rest=[i for i in range(4) if i not in axes]
            a,b=np.where(np.triu((self.st[:,None,rest]==self.st[None,:,rest]).all(axis=2),1))
            self.links[axes]=(a,b)
        H=self.H(0,0,0).real;self.E,self.Q=np.linalg.eigh(H)
        loc=[np.where((self.st==b).all(axis=1))[0][0] for b in BITS];_,j=linear_sum_assignment(-self.Q[loc]**2)
        self.V=self.Q[:,j]*np.sign(self.Q[loc,j]);assert min(abs(self.V[loc,range(16)]))>.7
        self.Vd=self.Q.T@self.V;self.drive={};self.cache={};self.f=np.array([m.energies[1] for m in self.nom.modes])
        for i in (1,3):
            a,b=self.links[(i,)];q=np.zeros_like(H);q[a,b]=q[b,a]=self.s.modes[i].charge[self.st[a,i],self.st[b,i]]/self.nom.modes[i].charge[0,1]
            q=self.Q.T@q@self.Q;q[abs(q)<1e-12]=0;self.drive[i]=csr_matrix(q)

    def H(self,node,amp,slope):
        s=self.st;m=self.s.modes[node];e,v=np.linalg.eigh(m.matrix(amp));v*=np.sign(np.diag(v));q=[m.charge for m in self.s.modes];q[node]=v.T@q[node]@v
        H=np.diag(sum((e-e[0] if k==node else mode.energies)[s[:,k]] for k,mode in enumerate(self.s.modes))).astype(complex)
        for i,j in itertools.combinations(range(4),2):
            a,b=self.links[i,j];x=self.s.couplings_GHz[i,j]*q[i][s[a,i],s[b,i]]*q[j][s[a,j],s[b,j]];H[a,b]+=x;H[b,a]+=x
        if slope:
            dh=v.T@m.cosine@v*(m.EJ_GHz*np.pi*np.sin(np.pi*amp)*slope);ed=e[None,:]-e[:,None];np.fill_diagonal(ed,1.)
            connection=-1j/(2*np.pi)*dh/ed;a,b=self.links[(node,)];x=connection[s[a,node],s[b,node]];H[a,b]+=x;H[b,a]+=x.conj()
        return H

    def flux(self,p,W):
        key=json.dumps(p,sort_keys=True)
        if key not in self.cache:
            i=p['node'];a=p['amplitude'];r=p['ramp_ns'];h=p['hold_ns'];s=p.get('shape','sin2');n=int(np.ceil(r/self.fluxdt));dt=r/n
            X=[np.eye(len(b),dtype=complex) for b in self.sectors]
            for u in (np.arange(n)+.5)/n:
                df=np.pi/2*np.sin(np.pi*u) if s=='sin2' else 30*u*u*(1-u)**2
                H=self.H(i,a*edge(u,s),a/r*df)
                for k,b in enumerate(self.sectors):
                    e,v=np.linalg.eigh(H[np.ix_(b,b)]);X[k]=v@(np.exp(-2j*np.pi*dt*e)[:,None]*(v.conj().T@X[k]))
            H=self.H(i,a,0);U=np.zeros_like(H)
            for b,x in zip(self.sectors,X):
                e,v=np.linalg.eigh(H[np.ix_(b,b)].real);y=v.T@x
                U[np.ix_(b,b)]=y.T@(np.exp(-2j*np.pi*h*e)[:,None]*y)
            self.cache[key]=self.Q.T@U@self.Q
        return self.cache[key]@W

    def mw(self,p,offset,W):
        # Fixed-step eighth-order Dormand-Prince in interaction picture of pruned idle H.
        # No fast free precession integrated numerically; do resolve real carrier.
        q=self.drive[p.node];n=int(np.ceil(p.duration_ns/self.dt));dt=p.duration_ns/n
        t=(np.arange(n)[:,None]+DOP853.C)*dt;u=np.exp(-2j*np.pi*t[:,:,None]*self.E)
        gdt=-2j*np.pi*dt*np.array([p.value(p.start_ns+z,offset) for z in t.ravel()]).reshape(t.shape);uc=gdt[:,:,None]*u.conj()
        A=[[(k,v) for k,v in enumerate(row) if v] for row in DOP853.A];B=[(k,v) for k,v in enumerate(DOP853.B) if v]
        for i in range(n):
            K=[]
            for j,row in enumerate(A):
                Y=W+sum(v*K[k] for k,v in row) if row else W
                K.append(uc[i,j,:,None]*(q@(u[i,j,:,None]*Y)))
            W=W+sum(v*K[k] for k,v in B)
        return np.exp(-2j*np.pi*p.duration_ns*self.E)[:,None]*W

    def evolve(self,w):
        W=self.Vd.copy();ofs=np.zeros(4);last=w['start_ns'];frames=iter(w['frames']);f=next(frames,None);trace=[]
        for p in sorted([*w['flux'],*w['microwave']],key=lambda x:x['start_ns']):
            t=p['start_ns'];W=np.exp(-2j*np.pi*(t-last)*self.E)[:,None]*W
            while f and f[0]<=t+1e-11:ofs+=f[1];f=next(frames,None)
            if 'ramp_ns' in p:W=self.flux(p,W);last=t+param(p)
            else:W=self.mw(IQPulse(**p),ofs[p['node']],W);last=t+p['duration_ns']
            m=metrics(self.Vd.T@W);trace.append(dict(end_ns=last,mean=m['average_final_leakage'],worst=m['worst_final_leakage']))
        W=np.exp(-2j*np.pi*(w['end_ns']-last)*self.E)[:,None]*W
        while f:ofs+=f[1];f=next(frames,None)
        ofs+=w['output_calibration_angles_rad'];M=np.exp(1j*BITS@(2*np.pi*w['physical_duration_ns']*self.f-ofs))[:,None]*(self.Vd.T@W)
        d=breakdown(self.Q@W,self.V,M,self.st);d['isometry_defect']=float(np.linalg.norm(W.conj().T@W-np.eye(16),2));d['trace']=trace
        return d,M

def main():
    p=argparse.ArgumentParser();p.add_argument('--gaps',type=int,nargs='+',default=[80,100,120,160]);p.add_argument('--names',nargs='+',default=['fixed','warm_start']);p.add_argument('--K',type=int,default=5);p.add_argument('--dt',type=float,default=.04);p.add_argument('--fluxdt',type=float,default=.4);args=p.parse_args()
    for gap in args.gaps:
        sim=Pruned(gap,args.K,args.dt,args.fluxdt)
        for name in args.names:
            w=waveform() if name=='fixed' else load(OUT/f'{name}_{gap}.json')['waveform'];d,M=sim.evolve(w)
            out=f'audit_{name}_{gap}_K{args.K}_mw{args.dt}_edge{args.fluxdt}.json';dump(out,dict(gap_um=gap,K=args.K,
                model='four-mode moving total-excitation cutoff surrogate, lab IQ, all charge-charge couplings',dimension=len(sim.E),
                waveform_sha256=hashlib.sha256(json.dumps(w,sort_keys=True,separators=(',',':')).encode()).hexdigest(),
                max_mw_step_ns=args.dt,max_edge_step_ns=args.fluxdt,metrics=d,map_real=M.real.tolist(),map_imag=M.imag.tolist()));print(out,metrics(M),flush=True)
if __name__=='__main__':main()
