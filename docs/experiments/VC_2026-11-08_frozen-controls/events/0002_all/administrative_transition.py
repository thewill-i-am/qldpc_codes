from datetime import datetime,timezone
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

root=Path('/mnt/c/Users/aguilw/qldpc-correlated-noise')
run=root/'results/pulse_calibration/VC_2026-11-08_frozen-controls'
load=lambda p:json.loads(p.read_text())
deadline=time.monotonic()+14000
while not (run/'numerical_review.json').exists():
    if time.monotonic()>deadline:
        raise TimeoutError('No numerical review before registered campaign ceiling')
    time.sleep(2)
if load(run/'numerical_review.json')['status']!='PASS':
    print('Numerical validation failed; no composition transition admitted',flush=True)
    sys.exit(0)
os.kill(470224,signal.SIGSTOP)
definitions=sorted((run/'jobs').glob('*/definition.json'))
while not all((p.parent/'result_digest.json').exists() for p in definitions):
    if time.monotonic()>deadline:
        raise TimeoutError('No completed pending job before campaign ceiling')
    time.sleep(2)
for pid in (470226,470229):
    try:
        os.killpg(pid,signal.SIGTERM)
    except ProcessLookupError:
        pass
try:
    os.kill(470224,signal.SIGTERM)
    os.kill(470224,signal.SIGCONT)
except ProcessLookupError:
    pass
event=run/'events/0002_all'
start=datetime.fromisoformat(load(event/'started.json')['at'])
with (event/'completed.json').open('x') as stream:
    json.dump(dict(status='NUMERICAL_CONFIRMATION_COMPLETED_THEN_WORKFLOW_TRANSITION',
        wall_seconds=(datetime.now(timezone.utc)-start).total_seconds(),
        reason='Freeze tested common-frame candidate-ranking policy before composition search. Any already admitted baseline job completed and sealed; no cancelled propagation or budget extension.'),stream,indent=2)
    stream.write('\n')
with (run/'controller_composition.log').open('x') as output:
    result=subprocess.run([sys.executable,'scripts/run_validation_followup.py','all'],cwd=root,stdout=output,stderr=subprocess.STDOUT)
print('Composition controller exit',result.returncode,flush=True)
if (run/'e6_admission.json').exists() and load(run/'e6_admission.json')['status']=='ADMITTED_LOCAL_REDUCTION_SCREEN':
    with (run/'e6_screen.log').open('x') as output:
        subprocess.run([sys.executable,'scripts/screen_e6_followup.py'],cwd=root,stdout=output,stderr=subprocess.STDOUT,check=True)
