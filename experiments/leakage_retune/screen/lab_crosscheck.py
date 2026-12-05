"""Optional crosscheck against the independent sibling moving-basis lab-IQ solver."""
from .model import ROOT,RESULTS,KEYS,load,digest,np
from .train import write
import argparse
from pathlib import Path
import time
import sys
import resource
import signal

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--candidate',required=True,type=Path)
    p.add_argument('--out',required=True,type=Path); p.add_argument('--seconds',default=360,type=int); a=p.parse_args()
    if not 30<=a.seconds<=900: p.error('invalid wall cap')
    out=a.out.resolve(); assert out.is_relative_to(RESULTS.resolve()); out.mkdir(exist_ok=False,parents=True)
    cap=3*1024**3; soft,hard=resource.getrlimit(resource.RLIMIT_AS); cap=min(v for v in (cap,soft,hard) if v>0)
    resource.setrlimit(resource.RLIMIT_AS,(cap,cap)); signal.alarm(a.seconds)
    other=ROOT/'experiments/leakage_retune/flux_design'; sys.path.insert(0,str(other)); from audit import Pruned
    rec=load(a.candidate); write(out/'candidate.json',rec); t=time.monotonic(); sys2=Pruned(rec['gap_um'],6,.04,.2)
    stats,M=sys2.evolve(rec['waveform']); assert stats['isometry_defect']<1e-7
    np.save(out/'map.npy',M,allow_pickle=False); write(out/'result.json',dict(method='Pruned, lab IQ DOP853, moving basis + connection, K6',
        gap_um=rec['gap_um'],external_sources={n:digest(other/n) for n in ('audit.py','fixed.py','scatter.py')},lab_dt=.04,flux_dt=.2,
        metrics={k:stats[k] for k in KEYS},isometry_defect=stats['isometry_defect'],wall_seconds=time.monotonic()-t,
        peak_RSS_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,diagnostics=stats))
    print(rec['gap_um'],{k:stats[k] for k in KEYS},flush=True)

if __name__=='__main__': main()
