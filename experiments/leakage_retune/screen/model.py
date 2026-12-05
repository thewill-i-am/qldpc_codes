"""Low-excitation four-island coherent endpoint screen for the serialized BB8 motif."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.dont_write_bytecode = True
for _v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS', 'BLIS_NUM_THREADS'):
    os.environ[_v] = '1'
sys.path.insert(0, str(ROOT / 'src'))

from functools import lru_cache
from itertools import product, combinations
import hashlib
import json
import numpy as np
from scipy.linalg import eigh, svd
from scipy.interpolate import CubicSpline
from scipy.sparse import csr_matrix
from qldpc_study.hamiltonian import TransmonSystem
from qldpc_study.dynamics import logical_cnot, map_metrics

ML = ROOT/'docs/experiments/ML_2026-11-09_coherent-memory-loop'
EM = ROOT/'docs/experiments/E9S_2026-11-27_spacing-em'
RESULTS = ROOT/'results/leakage_retune/screen'
NOMINAL = ROOT/'data/em/bb8_glass_h2_p3_final.json'
BITS = np.array(list(product(range(2), repeat=4)))
TARGET = logical_cnot(4,2,3) @ logical_cnot(4,0,1)
KEYS = ('average_target_overlap','average_final_leakage','worst_final_leakage')
TAU = 2*np.pi

def load(path):
    return json.loads(Path(path).read_bytes())

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def anchor_path():
    return ML/load(ML/'selected_reference.json')['finest_results']['full']

def baseline():
    best = load(anchor_path())['best']
    w = {k:best[k] for k in ('events','microwave','flux','frames','physical_duration_ns','output_calibration_angles_rad')}
    return dict(start_ns=w['events'][0]['start_ns'], end_ns=w['events'][-1]['end_ns'], **w)

def reference(gap):
    if gap == 100:
        path = anchor_path(); m = load(path)['best']['cycles'][0]['metrics']
    else:
        parent = 'E9S_2026-11-30_d160' if gap == 160 else 'E9S_2026-11-29_q2-intake/lecture-data'
        path = ROOT/'docs/experiments'/parent/f'd{gap}-three-role-exact-diagnostic.json'
        m = load(path)['gates']['full/basis']['metrics']
    return str(path.relative_to(ROOT)), {k:m[k] for k in KEYS}

def matrix_path(gap):
    if gap not in (80,100,120,160): raise ValueError('unregistered gap')
    return NOMINAL if gap == 100 else EM/f'd{gap}/dan_{gap}.json'

def labels(n):
    return [(a,b,c,n-a-b-c) for a in range(n+1) for b in range(n-a+1) for c in range(n-a-b+1)]

def check_wave(w, ref):
    for key in ('start_ns','end_ns','physical_duration_ns','events'):
        if w[key] != ref[key]: raise ValueError(f'changed {key}')
    frames = np.asarray([row[1] for row in w['frames']] + [w['output_calibration_angles_rad']])
    if ([r[0] for r in w['frames']] != [r[0] for r in ref['frames']] or
            frames.shape != (5,4) or not np.isfinite(frames).all()): raise ValueError('invalid frames')
    for typ in ('flux','microwave'):
        if len(w[typ]) != len(ref[typ]): raise ValueError('changed schedule')
        for p,q in zip(w[typ],ref[typ]):
            if set(p) - ({'shape'} if typ=='flux' else set()) != set(q): raise ValueError('unexpected fields')
            if any(p[k]!=q[k] for k in ('start_ns','node')): raise ValueError('changed slot')
            if not all(np.isfinite(float(v)) for k,v in p.items() if k not in ('shape','envelope')): raise ValueError('nonfinite pulse')
            if typ=='flux':
                if not (0<=p['amplitude']<=.3 and p['ramp_ns']>0 and p['hold_ns']>=0 and
                        abs(2*(p['ramp_ns']-q['ramp_ns'])+p['hold_ns']-q['hold_ns'])<=1e-12 and
                        p.get('shape','sin2') in ('sin2','quintic')): raise ValueError('invalid CZ')
            elif (any(p[k]!=q[k] for k in ('envelope','angle','phase','carrier_GHz','origin_ns','duration_ns')) or
                  not .5<=p['scale']<=1.5 or not -5<=p['detuning_MHz']<=5): raise ValueError('invalid IQ')

class Screen:
    """Cached segment operators on a shared *four*-mode Hilbert space.

    cap=5 retains all product labels up to total excitation 5 (126 states).
    cap+2 virtual shell used for canonical block downfolding in local flux basis.
    """
    def __init__(self, gap_um, cap=6, ramp_steps=32, iq_dt=.5, knots=25, local_levels=9):
        if cap not in (4,5,6) or not 8<=ramp_steps<=256 or not .1<=iq_dt<=2 or not 12<=knots<=100:
            raise ValueError('outside supported screen budget')
        self.gap, self.cap, self.steps, self.dt = gap_um, cap, ramp_steps, iq_dt
        path = matrix_path(gap_um)
        if local_levels not in (9,10,11): raise ValueError('unsupported local basis')
        self.spec = dict(gap_um=gap_um, cap=cap, ramp_steps=ramp_steps, iq_dt=iq_dt, knots=knots,
                         local_levels=local_levels, matrix_path=str(path.relative_to(ROOT)),matrix_sha256=digest(path),
                         anchor_sha256=digest(anchor_path()),model_sha256=digest(Path(__file__)))
        c = load(path); assert c['terminal_order']==['X0','D4','X1','D5']
        self.system = TransmonSystem(c['C_F'],[24,18,25,19],local_levels,22)
        nom = TransmonSystem(load(NOMINAL)['C_F'],[24,18,25,19],local_levels,22)
        self.n01 = [m.charge[0,1] for m in nom.modes]; self.freq = [m.energies[1] for m in nom.modes]
        self.ref = baseline()
        self.labels = np.array(sum((labels(n) for n in range(cap+3)),[]))
        L = self.labels; N = L.sum(axis=1)
        self.blocks = [slice(np.where(N==n)[0][0],np.where(N==n)[0][-1]+1) for n in range(cap+1)]
        self.dim = self.blocks[-1].stop; self.number = N[:self.dim]; self.I = np.eye(self.dim)
        self.edges = {}
        for pair in [*combinations(range(4),2), (1,), (3,)]:
            r,s = np.where(np.all(L[:,None,[i for i in range(4) if i not in pair]] ==
                                  L[None,:,[i for i in range(4) if i not in pair]],axis=-1))
            self.edges[pair] = (r,s,[(L[r,i],L[s,i]) for i in pair])
        self.grid = np.linspace(0,.3,knots)
        h, S = self._effective(0,0,True)
        self.idle_e = np.concatenate([np.linalg.eigvalsh(b) for b in h]); self.V=[]
        for b in h: self.V.append(np.linalg.eigh(b)[1])
        # Map the physical dressed states to the signed idle dressed eigenbasis.
        Vbig = np.column_stack([s @ v for s,v in zip(S,self.V)])
        cols = [np.flatnonzero((L==bit).all(axis=1))[0] for bit in BITS]
        ids = np.abs(Vbig[cols]).argmax(axis=1); weights=Vbig[cols,ids]
        if min(weights**2)<.5 or len(set(ids))!=16: raise ArithmeticError('ambiguous idle labels')
        self.embed = self.I[:,ids]*np.sign(weights)
        self.drive = {}; self.bs = {}; self.powers={}
        for i in (1,3):
            r,s,indices=self.edges[(i,)]; O=csr_matrix((self.system.modes[i].charge[indices[0]],(r,s)),shape=(len(N),)*2)
            Q = (Vbig.T @ (O@Vbig))/self.n01[i]
            R = np.where(self.number[:,None]-self.number==1,Q,0.)
            # Leading counterrotating (Bloch-Siegert) diagonal correction, in GHz.
            self.bs[i] = (R**2).sum(axis=1)-(R**2).sum(axis=0)
            R[abs(R)<1e-10]=0; self.drive[i]=csr_matrix(R)
            S=R+R.T; powers=[self.I,S]
            for order in range(2,7): powers.append((S@powers[-1])/order)
            self.powers[i]=powers
        self.flux_splines = {}
        for i in (0,2):
            samples=[h]+[self._effective(i,float(x))[0] for x in self.grid[1:]]
            # Express all blocks in the idle dressed coordinates at the boundaries.
            self.flux_splines[i]=[CubicSpline(self.grid,np.stack([v.T@row[j]@v for row in samples]))
                                  for j,v in enumerate(self.V)]
        # Per-instance bounded caches (not shared across jobs or models).
        self.iq_base=lru_cache(48)(self._iq_base)
        self.flux_gate=lru_cache(96)(self._flux_gate)
        self.spectra=lru_cache(32)(self._spectra)

    def _effective(self,node,flux,need_vectors=False):
        L=self.labels; modes=self.system.modes; n=len(L); mats=[]; es=[]
        for i,m in enumerate(modes):
            if i==node and flux:
                e,v=m.spectrum(flux); v*=np.where(v.diagonal()<0,-1,1); es.append(e-e[0]); mats.append(v.T@m.charge@v)
            else: es.append(m.energies); mats.append(m.charge)
        H=np.diag(sum(e[L[:,i]] for i,e in enumerate(es)))
        for pair in combinations(range(4),2):
            i,j=pair; r,s,inds=self.edges[pair]
            H[r,s]+=self.system.couplings_GHz[i,j]*mats[i][inds[0]]*mats[j][inds[1]]
        # Classify by norm in number-sector, not by eigenvalue order across sectors.
        e,v=eigh(H,check_finite=False,driver='evd'); out=[]; S=[]
        for b in self.blocks:
            weight=(v[b,:]**2).sum(axis=0); ids=np.where(weight>.5)[0]
            if len(ids)!=b.stop-b.start: raise ArithmeticError('ambiguous excitation manifold')
            u,sv,vt=svd(v[b,:][:,ids],check_finite=False); rot=u@vt
            out.append((rot*e[ids])@rot.T)
            if need_vectors: S.append(v[:,ids]@rot.T)
        return out,S

    def _spectra(self,node,amplitude,shape):
        u=(np.arange(self.steps)+.5)/self.steps
        z=np.sin(np.pi/2*u)**2 if shape=='sin2' else u**3*(10-15*u+6*u*u)
        pts=abs(amplitude)*np.r_[z,1.]
        return [np.linalg.eigh(sp(pts)) for sp in self.flux_splines[node]]

    def _flux_gate(self,node,amplitude,ramp,hold,shape):
        out=[]
        for e,v in self.spectra(node,amplitude,shape):
            phases=np.exp(-1j*TAU*(ramp/self.steps)*e[:-1]); step=(v[:-1]*phases[:,None,:])@v[:-1].transpose(0,2,1)
            U=step[0]
            for a in step[1:]: U=a@U
            # Real-symmetric lab H: reversed flank is transpose, NOT adjoint.
            A=v[-1].T@U; out.append(A.T@(np.exp(-1j*TAU*hold*e[-1])[:,None]*A))
        return out

    def _iq_base(self,node,carrier,T,strength,drag,initial=None):
        # RWA in total-number rotating frame in idle dressed coordinates.
        # Symmetric drift split; sixth-order polynomial for the tiny sparse drive kick.
        K=max(1,int(np.ceil(T/self.dt))); dt=T/K; I,S,S2,S3,S4,S5,S6=self.powers[node]
        e=self.idle_e-carrier*self.number; U=np.eye(self.dim,dtype=complex) if initial is None else initial.copy()
        for j in range(K):
            x=(j+.5)/K; g=np.sin(np.pi*x)**2; d=drag*np.pi/T*np.sin(TAU*x)
            z=strength*(g+1j*d)/2
            half=np.exp(-1j*np.pi*dt*(e+(abs(z)**2/(2*carrier))*self.bs[node]))
            # All raising edges change N by one. Rephase the REAL, fixed kick
            # by exp(i*N*arg(z)); one polynomial assembly and BLAS-3 multiply
            # replaces six large sparse-matrix multiple-RHS products per step.
            ph=np.exp(1j*self.number*np.angle(z)); b=-TAU*dt*abs(z); b2=b*b
            gate=(I-b2*(S2-b2*(S4-b2*S6)))+1j*b*(S-b2*(S3-b2*S5))
            U=(half*ph)[:,None]*(gate@((half*ph.conj())[:,None]*U))
        return U

    def propagate(self,w,*,direct_iq=()):
        check_wave(w,self.ref); W=self.embed.copy().astype(complex); now=w['start_ns']; frames=np.zeros(4)
        frames_queue=iter(w['frames']); nxt=next(frames_queue,None)
        for p in sorted([*w['flux'],*w['microwave']],key=lambda p:p['start_ns']):
            t=p['start_ns']; i=p['node']
            while nxt and nxt[0]<=t+1e-10:
                frames+=nxt[1]; nxt=next(frames_queue,None)
            if t-now>1e-10: W*=np.exp(-1j*TAU*(t-now)*self.idle_e)[:,None]
            if 'hold_ns' in p:
                for b,U in zip(self.blocks,self.flux_gate(i,p['amplitude'],p['ramp_ns'],p['hold_ns'],p.get('shape','sin2'))): W[b]=U@W[b]
                now=t+2*p['ramp_ns']+p['hold_ns']
            else:
                T=p['duration_ns']; fc=p['carrier_GHz']; df=p['detuning_MHz']/1000; f=fc+df
                phase=TAU*(fc*(t-p['origin_ns'])-df*T/2)+p['phase']+p['phase_offset']-frames[i]
                args=(i,f,T,p['angle']*p['scale']/(np.pi*T),p['drag_ns'])
                X=np.exp(1j*phase*self.number)[:,None]*W
                Ux=self._iq_base(*args,initial=X) if t in direct_iq else self.iq_base(*args)@X
                W=np.exp(-1j*(TAU*f*T+phase)*self.number)[:,None]*Ux
                now=t+T
        W*=np.exp(-1j*TAU*(w['end_ns']-now)*self.idle_e)[:,None]
        while nxt:
            frames+=nxt[1]; nxt=next(frames_queue,None)
        frames+=w['output_calibration_angles_rad']
        demod=np.exp(1j*(BITS@(TAU*w['physical_duration_ns']*np.array(self.freq)-frames)))
        return W,demod[:,None]*(self.embed.T@W)

    def evaluate(self,w):
        W,M=self.propagate(w); m=map_metrics(M,TARGET)
        defect=float(np.linalg.norm(W.conj().T@W-np.eye(16),2))
        if defect>1e-7 or not np.isfinite(M).all(): raise ArithmeticError(f'bad isometry {defect}')
        return {**{k:m[k] for k in KEYS},'isometry_defect':defect}
