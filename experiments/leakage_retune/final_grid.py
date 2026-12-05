"""Replay four already frozen experimental waveforms; no fitting or reselection here."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OUT=ROOT/'results/leakage_retune/validation/frozen-grid-v1'
PINS={80:('gap80_v1','05b6cf12d768b4aea021ce06eb725f338aaa25e5c500e3b3b4e029b3745337d5'),
      100:('gap100_v1','655d9d1207317d180e17e311dcc6e51df67d6baad402fe8008fba1c6f5b978a4'),
      120:('gap120_v1','50235b4f7b42e9c776a56d9d7e582d2d1fcf1c5fb41054a538836efad3b8c8e6'),
      160:('gap160_margin','05b8f06dd07d9a68f1bcd7b4448d19372d7418d0a9c03aa6430ea4f653397396')}
ROLES={'reference':(9,.00625),'time':(9,.0125),'basis':(11,.0125)}

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def one_gap(gap,cpu):
    name,pin=PINS[gap]; candidate=HERE/'modulation/pilots'/(name+'.json')
    for role,(level,dt) in ROLES.items():
        assert sha(candidate)==pin
        folder=OUT/f'd{gap}-{role}'
        if not (folder/'result.json').exists():
            if folder.exists(): raise RuntimeError(f'Incomplete run, inspect {folder}')
            with (OUT/f'd{gap}-{role}.log').open('x',buffering=1) as log:
                cmd=['prlimit','--as=2147483648:2147483648','--','taskset','-c',str(cpu),sys.executable,'-I','-B',
                     str(HERE/'validation/replay.py'),'--candidate',str(candidate),'--levels',str(level),'--dt',str(dt),'--out',str(folder)]
                subprocess.run(cmd,cwd=ROOT,check=True,stdout=log,stderr=subprocess.STDOUT,timeout=28800)
        result=json.loads((folder/'result.json').read_text()); plan=json.loads((folder/'plan.json').read_text())
        assert (result['status'],result['role'],result['gap_um'])==('COMPLETE_SINGLE_ROLE_GATE_REPLAY',role,gap)
        assert plan['candidate_source']['sha256']==pin and all(sha(folder/n)==h for n,h in result['files'].items())
        print(gap,role,result['gate']['metrics']['worst_final_leakage'],result['gate']['passed'],flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--cpus',default='0,2,4,6'); args=p.parse_args()
    cpus=list(map(int,args.cpus.split(','))); assert len(set(cpus))==4 and set(cpus)<=os.sched_getaffinity(0)
    assert subprocess.check_output(['git','branch','--show-current'],cwd=ROOT,text=True).strip()=='research/bb8-leakage-retune-by-gap'
    OUT.mkdir(exist_ok=True,parents=True)
    with ThreadPoolExecutor(max_workers=4) as pool: list(pool.map(one_gap,PINS,cpus))
