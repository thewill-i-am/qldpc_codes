"""Registered diagnostics, directed calibration and continuous-memory validation."""

import argparse
import copy
from datetime import datetime,timezone
import json
from pathlib import Path
import subprocess
import sys
import time

from pulse_calibration_worker import ROOT,canonical,load,save,sha,map_json

sys.path.insert(0,str(ROOT/'src'))
CONFIG=ROOT/'configs/e6_memory_loop.json'


def matrix(values):
    import numpy as np
    return np.array(values['real'])+1j*np.array(values['imag'])


def objective(metrics):
    return 1-metrics['average_target_overlap']+.5*metrics['worst_final_leakage']+.25*metrics['average_final_leakage']


def register():
    config=load(CONFIG)
    run=ROOT/'results/pulse_calibration'/config['run_id']
    if (run/'registration.json').exists():
        return run,load(run/'registration.json')
    parent=ROOT/'results/pulse_calibration'/config['parent']
    old=load(parent/'registration.json')
    review=load(parent/'review.json')
    assert review['status']=='CONFIRMED_IMPROVEMENT' and review['numerical_pass']
    for name,digest in {**old['input_hashes'],**old['plan']['kernel_hashes']}.items():
        assert sha(ROOT/name)==digest,name
    from qldpc_study.composition_analysis import apply_common_frame
    plan=copy.deepcopy(old['plan'])
    plan.update(limits=config['limits'],parallel=config['parallel'],numerics=config['numerics'],study=config,
        base_variant=review['selected_variant'],base_extra_angles=review['frozen_additional_output_angles_rad'])
    names=['src/qldpc_study/memory_dynamics.py','scripts/memory_loop_worker.py',str(CONFIG.relative_to(ROOT))]
    plan['kernel_hashes'].update({name:sha(ROOT/name) for name in names})
    inputs=dict(old['input_hashes'])
    for path in (CONFIG,parent/'registration.json',parent/'review.json',parent/'search_review.json'):
        inputs[str(path.relative_to(ROOT))]=sha(path)
    anchors={}
    for stage in ('20_finalist_basis.json','21_finalist_time.json'):
        for entry in load(parent/stage)['results']:
            row=load(parent/entry['result_path'])
            assert sha(parent/entry['result_path'])==load((parent/entry['result_path']).parent/'result_digest.json')['sha256']
            job=row['job']
            key=f"{job['arm']}:{job['numerics']['levels']}:{job['numerics']['dt']}"
            M=apply_common_frame(matrix(row['best']['corrected_map']),plan['base_extra_angles'])
            anchors[key]=map_json(M)
            inputs[str((parent/entry['result_path']).relative_to(ROOT))]=sha(parent/entry['result_path'])
    plan['anchor_maps']=anchors
    registration=dict(at=datetime.now(timezone.utc).isoformat(),plan=plan,input_hashes=inputs,
        source_signature=canonical(plan),source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        scope='New six-active-hour campaign; prior completed studies remain unchanged. Complete physical state retained between gate blocks. No hardware/QEC validity implied.')
    run.mkdir(parents=True,exist_ok=False)
    save(run/'registration.json',registration)
    for name in set(plan['kernel_hashes'])|set(inputs)|{'scripts/run_memory_loop.py','tests/test_memory_dynamics.py'}:
        target=run/'sources'/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes())
    return run,registration


class MemoryLoop:
    def __init__(self,run,registration):
        self.run=run
        self.registration=registration
        self.plan=registration['plan']
        for name,digest in {**registration['input_hashes'],**self.plan['kernel_hashes']}.items():
            assert sha(ROOT/name)==digest,name
        self.started=time.monotonic()
        self.spent=sum(load(p)['wall_seconds'] for p in (run/'sessions').glob('*/completed.json'))
        self.deadline=self.started+self.plan['limits']['campaign_wall_seconds']-self.spent
        self.pool=None

    def job(self,arm='full',levels=9,dt=.0125,cycles=1,variant=None,angles=None,snapshots=False,anchor=None):
        job=dict(kind='memory',arm=arm,numerics=dict(levels=levels,cutoff=22,dt=dt),cycles=cycles,variant=variant or {},save_snapshots=snapshots)
        if angles is not None:
            job['extra_output_angles']=angles
        if anchor is not None:
            job['anchor_map']=anchor
        return job

    def batch(self,label,jobs):
        path=self.run/(label+'.json')
        if path.exists():
            return [load(self.run/e['result_path']) for e in load(path)['results']]
        import pulse_pool_optimized
        from memory_loop_worker import run_memory
        pulse_pool_optimized.dispatch=run_memory
        if self.pool is None:
            self.pool=pulse_pool_optimized.IncrementalPool(self.run,self.plan,self.registration['source_signature'],workers=2,threads=1,expected_job_GiB=1.2,deadline=self.deadline)
        print('START '+label,flush=True)
        rows,performance=self.pool.batch(jobs,label)
        records=[]
        for row in rows:
            identity=canonical(dict(job=row['job'],source=self.registration['source_signature']))
            records.append(dict(job=row['job'],result_path=f'jobs/{identity}/result.json',metrics=row['best']['metrics'],isometry_defect=row['best']['isometry_defect']))
        save(path,dict(results=records,performance=performance))
        print('DONE '+label+' '+json.dumps(records),flush=True)
        return rows

    def diagnose(self):
        path=self.run/'reduction_decomposition.json'
        if path.exists():
            return
        from qldpc_study.reduction_diagnostics import decompose_reduction
        from qldpc_study.dynamics import logical_cnot
        from qldpc_study.composition_analysis import apply_common_frame
        names=['src/qldpc_study/reduction_diagnostics.py','tests/test_reduction_diagnostics.py']
        save(self.run/'decomposition_registration.json',dict(sources={n:sha(ROOT/n) for n in names},
            policy='Compare four explicit CP counterfactuals on all product inputs; no hybrid trace-inconsistent channels; not unique causal attribution'))
        parent=ROOT/'results/pulse_calibration'/self.plan['study']['parent']
        review=load(parent/'review.json')
        U=logical_cnot(4,2,3)@logical_cnot(4,0,1)
        result={}
        for entry in review['results']:
            row=load(parent/entry['result_path'])
            M=apply_common_frame(matrix(row['best']['corrected_map']),self.plan['base_extra_angles'])
            result[entry['arm']]=decompose_reduction(U.conj().T@M)
        save(path,result)
        print('DECOMPOSITION '+json.dumps(result),flush=True)

    def pilot(self):
        return self.batch('00_continuous_pilot',[self.job(cycles=3,snapshots=True)])[0]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['register','pilot'])
    args=parser.parse_args()
    run,registration=register()
    if args.action=='register':
        print(str(run))
        return
    loop=MemoryLoop(run,registration)
    sessions=run/'sessions'
    sessions.mkdir(exist_ok=True)
    session=sessions/f'{len(list(sessions.iterdir()))+1:04d}_{args.action}'
    session.mkdir()
    (session/'controller.py').write_bytes(Path(__file__).read_bytes())
    save(session/'started.json',dict(at=datetime.now(timezone.utc).isoformat(),action=args.action))
    status='PASS'
    error=None
    try:
        loop.diagnose()
        loop.pilot()
    except Exception as exc:
        import traceback
        status='FAIL'
        error=f'{type(exc).__name__}: {exc}'
        (session/'traceback.txt').write_text(traceback.format_exc())
        raise
    finally:
        if loop.pool is not None:
            loop.pool.close()
        save(session/'completed.json',dict(status=status,error=error,wall_seconds=time.monotonic()-loop.started))


if __name__=='__main__':
    main()
