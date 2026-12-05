"""Freeze a small geometry-specific handoff after matching independent readbacks."""
import argparse
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent; ROOT=HERE.parents[2]; OUT=ROOT/'results/leakage_retune/modulation'

def load(p): return json.loads(p.read_bytes())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--candidate',type=Path,required=True); ap.add_argument('--convergence',type=Path,required=True)
    ap.add_argument('--lab',type=Path); ap.add_argument('--name',required=True); ap.add_argument('--min-overlap',default=0.,type=float); ap.add_argument('--max-worst',default=1.,type=float); a=ap.parse_args(); name=a.name
    if not name.endswith('.json') or Path(name).name!=name: ap.error('use a pilot file name')
    c=a.candidate.resolve(); ref=a.convergence.resolve(); lab=a.lab.resolve() if a.lab else None
    if not all(x.is_relative_to(OUT.resolve()) for x in [c,ref]+([lab] if lab else [])): ap.error('sources must be commissioning outputs')
    row=load(c); w=row['waveform']; gap=row['gap_um']; key=('average_target_overlap','average_final_leakage','worst_final_leakage')
    for path in (ref,lab):
        if path:
            v=load(path/'input.json'); assert v['waveform']==w and v['gap_um']==gap
    r=load(ref/'convergence.json')[-1]; assert r['exact_spectral'] and r['substeps']>=8
    out=dict(gap_um=gap,waveform=w,fine_screen_metrics=r['metrics'],screen_substeps_per_interval=r['substeps'],
        training_metrics=row['screen_metrics'],training_objective=row['objective'],training_source=str(c.relative_to(ROOT)),training_source_sha256=sha(c),
        convergence_source=str(ref.relative_to(ROOT)),convergence_sha256=sha(ref/'convergence.json'),status='REDUCED_ENDPOINT_TRAINING_PILOT')
    if lab:
        d=load(lab/'lab.json'); out.update(lab_pruned_metrics={k:d['diagnostics'][k] for k in key},lab_K=d['K'],
                lab_method=d['model'],lab_source=str(lab.relative_to(ROOT)),lab_sha256=sha(lab/'lab.json'))
    for f in ('fine_screen_metrics','lab_pruned_metrics'):
        if f in out and (out[f][key[0]]<a.min_overlap or out[f][key[2]]>a.max_worst):
            raise ValueError(f'{f} missed requested publishing margin: {out[f]}')
    dest=HERE/'pilots'; dest.mkdir(exist_ok=True); p=dest/name; data=(json.dumps(out,indent=2,allow_nan=False)+'\n').encode()
    if p.exists() and p.read_bytes()!=data: raise FileExistsError(p)
    if not p.exists():
        with p.open('xb') as f: f.write(data)
    print(p.relative_to(ROOT),sha(p),flush=True)

if __name__=='__main__': main()
