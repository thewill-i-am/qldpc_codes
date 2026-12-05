"""Constrained local coherent-return search in the selected scattering basins."""
from chronology import *
from scipy.optimize import minimize

def run(gap):
    record=load(OUT/f'chronology_{gap}.json');w0=waveform();full=Replay(gap,5,160);screen=Replay(gap,5,56)
    ref=Replay(100,4,256);refsing=[]
    for p in w0['flux']:
        raw=ref.Vd.T@ref.flux(p)@ref.Vd;refsing.append(single_angles(raw))
    overlap_fixed=record['archive']['average_target_overlap'];rows=[]
    def evaluate(sim,pa):
        w=deepcopy(w0);w['flux']=pa;errs=[]
        for k,p in enumerate(pa):
            m=sim.Vd.T@sim.flux(p)@sim.Vd
            delta=np.angle(np.exp(1j*(single_angles(m)-refsing[k])));w['frames'][2*k][1]=(w['frames'][2*k][1]+delta).tolist()
            errs.append(signed_pi(phases(m[None],p['node']))[0].tolist())
        M,W=sim.evolve(w);a=fit(M);w['output_calibration_angles_rad']=(w['output_calibration_angles_rad']+a).tolist()
        Mf=np.exp(-1j*(BITS@a))[:,None]*M;d=metrics(Mf);loss=1-d['average_target_overlap'];L=d['worst_final_leakage'];avg=d['average_final_leakage']
        # Phase is gauge invariant, spectator-resolved. Penalise substantially
        # missing pi even when the two errors partially cancel in the composite.
        err=np.max(abs(np.array(errs)));score=L+avg+.45*loss+3*max(0, max(.99,overlap_fixed)-1+loss)+max(err-.12,0)**2
        return score,w,dict(**d,score=score,conditional_pi_errors_rad=errs,overlap_before_output_fit=metrics(M)['average_target_overlap'])
    seeds=[]
    for row in sorted(record['combinations'],key=lambda r:r['score']):
        i,j=row['slot_indices'];seed=[record['slots'][0][i]['pulse'],record['slots'][1][j]['pulse']]
        # One baseline-like basin + two distinct first-CZ interference basins.
        if all(abs(x[0]['ramp_ns']-seed[0]['ramp_ns'])>12 for x in seeds):seeds.append(seed)
        if len(seeds)==3:break
    best=None
    for sidx,seed in enumerate(seeds):
        history=[]
        def obj(x):
            pulses=deepcopy(seed)
            for k,p in enumerate(pulses):
                p['ramp_ns']=seed[k]['ramp_ns']+x[2*k+1];p['hold_ns']=param(seed[k])-2*p['ramp_ns'];p['amplitude']+=x[2*k]*.0001
            score,w,d=evaluate(screen,pulses);history.append((score,x.copy(),pulses));return score
        # Amplitude unit is about .28 MHz on this part of the local spectrum.
        # Start simplices in the local spectral basin; no random perturbations.
        bounds=[(-4,4),(-7.5,7.5),(-4,4),(-7.5,7.5)]
        result=minimize(obj,np.zeros(4),method='Nelder-Mead',bounds=bounds,options=dict(initial_simplex=np.vstack([np.zeros(4),np.diag([.65,1.2,.65,1.2])]),maxfev=200,xatol=.008,fatol=1e-7))
        win=min(history,key=lambda t:t[0]);sf,w,d=evaluate(full,win[2]);rows.append(dict(seed=seed,coarse_score=win[0],fine=d,evals=result.nfev,waveform=w))
        if best is None or sf<best[0]:best=(sf,w,d)
        screen.bound.clear();full.bound.clear()
    # Reevaluate seeds too: local optimisation at coarse edge resolution may regress.
    for seed in seeds:
        sf,w,d=evaluate(full,seed)
        if sf<best[0]:best=(sf,w,d)
    score,w,d=best;M,W=full.evolve(w);assert abs(metrics(M)['average_target_overlap']-d['average_target_overlap'])<1e-10
    dump(f'warm_start_{gap}.json',dict(gap_um=gap,waveform=w));dump(f'polish_{gap}.json',dict(model='four-mode exchange/drive-RWA motif surrogate',
        gap_um=gap,selected=d,charge_return=breakdown(W,full.V,M,full.states),basins=rows));print(gap,d,w['flux'],flush=True)

if __name__=='__main__':
    for g in (map(int,sys.argv[1:]) if len(sys.argv)>1 else [80,100,120,160]):run(g)
