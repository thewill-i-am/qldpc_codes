"""New bounded E5 confirmation/composition loop and conditional local E6 screen."""

import argparse
import copy
from datetime import datetime,timezone
import json
from pathlib import Path
import sys
import subprocess
import time

from pulse_calibration_worker import ROOT,canonical,load,save,sha

sys.path.insert(0,str(ROOT/'src'))

CONFIG=ROOT/'configs/e5_validation_followup.json'


def matrix(row,key='corrected_map'):
    import numpy as np
    return np.array(row[key]['real'])+1j*np.array(row[key]['imag'])


def comparison(first,second,plan):
    from qldpc_study.dynamics import map_difference
    a,b=first['best'],second['best']
    result=map_difference(matrix(a),matrix(b))
    result['average_leakage_difference']=abs(a['metrics']['average_final_leakage']-b['metrics']['average_final_leakage'])
    result['worst_leakage_difference']=abs(a['metrics']['worst_final_leakage']-b['metrics']['worst_final_leakage'])
    n=plan['numerics']
    result['status']='PASS' if result['global_phase_aligned_operator_norm']<=n['map_tolerance'] and max(result['average_leakage_difference'],result['worst_leakage_difference'])<=n['leakage_tolerance'] else 'FAIL'
    return result


def register(run,config):
    if (run/'registration.json').exists():
        return load(run/'registration.json')
    run.mkdir(parents=True,exist_ok=False)
    parent=ROOT/'docs/experiments'/config['parent']
    physical=load(ROOT/'configs/e5_pulse_calibration.json')
    plan=copy.deepcopy(config)
    plan['physical_plan']=physical
    plan['parallel'].update(available_memory_fraction=.5,memory_safety_factor=1.5)
    plan['common_output_angles_rad']=load(parent/'common_phase_review.json')['angles_rad']
    names=['src/qldpc_study/'+name+'.py' for name in ('hamiltonian','dynamics','controls','pulse_calibration','stationary_propagation','validated_propagation')]
    names+=['scripts/validation_followup_worker.py','scripts/pulse_calibration_worker.py','scripts/pulse_calibration_pool.py','scripts/pulse_pool_optimized.py','configs/e5_stationary_acceleration.json']
    plan['kernel_hashes']={name:sha(ROOT/name) for name in names}
    inputs=[CONFIG.relative_to(ROOT),Path(physical['em_artifact']),Path('configs/hardware.yaml')]
    inputs += [(parent/name).relative_to(ROOT) for name in ('full_review.json','common_phase_review.json','single_selection_refined.json','EXPORT_MANIFEST.json')]
    registration=dict(at=datetime.now(timezone.utc).isoformat(),parent_commit='2011420de94be524e528d1866c47bf605e447406',plan=plan,
        input_hashes={str(name):sha(ROOT/name) for name in inputs},source_signature=canonical(plan))
    save(run/'registration.json',registration)
    for name in [*names,*map(str,inputs),'scripts/run_validation_followup.py','tests/test_validated_propagation.py']:
        destination=run/'sources'/name
        destination.parent.mkdir(parents=True,exist_ok=True)
        destination.write_bytes((ROOT/name).read_bytes())
    return registration


class Campaign:
    def __init__(self,run,registration):
        self.run=run
        self.registration=registration
        self.plan=registration['plan']
        for name,digest in {**registration['input_hashes'],**self.plan['kernel_hashes']}.items():
            if sha(ROOT/name)!=digest:
                raise ValueError('Frozen input changed: '+name)
        self.started=time.monotonic()
        self.previous=sum(load(path)['wall_seconds'] for path in (run/'events').glob('*/completed.json'))
        self.deadline=self.started+self.plan['limits']['campaign_wall_seconds']-self.previous
        self.pool=None
        if not (run/'fused_numerical_registration.json').exists():
            names=['src/qldpc_study/fused_charge_propagation.py','scripts/validation_fused_worker.py','tests/test_fused_charge_propagation.py']
            save(run/'fused_numerical_registration.json',dict(at=datetime.now(timezone.utc).isoformat(),
                source_hashes={name:sha(ROOT/name) for name in names},
                numerical_change='Persistent full retained charge coordinates, fused adjacent fourth-order factors and small skew-Hermitian exponentials; no state repair or physical parameter change',
                verification='Defined independent dense, factor-equivalence and nonisometric-input tests in the recorded test source',budget='Original campaign limits unchanged'))
            for name in names:
                target=run/'fused_numerical_sources'/name
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes((ROOT/name).read_bytes())

    def batch(self,label,jobs):
        path=self.run/(label+'.json')
        if path.exists():
            data=load(path)
            return [load(self.run/row['result_path']) for row in data['results']]
        import pulse_pool_optimized
        from validation_fused_worker import run_fused
        pulse_pool_optimized.dispatch=run_fused
        if self.pool is None:
            self.pool=pulse_pool_optimized.IncrementalPool(self.run,self.plan,self.registration['source_signature'],
                workers=2,threads=1,expected_job_GiB=.8,deadline=self.deadline)
        print('START '+label,flush=True)
        rows,performance=self.pool.batch(jobs,label)
        summary=[]
        for row in rows:
            identity=canonical(dict(job=row['job'],source=self.registration['source_signature']))
            summary.append(dict(job=row['job'],metrics=row['best']['metrics'],isometry_defect=row['best']['isometry_defect'],
                score=row['best']['score'],result_path=f'jobs/{identity}/result.json'))
        save(path,dict(results=summary,performance=performance))
        print('DONE '+label+' '+json.dumps(summary),flush=True)
        return rows

    def job(self,arm='full',levels=9,dt=.025,variant=None,**extra):
        phase=load(self.run/'fused_numerical_registration.json')
        return dict(kind='full_followup',kernel='fused',numerical_variant_hashes=phase['source_hashes'],arm=arm,
            numerics=dict(levels=levels,cutoff=22,dt=dt),variant=variant or {},**extra)

    def diagnose(self):
        if (self.run/'diagnosis.json').exists():
            return
        import numpy as np
        from scipy.linalg import eigh
        from pulse_calibration_worker import model
        rows=[]
        system=model(self.plan['physical_plan'],9,22)
        for i,mode in enumerate(system.modes):
            old=system.charge_diagonalization[i][1]
            new=eigh(mode.charge,driver='evd')[1]
            rows.append(dict(node=i,old_orthogonality_norm=float(np.linalg.norm(old.T@old-np.eye(9),2)),
                evd_orthogonality_norm=float(np.linalg.norm(new.T@new-np.eye(9),2))))
        save(self.run/'diagnosis.json',dict(charge_basis=rows,interpretation='Repeated eigenbasis transformations can accumulate nonunitarity; compare actual complete evolutions before attributing the observed drift. No state norm repair.'))

    def confirm(self):
        if (self.run/'numerical_review.json').exists():
            return load(self.run/'numerical_review.json')
        self.diagnose()
        base=self.batch('01_fused_coarse',[self.job(arm) for arm in ('full','no_parasitic')])
        parent=load(ROOT/'docs/experiments'/self.plan['parent']/'full_review.json')
        # Parent finest rows use dt=.0125, so the matching coarse map is taken
        # from its preserved iteration ledger rather than comparing two dt values.
        previous=[]
        for name in ('FULL_00_sequential_memory_confirmation','FULL_01_shared_control_arms_and_time_confirmation'):
            previous+=load(ROOT/'docs/experiments'/self.plan['parent']/'iterations'/(name+'.json'))['results']
        from qldpc_study.dynamics import map_difference
        audit={}
        for row in base:
            arm=row['job']['arm']
            old=next(x['best'] for x in previous if x['job']['parameters']['arm']==arm and x['job']['numerics']['dt']==.025)
            audit[arm]=map_difference(matrix(old,'map'),matrix(row['best'],'map'))
        save(self.run/'old_kernel_comparison.json',audit)
        fine=self.batch('02_fused_fine',[self.job(arm,dt=.0125) for arm in ('full','no_parasitic')])
        basis=self.batch('03_full_basis',[self.job(arm,levels=11,dt=.0125) for arm in ('full','no_parasitic')])
        time_checks={a['job']['arm']:comparison(a,b,self.plan) for a,b in zip(base,fine)}
        basis_checks={a['job']['arm']:comparison(a,b,self.plan) for a,b in zip(fine,basis)}
        selected=fine
        finer=[]
        if any(row['status']=='FAIL' for row in time_checks.values()):
            finer=self.batch('04_additional_time',[self.job(arm,dt=.00625) for arm in ('full','no_parasitic')])
            final_time={a['job']['arm']:comparison(a,b,self.plan) for a,b in zip(fine,finer)}
            selected=finer
        else:
            final_time=time_checks
        all_maps=base+fine+basis+finer
        isometry={str(row['job']):row['best']['isometry_defect'] for row in all_maps}
        passed=all(row['status']=='PASS' for row in [*final_time.values(),*basis_checks.values()]) and max(isometry.values())<=self.plan['numerics']['isometry_guard']
        review=dict(status='PASS' if passed else 'FAIL',old_kernel_comparison=audit,initial_time_checks=time_checks,
            final_time_checks=final_time,basis_checks=basis_checks,isometry_defects=isometry,
            selected=[dict(job=row['job'],best=row['best']) for row in selected],
            qualification='Pairwise time/basis comparisons, not a rigorous continuum bound; retained-basis comparison at dt=.0125, with separate time check if .00625 selected. Original campaign failures unchanged.')
        save(self.run/'numerical_review.json',review)
        return review

    def compose(self,review):
        if (self.run/'composition_review.json').exists():
            return load(self.run/'composition_review.json')
        if review['status']!='PASS':
            result=dict(status='BLOCKED_NUMERICAL_VALIDATION',reason='Resolve failed full-map checks before a new expensive control search')
            save(self.run/'composition_review.json',result)
            return result
        families=[('hold_timing',[dict(hold_shift=[pair,shift]) for pair in ('0-1','2-3') for shift in (-4,4)]),
            ('ramp_shape',[dict(ramp=[pair,40]) for pair in ('0-1','2-3')]),
            ('microwave_composition',[dict(smooth_D4=True)])]
        from qldpc_study.composition_analysis import common_frame_fit,apply_common_frame
        from qldpc_study.dynamics import logical_cnot,map_metrics
        from pulse_calibration_worker import map_json,score
        target=logical_cnot(4,2,3)@logical_cnot(4,0,1)
        phase_fits=[]
        def fitted(row,angles=None):
            result=copy.deepcopy(row)
            original=matrix(row['best'])
            if angles is None:
                fit=common_frame_fit(original,target)
                phase_fits.append(dict(job=row['job'],fit=fit))
                angles=fit['angles_rad']
            changed=apply_common_frame(original,angles)
            result['best']['corrected_map']=map_json(changed)
            result['best']['metrics']=map_metrics(changed,target)
            result['best']['score']=score(result['best']['metrics'])
            result['best']['additional_common_output_angles_rad']=angles
            result['best']['derived_map_policy']='Classical common output-frame update; raw archive and sealed worker result unchanged'
            return result
        if not (self.run/'composition_registration.json').exists():
            names=['scripts/run_validation_followup.py','src/qldpc_study/composition_analysis.py','tests/test_composition_analysis.py']
            save(self.run/'composition_registration.json',dict(source_hashes={name:sha(ROOT/name) for name in names},families=families,
                policy='Fit only coarse full-arm common output phases to avoid confusing expected local dynamical phases with waveform quality; freeze selected angles for both fine/basis arms. Retain raw and corrected metrics; no state repair or leakage renormalization.',
                comparison_margin=1e-4,physical_parameters='UNCHANGED',budget='UNCHANGED'))
            for name in names:
                destination=self.run/'composition_sources'/name
                destination.parent.mkdir(parents=True,exist_ok=True)
                destination.write_bytes((ROOT/name).read_bytes())
        baseline=self.batch('05_composition_baseline',[self.job(levels=7)])[0]
        baseline=fitted(baseline)
        best=baseline
        variants=[]
        nonimproving=0
        for index,(name,values) in enumerate(families):
            rows=self.batch(f'06_{index}_{name}',[self.job(levels=7,variant=value) for value in values])
            rows=[fitted(row) for row in rows]
            for row in rows:
                variants.append(dict(job=row['job'],metrics=row['best']['metrics'],score=row['best']['score']))
            winner=min(rows,key=lambda row:row['best']['score'])
            if winner['best']['score']<best['best']['score']-1e-4:
                best=winner
                nonimproving=0
            else:
                nonimproving+=1
            if nonimproving>=3:
                break
        save(self.run/'composition_frame_fits.json',phase_fits)
        result=dict(status='NO_CONFIRMED_IMPROVEMENT',baseline=baseline['best']['metrics'],candidates=variants,
            exploratory_selected_variant=best['job']['variant'],nonimproving_families=nonimproving)
        if best['job']['variant']:
            forecast=sum(load(self.run/name)['performance']['wall_seconds'] for name in
                ('02_fused_fine.json','03_full_basis.json','04_additional_time.json') if (self.run/name).exists())*1.05
            remaining=self.deadline-time.monotonic()
            result.update(finalist_confirmation_forecast_seconds=forecast,remaining_active_seconds=remaining,
                forecast_policy='Reuse observed full-control fine/basis/time batch costs, with 5% margin; reserve 60 seconds for local E6 analysis')
            if forecast+60>remaining:
                result.update(status='EXPLORATORY_IMPROVEMENT_NOT_CONFIRMED_RESOURCE_ADMISSION',selected=review['selected'],
                    reason='Do not admit a finalist confirmation predicted to exceed the original active-time ceiling; retain the already numerically confirmed frozen reference')
                save(self.run/'composition_review.json',result)
                return result
            variant=best['job']['variant']
            finalist=self.batch('07_finalist_confirmation',[self.job(arm,levels=levels,dt=.0125,variant=variant)
                for levels in (9,11) for arm in ('full','no_parasitic')])
            finaltime=self.batch('08_finalist_time',[self.job(arm,dt=.00625,variant=variant) for arm in ('full','no_parasitic')])
            angles=best['best']['additional_common_output_angles_rad']
            finalist=[fitted(row,angles) for row in finalist]
            finaltime=[fitted(row,angles) for row in finaltime]
            checks=[]
            for arm in ('full','no_parasitic'):
                same=[r for r in finalist if r['job']['arm']==arm]
                last=next(r for r in finaltime if r['job']['arm']==arm)
                checks.extend([comparison(same[0],same[1],self.plan),comparison(same[0],last,self.plan)])
            numerical=all(row['status']=='PASS' for row in checks) and max(r['best']['isometry_defect'] for r in finalist+finaltime)<=self.plan['numerics']['isometry_guard']
            old=next(r for r in review['selected'] if r['job']['arm']=='full')
            new=next(r for r in finaltime if r['job']['arm']=='full')
            improved=new['best']['score']<old['best']['score']-1e-4
            result.update(status='CONFIRMED_IMPROVEMENT' if numerical and improved else 'FINALIST_REJECTED',
                numerical_pass=numerical,checks=checks,selected=finaltime if numerical and improved else review['selected'])
        else:
            result['selected']=review['selected']
        save(self.run/'composition_review.json',result)
        return result

    def admission(self,review,composition):
        if (self.run/'e6_admission.json').exists():
            return
        passed=review['status']=='PASS'
        save(self.run/'e6_admission.json',dict(status='ADMITTED_LOCAL_REDUCTION_SCREEN' if passed else 'BLOCKED',
            numerical_reference=review['status'],composition=composition['status'],
            scope='Conditional local channel reduction tests only. Full G6 requires declared BB8 detector/logical, repeated-operation and parameter-range validation; local channel algebra alone is insufficient.',
            selected=composition.get('selected',review['selected']) if passed else [],
            QEC='NOT RUN',hardware_validation='NOT ESTABLISHED'))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['register','confirm','compose','all'])
    args=parser.parse_args()
    config=load(CONFIG)
    run=ROOT/'results/pulse_calibration'/config['run_id']
    registration=register(run,config)
    if args.action=='register':
        print(str(run),flush=True)
        return
    campaign=Campaign(run,registration)
    events=run/'events'
    events.mkdir(exist_ok=True)
    event=events/f'{len(list(events.iterdir()))+1:04d}_{args.action}'
    event.mkdir()
    (event/'controller.py').write_bytes(Path(__file__).read_bytes())
    save(event/'started.json',dict(at=datetime.now(timezone.utc).isoformat(),action=args.action))
    status='PASS'
    error=None
    try:
        review=campaign.confirm()
        if args.action in ('compose','all'):
            composition=campaign.compose(review)
            campaign.admission(review,composition)
    except Exception as exc:
        import traceback
        status='FAIL'
        error=f'{type(exc).__name__}: {exc}'
        (event/'traceback.txt').write_text(traceback.format_exc())
        raise
    finally:
        if campaign.pool is not None:
            campaign.pool.close()
        save(event/'completed.json',dict(status=status,error=error,wall_seconds=time.monotonic()-campaign.started))
    if args.action=='all' and (run/'e6_admission.json').exists():
        admission=load(run/'e6_admission.json')
        if admission['status']=='ADMITTED_LOCAL_REDUCTION_SCREEN':
            spent=sum(load(path)['wall_seconds'] for path in events.glob('*/completed.json'))
            if spent+60>config['limits']['campaign_wall_seconds']:
                save(run/'e6_resource_stop.json',dict(status='NOT RUN',reason='Insufficient registered active allowance for the reserved local screen',active_seconds=spent))
            else:
                subprocess.run([sys.executable,str(ROOT/'scripts/screen_e6_followup.py')],check=True,timeout=60)


if __name__=='__main__':
    main()
