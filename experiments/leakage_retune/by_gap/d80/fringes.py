"""Spectator-aware scattering proposals, then full cap-6 Cartesian endpoint ranking.

Use all 16 computational *inputs* to propose CZ edges. Sample flanks together at
fixed flux in the plateau eigenbasis; X.T D X (not X† D X) includes both edges.
Only the proposal pass discards microwave history. joint.joint evaluates every
shortlisted combination via the full midpoint contraction and replays its winner.
"""
from .search import folder, Search, Screen, ROOT, load, write
from experiments.leakage_retune.screen import joint
from experiments.leakage_retune.screen.model import np, BITS, TAU
from scipy.ndimage import minimum_filter
from scipy.optimize import minimize
import argparse
import time
import resource


def shortlist(m,p,dest,extra,short=False,transit=False):
    node=p['node']; T=p['hold_ns']+2*p['ramp_ns']; cols=[np.where(BITS.sum(axis=1)==i)[0] for i in range(5)]
    if transit:cols=cols[:3]  # cheap transit proposals; ranking is always the full two-CNOT map
    used=np.sort(np.concatenate(cols));V=[m.embed[b,:][:,c] for b,c in zip(m.blocks,cols)]
    def scatter(a,rs,shape,n):
        u=(np.arange(n)+.5)/n
        edge=np.sin(np.pi*u/2)**2 if shape=='sin2' else u**3*(10-15*u+6*u**2)
        diag=np.ones((len(rs),16),complex); leak=np.zeros(len(rs)); mean=np.zeros(len(rs))
        for j,c in enumerate(cols):
            e,Q=np.linalg.eigh(m.flux_splines[node][j](a*np.r_[edge,1.]))
            qt=Q.transpose(0,2,1); R=qt[1:]@Q[:-1]; X=(qt[0]@V[j]).astype(complex)
            for rot,ph in zip(R,np.exp(-1j*(TAU/n)*e[:-1,None,:]*rs[None,:,None])):
                X=rot@(ph[:,:,None]*X)
            G=X.transpose(0,2,1)@(np.exp(-1j*TAU*e[-1]*(T-2*rs[:,None]))[:,:,None]*X)
            diag[:,c]=G.diagonal(axis1=1,axis2=2); loss=1-(abs(G)**2).sum(axis=1)
            leak=np.maximum(leak,loss.max(axis=1));mean+=loss.sum(axis=1)/len(used)
        return diag,leak,mean
    def phases(d):
        d=d/np.maximum(abs(d),1.e-15); single=d[:,[8,4,2,1]]/d[:,:1]
        return (d/d[:,:1])*np.exp(-1j*np.angle(single)@BITS.T)
    ref=phases(scatter(p['amplitude'],np.array([p['ramp_ns']]),p.get('shape','sin2'),96)[0])
    def measures(a,rs,s,n):
        d,worst,mean=scatter(a,rs,s,n); ph=phases(d)
        # Conditional and spectator phase differences relative to a calibrated slot.
        pherr=1-abs((ph*ref.conj())[:,used].mean(axis=1))**2
        wrong=(1-abs(d[:,used])**2).mean(axis=1)-mean
        return np.stack((worst,mean,pherr,wrong),axis=1)
    allpts=[]
    amps=np.linspace(.202 if node==2 else .209,.241 if node==2 else .247,261)
    rs=np.r_[np.arange(.85,21,.8),np.arange(21,90,2.5),np.arange(90,T*.493,5.5)]
    if short:
        amps=np.linspace(.195,.256,2049);rs=np.array([.76,1.35,2.05,2.85,3.7,4.6,5.6,6.7,8.,9.6,11.4,13.6,16.2,19.5,23.5,28.,33.])
    if transit:
        amps=np.linspace(.203,.298,491);rs=np.r_[np.arange(1,15,1.8),np.arange(15,T*.493,3.5)]
    grid=[]
    for s in ['sin2','quintic']:
        mat=np.array([measures(a,rs,s,84 if transit else (12 if short else 32)) for a in amps]); grid.append(mat); candidates=[]
        for phaseweight in ((.35,2.) if transit else ((.08,.5,2.) if short else (.25,.9,3.))):
            scores=mat@np.array([1.,1.,phaseweight,.8]); mask=minimum_filter(scores,size=(3,3))==scores
            picked=[]
            for ia,ir in zip(*np.unravel_index(np.argsort(np.where(mask,scores,np.inf).ravel()),scores.shape)):
                if not mask[ia,ir]: break
                a,r=amps[ia],rs[ir]
                if transit and sum(int((aa-.2)/.02)==int((a-.2)/.02) for aa,_ in picked)>=7:continue
                if any(abs(a-aa)<(.00007 if short else .00035) and abs(r-rr)<(1.8 if short else 4) for aa,rr in picked):continue
                picked.append((a,r)); candidates.append((a,r,phaseweight))
                if len(picked)>=(38 if short else 28):break
        # Locally resolve narrow interference minima. Preserve each distinct weight.
        refined=[]
        for a,r,wt in candidates:
            def cost(x):
                aa,rr=a+x[0]*.0001,r+x[1]
                if not .185<aa<(.299 if transit else .255) or not .75<=rr<=T*.498: return 1+abs(x[1])*.01
                return float(measures(aa,np.array([rr]),s,96 if transit else (24 if short else 48))[0] @ [1,1,wt,.8])
            res=minimize(cost,[0,0],method='Nelder-Mead',options=dict(maxiter=30,xatol=.045,fatol=1e-7,initial_simplex=[[0,0],[.85,0],[0,.65]]))
            aa,rr=float(a+res.x[0]*.0001),float(r+res.x[1]);
            if not any(abs(aa-b)<.000009 and abs(rr-q)<.22 for b,q,_ in refined): refined.append((aa,rr,s))
        allpts+=refined
    np.savez_compressed(dest/f'proposal_{node}.npz',amps=amps,ramps=rs,measures=grid)
    for w in extra: 
        q=w['flux'][node//2]; allpts.append((q['amplitude'],q['ramp_ns'],q.get('shape','sin2')))
    write(dest/f'proposals_{node}.json',allpts)
    print('CZ',node,'shortlist',len(allpts),flush=True);return allpts


def main():
    ap=argparse.ArgumentParser(); ap.add_argument('source'); ap.add_argument('tag'); ap.add_argument('--short-right',action='store_true'); ap.add_argument('--transit',action='store_true'); a=ap.parse_args()
    m=Screen(80,6,128,.5,25); w=load(folder(a.source)/'margin.json')['waveform']; r=Search(m,folder(a.tag),1800,100000,.99075,8.)
    extra=[load(folder(t)/'margin.json')['waveform'] for t in ['long','short','warm']]
    if a.short_right:
        left=load(folder('fringe')/'proposals_0.json')
        pts=[left,shortlist(m,w['flux'][1],r.path,extra,True)]
    else: pts=[shortlist(m,p,r.path,extra,transit=a.transit) for p in w['flux']]
    # Reuse commissioned chronological evaluator, replacing ONLY its proposals.
    joint.proposals=lambda _,p:pts[p['node']//2];joint.polish=lambda m,p,*v:v
    joint.joint(r,w,(max(map(len,pts))+1)**2+3);r.trace.close()
    write(r.path/'summary.json',dict(source=a.source,wall_seconds=time.monotonic()-r.t,evaluations=r.count,best=r.best,peak_RSS_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024))


if __name__=='__main__': main()
