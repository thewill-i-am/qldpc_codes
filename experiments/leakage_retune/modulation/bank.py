"""Coherent multi-start using Fourier-envelope hold perturbations in both CZs."""
import argparse
import time
import resource
import signal
from .model import Modulated,FIELD,LIMIT,OUT,ROOT,KEYS,BITS,TARGET,TAU,np,with_zeros,load,digest,validate,deepcopy
from .train import Search,write

def half(model,w,side,flux_matrix=None):
    m=model.m; cut=w['microwave'][4]['start_ns']; lo,hi=(w['start_ns'],cut) if not side else (cut,w['end_ns'])
    ops=[]; now=lo
    for p in sorted(w['microwave']+w['flux'],key=lambda p:p['start_ns']):
        t=p['start_ns'];
        if not lo<=t<hi: continue
        if t-now>1e-10: ops.append(('idle',np.exp(-1j*TAU*(t-now)*m.idle_e)))
        if 'hold_ns' in p: ops.append(('flux',p)); now=t+2*p['ramp_ns']+p['hold_ns']
        else: ops.append(('iq',model.iq(p,w))); now=t+p['duration_ns']
    if hi-now>1e-10: ops.append(('idle',np.exp(-1j*TAU*(hi-now)*m.idle_e)))
    W=m.embed.astype(complex)
    for name,U in (reversed(ops) if side else ops):
        if name=='idle': W*=(U.conj() if side else U)[:,None]
        elif name=='iq': W=(U.conj().T if side else U)@W
        else: W=model.flux(U,W,adjoint=bool(side))[0] if flux_matrix is None else (flux_matrix.conj().T if side else flux_matrix)@W
    if np.linalg.norm(W.conj().T@W-np.eye(16),2)>1e-7: raise ArithmeticError('nonisometric half')
    return W

def bank(run,base,K,seed_,size,broad,orbit):
    model=run.model; rng=np.random.default_rng(seed_); span=size
    _,(_,M0,*_)=run.trial(base,'bank:center'); fs=[]; libs=[]
    for j in (0,1):
        rows=[]; states=[]; f=base['flux'][j]; c=np.array(f[FIELD]); u=np.linspace(0,1,len(c)); n=f['node']; tag=model.phase_tag(f)[0]
        fixed=model.flux(f,model.m.I.astype(complex))[0] if size==0 and not broad else None
        for i in range(K):
            w=deepcopy(base); p=w['flux'][j]; frame=w['frames'][2*j][1]
            if i and span:
                # Mixed harmonics + a DC excursion under a zero-endpoint envelope.
                modes=rng.choice(np.arange(1,min((len(c)-1)//2,22)+1),size=rng.integers(1,min(6,(len(c)-1)//2)+1),replace=False)
                d=rng.normal(0,.5)+sum(rng.normal()*np.cos(TAU*k*u+rng.uniform(-np.pi,np.pi)) for k in modes)
                d*=np.sin(np.pi*u)**2; dc=d/max(abs(d))*span*10**rng.uniform(-1.,0.)
                y=c+dc
                # Scale the proposal, don't clip a differentiable waveform into a flat stop.
                r=1.; pos=dc>0; neg=dc<0
                if pos.any(): r=min(r,np.min((min(LIMIT,.3-p['amplitude'])-c[pos])/dc[pos]))
                if neg.any(): r=min(r,np.min((max(-LIMIT,-p['amplitude'])-c[neg])/dc[neg]))
                y=c+min(max(r,0),1)*.99999*dc; y[0]=y[-1]=0.; p[FIELD]=y.tolist()
                if broad and i%3==0:
                    T=p['ramp_ns']*2+p['hold_ns']; p['ramp_ns']=float(np.clip(p['ramp_ns']+rng.uniform(-8,8),2.5,T/2-1)); p['hold_ns']=T-2*p['ramp_ns']
                for k,d in enumerate(np.angle(np.exp(1j*(model.phase_tag(p)[0]-tag)))): frame[n+k]+=float(d)
            shifts=np.zeros(4); outshift=np.zeros(4)
            if orbit and i:
                bit=(i%2)*np.pi; v,s=rng.uniform(-np.pi,np.pi,2); shifts[:]=[bit,v,2*v-bit,s]; outshift[n:n+2]=[bit,2*(v-s)]
                for k,d in enumerate(shifts): w['microwave'][4*j+k]['phase_offset']+=float(d)
            states.append(half(model,w,j,fixed)); rows.append(dict(flux=p,frame=frame,iq_shift=shifts.tolist(),output_shift=outshift.tolist()))
        fs.append(np.array(states)); libs.append(rows)
    F,B=fs; clock=TAU*base['physical_duration_ns']*np.array(model.m.freq)-np.sum([row[1] for row in base['frames']],axis=0)-base['output_calibration_angles_rad']
    d0=np.array([r['frame'] for r in libs[0]])-base['frames'][0][1]; assert not d0[:,2:].any(); d0+=np.array([r['output_shift'] for r in libs[0]])
    scores=[]; angles=[]; costs=[]; top=None; best=None
    for j,b in enumerate(B):
        M=(b.conj().T@F)*np.exp(1j*(clock-d0-(np.array(libs[1][j]['frame'])-base['frames'][2][1])-libs[1][j]['output_shift'])@BITS.T)[:,:,None]
        if j==0 and np.linalg.norm(M[0]-M0,2)>1e-9: raise ArithmeticError('half contraction differs from chronology')
        d=(TARGET*M).sum(axis=2); delta=np.zeros((len(F),4))
        for _ in range(8):
            for k in range(4):
                mask=BITS[:,k]>0; a=np.angle(d[:,mask].sum(axis=1)*d[:,~mask].sum(axis=1).conj()); delta[:,k]+=a; d[:,mask]*=np.exp(-1j*a)[:,None]
        fro=(abs(M)**2).sum(axis=(1,2)); overlap=(fro+abs(d.sum(axis=1))**2)/(16*17); mean=1-fro/16
        worst=1-np.linalg.eigvalsh(M.conj().transpose(0,2,1)@M)[:,0]; mt=np.stack([overlap,mean,worst],axis=1)
        cost=worst+run.meanweight*mean+run.penalty*np.maximum(0.,run.goal-overlap); scores.append(mt); angles.append(delta); costs.append(cost)
        for i in range(K):
            key=(max(0.,.9903-overlap[i]),worst[i])
            if top is None or key<top: top=key; best=(i,j)
    def collect(i,j):
        w=deepcopy(base)
        for k,l in enumerate([i,j]):
            row=libs[k][l]; w['flux'][k]=row['flux']; w['frames'][2*k][1]=row['frame']
            for h,d in enumerate(row['iq_shift']): w['microwave'][4*k+h]['phase_offset']+=d
            w['output_calibration_angles_rad']=(np.array(w['output_calibration_angles_rad'])+row['output_shift']).tolist()
        w['output_calibration_angles_rad']=(w['output_calibration_angles_rad']+angles[j][i]).tolist(); return w
    write(run.path/'library.json',dict(base=base,halves=libs,axes=['right','left'],metrics=KEYS)); np.savez_compressed(run.path/'grid.npz',metrics=scores,output_delta=angles,objective=costs)
    i,j=best; w=collect(i,j); run.count+=K*K; run.trial(w,f'bank:replay:{i}:{j}')
    # Also keep low-leakage starts within .01 target overlap of the working gate.
    grid=np.array(scores); cost=grid[:,:,2]+.25*grid[:,:,1]+.05*np.maximum(0.,run.goal-grid[:,:,0]); chosen=[]
    for x in np.argsort(cost.ravel()):
        j,i=np.unravel_index(x,cost.shape)
        if grid[j,i,0]<.98 or any(i==a or j==b for a,b in chosen): continue
        chosen.append((i,j)); w=collect(i,j); write(run.path/f'seed{len(chosen)}.json',dict(gap_um=model.m.gap,waveform=w,screen_metrics=dict(zip(KEYS,grid[j,i])),indices=[int(i),int(j)]))
        if len(chosen)==6: break
    return best

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--gap',type=int,required=True,choices=(80,100,120,160)); ap.add_argument('--candidate',required=True,type=__import__('pathlib').Path)
    ap.add_argument('--count',default=81,type=int); ap.add_argument('--size',default=.006,type=float); ap.add_argument('--seed',default=401,type=int); ap.add_argument('--broad',action='store_true'); ap.add_argument('--orbit',action='store_true')
    ap.add_argument('--substeps',default=4,type=int); ap.add_argument('--seconds',type=int,default=300); ap.add_argument('--out',required=True,type=__import__('pathlib').Path); a=ap.parse_args()
    if not 3<=a.count<=240 or not 0<=a.size<=.025 or (a.size==0 and not a.orbit) or not 1<=a.seconds<=1500: ap.error('invalid budget')
    old=resource.getrlimit(resource.RLIMIT_AS); cap=min(x for x in (*old,3*1024**3) if x>0); resource.setrlimit(resource.RLIMIT_AS,(cap,old[1])); signal.alarm(a.seconds); t=time.monotonic()
    rec=load(a.candidate); assert rec['gap_um']==a.gap; w=rec['waveform']; validate(w)
    if any(FIELD not in p for p in w['flux']): w=with_zeros(w)
    run=Search(Modulated(a.gap,substeps=a.substeps),a.out,seconds=a.seconds,evals=a.count**2+10,meta=dict(seed=a.seed,count=a.count,size=a.size,broad=a.broad,source=digest(a.candidate),bank_sha256=digest(__import__('pathlib').Path(__file__))))
    bank(run,w,a.count,a.seed,a.size,a.broad,a.orbit); run.log.close(); write(run.path/'summary.json',dict(best=run.best['screen_metrics'],wall_s=time.monotonic()-t,evaluations=run.count))
    print(run.best['screen_metrics'],flush=True)

if __name__=='__main__': main()
