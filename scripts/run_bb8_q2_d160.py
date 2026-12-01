#!/usr/bin/env python3
"""Bounded split-only Q2 replay for Dan's 160 µm primary (31894aa)."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import math
from pathlib import Path
import resource
import shutil
import signal
import socket
import subprocess
import sys
import time
from types import SimpleNamespace

from run_bb8_geometry_risk import ROOT, case_definition, prepare
from run_bb8_q2_split_diagnostic import GIB, observe_job
from qldpc_study.geometry_risk_archive import evaluate, restore_endpoints
from qldpc_study.geometry_risk_pipeline import (checked, checkpoint, exclusive, immutable_json,
                                                load, read_checkpoint, require, sha, signature)
import numpy as np

MATRIX = ROOT/'docs/experiments/E9S_2026-11-27_spacing-em/d160/dan_160.json'
PIN = '30034ccea674d535c8e70dd009f300e1377bcf95092f66a6b076d21fe66c1c43'
OUT = ROOT/'results/bb8_q2_fixed_31894aa'
PROBE = ROOT/'scripts/benchmark_bb8_q2_fixed_controls.py'
TIMINGS = ROOT/'results/bb8_q2_fixed_395d887/d160-31894aa-forecasts'
ARMS = ('full','no_parasitic')
ROLES = ('time','reference','basis')
TIME_CAP = {'time':3600,'reference':7500,'basis':10800}
WAVEFORM = '55908634bd0ac3c22e47d4714a0ae0dadcaebf5714700cdb23f544ca445fe322'


def setup():
    return prepare(SimpleNamespace(matrix=checked(MATRIX,PIN), nominal_replay=False, em_variant='primary'))


def job(arm,role):
    return OUT/f'd160-{arm}-{role}-split-screen'


def timing(arm,role):
    tag='-serial' if role=='reference' else ''
    return TIMINGS/f'{arm}-{role}{tag}.json'


def read(arm,role):
    root=job(arm,role)
    result=read_checkpoint(root,load(root/'attempt-01/plan.json'))
    require(result and result['status']=='COMPLETE_ONE_ROLE_GATE_DIAGNOSTIC' and
            result['interface']['status']=='LOCAL_CODEC_CHECKS_PASS_ONLY' and result['waveform_sha256']==WAVEFORM,
            'Incomplete or incompatible physical endpoint')
    return result


def child(arm,role):
    root=job(arm,role); receipt=timing(arm,role)
    data,meta,h,w,*_=setup(); case=case_definition(meta,h)
    require(meta['sha256']==PIN and meta['spacing_um']==160 and signature(w)==WAVEFORM,'Wrong spacing or controls')
    f=load(receipt)
    require(f['status']=='MEASURED_SPLIT_ONLY_DIAGNOSTIC_FORECAST' and f['threads']==1 and
            f['case_id']==signature(case) and f['hostname']==socket.gethostname() and
            f['python_sha256']==sha(sys.executable) and f['probe_script_sha256']==sha(PROBE) and
            (f['arm'],f['role'],f['matrix']['sha256'])==(arm,role,PIN),'Wrong timing receipt')
    m=f['forecasts'][f'{arm}/{role}']; mem=(8 if role=='basis' else 4)*GIB
    cap=math.ceil(1.25*m['forecast_wall_seconds']); disk=64*1024**2
    require(cap<=TIME_CAP[role] and 1.25*m['forecast_memory_bytes']<=mem and
            1.25*m['forecast_disk_bytes']<=disk and shutil.disk_usage(OUT).free>=disk,'Job exceeds allocation')
    parents={}
    for r in ROLES[:ROLES.index(role)]:
        read(arm,r); parents[r]=sha(job(arm,r)/'checkpoint.json')
    plan=dict(kind='q2-d160-fixed-pulse-split-grid-v1',arm=arm,role=role,case=case,parents=parents,
              matrix_sha256=PIN,source='31894aa6840c3fc069505c02da16c7021654267f',
              forecast_sha256=sha(receipt),worker_sha256=sha(Path(__file__).with_name('run_bb8_q2_split_diagnostic.py')),
              threads=1,limits=dict(wall_seconds=cap,memory_bytes=mem,disk_bytes=disk))
    with exclusive(root):
        if read_checkpoint(root,plan):
            read(arm,role); return
        attempt=root/'attempt-01'; attempt.mkdir(exist_ok=False)
        immutable_json(attempt/'plan.json',plan)
        resource.setrlimit(resource.RLIMIT_AS,(mem,mem)); resource.setrlimit(resource.RLIMIT_FSIZE,(disk,disk))
        def stop(*_): raise TimeoutError('160 µm diagnostic exceeded its measured wall-time allocation')
        signal.signal(signal.SIGALRM,stop); signal.alarm(cap)
        try:
            result=observe_job(data,h,w,plan,attempt,time.monotonic())
            require(result['waveform_sha256']==WAVEFORM,'Changed waveform')
            immutable_json(attempt/'diagnostic.json',result)
            checkpoint(root,plan,result,[attempt/n for n in ('plan.json','progress.jsonl','endpoint.npz','diagnostic.json')])
        finally:
            signal.alarm(0)
        read(arm,role)


def launch(arm,role):
    receipt=timing(arm,role)
    if not receipt.exists():
        subprocess.run([sys.executable,'-B',str(PROBE),'--matrix',str(MATRIX),'--matrix-sha256',PIN,
                        '--arm',arm,'--role',role,'--split-only','--output',str(receipt)],check=True,timeout=270)
    subprocess.run([sys.executable,'-B',__file__,'--worker',arm,role],check=True,timeout=TIME_CAP[role]+180)


def score():
    _,_,h,w,_,dec,ctx,_=setup(); paths={}; refs={}
    for role in ROLES:
        embeddings=[]
        for arm in ARMS:
            root=job(arm,role); result=read(arm,role); paths[arm,role]=root/result['endpoint']
            refs[f'{arm}/{role}']=sha(root/'checkpoint.json')
            with np.load(paths[arm,role],allow_pickle=False) as ep: embeddings.append(ep['embedding'])
        require(np.array_equal(*embeddings),'Arms did not use the same input embedding')
    ep=restore_endpoints(paths,w,h.C); scored=evaluate(h,ep,dec,ctx)
    require(scored['gate_numerical_checks']['passed'] and not scored['decision']['admitted'],'Review numerical checks or admission')
    immutable_json(OUT/'d160-three-role-exact-diagnostic.json',dict(kind='q2-local-fixed-control-split-only-grid-v1',
                    evidence='DIAGNOSTIC_ONLY',spacing_um=160,matrix_sha256=PIN,endpoint_checkpoints=refs,**scored))


def queue():
    OUT.mkdir(exist_ok=True); TIMINGS.mkdir(exist_ok=True)
    with exclusive(OUT/'coordinator'):
        for role in ROLES:
            print(f'STAGE {role}',flush=True)
            # At most two 4 GiB workers, or one 8 GiB basis worker at a time.
            with ThreadPoolExecutor(max_workers=2 if role=='time' else 1) as pool:
                list(pool.map(lambda a:launch(a,role),ARMS))
        print('STAGE exact scoring',flush=True); score()
        print('STAGE four-gap publication',flush=True)
        subprocess.run([sys.executable,'-B',str(ROOT/'scripts/publish_bb8_q2_d160.py')],check=True)
        print('COMPLETE',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--queue',action='store_true'); g.add_argument('--score',action='store_true'); g.add_argument('--worker',nargs=2)
    a=p.parse_args()
    if a.queue: queue()
    elif a.score: score()
    else:
        require(a.worker[0] in ARMS and a.worker[1] in ROLES,'Invalid grid cell'); child(*a.worker)
