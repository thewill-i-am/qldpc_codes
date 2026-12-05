"""Freeze the small, validator-readable commissioning inputs and compact evidence."""
import json
from pathlib import Path
from hashlib import sha256

HERE=Path(__file__).resolve().parent; ROOT=HERE.parents[2]; OUT=ROOT/'results/leakage_retune/screen'

def load(p): return json.loads(p.read_bytes())

def dump(p,v):
    # Immutable, idempotent export; no edits to someone else's pilot.
    data=(json.dumps(v,indent=2,allow_nan=False)+'\n').encode()
    if p.exists():
        if p.read_bytes()!=data: raise FileExistsError(p)
    else:
        with p.open('xb') as f: f.write(data)

def main():
    dest=HERE/'pilots'; dest.mkdir(exist_ok=True); rows=[]
    for gap in (80,100,120,160):
        src=OUT/('frozen100' if gap==100 else f'all{gap}')/'candidate.json'; rec=load(src)
        lab=OUT/('lab100' if gap==100 else f'independent{gap}')
        independent=load(lab/'result.json'); method=independent.get('method') or f"Q2 full-H L9, dt={independent['dt_ns']} ns, stationary acceleration"
        if load(lab/'candidate.json')['waveform']!=rec['waveform']: raise ValueError('independent waveform mismatch')
        b=load(OUT/f'bench{gap}/benchmark.json'); row=dict(gap_um=gap,waveform=rec['waveform'],screen_metrics=rec['screen_metrics'],
            independent_metrics=independent['metrics'],independent_method=method,
            objective=rec['objective'],training_source=str(src.relative_to(ROOT)),source_sha256=sha256(src.read_bytes()).hexdigest(),
            model=rec['model'],status='COMMISSIONING_PILOT_NOT_QUALIFIED')
        dump(dest/f'gap{gap}.json',row); rows.append(dict(gap_um=gap,full_baseline=b['full_archive'],screen_baseline=b['screen'],
            baseline_gram_error=b['leakage_gram_operator_error'],baseline_witness_overlap_sq=b['full_worst_witness_overlap_sq'],
            independent_pilot=row['independent_metrics'],independent_method=row['independent_method'],independent_wall_seconds=independent['wall_seconds']))
    dump(dest/'comparisons.json',rows)
    if all((OUT/f'lab{g}/result.json').is_file() for g in (80,100,120,160)):
        checks=[]
        for g in (80,100,120,160):
            lab=OUT/f'lab{g}'; info=load(lab/'result.json'); inp=dest/f'gap{g}.json'
            if load(lab/'candidate.json')['waveform']!=load(inp)['waveform']: raise ValueError('tensor input mismatch')
            checks.append({**{k:info[k] for k in ('gap_um','levels','dt_ns','metrics','wall_seconds','peak_RSS_MiB','isometry_defect','status')},
                           'pilot_sha256':sha256(inp.read_bytes()).hexdigest(),'result_path':str((lab/'result.json').relative_to(ROOT)),
                           'result_sha256':sha256((lab/'result.json').read_bytes()).hexdigest()})
        dump(dest/'full_tensor_metrics.json',checks)
    if (OUT/'stronglab100/result.json').is_file():
        q=load(OUT/'stronglab100/candidate.json'); v=load(OUT/'stronglab100/result.json')
        dump(dest/'gap100_short.json',{**q,'status':'COMMISSIONING_PILOT_NOT_QUALIFIED','independent_metrics':v['metrics'],
             'independent_method':'Q2 full-H L9, dt=.05 ns, stationary acceleration',
             'training_source':'results/leakage_retune/screen/strong100/candidate.json',
             'independent_result_sha256':sha256((OUT/'stronglab100/result.json').read_bytes()).hexdigest()})
    for g,sub in ((80,'short80'),(120,'short120'),(160,'shortIQ160')):
        if (OUT/sub/'summary.json').is_file():
            q=load(OUT/sub/'candidate.json'); dump(dest/f'gap{g}_short_screen.json',{**q,
                'status':'REDUCED_SCREEN_ONLY','training_source':str((OUT/sub/'candidate.json').relative_to(ROOT))})

if __name__=='__main__': main()
