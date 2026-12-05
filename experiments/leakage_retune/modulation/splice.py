"""Coherent full-space contraction of distinct trained left/right pulse basins."""
import argparse
from pathlib import Path
import resource
import signal
import time
from .model import Modulated,OUT,BITS,TARGET,FIELD,KEYS,TAU,np,load,deepcopy,with_zeros,validate,digest,metrics
from .train import write
from .bank import half

def total(w): return np.array(w['output_calibration_angles_rad'])+np.sum([row[1] for row in w['frames']],axis=0)

def combine(left,right,delta):
    w=deepcopy(left); w['flux'][1]=deepcopy(right['flux'][1]); w['frames'][2:]=deepcopy(right['frames'][2:]); w['microwave'][4:]=deepcopy(right['microwave'][4:])
    df=np.sum([np.array(a[1])-b[1] for a,b in zip(left['frames'][:2],right['frames'][:2])],axis=0)
    for p in w['microwave'][4:]: p['phase_offset']+=float(df[p['node']])
    w['output_calibration_angles_rad']=(np.r_[total(left)[:2],total(right)[2:]]-np.sum([row[1] for row in w['frames']],axis=0)+delta).tolist(); return w

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--gap',required=True,type=int,choices=(80,100,120,160)); ap.add_argument('--sources',nargs='+',type=Path,required=True); ap.add_argument('--out',required=True,type=Path)
    ap.add_argument('--variants',type=int,default=16); ap.add_argument('--substeps',type=int,default=4); ap.add_argument('--seed',type=int,default=907); ap.add_argument('--seconds',type=int,default=450); a=ap.parse_args()
    out=a.out.resolve(); K=len(a.sources)*a.variants
    if not out.is_relative_to(OUT.resolve()) or not 1<=K<=360 or not 10<=a.seconds<=1500: ap.error('invalid budget')
    cap=min(x for x in (*resource.getrlimit(resource.RLIMIT_AS),3*1024**3) if x>0); resource.setrlimit(resource.RLIMIT_AS,(cap,cap)); signal.alarm(a.seconds); t=time.monotonic(); out.mkdir(exist_ok=False,parents=True)
    m=Modulated(a.gap,substeps=a.substeps); rng=np.random.default_rng(a.seed); waves=[]; fs=[]; origins=[]; bal=[]
    for side in (0,1):
        W=[]; mats=[]; offs=[]; desc=[]; local=[]
        for l,path in enumerate(a.sources):
            rec=load(path); w=rec['waveform']; validate(w)
            if any(FIELD not in p for p in w['flux']): w=with_zeros(w)
            G=m.flux(w['flux'][side],m.m.I.astype(complex))[0]; Gb=np.linalg.norm(G.conj().T@G-m.m.I,2)
            if Gb>1e-7: raise ArithmeticError('bad flux gate')
            for j in range(a.variants):
                wt=deepcopy(w); vis=(rng.uniform(-np.pi,np.pi,2) if j else [0.,0.]); v,s=vis; bit=np.pi*(j%2) if j else 0.
                for h,d in enumerate([bit,v,2*v-bit,s]): wt['microwave'][4*side+h]['phase_offset']+=float(d)
                wt['output_calibration_angles_rad'][2*side]+=float(bit); wt['output_calibration_angles_rad'][2*side+1]+=float(2*(v-s))
                X=half(m,wt,side,G); M=m.m.embed.T@X; local.append((1-np.linalg.eigvalsh(M.conj().T@M)[0],1-np.vdot(M,M).real/16))
                W.append(wt); mats.append(X); offs.append(total(wt)[2*side:2*side+2]); desc.append(dict(source=l,variant=j,phase_bit_rad=bit,v_rad=v,s_rad=s))
        waves.append(W); fs.append(np.array(mats)); origins.append((desc,np.array(offs))); bal.append(local)
    clock=TAU*waves[0][0]['physical_duration_ns']*np.array(m.m.freq); F,B=fs; angles=[]; scores=[]
    for j,b in enumerate(B):
        df=np.column_stack((origins[0][1],np.repeat(origins[1][1][j][None],len(F),axis=0)))
        M=(b.conj().T@F)*np.exp(1j*(clock-df)@BITS.T)[:,:,None]; d=(TARGET*M).sum(axis=2); delta=np.zeros((len(F),4))
        for _ in range(10):
            for n in range(4):
                sel=BITS[:,n]>0; q=np.angle(d[:,sel].sum(axis=1)*d[:,~sel].sum(axis=1).conj()); delta[:,n]+=q; d[:,sel]*=np.exp(-1j*q)[:,None]
        fro=(abs(M)**2).sum(axis=(1,2)); ol=(fro+abs(d.sum(axis=1))**2)/(16*17); lc=1-fro/16; wc=1-np.linalg.eigvalsh(M.conj().transpose(0,2,1)@M)[:,0]
        angles.append(delta); scores.append(np.stack([ol,lc,wc],axis=1))
    grid=np.array(scores); cost=grid[:,:,2]+.3*grid[:,:,1]+8*np.maximum(0.,.9906-grid[:,:,0]); np.savez_compressed(out/'grid.npz',metrics=grid,objective=cost,angle_delta=angles,half_worst_mean=bal)
    write(out/'library.json',dict(gap_um=a.gap,sources=[dict(path=str(p),sha256=digest(p),candidate=load(p)) for p in a.sources],left=origins[0][0],right=origins[1][0],axes=['right','left'],keys=KEYS,seed=a.seed,variants=a.variants,model=m.spec))
    def save(j,i,name):
        w=combine(waves[0][i],waves[1][j],angles[j][i]); mt=m.evaluate(w)
        if max(abs(mt[k]-grid[j,i,n]) for n,k in enumerate(KEYS))>1e-8: raise ArithmeticError('splice replay differs from bank')
        write(out/(name+'.json'),dict(gap_um=a.gap,waveform=w,screen_metrics=mt,objective=cost[j,i],indices=[int(j),int(i)],status='MODULATED_REDUCED_SCREEN_ONLY'))
        print(name,i,j,mt,flush=True)
    for name,scores_ in [('feasible',np.where(grid[:,:,0]>=.9903,grid[:,:,2],1-grid[:,:,0]+1)),('low',grid[:,:,2]+.3*grid[:,:,1]+.25*np.maximum(0.,.99-grid[:,:,0]))]:
        seen=set(); n=0
        for x in np.argsort(scores_.ravel()):
            j,i=np.unravel_index(x,scores_.shape); pair=(origins[0][0][i]['source'],origins[1][0][j]['source'])
            if pair in seen: continue
            save(j,i,name+str(n)); n+=1; seen.add(pair)
            if n==6: break
    write(out/'summary.json',dict(evals=K*K,seconds=time.monotonic()-t,peak_RSS_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024))

if __name__=='__main__': main()
