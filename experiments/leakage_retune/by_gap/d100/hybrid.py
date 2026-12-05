"""Replay independently calibrated long-pilot / ML IQ on selected return curves."""
import argparse
import copy
import os
import resource

resource.setrlimit(resource.RLIMIT_AS,(3*2**30,3*2**30))
from experiments.leakage_retune.screen.model import Screen,RESULTS,ROOT,KEYS,baseline,load,np
from experiments.leakage_retune.screen.train import Run,cz_phases,phase_orbit,write
from experiments.leakage_retune.screen.joint import halves,apply_row
from .search import product,pulse_tuple,row_for
from scipy.stats import qmc


def main(a):
    assert os.sched_getaffinity(0)=={4} and a.name.isidentifier(); m=Screen(100,6,128,.5,25)
    dest=RESULTS/('d100_'+a.name); run=Run(m,dest,700,1200,goal=.99012,penalty=7.)
    w=load(a.start)['waveform']; pilot=ROOT/'experiments/leakage_retune/screen/pilots'
    sources=[('incumbent',w),('long',load(pilot/'gap100.json')['waveform']),('short',load(pilot/'gap100_short.json')['waveform']),('ML',baseline())]
    sources += [(str(p.relative_to(ROOT)),load(p)['waveform']) for p in sorted((RESULTS/'d100_multi').glob('s*/candidate.json'))]
    rows=[]; both=[]; samples=qmc.Sobol(4,scramble=True,seed=395).random_base2(5)
    for j in (0,1):
        pulses=[pulse_tuple(old['flux'][j]) for _,old in sources]; side=['left','right'][j]
        for g in sorted((RESULTS/'d100_fringes').glob('g*')):
            lib=load(g/'joint_library.json'); mt=np.load(g/'joint_scores.npz')['metrics']
            for pen in (.15,2.):
                cost=(mt[:,:,2]+.4*mt[:,:,1]+pen*np.maximum(.9901-mt[:,:,0],0.)).min(axis=j); taken=[]
                for ix in np.argsort(cost):
                    amp,r,s=pulse_tuple(lib[side][ix]['pulse'])
                    if any(abs(amp-b)<.00008 and abs(r-v)<1.4 and s==ss for b,v,ss in taken): continue
                    taken.append((amp,r,s))
                    if len(taken)>=7:break
                pulses+=taken
        pulses=list(dict.fromkeys(pulses)); li=[]; H=[]; i=2*j; sl=slice(4*j,4*j+4)
        for src,old in sources:
            ref=cz_phases(m,old['flux'][j]); refbase=copy.deepcopy(w)
            refbase['frames'][2*j][1][i:i+2]=old['frames'][2*j][1][i:i+2]
            # Frame events from earlier slots are fixed before any product.
            prior=sum(ev[1][i+1] for ev in w['frames'][:2*j])-sum(ev[1][i+1] for ev in old['frames'][:2*j])
            refbase['microwave'][sl]=copy.deepcopy(old['microwave'][sl]);
            for p in refbase['microwave'][sl]: p['phase_offset']+=prior
            for k,item in enumerate(pulses):
                row=row_for(m,refbase,j,item,ref); cp=copy.deepcopy(refbase); apply_row(cp,row,j)
                for orbit in (0,1,2):
                    idx=(k*2+orbit)%len(samples); x=np.zeros(4) if not orbit else samples[idx]*2*np.pi; bits=[0,0] if not orbit else [idx&1,(idx>>1)&1]
                    cp2=phase_orbit(cp,x,bits); li.append(dict(**row,microwave=cp2['microwave'][sl],origin=src,orbit=orbit))
                    H.append(halves(m,cp2,j))
        rows.append(li); both.append(np.array(H)); print('hybrid side',j,len(li),flush=True)
    mt,delta=product(m,w,rows,*both); write(dest/'library.json',dict(base=w,left=rows[0],right=rows[1],axis_order=['right','left'],metrics=KEYS))
    np.savez_compressed(dest/'scores.npz',metrics=mt,output_delta_rad=delta)
    for label,obj in [('feasible',mt[:,:,2]+np.where(mt[:,:,0]<.99,100,0)),('mean',mt[:,:,1]+np.where(mt[:,:,0]<.99,100,0)),('weak',mt[:,:,2]+.3*mt[:,:,1]+.25*np.maximum(.99012-mt[:,:,0],0.))]:
        b,l=np.unravel_index(np.argmin(obj),obj.shape); cp=copy.deepcopy(w)
        for j,ix in enumerate([l,b]):
            row=rows[j][ix]; apply_row(cp,row,j); cp['microwave'][4*j:4*j+4]=row['microwave']
        cp['output_calibration_angles_rad']=(cp['output_calibration_angles_rad']+delta[b,l]).tolist()
        _,_,met=run.simulate(cp,f'{label}:{b}:{l}'); assert max(abs(np.array([met[k] for k in KEYS])-mt[b,l]))<1e-9
        write(dest/f'{label}.json',dict(gap_um=100,waveform=cp,source=[int(b),int(l)],screen_metrics=met)); print(label,met,flush=True)
    run.optimize(load(dest/'weak.json')['waveform'],'all',a.it,1.3); run.trace.close(); write(dest/'receipt.json',dict(pairs=int(mt.size//3),trials=run.count,best=run.best))

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--name',required=True); p.add_argument('--start',required=True); p.add_argument('--it',type=int,default=12); main(p.parse_args())
