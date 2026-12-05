"""Re-pair CZs with spectator-aware internal frame proposals (120 µm only)."""
import argparse
from copy import deepcopy
from pathlib import Path
import resource
import time
from ...screen.joint import halves,apply_row
from ...screen.model import BITS,KEYS,RESULTS,TARGET,TAU,Screen,load,np
from ...screen.train import Run,write


def diagonal(m,p):
    g=m.flux_gate(p['node'],p['amplitude'],p['ramp_ns'],p['hold_ns'],p.get('shape','sin2'))
    return sum((V*(G@V)).sum(axis=0) for b,G in zip(m.blocks,g) for V in [m.embed[b]])


def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('base',type=Path); ap.add_argument('library',type=Path); ap.add_argument('out',type=Path)
    args=ap.parse_args(); assert args.out.resolve().parent==RESULTS.resolve() and args.out.name.startswith('d120_')
    resource.setrlimit(resource.RLIMIT_AS,(3*2**30,3*2**30)); start=time.monotonic()
    m=Screen(120,ramp_steps=128); assert load(args.base)['gap_um']==load(args.library/'settings.json')['model']['gap_um']==120
    run=Run(m,args.out,1200,10); base=load(args.base)['waveform']; lib=load(args.library/'joint_library.json'); groups=[]; vectors=[]
    for side,key in enumerate(['left','right']):
        b=base['flux'][side]; d=diagonal(m,b); rows=[]; vec=[]; f0=np.array(base['frames'][2*side][1]);
        for p in [b,*[row['pulse'] for row in lib[key]]]:
            ratio=diagonal(m,p)*d.conj(); delta=[]
            for s in BITS.T.astype(bool): delta.append(np.angle(np.vdot(ratio[~s],ratio[s])))
            for parity in (range(2) if side==0 else (0,)):
                frame=f0+delta; frame[3]+=parity*np.pi
                row=dict(pulse=p,frame=frame.tolist()); w=deepcopy(base); apply_row(w,row,side); X=halves(m,w,side)
                # Compensating left D5 frame h also rotates both right-side Hs.
                # All undriven screen blocks conserve N. Pull exp(-ihN) back
                # onto the left columns; keep the output exp(+ihN) below.
                if side==0: X*=np.exp(-1j*(frame[3]-f0[3])*m.number)[:,None]
                rows.append(row); vec.append(X)
        groups.append(rows); vectors.append(np.array(vec)); print(key,len(rows),flush=True)
    F,B=vectors; lf=np.array([r['frame'] for r in groups[0]])-base['frames'][0][1]
    clock=TAU*base['physical_duration_ns']*np.array(m.freq)-np.sum([r[1] for r in base['frames']],axis=0)-base['output_calibration_angles_rad']
    rows=[]; dels=[]; best=None; ix=None
    for j,G in enumerate(B):
        rf=np.array(groups[1][j]['frame'])-base['frames'][2][1]; demod=(clock-rf-lf+lf[:,3,None])@BITS.T
        M=(G.conj().T@F)*np.exp(1j*demod)[:,:,None]; d=(M*TARGET).sum(axis=2); dz=np.zeros((len(F),4))
        for _ in range(8):
            for k,s in enumerate(BITS.T.astype(bool)):
                a=np.angle(d[:,s].sum(axis=1)*d[:,~s].sum(axis=1).conj()); d[:,s]*=np.exp(-1j*a)[:,None]; dz[:,k]+=a
        fro=(abs(M)**2).sum(axis=(1,2)); ol=(fro+abs(d.sum(axis=1))**2)/(16*17)
        mt=np.stack((ol,1-fro/16,1-np.linalg.eigvalsh(M.conj().transpose(0,2,1)@M)[:,0]),axis=1); rows.append(mt); dels.append(dz)
        i=np.lexsort((mt[:,2],np.maximum(.99-ol,0.)))[0]; rank=(max(.99-ol[i],0.),mt[i,2])
        if best is None or rank<best: best=rank; ix=(j,i)
    write(run.path/'joint_library.json',dict(base=base,left=groups[0],right=groups[1],axis_order=['right','left'],metrics=KEYS))
    np.savez_compressed(run.path/'joint_scores.npz',metrics=rows,output_delta_rad=dels)
    # Both parity choices and the best must replay with the explicit timed frames.
    for j,i in [(0,1),(len(B)//2,len(F)//2),ix]:
        w=deepcopy(base); apply_row(w,groups[0][i],0); apply_row(w,groups[1][j],1)
        w['output_calibration_angles_rad']=(base['output_calibration_angles_rad']+dels[j][i]).tolist()
        _,_,v=run.simulate(w,f'frames:{j}:{i}'); assert max(abs(v[k]-rows[j][i,n]) for n,k in enumerate(KEYS))<1e-9
    run.trace.close(); write(run.path/'summary.json',dict(best=run.best,grid=[len(B),len(F)],base=str(args.base),library=str(args.library),
          wall_seconds=time.monotonic()-start,peak_RSS_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024))


if __name__=='__main__': main()
