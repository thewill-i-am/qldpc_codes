"""Local derivative-free search of the selected fixed-duration CZ flanks."""
import argparse
import copy
import os
import resource
import time
resource.setrlimit(resource.RLIMIT_AS,(3*2**30,3*2**30))
from experiments.leakage_retune.screen.model import Screen,KEYS,RESULTS,load,np
from experiments.leakage_retune.screen.train import Run,BudgetStop,write
from experiments.leakage_retune.screen.basins import refit_output
from experiments.leakage_retune.screen.joint import apply_row,halves
from experiments.leakage_retune.screen.train import cz_phases
from .search import pulse_tuple,row_for,product
from scipy.optimize import minimize


def mix(m,run,A,B):
    rows=[]; H=[]
    for j in (0,1):
        li=[]; hs=[]; node=2*j+1; sl=slice(4*j,4*j+4); bases=[cz_phases(m,w['flux'][j]) for w in [A,B]]
        for seed in (A,B):
            item=pulse_tuple(seed['flux'][j]); ca=copy.deepcopy(A); cb=copy.deepcopy(B)
            ra=row_for(m,A,j,item,bases[0]); rb=row_for(m,B,j,item,bases[1]); apply_row(ca,ra,j);apply_row(cb,rb,j)
            for x in np.linspace(0,1,9):
                cp=copy.deepcopy(ca)
                for p,b in zip(cp['microwave'][sl],cb['microwave'][sl]):
                    for key in ('scale','detuning_MHz','drag_ns'): p[key]+=float(x*(b[key]-p[key]))
                    diff=sum(ev[1][node] for ev in ca['frames'] if ev[0]<=p['start_ns'])-sum(ev[1][node] for ev in cb['frames'] if ev[0]<=p['start_ns'])
                    p['phase_offset']+=float(x*np.angle(np.exp(1j*(b['phase_offset']+diff-p['phase_offset']))))
                li.append(dict(**ra,microwave=cp['microwave'][sl],fraction=float(x))); hs.append(halves(m,cp,j))
        rows.append(li); H.append(np.array(hs))
    mt,delta=product(m,A,rows,*H); write(run.path/'mix_library.json',dict(base=A,left=rows[0],right=rows[1],metrics=KEYS,axis_order=['right','left']))
    np.savez_compressed(run.path/'mix_scores.npz',metrics=mt,output_delta_rad=delta)
    cost=mt[:,:,2]+np.where(mt[:,:,1]>.001,1,0)+np.where(mt[:,:,0]<.99003,2,0); pos=np.unravel_index(np.argmin(cost),cost.shape); b,l=pos
    w=copy.deepcopy(A)
    for j,ix in enumerate((l,b)):
        r=rows[j][ix]; apply_row(w,r,j); w['microwave'][4*j:4*j+4]=r['microwave']
    w['output_calibration_angles_rad']=(w['output_calibration_angles_rad']+delta[pos]).tolist(); _,_,v=run.simulate(w,f'mix:{b}:{l}')
    assert max(abs(mt[pos]-[v[k] for k in KEYS]))<1e-9
    return w,v


def main(a):
    assert os.sched_getaffinity(0)=={4}; m=Screen(100,6,128,.5,41); out=RESULTS/'d100_touchup'; run=Run(m,out,a.seconds,999)
    best=None; write(out/'parameters.json',vars(a));
    try:
        mixed,v=mix(m,run,load(a.mean)['waveform'],load(a.worst)['waveform']); ol,mean,worst=[v[k] for k in KEYS]
        best=((max(0.,.99-ol),mean>.001,worst,mean),mixed); write(out/'threshold_best.json',dict(waveform=mixed,gap_um=100,screen_metrics=v))
        for src,beta in [('mix',1.5),(a.mean,10.),(a.worst,.4)]:
            w=mixed if src=='mix' else load(src)['waveform'];
            for it,j in enumerate((1,0,1,0)):
                p=w['flux'][j]; amp,r,s=pulse_tuple(p)
                ref=cz_phases(m,p); win=[None,None]
                def fun(x):
                    nonlocal best
                    cp=copy.deepcopy(w); row=row_for(m,w,j,(amp+x[0]*.000012,r+.18*x[1],s),ref); apply_row(cp,row,j); refit_output(m,cp)
                    _,_,v=run.simulate(cp,f'{src}:{it}:{x.tolist()}'); ol,mean,worst=[v[k] for k in KEYS]; cost=worst+beta*mean+(beta+5)*max(0.,.99006-ol)
                    key=(max(0.,.99-ol),mean>.001,worst,mean)
                    if best is None or key<best[0]: best=(key,cp); write(out/'threshold_best.json',dict(waveform=cp,gap_um=100,screen_metrics=v))
                    if win[0] is None or cost<win[0]: win[:]=[cost,cp]
                    return cost
                minimize(fun,[0.,0.],method='Nelder-Mead',options=dict(maxfev=32,xatol=.004,fatol=1e-8,initial_simplex=[[0,0],[1,0],[0,1]])); w=win[1]
    except BudgetStop:pass
    run.trace.close(); write(out/'receipt.json',dict(trials=run.count,seconds=time.monotonic()-run.t,best=run.best))

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--mean',required=True); p.add_argument('--worst',required=True); p.add_argument('--seconds',type=int,default=125); main(p.parse_args())
