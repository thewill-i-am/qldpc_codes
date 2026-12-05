"""Broad CZ basin proposals from the four-mode one/two-excitation manifolds.

The proposal score is not the training objective. Every shortlisted waveform is
rescored with all columns, BOTH CZs, eight IQ pulses, idles and explicit frames.
"""
import copy
import numpy as np
from scipy.ndimage import minimum_filter

def proposals(m,p,amp_grid=281):
    node=p['node']; T=2*p['ramp_ns']+p['hold_ns']; rs=np.r_[np.arange(1.5,15,1.5),np.arange(15,T/2,3.)]
    # Includes 11-02, 11-20 and 10-01 interactions, across both sides of resonance.
    amps=np.linspace(.194,.251,amp_grid); steps=40; u=(np.arange(steps)+.5)/steps
    proposals=[]
    for shape in ('sin2','quintic'):
        z=u**3*(10-15*u+6*u*u) if shape=='quintic' else np.sin(np.pi*u/2)**2
        tables=[]
        for a in amps:
            ds=[]; leak=[]
            for j in (1,2):
                b=m.blocks[j]; cols=[c for c in range(16) if c.bit_count()==j]
                V=m.embed[b,:][:,cols]; h=m.flux_splines[node][j](a*np.r_[z,1.]); e,q=np.linalg.eigh(h)
                qt=q.transpose(0,2,1); changes=qt[1:]@q[:-1]; x=(qt[0]@V).astype(complex)
                phases=np.exp(-2j*np.pi/steps*rs[None,:,None]*e[:-1,None,:]);
                for rot,phase in zip(changes,phases): x=rot@(phase[:,:,None]*x)
                gate=x.transpose(0,2,1)@(np.exp(-2j*np.pi*(T-2*rs[:,None])*e[-1])[:,:,None]*x)
                ds.append(dict(zip(cols,np.diagonal(gate,axis1=1,axis2=2).T)))
                leak.append(1-(abs(gate)**2).sum(axis=1))
            h0=m.flux_splines[node][0](a*np.r_[z,1.]).ravel(); ground=np.exp(-2j*np.pi*(2*rs*np.mean(h0[:-1])+(T-2*rs)*h0[-1]))
            ac,at=1<<(3-node),1<<(2-node); ctrl=ac+at
            err=abs(np.angle(-ds[1][ctrl]*ground*(ds[0][ac]*ds[0][at]).conj()))
            transfer=1-np.min([abs(ds[0][ac])**2,abs(ds[0][at])**2],axis=0)
            leak2=np.max(leak[1],axis=1); gate2=1-abs(ds[1][ctrl])**2
            tables.append(np.stack([leak2,err**2,transfer,gate2],axis=1))
        tables=np.asarray(tables)
        for weight in (.04,.35):
            obj=tables[:,:,0]+weight*tables[:,:,1]+.3*tables[:,:,2]+.4*tables[:,:,3]
            mask=(obj==minimum_filter(obj,size=(3,3),mode='nearest')) & (tables[:,:,1]<.65**2)
            ai,ri=np.where(mask); order=np.argsort(obj[ai,ri]); added=[]
            for idx in order:
                i,k=ai[idx],ri[idx]; A,R=amps[i],rs[k]
                if any(abs(A-aa)<.00065 and abs(R-rr)<8 for aa,rr in added): continue
                added.append((A,R)); proposals.append((obj[i,k],i//35,shape,A,R))
                if len(added)>=180: break
    # Interleave amplitude bands rather than spending all candidates at one crossing.
    result=[]; groups={}
    for sc,band,shape,a,r in sorted(proposals):
        gr=groups.setdefault((band,shape),[]); item=(a,r,shape)
        if item not in gr: gr.append(item)
    for k in range(max(map(len,groups.values()))):
        for gr in groups.values():
            if k<len(gr): result.append(gr[k])
    return result

def refit_output(m,w):
    _,M=m.propagate(w)
    from .model import TARGET,BITS
    d=(M*TARGET).sum(axis=1); delta=np.zeros(4)
    for _ in range(8):
        for k in range(4):
            sel=BITS[:,k].astype(bool); a=np.angle(d[sel].sum()*d[~sel].sum().conj()); d[sel]*=np.exp(-1j*a); delta[k]+=a
    w['output_calibration_angles_rad']=(w['output_calibration_angles_rad']+delta).tolist()

def scan(run,w,node,count):
    from .train import cz_phases,loss
    m=run.m; j=node//2; base=w['flux'][j]; T=base['ramp_ns']*2+base['hold_ns']; ref=cz_phases(m,base)
    pts=proposals(m,base); run.simulate(w,'basin:center'); best=w; minimum=np.inf
    for a,r,s in pts[:count]:
        test=copy.deepcopy(w); p=test['flux'][j]; p.update(amplitude=float(a),ramp_ns=float(r),hold_ns=float(T-2*r))
        if s=='quintic': p['shape']=s
        else: p.pop('shape',None)
        da=np.angle(np.exp(1j*(cz_phases(m,p)-ref)))
        for k in (0,1): test['frames'][2*j][1][node+k]+=float(da[k])
        refit_output(m,test); _,_,v=run.simulate(test,f'basin:{node}:{s}')
        if loss(v,run.goal,run.penalty)<minimum: minimum=loss(v,run.goal,run.penalty); best=test
    return best
