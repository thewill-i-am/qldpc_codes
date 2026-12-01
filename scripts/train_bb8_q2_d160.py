#!/usr/bin/env python3
"""Run the separate bounded V2 timing probe and training screen at 160 µm."""
import json
import math
from pathlib import Path
import socket
import subprocess
import sys

from run_bb8_q2_d160 import ROOT, OUT, MATRIX, PIN
from qldpc_study.geometry_risk_pipeline import checked, immutable_json, load, require, sha

CLI=ROOT/'scripts/run_bb8_production_calibration_v2.py'
REGISTRY=ROOT/'results/bb8_production_calibration'


def run(*args,timeout):
    return json.loads(subprocess.check_output([sys.executable,'-B',str(CLI),*args],cwd=ROOT,timeout=timeout))


def screen():
    checked(MATRIX,PIN); parent=None
    for benchmark in (True,False):
        attempt='q2-31894aa-d160-training'+('-timing' if benchmark else '')
        cp=REGISTRY/attempt/'completion.json'
        opts=['--prepare-benchmark'] if benchmark else ['--host-benchmark',parent['path'],'--host-benchmark-sha256',parent['sha256']]
        planned=run('dry-run','--role','training','--matrix',str(MATRIX.relative_to(ROOT)),'--matrix-sha256',PIN,*opts,timeout=120)
        p=planned['plan']; c=p['cases'][0]; m=p['benchmark']['forecast_active_seconds']
        wall=120 if benchmark else math.ceil(1.5*m)+30
        require(wall<=2400,'V2 forecast outside the bounded training allocation')
        g=dict(kind='bb8-v-production-calibration-grant-v2',attempt=attempt,host=socket.gethostname(),
               active_seconds=wall,campaign_registration=p['campaign_registration'],profile='bounded',role='training',
               inputs=[{k:c[k] for k in ('matrix','matrix_sha256','matrix_payload_sha256')}],parent_completion=None,
               freeze_authority=None,benchmark_only=benchmark,host_benchmark=parent,plan_sha256=planned['plan_sha256'],
               producer_sources=p['producer_sources'],slot='coordinated-followup')
        grant=OUT/(attempt+'-allocation.json'); immutable_json(grant,g)
        if not cp.is_file():
            run('run','--grant',str(grant.relative_to(ROOT)),'--grant-sha256',sha(grant),timeout=wall+120)
        receipt=load(cp); require(receipt['grant']==dict(path=grant.relative_to(ROOT).as_posix(),sha256=sha(grant)),'Wrong training receipt')
        parent=dict(path=cp.relative_to(ROOT).as_posix(),sha256=sha(cp))
        if benchmark: require('HOST_BENCHMARK_MEASURED' in receipt['outcomes'].values(),'Timing receipt failed')
    result=run('export','--completion',parent['path'],'--completion-sha256',parent['sha256'],timeout=120)
    immutable_json(OUT/'d160-family-b-training-export.json',result)
    return result


if __name__=='__main__': print(json.dumps(screen(),indent=2))
