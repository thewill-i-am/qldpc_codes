"""Optional coarse single-grid holdout using the independent physical pulse source.

Uses the sibling validator's parser/trace audit and the stock full tensor split.
The reduced modulation dynamics and optimizer are not imported in this process.
"""
import argparse
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
sys.dont_write_bytecode=True
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS','NUMEXPR_NUM_THREADS'): os.environ[key]='1'
HERE=Path(__file__).resolve().parent; ROOT=HERE.parents[2]; OUT=ROOT/'results/leakage_retune/modulation'; VALID=HERE.parent/'validation'
sys.path[:0]=[str(VALID),str(ROOT/'src')]

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--candidate',required=True,type=Path); ap.add_argument('--out',required=True,type=Path)
    ap.add_argument('--dt',type=float,default=.025); ap.add_argument('--seconds',type=int,default=1500); a=ap.parse_args(); out=a.out.resolve()
    if not .0125<=a.dt<=.05 or not 10<=a.seconds<=2700 or not out.is_relative_to(OUT.resolve()): ap.error('outside budget')
    cap=min(x for x in (*resource.getrlimit(resource.RLIMIT_AS),3*1024**3) if x>0); resource.setrlimit(resource.RLIMIT_AS,(cap,cap)); signal.alarm(a.seconds); t=time.monotonic()
    import numpy as np
    from spec import matrix,archived_wave,check_wave,context
    from endpoint import audit
    from qldpc_study.geometry_risk_physics import make_model,embedding,frame_from_waveform,endpoint_map
    from qldpc_study.geometry_risk_pipeline import sha,signature
    from qldpc_study.memory_dynamics import ContinuousPropagator
    rec=json.loads(a.candidate.read_bytes()); gap,w=rec['gap_um'],rec['waveform']; flux=check_wave(w,archived_wave()); C,primary=matrix(gap); C0,anchor=matrix(100)
    out.mkdir(exist_ok=False,parents=True)
    def write(name,v):
        with (out/name).open('x') as f: json.dump(v,f,indent=2,allow_nan=False); f.write('\n')
    write('input.json',dict(gap_um=gap,waveform=w)); write('plan.json',dict(levels=9,dt_ns=a.dt,source_sha256=sha(a.candidate),waveform_sha256=signature(w),matrix=primary,
        anchor=anchor,solver='ContinuousPropagator/FusedChargeSplit, no stationary approximation',scope='independent single-grid commissioning replay',limits=[1,cap,a.seconds],
        implementation={str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),VALID/'spec.py',VALID/'plateau.py',VALID/'endpoint.py',ROOT/'src/qldpc_study/fused_charge_propagation.py']}))
    full=make_model(C,9); nom=full if gap==100 else make_model(C0,9); V,track=embedding(full,nom); ctx=context(w,flux,full,nom); fr=frame_from_waveform(w,nom)
    with (out/'progress.jsonl').open('x',buffering=1) as fp:
        def observe(W,t1,kind): fp.write(json.dumps(dict(time_ns=t1,kind=kind,seconds=time.monotonic()-t))+'\n')
        r=ContinuousPropagator(full,{'eigenvector_prefixes':[]}).cycle(ctx,V,V,a.dt,np.zeros(4),w['start_ns'],observer=observe)
    if not np.array_equal(r['offsets'],fr.offsets_rad): raise ArithmeticError('frame mismatch')
    M=endpoint_map(r['raw_map'],r['offsets'],fr.duration_ns,nom); stats,arr=audit(V,r['states'],r['raw_map'],M,fr.nominal_f01_GHz,fr.duration_ns,r['offsets'],9)
    np.savez_compressed(out/'endpoint.npz',states=r['states'],embedding=V,computational_map=M,raw_map=r['raw_map'],**arr)
    write('result.json',dict(status='COARSE_SINGLE_GRID_FULL_TENSOR_COMMISSIONING_CHECK',gap_um=gap,dt_ns=a.dt,levels=9,seconds=time.monotonic()-t,
          endpoint_sha256=sha(out/'endpoint.npz'),peak_RSS_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,steps=r['steps'],tracking=track,readback=stats))
    print(stats['gate'],flush=True)

if __name__=='__main__': main()
