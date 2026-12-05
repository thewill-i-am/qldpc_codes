"""100 um only. Adaptive product search, with a full 210-state midpoint contraction.

Run as a module, pinned with taskset -c 4. Each generation retains its library,
explicit fitted output-Z deltas and scores, including non-feasible pairs.
"""
import argparse
import copy
import os
import resource
import time
from pathlib import Path

resource.setrlimit(resource.RLIMIT_AS, (3 * 2**30, 3 * 2**30))
from experiments.leakage_retune.screen.model import Screen, BITS, KEYS, TAU, TARGET, load, RESULTS, np
from experiments.leakage_retune.screen.joint import halves, apply_row, restart_seeds
from experiments.leakage_retune.screen.train import Run, cz_phases, write
from scipy.ndimage import minimum_filter


def proposal_grid(m, j, dense=False):
    """Find sharp interference fringes using small sectors only for proposals."""
    p = m.ref['flux'][j]; i = p['node']; T = 2*p['ramp_ns']+p['hold_ns']
    rs = np.r_[np.arange(.8, 12, .4), np.arange(12, 32, .8), np.arange(32, 100, 1.8), np.arange(100, 280, 4.)]
    # 11-20 and 11-02 intended crossings; fine enough to resolve the return fringes.
    amps = np.r_[np.arange(.206, .224, .000065), np.arange(.232, .252, .000065)]
    if dense:
        rs = (np.r_[np.arange(.8,32,.4),np.arange(32,95,.65),np.arange(95,166,1.1)] if j==0 else
              np.r_[np.arange(.8,20,.09),np.arange(20,37,.24),np.arange(37,65,.5)])
        # Separate bands for each slot; include negative as well as positive detuning.
        lo=.2145 if j==0 else .2090
        amps=np.r_[np.arange(lo,lo+.009,.000045),np.arange(lo+.020,lo+.030,.000045)]
    V = [m.embed[b, :][:, BITS.sum(axis=1)==k] for k,b in enumerate(m.blocks[:3])]
    proposals = []
    for shape in ['sin2', 'quintic']:
        u = (np.arange(32)+.5)/32
        z = np.r_[np.sin(np.pi*u/2)**2 if shape=='sin2' else u**3*(10-15*u+6*u*u), 1.]
        table = []
        for a in amps:
            gs = []
            for b in (1,2):
                e, Q = np.linalg.eigh(m.flux_splines[i][b](z*a)); qt = Q.transpose(0,2,1)
                x = (qt[0]@V[b])[None,:,:]
                phases = np.exp(-1j*TAU/32*e[:-1,None,:]*rs[None,:,None]); rotates = qt[1:]@Q[:-1]
                for rot, ph in zip(rotates, phases): x = rot @ (ph[:,:,None]*x)
                gs.append(x.transpose(0,2,1)@(np.exp(-1j*TAU*e[-1]*(T-2*rs[:,None]))[:,:,None]*x))
            h = m.flux_splines[i][0](z*a).ravel(); g = np.exp(-1j*TAU*(2*rs*h[:-1].mean()+(T-2*rs)*h[-1]))
            d1, d2 = [np.diagonal(G,axis1=1,axis2=2) for G in gs]; inds = np.flatnonzero(BITS.sum(axis=1)==2)
            c,t = 3-i,2-i; target = int(np.flatnonzero(inds==(1<<c)+(1<<t))[0])
            err = np.angle(-d2[:,target]*g*(d1[:,c]*d1[:,t]).conj())
            loss2 = (1-(abs(gs[1])**2).sum(axis=1)).max(axis=1)
            swap = 1-abs(d1).min(axis=1)**2
            table.append(np.stack([loss2, swap, err**2], axis=1))
        table = np.array(table)
        if dense:
            # Refine the amplitude on EACH fringe at each R. Nulls of survival
            # can be far narrower than the amplitude mesh. Sample the resulting
            # 1-D return curves around spectator minima as well as uniformly.
            for w in [.02,.001]:
                obj=table[:,:,0]+.09*table[:,:,1]+w*table[:,:,2]
                b,c,d=obj[:-2],obj[1:-1],obj[2:]; grad=(d-b)/2; curv=b+d-2*c
                k,v=np.where((c<b)&(c<d)&(table[1:-1,:,2]<1.0)&(np.diff(amps)[:-1,None]<.0001)&(np.diff(amps)[1:,None]<.0001))
                dx=-grad[k,v]/curv[k,v]; amp=amps[k+1]+.000045*dx
                score=c[k,v]+.5*dx*grad[k,v]
                # Distinct bins within each return branch, including weak-proxy
                # points: the other slot can cancel a residual at the endpoint.
                for a,r,sc in zip(amp,rs[v],score):
                    band=(shape,int((a-lo)/.0007),w)
                    proposals.append((band,float(sc),float(a),float(r),shape))
            continue
        for w in (.018,.18):
            obj = table[:,:,0]+.23*table[:,:,1]+w*table[:,:,2]
            mask = (minimum_filter(obj,size=(3,3),mode='nearest')==obj) & (table[:,:,2]<.95**2)
            ai,ri = np.where(mask)
            for k in np.argsort(obj[ai,ri]):
                a,r = amps[ai[k]],rs[ri[k]]; band = (shape,int(a>.23), int(np.searchsorted([3,9,25,90],r)),w)
                proposals.append((band,float(obj[ai[k],ri[k]]),float(a),float(r),shape))
    groups = {}
    for band,score,a,r,s in sorted(proposals):
        li = groups.setdefault(band,[])
        if not any(abs(b-a)<.00017 and abs(v-r)<(.75 if dense else 2) for b,v,_ in li): li.append((a,r,s))
    return list(dict.fromkeys(item for k in range(max(map(len,groups.values()))) for g in groups.values() for item in g[k:k+1]))


def row_for(m,w,j,item,ref):
    p = w['flux'][j].copy(); T=2*p['ramp_ns']+p['hold_ns']; i=p['node']; a,r,s=item
    p.update(amplitude=a,ramp_ns=r,hold_ns=T-2*r); p['shape']=s
    f = w['frames'][2*j][1].copy(); da = np.angle(np.exp(1j*(cz_phases(m,p)-ref)))
    f[i:i+2] = (np.array(f[i:i+2])+da).tolist()
    return dict(pulse=p,frame=f)


def product(m,w,rows,F,B):
    total = np.sum([r[1] for r in w['frames']],axis=0)+w['output_calibration_angles_rad']
    off = TAU*w['physical_duration_ns']*np.array(m.freq)-total
    d0 = np.array([r['frame'] for r in rows[0]])-w['frames'][0][1]
    assert not np.any(d0[:,2:]); scores=[]; angles=[]
    for row,G in zip(rows[1],B):
        off1 = off-(np.array(row['frame'])-w['frames'][2][1]); raw=G.conj().T@F
        M = raw*np.exp(1j*(off1-d0)@BITS.T)[:,:,None]; d=(M*TARGET).sum(axis=2); delta=np.zeros((len(F),4))
        for _ in range(8):
            for k in range(4):
                sel=BITS[:,k].astype(bool); a=np.angle(d[:,sel].sum(axis=1)*d[:,~sel].sum(axis=1).conj()); delta[:,k]+=a; d[:,sel]*=np.exp(-1j*a[:,None])
        fro=(abs(M)**2).sum(axis=(1,2)); worst=1-np.linalg.eigvalsh(M.conj().transpose(0,2,1)@M)[:,0]
        scores.append(np.stack([(fro+abs(d.sum(axis=1))**2)/(16*17),1-fro/16,worst],axis=1)); angles.append(delta)
    return np.array(scores),np.array(angles)


def pulse_tuple(p): return p['amplitude'],p['ramp_ns'],p.get('shape','sin2')


def search(args):
    m=Screen(100,6,args.steps,.5,25); w=load(args.start)['waveform']; rng=np.random.default_rng(args.seed)
    out=RESULTS/('d100_'+args.name); run=Run(m,out,3300,100000); run.simulate(w,'start')
    write(out/'parameters.json',vars(args)); ts=time.monotonic()
    bank=[{},{}]; incumbent=[[],[]]; refs=[cz_phases(m,p) for p in w['flux']]
    old=load(RESULTS/'joint100/joint_library.json')
    for g in range(args.generations):
        rows=[]; halves_=[]
        for j in range(2):
            if g==0:
                pts=[pulse_tuple(w['flux'][j])]+[pulse_tuple(row['pulse']) for row in old[['left','right'][j]]]
                if args.grids: pts+=proposal_grid(m,j,args.dense)[:args.grids]
            else:
                parents=incumbent[j]; pts=[pulse_tuple(w['flux'][j])]+parents.copy()
                sigA,sigR=[(.00015,2.5),(.000065,1.2),(.000032,.58),(.000016,.3)][min(g-1,3)]
                while len(pts)<args.n:
                    a,r,s=parents[rng.integers(len(parents))]; wid=rng.choice([.6,1,2.2]); a+=sigA*wid*rng.normal(); r+=sigR*wid*rng.normal()
                    if .18<a<.26 and .75<=r<300: pts.append((a,r,s))
            li=[]; x=[]
            for item in dict.fromkeys(pts):
                if item not in bank[j]:
                    row=row_for(m,w,j,item,refs[j]); cp=copy.deepcopy(w); apply_row(cp,row,j)
                    bank[j][item]=(row,halves(m,cp,j))
                row,h=bank[j][item]; li.append(row); x.append(h)
            rows.append(li); halves_.append(np.array(x))
        mt,delta=product(m,w,rows,*halves_); dest=out/f'g{g}'; dest.mkdir()
        write(dest/'joint_library.json',dict(base=w,left=rows[0],right=rows[1],metrics=KEYS,axis_order=['right','left']))
        np.savez_compressed(dest/'joint_scores.npz',metrics=mt,output_delta_rad=delta)
        checked=set(); incumbent=[[],[]]
        # Explore both low-leak initially imperfect gates and already feasible ones.
        for pen in (.025,.12,.6,3.,30.):
            cost=mt[:,:,2]+.15*mt[:,:,1]+pen*np.maximum(0,.9903-mt[:,:,0]); cost[mt[:,:,0]<.94]=2
            pos=np.unravel_index(np.argmin(cost),cost.shape); b,a=pos
            if pos not in checked:
                cp=copy.deepcopy(w); apply_row(cp,rows[0][a],0); apply_row(cp,rows[1][b],1)
                cp['output_calibration_angles_rad']=(cp['output_calibration_angles_rad']+delta[pos]).tolist()
                _,_,met=run.simulate(cp,f'g{g}:{b}:{a}:pen{pen}'); assert max(abs(mt[pos][k]-met[key]) for k,key in enumerate(KEYS))<1e-9
                write(dest/f'pen{pen}.json',dict(gap_um=100,waveform=cp,screen_metrics=met)); checked.add(pos)
            for j in range(2):
                opts=cost.min(axis=j); group=[]
                for ix in np.argsort(opts):
                    aa,rr,ss=pulse_tuple(rows[j][ix]['pulse'])
                    if any(ss==s and abs(aa-a)<.00010 and abs(rr-r)<2.5 for a,r,s in group): continue
                    group.append((aa,rr,ss))
                    if len(group)>=args.parents: break
                incumbent[j].extend(group)
        incumbent=[list(dict.fromkeys(li)) for li in incumbent]; print('generation',g,mt.shape,'seconds',time.monotonic()-ts,run.best,flush=True)
        write(dest/'receipt.json',dict(pairs=int(mt.shape[0]*mt.shape[1]),seconds=time.monotonic()-ts,replays=len(checked),best=run.best))
    run.trace.close()

if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('--start',required=True); ap.add_argument('--name',required=True)
    ap.add_argument('--dense',action='store_true')
    for k,v in [('steps',96),('seed',7100),('generations',5),('n',160),('parents',7),('grids',96)]: ap.add_argument('--'+k,type=int,default=v)
    a=ap.parse_args(); assert os.sched_getaffinity(0)=={4} and a.name.isidentifier(); search(a)
