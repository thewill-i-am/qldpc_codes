from datetime import datetime,timezone
import hashlib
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
def save(p,data):
    with p.open('x') as stream:
        json.dump(data,stream,indent=2)
        stream.write('\n')

definitions=sorted((run/'jobs').glob('*/definition.json'))
assert len(definitions)==2
deadline=time.monotonic()+3600
while not all((path.parent/'result_digest.json').exists() for path in definitions):
    if time.monotonic()>deadline:
        raise TimeoutError('Coarse jobs did not finish within transition allowance')
    time.sleep(5)
rows=[load(path.parent/'result.json') for path in definitions]
assert all(row['status']=='PASS' for row in rows)
for path,row in zip(definitions,rows):
    assert hashlib.sha256((path.parent/'result.json').read_bytes()).hexdigest()==load(path.parent/'result_digest.json')['sha256']
for pid in (469460,469463):
    try:
        os.killpg(pid,signal.SIGTERM)
    except ProcessLookupError:
        pass
try:
    os.kill(469457,signal.SIGTERM)
    os.kill(469457,signal.SIGCONT)
except ProcessLookupError:
    pass
event=run/'events/0001_all'
start=datetime.fromisoformat(load(event/'started.json')['at'])
elapsed=(datetime.now(timezone.utc)-start).total_seconds()
save(event/'completed.json',dict(status='COMPLETED_COARSE_THEN_CONTROLLED_TRANSITION',wall_seconds=elapsed,
    reason='Both admitted jobs completed and sealed; controller held before admitting more jobs while testing an algebraically equivalent fused numerical variant. All elapsed time remains charged; no budget extension.',
    worker_jobs_cancelled=0))
save(run/'00_unfused_evd_coarse.json',dict(results=[dict(job=row['job'],metrics=row['best']['metrics'],
    isometry_defect=row['best']['isometry_defect'],worker_seconds=row['worker_wall_seconds'],
    result_path=str((path.parent/'result.json').relative_to(run))) for path,row in zip(definitions,rows)]))
names=['src/qldpc_study/fused_charge_propagation.py','scripts/validation_fused_worker.py','tests/test_fused_charge_propagation.py']
hashes={name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in names}
save(run/'fused_numerical_registration.json',dict(at=datetime.now(timezone.utc).isoformat(),source_hashes=hashes,
    numerical_change='Persist full retained state in charge coordinates within driven/ramp segments; fuse adjacent local Yoshida factors and use small skew-Hermitian expm. Interaction remains diagonal and exact; constant-segment accelerator unchanged.',
    verification='3 tests passed: factor equivalence with frames and time-dependent drives/flux, independent dense exponential convergence, nonisometric inputs not repaired',
    physical_controls='UNCHANGED',budget='Original new-campaign limits unchanged; all earlier work counted',
    rationale='Avoid repeated coordinate transforms and reduce tensor operations; compare complete maps with prior numerical kernels before interpreting results'))
for name in names:
    target=run/'fused_numerical_sources'/name
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_bytes((root/name).read_bytes())
print(json.dumps(dict(coarse_results=[dict(arm=row['job']['arm'],metrics=row['best']['metrics'],isometry_defect=row['best']['isometry_defect'],worker_seconds=row['worker_wall_seconds']) for row in rows],elapsed_seconds=elapsed),indent=2),flush=True)
with (run/'controller_fused.log').open('x') as output:
    subprocess.run([sys.executable,'scripts/run_validation_followup.py','all'],cwd=root,stdout=output,stderr=subprocess.STDOUT,check=True)
