"""Extract previously simulated joint CZ clock basins for modulated retraining."""
import argparse
from pathlib import Path
from .model import OUT,KEYS,np,load,deepcopy
from .train import write

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--joint',type=Path,required=True)
    ap.add_argument('--rise',type=float,nargs=2,default=(0,300)); ap.add_argument('--amplitude',type=float,nargs=2,default=(.16,.28))
    ap.add_argument('--gap',required=True,type=int); ap.add_argument('--out',type=Path,required=True); ap.add_argument('--count',type=int,default=4); a=ap.parse_args()
    if not a.out.resolve().is_relative_to(OUT.resolve()): ap.error('new modulation results directory required')
    a.out.mkdir(exist_ok=False,parents=True); meta=load(a.joint/'settings.json'); assert meta['model']['gap_um']==a.gap; lib=load(a.joint/'joint_library.json')
    with np.load(a.joint/'joint_scores.npz') as z: mt=z['metrics']; angles=z['output_delta_rad']
    scores=mt[:,:,2]+.3*mt[:,:,1]+2*np.maximum(0.,.99-mt[:,:,0]); n=0; taken=[]
    for idx in np.argsort(scores.ravel()):
        j,i=np.unravel_index(idx,scores.shape); p=lib['right'][j]['pulse']; r=p['ramp_ns']; A=p['amplitude']
        if not a.rise[0]<=r<=a.rise[1] or not a.amplitude[0]<=A<=a.amplitude[1]: continue
        if any(abs(r-rr)<4 and abs(A-aa)<.001 for aa,rr in taken): continue
        w=deepcopy(lib['base']); taken.append((A,r))
        for k,row in enumerate((lib['left'][i],lib['right'][j])): w['flux'][k]=row['pulse']; w['frames'][2*k][1]=row['frame']
        w['output_calibration_angles_rad']=(w['output_calibration_angles_rad']+angles[j,i]).tolist(); n+=1
        write(a.out/f'seed{n}.json',dict(gap_um=a.gap,waveform=w,old_screen_metrics=dict(zip(KEYS,mt[j,i])),source=str(a.joint),indices=[int(i),int(j)]))
        if n>=a.count: break
    if n==0: raise ValueError('no basins')

if __name__=='__main__': main()
