"""Combine independent IQ phase orbits at the full 210-state motif midpoint."""
import argparse
import resource
import time
from pathlib import Path
from ...screen.model import BITS, KEYS, RESULTS, TAU, TARGET, Screen, load, np
from ...screen.train import Run, phase_orbit, write
from ...screen.joint import halves
from scipy.stats import qmc


def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('base',type=Path); ap.add_argument('out',type=Path)
    ap.add_argument('--power',type=int,default=8); ap.add_argument('--seed',type=int,default=120)
    a=ap.parse_args(); start=time.monotonic(); assert a.out.resolve().parent==RESULTS.resolve() and a.out.name.startswith('d120_')
    resource.setrlimit(resource.RLIMIT_AS,(3*2**30,3*2**30)); rec=load(a.base); assert rec['gap_um']==120
    base=rec['waveform']; m=Screen(120,ramp_steps=128); run=Run(m,a.out,300,64)
    angles=[np.vstack([[0.,0.],TAU*qmc.Sobol(2,scramble=True,seed=a.seed+i).random_base2(a.power)]) for i in (0,1)]
    def wave(l,r): return phase_orbit(base,[*angles[0][l],*angles[1][r]],[l%2,r%2])
    F=np.array([halves(m,wave(l,0),0) for l in range(len(angles[0]))]); rows=[]; dels=[]
    # Baseline output plus orbit output changes appear only in demodulation, so
    # optimize the four explicit final Z deltas relative to the baseline gauge.
    clock=np.exp(1j*BITS@(TAU*base['physical_duration_ns']*np.array(m.freq)-np.sum([r[1] for r in base['frames']],axis=0)-base['output_calibration_angles_rad']))
    for r in range(len(angles[1])):
        M=(halves(m,wave(0,r),1).conj().T@F)*clock[:,None]; d=(M*TARGET).sum(axis=2); dz=np.zeros((len(F),4))
        for _ in range(8):
            for k in range(4):
                s=BITS[:,k].astype(bool); ph=np.angle(d[:,s].sum(axis=1)*d[:,~s].sum(axis=1).conj())
                d[:,s]*=np.exp(-1j*ph)[:,None]; dz[:,k]+=ph
        fro=(abs(M)**2).sum(axis=(1,2)); overlaps=(fro+abs(d.sum(axis=1))**2)/(16*17)
        rows.append(np.stack((overlaps,1-fro/16,1-np.linalg.eigvalsh(M.conj().transpose(0,2,1)@M)[:,0]),axis=1)); dels.append(dz)
    mt=np.array(rows); np.savez_compressed(run.path/'grid.npz',metrics=mt,dz=dels,left=angles[0],right=angles[1])
    run.simulate(base,'orbit:base'); seeds=[]
    for cutoff in (.99,.985,.975):
        n=0
        for flat in np.argsort(np.where(mt[:,:,0]>=cutoff,mt[:,:,2],np.inf).ravel()):
            r,l=np.unravel_index(flat,mt.shape[:2]);
            if mt[r,l,0]<cutoff: break
            x=np.r_[l%2*np.pi,angles[0][l],r%2*np.pi,angles[1][r]]
            if any(np.linalg.norm(np.angle(np.exp(1j*(x-v))))<1.0 for v in seeds): continue
            w=wave(l,r); w['output_calibration_angles_rad']=(base['output_calibration_angles_rad']+dels[r][l]).tolist()
            _,_,metric=run.simulate(w,f'orbit:{l},{r}'); err=max(abs(mt[r,l,j]-metric[k]) for j,k in enumerate(KEYS)); assert err<1e-9
            write(run.path/f'seed{cutoff}_{n}.json',dict(gap_um=120,waveform=w,screen_metrics=metric)); seeds.append(x); n+=1
            if n==3: break
    run.trace.close(); write(run.path/'summary.json',dict(base=str(a.base),seed=a.seed,grid=mt.shape[:2],best=run.best,
        chronological=run.count,wall_seconds=time.monotonic()-start,peak_RSS_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024))
    print(run.best,flush=True)


if __name__=='__main__': main()
