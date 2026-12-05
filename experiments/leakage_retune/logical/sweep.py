"""Nominal Q1 reference sweep with the retuned 100 µm waveform frozen at a=1."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent; sys.dont_write_bytecode=True

def interior(a):
    from off import (ROOT,FULL,EXP,PINS,sha,np,archived_wave,check_wave,context,matrix,make_model,frame_from_waveform,
                     ContinuousPropagator,endpoint_map,audit,TARGET,signature,immutable_json,ROLES)
    from qldpc_study.coupling_sweep import scaled_system,CROSS_PAIRS
    gap,role=100,'reference'; n,dt=ROLES[role]; fn,pin=PINS[gap]; path=EXP/'modulation/pilots'/(fn+'.json'); assert sha(path)==pin
    assert a in (.25,.5,.75); w=json.loads(path.read_text())['waveform']; frozen=signature(w)
    parent=FULL/'d100-reference'; receipt=json.loads((parent/'result.json').read_text()); raw=parent/'endpoint.npz'
    assert sha(raw)==receipt['files']['endpoint.npz'] and receipt['gate']['passed']
    with np.load(raw,allow_pickle=False) as z: V=z['embedding']; assert z['waveform_sha256'].item()==frozen
    dest=ROOT/'results/leakage_retune/logical/q1-v1'/f'a{a:.2f}'; out=dest/'result.json'
    if out.exists():
        j=json.loads(out.read_text()); assert j['endpoint_sha256']==sha(dest/'endpoint.npz') and j['scale']==a and j['waveform_sha256']==frozen; return
    dest.mkdir(exist_ok=False,parents=True); start=time.monotonic()
    C,meta=matrix(gap); full=make_model(C,n); system=scaled_system(full,a)
    g=full.couplings_GHz.copy()
    for i,k in CROSS_PAIRS: g[i,k]*=a; g[k,i]*=a
    assert np.array_equal(g,system.couplings_GHz) and all(x is y for x,y in zip(full.modes,system.modes))
    ctx=context(w,check_wave(w,archived_wave()),system,full); f=frame_from_waveform(w,full)
    pc=json.loads((parent/'controls.json').read_text()); assert pc['pulse_boundaries_ns']==ctx.boundaries() and [vars(p) for p in ctx.microwave]==pc['compiled_iq']
    def obs(_,t,kind): assert kind=='driven_or_ramp'; print(a,t,flush=True)
    r=ContinuousPropagator(system,{'eigenvector_prefixes':[]}).cycle(ctx,V,V,dt,np.zeros(4),ctx.start_ns,observer=obs)
    assert r['steps']==receipt['steps'] and np.array_equal(r['offsets'],f.offsets_rad)
    M=endpoint_map(r['raw_map'],r['offsets'],f.duration_ns,full); ck,_=audit(V,r['states'],r['raw_map'],M,f.nominal_f01_GHz,f.duration_ns,r['offsets'],n)
    with (dest/'endpoint.npz').open('xb') as fd:
        np.savez_compressed(fd,states=r['states'],embedding=V,raw_map=r['raw_map'],computational_map=M,target=TARGET,
                            frame_duration_ns=np.array(f.duration_ns),frame_offsets_rad=r['offsets'],nominal_f01_GHz=np.array(f.nominal_f01_GHz),
                            waveform_sha256=np.array(frozen))
    immutable_json(out,dict(gap_um=100,scale=a,role=role,gate=ck['gate'],isometry=ck['states_isometry_defect'],steps=r['steps'],
        waveform_sha256=frozen,matrix=meta,level=n,dt_ns=dt,parent_sha256=sha(parent/'result.json'),endpoint_sha256=sha(dest/'endpoint.npz'),seconds=time.monotonic()-start))

def queue():
    # Start each interior point only after its particular off lane finishes, keeping <=4 dynamics workers and 8 GiB total.
    from concurrent.futures import ThreadPoolExecutor
    root=HERE.parents[2]; off=root/'results/leakage_retune/logical/off-v1'; out=off.parent/'q1-v1'; out.mkdir(exist_ok=True)
    def lane(spec):
        a,waitgap,cpu=spec; parent=off/f'd{waitgap}-basis/result.json'; end=time.monotonic()+28*3600
        while not parent.exists():
            if time.monotonic()>end: raise TimeoutError('Off lane did not finish')
            time.sleep(20)
        with (out/f'a{a:.2f}.log').open('a') as log:
            subprocess.run(['prlimit','--as=2147483648:2147483648','--','taskset','-c',str(cpu),sys.executable,'-I','-B',str(Path(__file__).resolve()),
                            '--scale',str(a)],cwd=root,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=28800)
        print('Q1 interior finished:',a,flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool: list(pool.map(lane,[(.25,80,0),(.5,100,2),(.75,160,6)]))

if __name__=='__main__':
    sys.path.insert(0,str(HERE)); p=argparse.ArgumentParser(description=__doc__); g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--queue',action='store_true'); g.add_argument('--scale',type=float,choices=(.25,.5,.75)); args=p.parse_args()
    if args.queue: queue()
    else: interior(args.scale)
