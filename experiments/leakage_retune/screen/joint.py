"""Search a Cartesian product of CZ basins via a full-space midpoint contraction."""
from .model import np,TAU,BITS,TARGET,KEYS
from .train import cz_phases,rank,write,BudgetStop
from .basins import proposals
from scipy.optimize import minimize
import copy
import time

def halves(m,w,side):
    start=w['start_ns']; split=w['microwave'][4]['start_ns']; end=w['end_ns']; lo,hi=(start,split) if side==0 else (split,end)
    ops=[]; now=lo
    for p in sorted(w['microwave']+w['flux'],key=lambda p:p['start_ns']):
        t=p['start_ns']; i=p['node'];
        if not lo<=t<hi: continue
        if t-now>1e-10: ops.append(('idle',np.exp(-1j*TAU*m.idle_e*(t-now))))
        if 'ramp_ns' in p:
            ops.append(('cz',m.flux_gate(i,p['amplitude'],p['ramp_ns'],p['hold_ns'],p.get('shape','sin2')))); now=t+2*p['ramp_ns']+p['hold_ns']
        else:
            T=p['duration_ns']; fc=p['carrier_GHz']; df=p['detuning_MHz']/1000; f=fc+df
            frame=sum(row[1][i] for row in w['frames'] if row[0]<=t+1e-10)
            phi=TAU*(fc*(t-p['origin_ns'])-df*T/2)+p['phase']+p['phase_offset']-frame
            P=m.iq_base(i,f,T,p['angle']*p['scale']/(np.pi*T),p['drag_ns'])
            ops.append(('mw',(np.exp(-1j*(TAU*f*T+phi)*m.number),P,np.exp(1j*phi*m.number))))
            now=t+T
    if hi-now>1e-10: ops.append(('idle',np.exp(-1j*TAU*m.idle_e*(hi-now))))
    X=m.embed.astype(complex)
    for name,U in (ops if side==0 else reversed(ops)):
        if name=='idle': X*=(U.conj() if side else U)[:,None]
        elif name=='cz':
            for b,G in zip(m.blocks,U): X[b]=(G.conj().T if side else G)@X[b]
        else:
            a,P,b=U
            X=(b.conj()[:,None]*(P.conj().T@(a.conj()[:,None]*X)) if side else a[:,None]*(P@(b[:,None]*X)))
    if np.linalg.norm(X.conj().T@X-np.eye(16),2)>1e-7: raise ArithmeticError('half isometry')
    return X

def polish(m,p,a,r,shape):
    """Fast basin proposal only; all six couplings, n=0,1,2 spectator states."""
    i=p['node']; T=2*p['ramp_ns']+p['hold_ns']; n=36; u=(np.arange(n)+.5)/n
    z=np.r_[u**3*(10-15*u+6*u*u) if shape=='quintic' else np.sin(np.pi*u/2)**2,1.]
    cols=[[c for c in range(16) if c.bit_count()==k] for k in (1,2)]
    vs=[m.embed[b,:][:,cols[j]] for j,b in enumerate(m.blocks[1:3])]; ac=1<<(3-i); at=ac>>1
    def cost(x):
        A=a+x[0]*.0001; R=r+x[1]; d=[]; le=[]
        if not .18<A<.27 or not 1.<=R<T*.495: return 10+abs(x[1])*.01
        for j,V in enumerate(vs):
            e,Q=np.linalg.eigh(m.flux_splines[i][j+1](z*A)); qt=Q.transpose(0,2,1); X=qt[0]@V
            for rot,ph in zip(qt[1:]@Q[:-1],np.exp(-1j*TAU*R/n*e[:-1])): X=rot@(ph[:,None]*X)
            G=X.T@(np.exp(-1j*TAU*(T-2*R)*e[-1])[:,None]*X); d.append(dict(zip(cols[j],G.diagonal()))); le.extend(1-(abs(G)**2).sum(axis=0))
        h=m.flux_splines[i][0](z*A).ravel(); g=np.exp(-1j*TAU*(2*R*h[:-1].mean()+(T-2*R)*h[-1])); ph=np.angle(-d[1][ac+at]*g*(d[0][ac]*d[0][at]).conj())
        return max(le)+.3*(1-min(abs(d[0][ac])**2,abs(d[0][at])**2))+.15*ph**2+.3*(1-abs(d[1][ac+at])**2)
    res=minimize(cost,[0.,0.],method='Nelder-Mead',options=dict(maxiter=48,xatol=.02,fatol=1e-7,initial_simplex=[[0,0],[1,0],[0,.8]]))
    return float(a+.0001*res.x[0]),float(r+res.x[1]),shape

def apply_row(w,row,j):
    w['flux'][j]=row['pulse'].copy(); w['frames'][2*j][1]=row['frame'].copy()

def restart_seeds(path,number=5,min_overlap=.975):
    """Recover actual near-feasible low-leakage basins, including rejected pairs."""
    from .model import load
    lib=load(path/'joint_library.json'); seeds=[]; tags=[]
    with np.load(path/'joint_scores.npz',allow_pickle=False) as z:
        mt=z['metrics']; angles=z['output_delta_rad']; costs=mt[:,:,2]+.3*mt[:,:,1]
        for idx in np.argsort(costs.ravel()):
            j,i=np.unravel_index(idx,costs.shape)
            if mt[j,i,0]<min_overlap: continue
            w=copy.deepcopy(lib['base']); apply_row(w,lib['left'][i],0); apply_row(w,lib['right'][j],1)
            # Do not spend restarts on duplicate finer points in one interference basin.
            sig=np.array([[p['amplitude']/.0004,p['ramp_ns']/7,10*(p.get('shape','sin2')=='quintic')] for p in w['flux']])
            if any(np.max(abs(sig-s))<1 for s in tags): continue
            tags.append(sig); w['output_calibration_angles_rad']=(w['output_calibration_angles_rad']+angles[j,i]).tolist(); seeds.append(w)
            if len(seeds)>=number: break
    return seeds

def joint(run,base,limit):
    m=run.m; k=max(1,int(np.sqrt(limit-3))); W0,M0,_=run.simulate(base,'joint:center'); libs=[]; halves_= []
    for j in (0,1):
        p=base['flux'][j]; T=2*p['ramp_ns']+p['hold_ns']; a0=cz_phases(m,p); i=p['node']
        pts=proposals(m,p); rows=[]; blocks=[]
        for ix,item in enumerate([None,*pts]):
            if time.monotonic()>=run.deadline: raise BudgetStop
            q=p.copy(); frame=base['frames'][2*j][1].copy()
            if item:
                a,r,s=polish(m,p,*item)
                if any(abs(a-row['pulse']['amplitude'])<.00002 and abs(r-row['pulse']['ramp_ns'])<.4 and s==row['pulse'].get('shape','sin2') for row in rows): continue
                q.update(amplitude=a,ramp_ns=r,hold_ns=T-2*r)
                if s=='quintic': q['shape']=s
                else: q.pop('shape',None)
                for b,da in enumerate(np.angle(np.exp(1j*(cz_phases(m,q)-a0)))): frame[i+b]+=float(da)
            row=dict(pulse=q,frame=frame); w=copy.deepcopy(base); apply_row(w,row,j); blocks.append(halves(m,w,j)); rows.append(row)
            if len(rows)>=k: break
        libs.append(rows); halves_.append(np.array(blocks))
    F,B=halves_; total=np.sum([r[1] for r in base['frames']],axis=0)+base['output_calibration_angles_rad'];
    clock=TAU*base['physical_duration_ns']*np.array(m.freq)-total
    frame1=np.array([row['frame'] for row in libs[0]])-base['frames'][0][1]
    if np.any(frame1[:,2:]): raise ValueError('left control changed right microwave phases')
    rows=[]; best=None; bx=None; ds=[]; ax=[]
    for j,G in enumerate(B):
        raw=G.conj().T@F
        offsets=clock[None,:]-frame1-(np.array(libs[1][j]['frame'])-base['frames'][2][1])[None,:]
        M=raw*np.exp(1j*offsets@BITS.T)[:,:,None]
        if j==0 and np.linalg.norm(M[0]-M0,2)>1e-9: raise ArithmeticError('joint midpoint contraction differs from complete propagation')
        delta=np.zeros((len(F),4)); d=(M*TARGET).sum(axis=2)
        for _ in range(9):
            for h in range(4):
                sel=BITS[:,h].astype(bool); a=np.angle(d[:,sel].sum(axis=1)*d[:,~sel].sum(axis=1).conj()); delta[:,h]+=a; d[:,sel]*=np.exp(-1j*a)[:,None]
        fro=(abs(M)**2).sum(axis=(1,2)); ol=(fro+abs(d.sum(axis=1))**2)/(16*17); mean=1-fro/16
        worst=1-np.linalg.eigvalsh(M.conj().transpose(0,2,1)@M)[:,0]
        mt=np.stack((ol,mean,worst),axis=1); rows.append(mt); ds.append(delta)
        ax.append(worst+.025*mean+run.penalty*np.maximum(0.,run.goal-ol)); run.count+=len(F)
        for i,vals in enumerate(mt):
            key=rank(dict(zip(KEYS,vals)))
            if best is None or key<best: best=key; bx=(i,j,delta[i])
    write(run.path/'joint_library.json',dict(base=base,left=libs[0],right=libs[1],axis_order=['right','left'],metrics=KEYS))
    np.savez_compressed(run.path/'joint_scores.npz',metrics=rows,output_delta_rad=ds,objective=ax)
    i,j,delta=bx; w=copy.deepcopy(base); apply_row(w,libs[0][i],0); apply_row(w,libs[1][j],1)
    w['output_calibration_angles_rad']=(w['output_calibration_angles_rad']+delta).tolist()
    _,_,verified=run.simulate(w,f'joint:replay:{i}:{j}')
    if np.max(abs(np.array([verified[k] for k in KEYS])-rows[j][i]))>1e-9: raise ArithmeticError('selected map replay mismatch')
    return w
