"""Optional expensive single-grid pilot check using the repository Q2 lab-H kernel.

This is an engineering check on a coarse time grid, not a validation-role replay.
All simulations used *for training* are in train.py. No parameters fitted here.
"""
from .model import (np,ROOT,RESULTS,load,baseline,check_wave,matrix_path,KEYS,TARGET,digest,map_metrics)
from .train import write
import argparse
import resource
import signal
import time
from dataclasses import replace
from pathlib import Path
from qldpc_study.geometry_risk_physics import make_model,frame_from_waveform,endpoint_map
from qldpc_study.memory_dynamics import ContinuousPropagator,shifted_cycle
from qldpc_study.bb8_cz_search import ShapedFlux
from qldpc_study.pulse_calibration import IQPulse,CalibrationContext

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--candidate',required=True,type=Path)
    ap.add_argument('--out',required=True,type=Path); ap.add_argument('--dt',type=float,default=.03125)
    ap.add_argument('--seconds',type=int,default=1200); ap.add_argument('--prefix',type=int,choices=(384,512)); a=ap.parse_args()
    if not .0125<=a.dt<=.05 or not 30<=a.seconds<=2700: ap.error('invalid step or wall budget')
    out=a.out.resolve(); assert out.is_relative_to(RESULTS.resolve()); out.mkdir(parents=True,exist_ok=False)
    soft,hard=resource.getrlimit(resource.RLIMIT_AS); resource.setrlimit(resource.RLIMIT_AS,(min(v for v in (soft,hard,3*1024**3) if v>0),hard))
    signal.alarm(a.seconds); t=time.monotonic(); rec=load(a.candidate); gap=rec['gap_um']; w=rec['waveform']; check_wave(w,baseline())
    full=make_model(load(matrix_path(gap))['C_F'],9); nom=full if gap==100 else make_model(load(matrix_path(100))['C_F'],9)
    V=full.computational_embedding()['embedding']; iq=[]
    for row in w['microwave']:
        p=IQPulse(**row); i=p.node; iq.append(replace(p,scale=p.scale*full.modes[i].charge[0,1]/nom.modes[i].charge[0,1]))
    base=CalibrationContext(w['start_ns'],w['end_ns'],[ShapedFlux(**p) for p in w['flux']],iq,w['frames'])
    ctx=shifted_cycle(base,0,w['output_calibration_angles_rad']); settings=load(ROOT/'configs/e5_stationary_acceleration.json')
    settings['eigenvector_prefixes']=[a.prefix] if a.prefix else [256,384]; eng=ContinuousPropagator(full,settings)
    write(out/'candidate.json',rec); write(out/'settings.json',dict(levels=9,dt_ns=a.dt,wall_budget_s=a.seconds,
              implementation='ContinuousPropagator full stationary + FusedChargeSplit',stationary=settings,
              candidate_sha256=digest(a.candidate.resolve()),matrix_sha256=digest(matrix_path(gap))))
    with (out/'progress.jsonl').open('x',buffering=1) as fp:
        import json
        def observe(W,when,kind):
            fp.write(json.dumps(dict(time_ns=when,kind=kind,elapsed_s=time.monotonic()-t))+'\n')
        res=eng.cycle(ctx,V,V,a.dt,np.zeros(4),w['start_ns'],observer=observe)
    fr=frame_from_waveform(w,nom); assert np.array_equal(fr.offsets_rad,res['offsets']); W=res['states']
    raw=V.conj().T@W; M=endpoint_map(raw,res['offsets'],w['physical_duration_ns'],nom)
    L=W-V@raw; Q=L.conj().T@L; m=map_metrics(M,TARGET)
    err=np.linalg.norm(Q+M.conj().T@M-np.eye(16),2); assert max(err,res['isometry_defect'])<1e-8
    np.savez_compressed(out/'endpoint.npz',W=W,V=V,M=M,raw=raw,Q=Q)
    summary=dict(status='SINGLE_COARSE_TIME_GRID_ENGINEERING_CHECK',gap_um=gap,metrics={k:m[k] for k in KEYS},
                 leakage_gram_readback_error=float(err),isometry_defect=res['isometry_defect'],levels=9,dt_ns=a.dt,
                 stationary_segments=res['stationary_segments'],wall_seconds=time.monotonic()-t,
                 peak_RSS_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024)
    write(out/'result.json',summary); print(summary['metrics'],flush=True)

if __name__=='__main__': main()
