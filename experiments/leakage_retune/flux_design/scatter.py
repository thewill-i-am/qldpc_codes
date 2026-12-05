"""Fixed-clock four-mode, excitation-conserving CZ scattering screen (GHz, ns)."""
import os
import resource
for key in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS', 'BLIS_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'
resource.setrlimit(resource.RLIMIT_AS, (3*2**30, 3*2**30))

import argparse
import hashlib
import itertools
import json
import sys
from pathlib import Path
from copy import deepcopy

import numpy as np
from scipy.optimize import brentq, linear_sum_assignment

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'src'))
from qldpc_study.hamiltonian import TransmonSystem

DOC = ROOT/'docs/experiments'
ML = DOC/'ML_2026-11-09_coherent-memory-loop'
OUT = ROOT/'results/leakage_retune/flux_design'
BITS = np.array(list(itertools.product(range(2), repeat=4)))
WIRES = ['X0','D4','X1','D5']
EJ = [24,18,25,19]
def load(path): return json.loads(path.read_text())
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def dump(name, obj):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT/name).write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
def model(gap):
    path = (DOC/'BB8_2026-11-24_pre-em-campaign/spacing/examples/nominal_100.json' if gap == 100 else
            DOC/f'E9S_2026-11-27_spacing-em/d{gap}/dan_{gap}.json')
    d = load(path)
    assert d['terminal_order'] == WIRES
    return TransmonSystem(d['C_F'], EJ, 9, 22), path
def source():
    path = ML/load(ML/'selected_reference.json')['finest_results']['full']
    return path,load(path)['best']
def waveform():
    _, best = source()
    w = {k:best[k] for k in ('microwave','flux','events','frames','output_calibration_angles_rad','physical_duration_ns')}
    w.update(start_ns=w['events'][0]['start_ns'],end_ns=w['events'][-1]['end_ns'])
    assert w['end_ns']-w['start_ns'] == w['physical_duration_ns']
    return w
def label(x): return ''.join(map(str,x))
def param(p): return 2*p['ramp_ns']+p['hold_ns']
def edge(u,shape): return np.sin(np.pi*u/2)**2 if shape=='sin2' else u**3*(10+u*(6*u-15))
def signed_pi(x): return np.angle(-np.exp(1j*x))
def phases(M,node):
    diag=np.diagonal(M,axis1=-2,axis2=-1).reshape((-1,4,4))
    if node==2: diag=diag.swapaxes(1,2)
    return np.angle(diag[:,0]*diag[:,3]*(diag[:,1]*diag[:,2]).conj())

class Scatter:
    def __init__(self,system,node,maxN=4):
        self.sys,self.node=system,node
        self.blocks=[]
        for N in range(maxN+1):
            states=np.array([s for s in itertools.product(range(N+1),repeat=4) if sum(s)==N])
            binary=(BITS.sum(axis=1)==N).nonzero()[0]
            loc=np.array([np.where((states==b).all(axis=1))[0][0] for b in BITS[binary]],dtype=int)
            links=[]
            for i,j in itertools.combinations(range(4),2):
                rest=[k for k in range(4) if k not in (i,j)]
                a,b=np.where(np.triu((states[:,None,rest]==states[None,:,rest]).all(axis=-1),1))
                links.append((i,j,a,b))
            self.blocks.append((states,binary,loc,links))
        self.idle=[]
        for block,H in zip(self.blocks,self.H([0.])):
            _,Q=np.linalg.eigh(H[0]); loc=block[2]
            _,col=linear_sum_assignment(-Q[loc]**2)
            V=Q[:,col]*np.sign(Q[loc,col]);assert np.all(abs(V[loc,range(len(col))])>.7)
            self.idle.append(V)

    def detune(self,a):
        e=self.sys.modes[self.node].spectrum(a)[0]
        return 1000*(e[2]-e[1]-self.sys.modes[self.node+1].energies[1])

    def H(self,amps):
        # Instantaneous local energy basis: parallel real gauge, ignore local
        # derivative couplings (change excitation by >=2). Keep all exchange
        # terms preserving total local excitation, including spectator exchange.
        amps=np.asarray(amps); B=len(amps); energies=[]; charges=[]
        for i,m in enumerate(self.sys.modes):
            x=amps if i==self.node else np.zeros(1)
            h=np.diag(m.energies)+m.EJ_GHz*(1-np.cos(np.pi*x[:,None,None]))*m.cosine
            e,v=np.linalg.eigh(h);v*=np.sign(np.diagonal(v,axis1=1,axis2=2))[:,None,:]
            energies.append(e-e[:,:1]);charges.append(v.transpose(0,2,1)@m.charge@v)
        for s,binary,loc,links in self.blocks:
            H=np.zeros((B,len(s),len(s))); idx=np.arange(len(s))
            H[:,idx,idx]=sum(energies[k][:,s[:,k]] for k in range(4))
            for i,j,a,b in links:
                v=self.sys.couplings_GHz[i,j]*charges[i][:,s[a,i],s[b,i]]*charges[j][:,s[a,j],s[b,j]]
                H[:,a,b]=H[:,b,a]=v
            yield H

    def maps(self,A,R,T,shape,n):
        R=np.asarray(R); M=np.zeros((len(R),16,16),complex)
        amps=A*np.r_[edge((np.arange(n)+.5)/n,shape),1.]
        for (_,indices,_,_),V,H in zip(self.blocks,self.idle,self.H(amps)):
            e,Q=np.linalg.eigh(H);qt=Q.transpose(0,2,1)
            # Remove common scalar in each block analytically? Keep all phases;
            # fast inter-sector phases matter to the conditional CZ invariant.
            X=qt[0]@V
            rotate=qt[1:]@Q[:-1]
            exp=np.exp((-2j*np.pi/n)*e[:-1,None,:]*R[None,:,None])
            for S,f in zip(rotate,exp): X=S@(X*f[:,:,None])
            D=np.exp(-2j*np.pi*(T-2*R)[:,None]*e[-1]);M[:,indices[:,None],indices]=X.transpose(0,2,1)@(X*D[:,:,None])
        return M

    def metrics(self,M):
        n=len(M);surv=M.conj().transpose(0,2,1)@M
        mean=1-np.trace(surv,axis1=1,axis2=2).real/16; worst=1-np.linalg.eigvalsh(surv)[:,0]
        pe=signed_pi(phases(M,self.node)); transfer=(abs(M-np.eye(16)*M.diagonal(axis1=1,axis2=2)[:,None,:])**2).sum(axis=1).max(axis=1)
        score=worst+.5*mean+.25*transfer+.25*np.max(pe**2,axis=1)
        return np.column_stack((score,mean,worst,transfer,np.max(abs(pe),axis=1)))

def search(system,p):
    node=p['node']; sim=Scatter(system,node);T=param(p); entries=[]
    def run(ds,rs,shape,n):
        rows=[]
        for d in ds:
            a=brentq(lambda x:sim.detune(x)-d,.17,.25,xtol=1e-14)
            mets=sim.metrics(sim.maps(a,rs,T,shape,n))
            rows.extend((float(m[0]),float(d),float(r),a,shape) for m,r in zip(mets,rs))
        return rows
    for shape in ('sin2','quintic'):
        entries+=run(np.arange(-15,20.01,.5),np.arange(20.,T*.47,4.),shape,40)
    # Disjoint interference basins, then local meshes. Avoid trusting one sharp null.
    seeds=[]
    for row in sorted(entries):
        if all(abs(row[1]-s[1])>1 or abs(row[2]-s[2])>12 or row[4]!=s[4] for s in seeds):seeds.append(row)
        if len(seeds)==6:break
    finals=[]; neval=len(entries)
    for _,d,r,_,shape in seeds:
        rows=run(d+np.arange(-.5,.51,.1),np.clip(r+np.arange(-6.,6.1,1.),20.,T*.48),shape,96);neval+=len(rows)
        _,d,r,_,_=min(rows)
        rows=run(d+np.arange(-.1,.101,.025),np.clip(r+np.arange(-1.2,1.21,.3),20.,T*.48),shape,160);neval+=len(rows)
        finals.append(min(rows))
    def details(a,r,shape):
        M=sim.maps(a,[r],T,shape,384);m=sim.metrics(M)[0]
        return dict(zip(('score','mean_leak','worst_leak','max_column_transfer','max_abs_pi_error_rad'),map(float,m)))|dict(
            cond_phase_rad_by_spectator=phases(M,node)[0].tolist(),signed_pi_error_rad=signed_pi(phases(M,node))[0].tolist(),
            binary_column_loss=(1-(abs(M[0])**2).sum(axis=0)).tolist(),local_20_minus_11_MHz=sim.detune(a),
            pulse=dict(node=node,start_ns=p['start_ns'],amplitude=a,ramp_ns=r,hold_ns=T-2*r,**({'shape':shape} if shape!='sin2' else {})))
    refined=sorted([details(a,r,s) for _,d,r,a,s in finals],key=lambda f:f['score'])
    return dict(node=node,grid_evals=neval,baseline=details(p['amplitude'],p['ramp_ns'],'sin2'),finalists=refined)

def single_angles(M):
    D=M.diagonal(); return np.angle(D[[8,4,2,1]]*D[0].conj())
def compensate(w,system,nominal):
    old=waveform()
    for k,p in enumerate(w['flux']):
        n=p['node'];s=Scatter(system,n);s0=Scatter(nominal,n);T=param(old['flux'][k]);o=old['flux'][k]
        A=s.maps(p['amplitude'],[p['ramp_ns']],T,p.get('shape','sin2'),384)[0]
        B=s0.maps(o['amplitude'],[o['ramp_ns']],T,'sin2',384)[0]
        delta=np.angle(np.exp(1j*(single_angles(A)-single_angles(B))))
        # ContinuousPropagator subtracts offsets in both drive and endpoint.
        t,angs=w['frames'][2*k];assert abs(t-(p['start_ns']+param(p)))<1e-10
        w['frames'][2*k]=[t,(angs+delta).tolist()]
    return w

def main(gaps):
    nominal,_=model(100)
    for gap in gaps:
        system,path=model(gap);w=waveform();slots=[]
        for p in w['flux']:
            slots.append(search(system,p));print(gap,p['node'],slots[-1]['finalists'][0],flush=True)
        dump(f'search_{gap}.json',dict(gap_um=gap,model='four-mode number-conserving isolated CZ surrogate',
            wire_order=WIRES,matrix=str(path.relative_to(ROOT)),matrix_sha256=sha(path),ml_source_sha256=sha(source()[0]),slots=slots))
        w['flux']=[deepcopy(s['finalists'][0]['pulse']) for s in slots]
        dump(f'candidate_{gap}.json',dict(gap_um=gap,waveform=compensate(w,system,nominal)))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('gaps',type=int,nargs='*',default=[80,100,120,160]);main(p.parse_args().gaps)
