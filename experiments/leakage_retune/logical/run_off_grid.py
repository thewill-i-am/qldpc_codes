"""Four job lanes, one frozen geometry per physical core, without pulse refitting."""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
OUT=ROOT/'results/leakage_retune/logical/off-v1'

def lane(pair):
    gap,cpu=pair
    for role in ('reference','time','basis'):
        with (OUT/f'd{gap}-{role}.log').open('a',buffering=1) as f:
            subprocess.run(['prlimit','--as=2147483648:2147483648','--','taskset','-c',str(cpu),sys.executable,'-I','-B',
                            str(HERE/'off.py'),str(gap),role],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,timeout=28800,check=True)
        print(gap,role,'complete',flush=True)

if __name__=='__main__':
    assert subprocess.check_output(['git','branch','--show-current'],cwd=ROOT,text=True).strip()=='research/bb8-leakage-retune-by-gap'
    assert {0,2,4,6}<=os.sched_getaffinity(0); OUT.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(max_workers=4) as pool: list(pool.map(lane,zip((80,100,120,160),(0,2,4,6))))
