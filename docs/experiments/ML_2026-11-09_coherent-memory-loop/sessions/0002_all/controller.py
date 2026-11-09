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
        self.deadline=self.started+self.plan['limits']['campaign_wall_seconds']-self.spent-300
        self.pool=None

    def job(self,arm='full',levels=9,dt=.0125,cycles=1,variant=None,angles=None,snapshots=False,anchor=None):
        job=dict(kind='memory',arm=arm,numerics=dict(levels=levels,cutoff=22,dt=dt),cycles=cycles,variant=variant or {},save_snapshots=snapshots)
        if angles is not None:
            job['extra_output_angles']=angles
        if anchor is not None:
            job['anchor_map']=anchor
        if any(key.startswith('second_') for key in job['variant']):
            job['supplemental_kernel_hashes']=load(self.run/'calibration_registration.json')['sources']
        return job

    def batch(self,label,jobs):
        path=self.run/(label+'.json')
        if path.exists():
            entries=load(path)['results']
            assert len(entries)==len(jobs),'Saved batch definition mismatch'
            rows=[]
            for entry,job in zip(entries,jobs):
                result_path=self.run/entry['result_path']
                row=load(result_path)
                assert row['job']==job and row['source_signature']==self.registration['source_signature']
                assert sha(result_path)==load(result_path.parent/'result_digest.json')['sha256']
                rows.append(row)
            return rows
        import pulse_pool_optimized
        from memory_dispatch import dispatch
        pulse_pool_optimized.dispatch=dispatch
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

    def calibrate(self,pilot):
        path=self.run/'calibration_review.json'
        if path.exists():
            return load(path)
        import numpy as np
        from qldpc_study.composition_analysis import common_frame_fit,apply_common_frame
        from qldpc_study.dynamics import logical_cnot,map_metrics
        U=logical_cnot(4,2,3)@logical_cnot(4,0,1)
        parent=ROOT/'results/pulse_calibration'/self.plan['study']['parent']
        old_search=load(parent/'search_review.json')
        baseline=old_search['selected_metrics']
        source_names=['scripts/second_cz_worker.py','scripts/memory_dispatch.py','tests/test_second_cz_controls.py']
        save(self.run/'calibration_registration.json',dict(sources={name:sha(ROOT/name) for name in source_names},
            diagnosis='Pilot endpoint population outside dressed computational space is largest on X1 (node 2), and rises across second CZ; target the second CZ, retaining the completed first-CZ optimization',
            candidate_policy='Second CZ amplitude +/-5e-5 Phi0, hold +/-0.25 ns; four candidates, one finalist, full physical carriers/frames shared across arms',
            snapshot_source_sha256=sha(self.run/'00_continuous_pilot.json')))
        for name in source_names:
            target=self.run/'calibration_sources'/name
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes((ROOT/name).read_bytes())
        candidates=[{'second_amplitude_delta':sign*.00005} for sign in (-1,1)]+[{'second_hold_delta_ns':sign*.25} for sign in (-1,1)]
        rows=self.batch('01_second_CZ_candidates',[self.job(levels=7,dt=.025,variant=v) for v in candidates])
        points=[]
        winner=None
        for row in rows:
            fit=common_frame_fit(matrix(row['best']['map']),U)
            changed=apply_common_frame(matrix(row['best']['map']),fit['angles_rad'])
            metrics=map_metrics(changed,U)
            point=dict(job=row['job'],metrics=metrics,fit=fit,objective=objective(metrics))
            points.append(point)
            acceptable=(objective(metrics)<objective(baseline)-1e-5 and metrics['average_target_overlap']>=baseline['average_target_overlap']-.0002 and
                metrics['average_final_leakage']<=baseline['average_final_leakage']+.0002 and metrics['worst_final_leakage']<=baseline['worst_final_leakage']+.0002)
            if acceptable and (winner is None or point['objective']<winner['objective']):
                winner=point
        result=dict(status='PARENT_RETAINED',baseline=baseline,candidates=points,variant={},angles=self.plan['base_extra_angles'])
        if winner is not None:
            # Historical one-pass confirmation costs forecast the six finalist
            # jobs; a separate reserve protects continuous repetition/model tests.
            confirmation=sum(load(parent/name)['performance']['wall_seconds'] for name in ('20_finalist_basis.json','21_finalist_time.json'))*1.1
            remaining=self.deadline-time.monotonic()
            if confirmation+self.plan['study']['search']['repetition_and_reduction_reserve_seconds']>remaining:
                result.update(status='EXPLORATORY_WINNER_NOT_ADMITTED',winner=winner,confirmation_forecast_seconds=confirmation,remaining_seconds=remaining)
            else:
                variant=winner['job']['variant']
                angles=(np.array(self.plan['base_extra_angles'])+np.array(winner['fit']['angles_rad'])).tolist()
                fine=self.batch('02_candidate_basis',[self.job(arm,levels,.0125,variant=variant,angles=angles) for levels in (9,11) for arm in ('full','no_parasitic')])
                finer=self.batch('03_candidate_time',[self.job(arm,9,.00625,variant=variant,angles=angles) for arm in ('full','no_parasitic')])
                checks=self.check_sets(fine,finer)
                numerical=all(row['status']=='PASS' for row in checks)
                old=next(row for row in load(parent/'review.json')['results'] if row['arm']=='full')['metrics']
                new=finer[0]['best']['metrics']
                improved=objective(new)<objective(old)-1e-5 and new['average_target_overlap']>=old['average_target_overlap']-.0002
                if numerical and improved:
                    anchors={f"{r['job']['arm']}:{r['job']['numerics']['levels']}:{r['job']['numerics']['dt']}":r['best']['cycles'][0]['map'] for r in fine+finer}
                    result.update(status='CONFIRMED_IMPROVEMENT',variant=variant,angles=angles,checks=checks,one_pass=finer,anchor_maps=anchors)
                else:
                    result.update(status='CANDIDATE_REJECTED',checks=checks,one_pass=finer)
        save(path,result)
        return result

    def check_sets(self,fine,finer):
        from qldpc_study.dynamics import map_difference
        checks=[]
        for arm in ('full','no_parasitic'):
            group=[row for row in fine if row['job']['arm']==arm]
            last=next(row for row in finer if row['job']['arm']==arm)
            for category,a,b in (('basis',group[0],group[1]),('time',group[0],last)):
                for x,y in zip(a['best']['cycles'],b['best']['cycles']):
                    difference=map_difference(matrix(x['map']),matrix(y['map']))
                    dl=abs(x['metrics']['average_final_leakage']-y['metrics']['average_final_leakage'])
                    dw=abs(x['metrics']['worst_final_leakage']-y['metrics']['worst_final_leakage'])
                    iso=max(x['isometry_defect'],y['isometry_defect'])
                    difference.update(arm=arm,category=category,cycle=x['cycle'],average_leakage_difference=dl,worst_leakage_difference=dw,isometry_defect=iso,
                        status='PASS' if difference['global_phase_aligned_operator_norm']<=.0002 and max(dl,dw)<=.0002 and iso<=1e-9 else 'FAIL')
                    checks.append(difference)
        return checks

    def repeat(self,selection):
        path=self.run/'repetition_review.json'
        if path.exists():
            return load(path)
        variant=selection['variant']
        angles=selection['angles'] if variant else None
        anchors=selection.get('anchor_maps',{})
        fine=self.batch('10_continuous_basis',[self.job(arm,levels,.0125,3,variant,angles,
            snapshots=levels==9,anchor=anchors.get(f'{arm}:{levels}:0.0125')) for levels in (9,11) for arm in ('full','no_parasitic')])
        finer=self.batch('11_continuous_time',[self.job(arm,9,.00625,3,variant,angles,anchor=anchors.get(f'{arm}:9:0.00625')) for arm in ('full','no_parasitic')])
        checks=self.check_sets(fine,finer)
        result=dict(status='PASS' if all(row['status']=='PASS' for row in checks) else 'FAIL',checks=checks,
            reference_results={row['job']['arm']:f"jobs/{canonical(dict(job=row['job'],source=self.registration['source_signature']))}/result.json" for row in fine if row['job']['numerics']['levels']==9},
            finest_results={row['job']['arm']:f"jobs/{canonical(dict(job=row['job'],source=self.registration['source_signature']))}/result.json" for row in finer},
            qualification='Continuous gate-block repetitions with complete physical leakage memory; not syndrome-round resets')
        save(path,result)
        save(self.run/'selected_reference.json',dict(**result,selection=selection['status'],variant=variant,extra_angles=angles or self.plan['base_extra_angles']))
        return result

    def memory_models(self,reference):
        path=self.run/'memory_model_review.json'
        if path.exists():
            return load(path)
        names=['src/qldpc_study/coherent_memory_model.py','scripts/memory_model_worker.py','scripts/memory_dispatch.py',
            'scripts/second_cz_worker.py','tests/test_coherent_memory_model.py']
        hashes={name:sha(ROOT/name) for name in names}
        save(self.run/'memory_model_registration.json',dict(sources=hashes,training='First-cycle checkpoints only',ranks=[64,128,256],rtol=1e-10,atol=1e-12,
            readouts='Complete state/map comparisons at cycles 1/2/3, then local X/Z and instrumented BB8 context comparisons',
            policy='No projection of physical reference; rank growth stops at pass or remaining allowance. Model basis QR is not physical state repair.'))
        for name in names:
            target=self.run/'memory_model_sources'/name
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes((ROOT/name).read_bytes())
        pending=['full','no_parasitic']
        selected={}
        trials=[]
        for rank,forecast in ((64,300),(128,1000),(256,2500)):
            if not pending or self.deadline-time.monotonic()<forecast+120:
                break
            jobs=[]
            for arm in pending:
                relative=reference['reference_results'][arm]
                jobs.append(dict(kind='projected_memory',arm=arm,rank=rank,rtol=1e-10,
                    reference_result=relative,reference_sha256=sha(self.run/relative),model_source_hashes=hashes))
            rows=self.batch(f'20_memory_rank_{rank}',jobs)
            for row in rows:
                identity=canonical(dict(job=row['job'],source=self.registration['source_signature']))
                trials.append(dict(arm=row['job']['arm'],rank=rank,validation=row['best']['validation'],comparisons=row['best']['comparisons'],result_path=f'jobs/{identity}/result.json'))
                if row['best']['validation']=='PASS':
                    selected[row['job']['arm']]=f'jobs/{identity}/result.json'
            pending=[arm for arm in pending if arm not in selected]
        result=dict(status='PASS_SCOPED_MEMORY_MODEL' if not pending else 'REDUCTION_UNCONFIRMED_OR_FAILED',trials=trials,selected=selected,
            qualification='Nominal full-H first-cycle-trained memory models, later-cycle validation; no universal hardware or G6 claim')
        save(path,result)
        return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['register','pilot','all'])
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
        pilot=loop.pilot()
        if args.action=='all':
            selection=loop.calibrate(pilot)
            reference=loop.repeat(selection)
            if reference['status']=='PASS':
                loop.memory_models(reference)
            else:
                save(run/'memory_model_review.json',dict(status='BLOCKED_REFERENCE_NUMERICS',qualification='No numerical PASS transferred from a single operation into three repeated blocks'))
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
    if args.action=='all' and (run/'selected_reference.json').exists():
        subprocess.run([sys.executable,str(ROOT/'scripts/validate_memory_contexts.py')],check=True,timeout=300)


if __name__=='__main__':
    main()
