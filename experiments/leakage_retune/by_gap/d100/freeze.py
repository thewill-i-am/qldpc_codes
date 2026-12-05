"""Rescore finalists and both pilots at the same high resolution before freezing."""
import argparse
import json
import os
import resource
import time
from pathlib import Path

resource.setrlimit(resource.RLIMIT_AS,(3*2**30,3*2**30))
from experiments.leakage_retune.screen.model import Screen, RESULTS, ROOT, KEYS, baseline, digest, load, np
from experiments.leakage_retune.screen.train import Run, rank, write
import sys
sys.path.insert(0,str(ROOT/'experiments/leakage_retune/validation'))
from experiments.leakage_retune.validation.spec import check_wave, archived_wave


def main(a):
    assert os.sched_getaffinity(0)=={4} and a.name.isidentifier(); out=RESULTS/('d100_'+a.name)
    m=Screen(100,6,256,.25,41); run=Run(m,out,1500,500); records={}; start=time.monotonic()
    pilotdir=ROOT/'experiments/leakage_retune/screen/pilots'
    cand={str(Path(f)):load(f)['waveform'] for f in a.finalists}
    for name,w in dict(original=baseline(),long_pilot=load(pilotdir/'gap100.json')['waveform'],
                       short_pilot=load(pilotdir/'gap100_short.json')['waveform'],**cand).items():
        check_wave(w,archived_wave()); _,_,metric=run.simulate(w,name); records[name]=metric
    run.trace.close()
    def selection_key(f):
        m=records[f]; return (max(0,.99-m[KEYS[0]]),m[KEYS[1]]>.001,m[KEYS[2]],m[KEYS[1]])
    selected=min(cand,key=selection_key); w=cand[selected]
    write(out/'frozen.json',dict(gap_um=100,waveform=w)); h=digest(out/'frozen.json')
    np.testing.assert_equal(check_wave(load(out/'frozen.json')['waveform'],archived_wave())[0].node,0)
    met=records[selected]; checks=dict(overlap_at_least_099=met[KEYS[0]]>=.99,mean_at_most_0001=met[KEYS[1]]<=.001,worst_at_most_0001=met[KEYS[2]]<=.001)
    summary=dict(status='REDUCED_ENDPOINT_SCREEN_ONLY',candidate_sha256=h,source=selected,source_sha256=digest(Path(selected)),
                 duration_ns=w['physical_duration_ns'],model=m.spec,metrics=met,checks=checks,records=records,
                 selection='Overlap >= .99 first. Among feasible controls prefer mean <= .001 when available, then minimize coherent worst leakage, breaking ties by mean.',
                 resource=dict(cpu=4,RLIMIT_AS_GiB=3,elapsed_s=time.monotonic()-start,ru_maxrss_MiB_including_pre_exec_launcher=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024))
    if a.publish:
        # The campaign counts products (including centers repeated between grids)
        # separately from chronological FD, orbit, trust-step and rescore trials.
        receipts={}
        for stage in ('shortorbit','local','adaptive','multi','fringes','hybrid','balance','touchup','freeze'):
            dr=RESULTS/('d100_'+stage); traces=sorted(dr.rglob('trials.jsonl'))
            pairs=sum(load(f)['pairs'] for f in dr.glob('g*/receipt.json'))
            if stage=='hybrid':pairs=load(dr/'receipt.json')['pairs']
            if stage=='touchup' and (dr/'mix_scores.npz').exists():
                with np.load(dr/'mix_scores.npz') as z: pairs=int(z['metrics'].size//3)
            count=0
            for f in traces:
                with f.open('rb') as fd: count+=sum(1 for _ in fd)
            receipts[stage]=dict(directory=str(dr.relative_to(ROOT)),chronological_trials=count,midpoint_pairs=pairs)
        summary['trial_receipts']=receipts
        commissioning=next(v for v in load(pilotdir/'comparisons.json') if v['gap_um']==100)
        summary['historical_full_H_comparators']=dict(original=commissioning['full_baseline'],long_pilot=commissioning['independent_pilot'],short_pilot=load(pilotdir/'gap100_short.json')['independent_metrics'])
    write(out/'comparison.json',summary)
    if a.publish:
        dest=Path(__file__).parent
        assert not (dest/'candidate.json').exists(), 'do not silently replace a frozen candidate'
        write(dest/'candidate.json',load(out/'frozen.json')); assert digest(dest/'candidate.json')==h
        write(dest/'metrics.json',summary)
    print(json.dumps(dict(source=selected,sha256=h,checks=checks,metrics=met)))

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--name',required=True); p.add_argument('--publish',action='store_true'); p.add_argument('finalists',nargs='+'); main(p.parse_args())
