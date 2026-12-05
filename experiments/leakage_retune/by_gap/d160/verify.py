"""Refined chronological readback, leakage witness, and optional fixed-frame sensitivity."""
import argparse
import copy
import os
import resource
import time
import json
import sys
from pathlib import Path

from experiments.leakage_retune.screen.model import Screen, RESULTS, BITS, KEYS, TAU, np, load, digest
from experiments.leakage_retune.screen.train import Run, write
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'validation'))
from experiments.leakage_retune.validation.spec import check_wave, archived_wave


def witness(m,W,M,w):
    gram=np.eye(16)-M.conj().T@M; le,Q=np.linalg.eigh(gram); v=Q[:,-1]; x=W@v; x[m.embed.any(axis=1)]=0
    labels=[]
    for b,V in zip(m.blocks,m.V): labels.extend(''.join(map(str,row)) for row in m.labels[b][(V**2).argmax(axis=0)])
    def leading(vals,keys): return [(keys[i],float(vals[i])) for i in np.argsort(vals)[::-1][:8]]
    state=m.embed@v; now=w['start_ns']; stages=[]; leak=~m.embed.any(axis=1)
    for p in sorted(w['microwave']+w['flux'],key=lambda p:p['start_ns']):
        t=p['start_ns']; i=p['node']; state*=np.exp(-1j*TAU*m.idle_e*(t-now))
        if 'ramp_ns' in p:
            for b,G in zip(m.blocks,m.flux_gate(i,p['amplitude'],p['ramp_ns'],p['hold_ns'],p.get('shape','sin2'))): state[b]=G@state[b]
            now=t+2*p['ramp_ns']+p['hold_ns']; kind='CZ'
        else:
            T=p['duration_ns']; fc=p['carrier_GHz']; df=p['detuning_MHz']*.001; f=fc+df
            phi=TAU*(fc*(t-p['origin_ns'])-df*T/2)+p['phase']+p['phase_offset']-sum(row[1][i] for row in w['frames'] if row[0]<=t+1e-10)
            U=m.iq_base(i,f,T,p['angle']*p['scale']/(np.pi*T),p['drag_ns']); state=np.exp(-1j*(TAU*f*T+phi)*m.number)*(U@(np.exp(1j*phi*m.number)*state)); now=t+T; kind='IQ'
        stages.append(dict(after=kind,node=i,time_ns=now,leakage=float(np.sum(abs(state[leak])**2))))
    state*=np.exp(-1j*TAU*m.idle_e*(w['end_ns']-now)); assert np.linalg.norm(state-W@v)<1e-8
    return dict(leakage_eigenvalues=le.tolist(),input_weights=leading(abs(v)**2,[''.join(map(str,row)) for row in BITS]),
                stages_for_final_worst_input=stages,leaked_output_share_by_dominant_dressed_label=leading(abs(x)**2/np.vdot(x,x).real,labels))


def export(src,goal,name):
    """Select a saved full waveform subject to a tighter overlap margin."""
    assert src.name.startswith('d160_') and src.parent.resolve()==RESULTS.resolve() and '/' not in name
    with (src/'trials.jsonl').open() as f:
        row=min(map(json.loads,f),key=lambda x:(max(0,goal-x['screen_metrics'][KEYS[0]]),x['screen_metrics'][KEYS[2]]))
    write(src/name,{**row,'model':load(src/'settings.json')['model'],'status':'REDUCED_ENDPOINT_SCREEN_ONLY'})


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('out'); p.add_argument('files',nargs='+'); p.add_argument('--sensitivity',action='store_true'); p.add_argument('--freeze',action='store_true'); a=p.parse_args()
    assert os.sched_getaffinity(0)=={8} and a.out.startswith('d160_') and '/' not in a.out
    resource.setrlimit(resource.RLIMIT_AS,(3*1024**3,3*1024**3)); t=time.monotonic()
    m=Screen(160,ramp_steps=256,iq_dt=.25,knots=41); run=Run(m,RESULTS/a.out,600,1000,.9906)
    rows=[]; waves=[]
    for path in a.files:
        rec=load(path); assert rec['gap_um']==160; w=rec['waveform']; check_wave(w,archived_wave()); waves.append(w)
        W,M,mt=run.simulate(w,f'frozen:{path}'); rows.append(dict(source=path,source_sha256=digest(Path(path)),metrics=mt,witness=witness(m,W,M,w)))
    i=min(range(len(rows)),key=lambda i:(max(.99-rows[i]['metrics'][KEYS[0]],0),rows[i]['metrics'][KEYS[2]])); base=waves[i]; tests=[]
    if a.freeze:
        path=Path(__file__).with_name('candidate.json'); assert not path.exists()
        write(path,dict(gap_um=160,waveform=base,screen_metrics=rows[i]['metrics'],model=m.spec,status='FROZEN_REDUCED_ENDPOINT_SCREEN_ONLY',
                        source=rows[i]['source'],source_sha256=rows[i]['source_sha256'],readback=str(run.path.relative_to(RESULTS.parent.parent.parent))))
        check_wave(load(path)['waveform'],archived_wave()); write(run.path/'freeze.json',dict(filename=str(path.name),sha256=digest(path),selected_index=i))
    if a.sensitivity:
        for family,j,step in [('amplitude',0,.000002),('amplitude',1,.000002),('ramp_ns',0,.02),('ramp_ns',1,.02),('IQ_scale',None,.001),('detuning_MHz',None,.01)]:
            for sign in [-1,1]:
                w=copy.deepcopy(base); d=sign*step; direct=[]
                if j is not None:
                    w['flux'][j][family]+=d
                    if family=='ramp_ns': w['flux'][j]['hold_ns']-=2*d
                else:
                    for pulse in w['microwave']:
                        if family=='IQ_scale': pulse['scale']*=1+d
                        else: pulse[family]+=d
                        direct.append(pulse['start_ns'])
                if any(abs(p['detuning_MHz'])>5 for p in w['microwave']):
                    tests.append(dict(family=family,index=j,step=d,status='OUTSIDE_FIXED_IQ_DOMAIN')); continue
                _,_,mt=run.simulate(w,f'sensitivity:{family}:{j}:{d}',direct)
                tests.append(dict(family=family,index=j,step=d,metrics=mt))
    hwm=next(int(s.split()[1])/1024 for s in Path('/proc/self/status').read_text().splitlines() if s.startswith('VmHWM:'))
    run.trace.close(); write(run.path/'readback.json',dict(rows=rows,sensitivity=tests,model=m.spec,wall_s=time.monotonic()-t,process_VmHWM_MiB=hwm,AS_limit_bytes=resource.getrlimit(resource.RLIMIT_AS)[0],ru_maxrss_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024))
