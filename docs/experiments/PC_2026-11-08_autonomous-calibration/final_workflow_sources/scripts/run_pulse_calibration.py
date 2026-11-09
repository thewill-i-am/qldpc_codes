"""Autonomous, staged pulse calibration with measured bounded parallel execution."""

import argparse
from datetime import datetime,timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
import time

from pulse_calibration_worker import canonical,load,save,sha,model
from pulse_calibration_pool import BoundedPool,hardware_profile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
PLAN=ROOT/'configs/e5_pulse_calibration.json'


def attained(best,plan,margin=False):
    metrics=best['metrics']
    overlap=plan['single_qubit']['composition_margin_overlap'] if margin else plan['aspirations']['average_overlap_min']
    worst=plan['single_qubit']['composition_margin_worst_leakage'] if margin else plan['aspirations']['worst_leakage_max']
    return (metrics['average_target_overlap']>=overlap and metrics['average_final_leakage']<=plan['aspirations']['average_leakage_max'] and
            metrics['worst_final_leakage']<=worst)


def numerical_settings(plan,levels=None,dt=None):
    n=plan['numerics']
    return dict(levels=levels or n['explore_levels'],cutoff=n['charge_cutoff'],dt=dt or n['explore_dt_ns'])


def single_job(plan,node,gate,duration,envelope=None,parameters=None,variables=None,bounds=None,family='amplitude'):
    params=dict(node=node,gate=gate,duration_ns=duration,scale=1.,envelope=envelope or plan['single_qubit']['initial_envelope'],
        drag_ns=0.,detuning_MHz=0.,phase_offset=0.)
    if parameters:
        params.update(parameters)
    return dict(kind='single_calibrate',parameters=params,numerics=numerical_settings(plan),family=family,
        variables=variables or ['scale'],bounds=bounds or [plan['single_qubit']['scale_bounds']],
        max_evaluations=plan['single_qubit']['amplitude_optimization_max_iterations'] if not variables or len(variables)==1 else plan['single_qubit']['local_optimization_max_evaluations'])


def job_ref(run,job,signature,root=None):
    base=Path(root) if root else run/'jobs'
    return base/canonical(dict(job=job,source=signature))/'result.json'


def numerical_difference(a,b,plan):
    import numpy as np
    from qldpc_study.dynamics import map_difference
    def matrix(row):
        return np.array(row['map']['real'])+1j*np.array(row['map']['imag'])
    report=map_difference(matrix(a),matrix(b))
    report['average_leakage_difference']=abs(a['metrics']['average_final_leakage']-b['metrics']['average_final_leakage'])
    report['worst_leakage_difference']=abs(a['metrics']['worst_final_leakage']-b['metrics']['worst_final_leakage'])
    report['status']='PASS' if report['global_phase_aligned_operator_norm']<=plan['numerics']['map_difference_working_tolerance'] and max(
        report['average_leakage_difference'],report['worst_leakage_difference'])<=plan['numerics']['leakage_difference_working_tolerance'] else 'FAIL'
    return report


def frozen_inputs():
    paths=[PLAN,ROOT/'data/em/bb8_glass_h2_p3_final.json',ROOT/'configs/hardware.yaml',ROOT/'configs/hardware_glass_top_ground_v1.yaml',
        ROOT/'src/qldpc_study/hamiltonian.py',ROOT/'src/qldpc_study/dynamics.py',ROOT/'src/qldpc_study/controls.py',
        ROOT/'src/qldpc_study/pulse_calibration.py',ROOT/'scripts/pulse_calibration_worker.py',ROOT/'scripts/pulse_calibration_pool.py']
    artifact=load(paths[1])
    paths += [ROOT/artifact[key] for key in ('source_result','acceptance_record')]
    return {str(path.relative_to(ROOT)):sha(path) for path in paths}


def register(run):
    plan=load(PLAN)
    artifact=load(ROOT/plan['em_artifact'])
    assert artifact['status']=='OWNER_ACCEPTED_FINAL'
    for key in ('source_result','acceptance_record','physics_contract','static_circuit_contract'):
        if sha(ROOT/artifact[key])!=artifact[key+'_sha256']:
            raise ValueError('Accepted physical-model provenance mismatch')
    for name in ('E5_2026-11-08_nominal-dynamics-02',):
        record=ROOT/'docs/experiments'/name
        for relative,digest in load(record/'EXPORT_MANIFEST.json')['files'].items():
            if sha(record/relative)!=digest:
                raise ValueError('Parent E5 evidence changed')
    run.mkdir(parents=True,exist_ok=False)
    hashes=frozen_inputs()
    for relative in hashes:
        target=run/'sources'/relative
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT/relative).read_bytes())
    save(run/'registration.json',dict(at=datetime.now(timezone.utc).isoformat(),plan=plan,input_hashes=hashes,
        source_signature=canonical(hashes),controller_source_sha256=sha(Path(__file__)),
        policy='Numerical/physics kernels and protocol frozen. Each staged controller invocation preserves its source and decision; routine workflow refinements cannot change the physical/numerical kernel silently.',
        maximum_new_EM_extractions=0,maximum_QEC_runs=0,old_E5_assessment='FAIL statuses preserved'))
    print(json.dumps(dict(registered=str(run),limits=plan['limits']),indent=2))


class Campaign:
    def __init__(self,run):
        self.run=run
        self.registration=load(run/'registration.json')
        self.plan=self.registration['plan']
        self.signature=self.registration['source_signature']
        for relative,digest in self.registration['input_hashes'].items():
            if sha(ROOT/relative)!=digest:
                raise ValueError(f'Registered kernel/protocol changed: {relative}')
        self.started=time.monotonic()
        self.events=run/'phase_events'
        self.events.mkdir(exist_ok=True)
        used=0
        for path in self.events.glob('*/completed.json'):
            used+=load(path)['wall_seconds']
        for path in self.events.glob('*/started.json'):
            if not (path.parent/'completed.json').exists():
                used+=max(0,time.time()-load(path)['unix_time'])
        self.prior_seconds=used
        self.deadline=self.started+self.plan['limits']['campaign_wall_seconds']-used
        if self.deadline-self.started<30:
            raise TimeoutError('Registered campaign allowance exhausted')

    def remaining(self):
        return self.deadline-time.monotonic()

    def pool(self,layout,root=None,expected=.2):
        from pulse_pool_optimized import IncrementalPool
        return IncrementalPool(self.run,self.plan,self.signature,layout[0],layout[1],root,expected,deadline=self.deadline)

    def stage(self,pool,name,jobs,reason):
        directory=self.run/'iterations'
        directory.mkdir(exist_ok=True)
        decision=directory/(name+'.decision.json')
        proposed=dict(name=name,reason=reason,jobs=jobs,controller_sha256=sha(Path(__file__)))
        if decision.exists():
            if load(decision)['jobs']!=jobs:
                raise ValueError('Iteration ID already has different candidate definitions')
        else:
            save(decision,proposed)
        rows,measure=pool.batch(jobs,name)
        path=directory/(name+'.json')
        compact=[dict(best=row['best'],job_id=canonical(dict(job=row['job'],source=self.signature)),
            result_path=str(job_ref(self.run,row['job'],self.signature,pool.root).relative_to(self.run)),
            job=row['job']) for row in rows]
        if not path.exists():
            save(path,dict(name=name,reason=reason,results=compact,performance=measure))
        return compact

    def audit(self):
        import sys
        sys.path.insert(0,str(ROOT/'src'))
        from pulse_calibration_worker import simulate_single
        prior=load(ROOT/self.plan['parent_experiment']/'controls.json')
        checks=[]
        for node in (1,3):
            for gate in ('x_pi','y_half_pi'):
                old=prior['rotations'][str(node)][gate]
                params=dict(node=node,gate=gate,duration_ns=20,scale=old['scale'],envelope='hard_gaussian',
                    drag_ns=0.,detuning_MHz=0.,phase_offset=0.)
                result=simulate_single(self.plan,params,dict(levels=9,cutoff=18,dt=.05))
                difference=max(abs(result['metrics'][key]-old['metrics'][key]) for key in
                    ('average_target_overlap','average_final_leakage','worst_final_leakage'))
                if difference>1e-7:
                    raise ValueError('Fixed-parameter historical drive reproduction failed; do not optimize')
                checks.append(dict(node=node,gate=gate,max_metric_difference=difference,status='PASS'))
        result=simulate_single(self.plan,dict(node=1,gate='y_half_pi',duration_ns=200,scale=1.,envelope='hard_gaussian',
            drag_ns=0.,detuning_MHz=0.,phase_offset=0.),dict(levels=2,cutoff=22,dt=.05))
        if result['metrics']['average_target_overlap']<.9999:
            raise ValueError('Two-level area/quadrature/rotating-frame audit failed')
        save(self.run/'audit.json',dict(status='PASS',historical_fixed_pulse_checks=checks,
            two_level_long_rotation_metrics=result['metrics'],
            amplitude_normalization='a=scale*theta/(2*pi*area), multiply real carrier by n/n01; verified full-carrier long-pulse two-level limit',
            quadrature='X phase 0, positive Y phase -pi/2 in the existing real-n01 gauge',
            envelope_diagnosis='Historical Gaussian is hard truncated at exp(-2)=0.1353 of peak; new sin2 envelope and its DRAG derivative both vanish at endpoints',
            virtual_Z_diagnosis='Earlier computational-subspace ideal unitary is an explicit idealization, not a literal software phase update. New variant tracks carrier and reported frame without a physical-state jump; synthetic no-drive test preserves the complete physical state.',
            leakage='Idle-dressed endpoint loss, not renormalized. Polar unitary used only to diagnose coherent error. Isolated targets checked independently.',
            new_kernel_smoke_tests='See tests/test_pulse_calibration.py; seven targeted tests including actual spawn pool and exact resume'))

    def benchmark(self):
        if not (self.run/'audit.json').exists():
            raise RuntimeError('Audit must pass before calibration benchmarks')
        hardware=hardware_profile()
        save(self.run/'hardware.json',hardware)
        jobs=[single_job(self.plan,node,gate,T) for node in (1,3) for gate in ('x_pi','y_half_pi')
              for T in self.plan['single_qubit']['initial_durations_ns']]
        timings=[]
        baseline=None
        for workers,threads in self.plan['parallel']['benchmark_layouts']:
            if workers>hardware['physical_CPUs'] or workers*threads>len(hardware['cpu_affinity']):
                continue
            root=self.run/'benchmark'/f'w{workers}_t{threads}'
            t=time.monotonic()
            pool=self.pool([workers,threads],root)
            try:
                rows,stats=pool.batch(jobs,'isolated_duration_benchmark')
            finally:
                pool.close()
            wall=time.monotonic()-t
            if baseline is None:
                baseline=rows
            difference=max(abs(row['best']['metrics'][key]-ref['best']['metrics'][key]) for row,ref in zip(rows,baseline)
                for key in ('average_target_overlap','average_final_leakage','worst_final_leakage'))
            valid=difference<=self.plan['parallel']['benchmark_metric_equivalence_tolerance']
            timings.append(dict(**stats,end_to_end_wall_seconds=wall,numerically_equivalent=valid,
                maximum_metric_difference_from_serial=difference,root=str(root.relative_to(self.run)),
                candidates_per_minute=60*len(jobs)/wall))
        serial=timings[0]['end_to_end_wall_seconds']
        for row in timings:
            row['speedup_vs_serial']=serial/row['end_to_end_wall_seconds']
            row['candidate_evaluations_per_minute']=60*row['newly_simulated_scalar_evaluations']/row['end_to_end_wall_seconds']
        selected=min((row for row in timings if row['numerically_equivalent']),key=lambda row:row['end_to_end_wall_seconds'])
        profile_jobs=[dict(kind='full_profile',parameters=dict(arm=arm),numerics=dict(levels=9,cutoff=22,dt=.05))
            for arm in ('full','no_parasitic')]
        full=[]
        for workers,threads in self.plan['parallel']['full_system_layouts']:
            t=time.monotonic()
            pool=self.pool([workers,threads],self.run/'benchmark'/f'full_w{workers}_t{threads}',expected=.5)
            try:
                rows,stats=pool.batch(profile_jobs,'40ns_full_idle_profile')
            finally:
                pool.close()
            full.append(dict(**stats,end_to_end_wall_seconds=time.monotonic()-t,
                observed_peak_process_RSS_KiB=max(row['worker_peak_RSS_KiB'] for row in rows)))
        for row in full:
            row['speedup_vs_serial']=full[0]['end_to_end_wall_seconds']/row['end_to_end_wall_seconds']
        selected_full=min(full,key=lambda row:row['end_to_end_wall_seconds'])
        save(self.run/'parallel_selection.json',dict(isolated_benchmarks=timings,full_profiles=full,
            selected_isolated_layout=[selected['workers'],selected['BLAS_threads_per_worker']],
            selected_full_layout=[selected_full['workers'],selected_full['BLAS_threads_per_worker']],
            baseline_duration_jobs=jobs,baseline_results_root=selected['root'],
            policy='Measured end-to-end throughput including startup/output; no CPU oversubscription, conservative memory admission. Full concurrency separately profiled.',
            numerical_library_environment=hardware['numerical_environment']))

    def singles(self):
        selection=load(self.run/('parallel_selection_optimized.json' if (self.run/'parallel_selection_optimized.json').exists() else 'parallel_selection.json'))
        pool=self.pool(selection['selected_isolated_layout'])
        all_rows=[]
        stages=[]
        try:
            for job in selection['baseline_duration_jobs']:
                path=job_ref(self.run,job,self.signature,self.run/selection['baseline_results_root'])
                row=load(path)
                all_rows.append(dict(best=row['best'],job=row['job'],result_path=str(path.relative_to(self.run)),
                    job_id=canonical(dict(job=row['job'],source=self.signature))))
            save_path=self.run/'iterations/00_hard_gaussian_duration_baseline.json'
            save_path.parent.mkdir(exist_ok=True)
            if not save_path.exists():
                save(save_path,dict(reason='Reuse exact deterministic Stage-A jobs from the selected benchmark, not rerun completed evaluations',results=all_rows.copy()))
            def selected():
                chosen={}
                for node in (1,3):
                    for gate in ('x_pi','y_half_pi'):
                        candidates=[row for row in all_rows if row['best']['parameters']['node']==node and row['best']['parameters']['gate']==gate]
                        best=min(candidates,key=lambda row:(row['best']['score'],row['best']['parameters']['duration_ns']))
                        chosen[f'{node}:{gate}']=best
                return chosen
            jobs=[single_job(self.plan,node,gate,T,self.plan['single_qubit']['smooth_envelope']) for node in (1,3)
                for gate in ('x_pi','y_half_pi') for T in self.plan['single_qubit']['initial_durations_ns']]
            all_rows+=self.stage(pool,'01_smooth_envelope',jobs,'Change envelope only to zero-ended sin2; recalibrate amplitude at each original duration')
            chosen=selected()
            jobs=[]
            for key,row in chosen.items():
                if attained(row['best'],self.plan,margin=True):
                    continue
                p=row['best']['parameters']
                local=model(self.plan,9,22,[p['node']])
                energies=local.modes[0].energies
                alpha=energies[2]-2*energies[1]
                beta0=-1/(2*math.pi*alpha)
                for factor in self.plan['single_qubit']['drag_factors']:
                    jobs.append(single_job(self.plan,p['node'],p['gate'],p['duration_ns'],
                        parameters={**p,'drag_ns':factor*beta0},family='DRAG_derivative_quadrature'))
            if jobs:
                all_rows+=self.stage(pool,'02_DRAG',jobs,'Derivative quadrature motivated by weak anharmonicity; signed coarse factors include the opposite sign as a control')
            chosen=selected()
            jobs=[]
            for row in chosen.values():
                if attained(row['best'],self.plan,margin=True):
                    continue
                p=row['best']['parameters']
                jobs.append(single_job(self.plan,p['node'],p['gate'],p['duration_ns'],parameters=p,
                    variables=['scale','detuning_MHz'],bounds=[self.plan['single_qubit']['scale_bounds'],self.plan['single_qubit']['detuning_bounds_MHz']],family='carrier_detuning_and_amplitude'))
            if jobs:
                all_rows+=self.stage(pool,'03_detuning',jobs,'Target residual coherent/Stark error after envelope/DRAG; pulse-centered detuning preserves schedule transfer')
            chosen=selected()
            jobs=[]
            for row in chosen.values():
                if attained(row['best'],self.plan,margin=True):
                    continue
                p=row['best']['parameters']
                local=model(self.plan,9,22,[p['node']])
                en=local.modes[0].energies
                beta0=abs(1/(2*math.pi*(en[2]-2*en[1])))
                variables=['scale','drag_ns','detuning_MHz']
                bounds=[self.plan['single_qubit']['scale_bounds'],[-2*beta0,2*beta0],self.plan['single_qubit']['detuning_bounds_MHz']]
                if row['best']['metrics']['worst_final_leakage']<=self.plan['aspirations']['worst_leakage_max']:
                    variables=['scale','detuning_MHz','phase_offset']
                    bounds=[self.plan['single_qubit']['scale_bounds'],self.plan['single_qubit']['detuning_bounds_MHz'],self.plan['single_qubit']['phase_bounds_rad']]
                jobs.append(single_job(self.plan,p['node'],p['gate'],p['duration_ns'],parameters=p,
                    variables=variables,bounds=bounds,family='focused_residual_refinement'))
            if jobs:
                all_rows+=self.stage(pool,'04_focused_refinement',jobs,'Refine the best neighborhood only; use leakage-versus-coherent diagnosis to select DRAG or phase as the extra coordinate')
            chosen=selected()
            jobs=[]
            for row in chosen.values():
                if attained(row['best'],self.plan,margin=True):
                    continue
                p=row['best']['parameters']
                for duration in self.plan['single_qubit']['additional_durations_ns']:
                    params={**p,'duration_ns':duration,'detuning_MHz':p['detuning_MHz']*(p['duration_ns']/duration)**2}
                    jobs.append(single_job(self.plan,p['node'],p['gate'],duration,parameters=params,
                        variables=['scale','detuning_MHz'],bounds=[self.plan['single_qubit']['scale_bounds'],self.plan['single_qubit']['detuning_bounds_MHz']],family='longer_duration_for_residual_error'))
            if jobs:
                all_rows+=self.stage(pool,'05_longer_duration',jobs,'Residual after several targeted families justifies one longer duration; physical model and envelope family remain fixed')
            chosen=selected()
            checks={}
            accepted={}
            for key,row in chosen.items():
                p=row['best']['parameters']
                jobs=[dict(kind='single_evaluate',parameters=p,numerics=numerical_settings(self.plan,levels=levels,dt=.025)) for levels in (9,11)]
                validation=self.stage(pool,'06_validation_'+key.replace(':','_'),jobs,'Targeted finer-step and larger-basis confirmation of selected pulse')
                time_check=numerical_difference(row['best'],validation[0]['best'],self.plan)
                basis_check=numerical_difference(validation[0]['best'],validation[1]['best'],self.plan)
                final=validation[1]['best']
                dt=.025
                if time_check['status']!='PASS':
                    extra=[dict(kind='single_evaluate',parameters=p,numerics=numerical_settings(self.plan,levels=levels,dt=.0125)) for levels in (9,11)]
                    refined=self.stage(pool,'07_finer_validation_'+key.replace(':','_'),extra,'Finer candidate time comparison required by observed endpoint-map difference')
                    time_check=numerical_difference(validation[0]['best'],refined[0]['best'],self.plan)
                    basis_check=numerical_difference(refined[0]['best'],refined[1]['best'],self.plan)
                    final=refined[1]['best']
                    dt=.0125
                checks[key]=dict(time=time_check,basis=basis_check,attains_aspirations=attained(final,self.plan),
                    dt_ns=dt,levels=11)
                accepted[key]=final
            save(self.run/'single_selection.json',dict(selected=accepted,validation=checks,
                all_aspirations=all(attained(row,self.plan) for row in accepted.values()),
                all_numerical_checks_pass=all(row['time']['status']=='PASS' and row['basis']['status']=='PASS' for row in checks.values()),
                major_iterations=[path.name for path in sorted((self.run/'iterations').glob('0*.json')) if '.decision.' not in path.name],
                policy='Selected by measured loss-aware objective; all regressions and previous candidates preserved. No optimizer termination is called hardware validation.'))
        finally:
            pool.close()

    def cz(self):
        single=load(self.run/'single_selection.json')
        if not single['all_aspirations'] or not single['all_numerical_checks_pass']:
            save(self.run/'cz_selection.json',dict(status='BLOCKED_SINGLE_QUBIT_PREREQUISITE',
                reason='Retain best isolated results; do not optimize CZ around nonfunctional/unconfirmed local rotations'))
            return
        from scipy.optimize import brentq
        selected_layout=load(self.run/('parallel_selection_optimized.json' if (self.run/'parallel_selection_optimized.json').exists() else 'parallel_selection.json'))
        pool=self.pool(selected_layout['selected_full_layout'],expected=.4)
        all_rows=[]
        crossings={}
        try:
            for pair in self.plan['intended_pairs']:
                local=model(self.plan,9,22,pair)
                def detuning(flux):
                    values=local.modes[0].spectrum(flux)[0]
                    return values[2]-values[1]-local.modes[1].energies[1]
                crossings['-'.join(map(str,pair))]=float(brentq(detuning,0,.3))
            def selected():
                return {'-'.join(map(str,pair)):min([row for row in all_rows if row['best']['parameters']['pair']==pair],
                    key=lambda row:row['best']['score']) for pair in self.plan['intended_pairs']}
            def amplitude_bounds(pair):
                cross=crossings['-'.join(map(str,pair))]
                window=self.plan['CZ']['amplitude_window_around_crossing']
                return [max(0,cross-window),min(.3,cross+window)]
            jobs=[]
            for pair in self.plan['intended_pairs']:
                cross=crossings['-'.join(map(str,pair))]
                for duration in self.plan['CZ']['initial_sin2_durations_ns']:
                    jobs.append(dict(kind='CZ_calibrate',parameters=dict(pair=pair,shape='sin2',amplitude=cross,duration_ns=duration),
                        numerics=numerical_settings(self.plan),variables=['amplitude'],bounds=[amplitude_bounds(pair)],
                        max_evaluations=18,family='sin2_duration_amplitude'))
            all_rows+=self.stage(pool,'CZ_00_sin2_durations',jobs,'First change the old 60 ns timing hypothesis: bounded amplitude searches at 60, 150 and 300 ns; inspect phase and return, not survival alone')
            chosen=selected()
            if not all(attained(row['best'],self.plan) for row in chosen.values()):
                jobs=[]
                for pair in self.plan['intended_pairs']:
                    if attained(chosen['-'.join(map(str,pair))]['best'],self.plan):
                        continue
                    cross=crossings['-'.join(map(str,pair))]
                    for offset in self.plan['CZ']['crossing_offsets_Phi0']:
                        for hold in self.plan['CZ']['initial_hold_ns']:
                            jobs.append(dict(kind='CZ_evaluate',parameters=dict(pair=pair,shape='plateau',amplitude=cross+offset,
                                ramp_ns=self.plan['CZ']['flat_top_initial_ramp_ns'],hold_ns=hold),numerics=numerical_settings(self.plan)))
                if jobs:
                    all_rows+=self.stage(pool,'CZ_01_plateau_seed_grid',jobs,'Poor sin2 conditional phase/return motivates a resonance hold, with smooth rise/fall; a small seed grid only in cheap pair models')
                chosen=selected()
                for iteration,ramp in enumerate([self.plan['CZ']['flat_top_initial_ramp_ns'],*self.plan['CZ']['flat_top_followup_ramps_ns']]):
                    jobs=[]
                    for pair in self.plan['intended_pairs']:
                        previous=chosen['-'.join(map(str,pair))]['best']
                        if attained(previous,self.plan):
                            continue
                        if previous['parameters']['shape']=='plateau':
                            params={**previous['parameters'],'ramp_ns':ramp}
                        else:
                            params=dict(pair=pair,shape='plateau',amplitude=crossings['-'.join(map(str,pair))],ramp_ns=ramp,hold_ns=160)
                        jobs.append(dict(kind='CZ_calibrate',parameters=params,numerics=numerical_settings(self.plan),
                            variables=['amplitude','hold_ns'],bounds=[amplitude_bounds(pair),self.plan['CZ']['hold_bounds_ns']],
                            max_evaluations=self.plan['CZ']['local_optimization_max_evaluations'],family='plateau_return_phase_and_leakage'))
                    if not jobs:
                        break
                    all_rows+=self.stage(pool,f'CZ_02_ramp_{ramp:g}',jobs,
                        'Refine resonance amplitude and return time; increase only the ramp-time family when residual nonadiabatic leakage/coherent phase prevents the aspiration')
                    current=selected()
                    gains={key:chosen[key]['best']['score']-current[key]['best']['score'] for key in chosen}
                    save_path=self.run/'iterations'/f'CZ_02_ramp_{ramp:g}.diagnosis.json'
                    if not save_path.exists():
                        save(save_path,dict(score_improvement=gains,selected={key:row['best'] for key,row in current.items()},
                            interpretation='Optimizer success alone is insufficient; raw overlap/leakage and phase residual determine functionality'))
                    chosen=current
                    if all(attained(row['best'],self.plan) for row in chosen.values()):
                        break
                    if self.remaining()<4500:
                        break
            chosen=selected()
            final={}
            validation={}
            for key,row in chosen.items():
                p=row['best']['parameters']
                jobs=[dict(kind='CZ_evaluate',parameters=p,numerics=numerical_settings(self.plan,levels=levels,dt=.025)) for levels in (9,11)]
                checked=self.stage(pool,'CZ_validation_'+key,jobs,'Confirm the selected pair pulse at finer dt and larger retained basis without changing its controls')
                step=numerical_difference(row['best'],checked[0]['best'],self.plan)
                basis=numerical_difference(checked[0]['best'],checked[1]['best'],self.plan)
                result=checked[1]['best']
                dt=.025
                if step['status']!='PASS' and self.remaining()>4000:
                    jobs=[dict(kind='CZ_evaluate',parameters=p,numerics=numerical_settings(self.plan,levels=levels,dt=.0125)) for levels in (9,11)]
                    refined=self.stage(pool,'CZ_finer_validation_'+key,jobs,'The selected finalist requires an additional pair-level time-resolution check')
                    step=numerical_difference(checked[0]['best'],refined[0]['best'],self.plan)
                    basis=numerical_difference(refined[0]['best'],refined[1]['best'],self.plan)
                    result=refined[1]['best']
                    dt=.0125
                final[key]=result
                validation[key]=dict(time=step,basis=basis,levels=11,dt_ns=dt,attains_aspirations=attained(result,self.plan))
            save(self.run/'cz_selection.json',dict(status='COMPLETED',selected=final,validation=validation,
                all_aspirations=all(attained(row,self.plan) for row in final.values()),
                all_numerical_checks_pass=all(row['time']['status']=='PASS' and row['basis']['status']=='PASS' for row in validation.values()),
                crossings_Phi0=crossings,policy='Pair-derived phase compensation and candidate controls frozen for composition/full-arm comparisons. No physics fitting.'))
        finally:
            pool.close()

    def benchmark_optimized(self):
        original=load(self.run/'parallel_selection.json')
        hardware=load(self.run/'hardware.json')
        jobs=original['baseline_duration_jobs']
        results=[]
        serial_rows=None
        for workers,threads in self.plan['parallel']['benchmark_layouts']:
            if workers>hardware['physical_CPUs'] or workers*threads>len(hardware['cpu_affinity']):
                continue
            root=self.run/'benchmark_optimized'/f'w{workers}_t{threads}'
            t=time.monotonic()
            pool=self.pool([workers,threads],root)
            try:
                rows,stats=pool.batch(jobs,'same_isolated_candidates_optimized_disk_monitor')
            finally:
                pool.close()
            wall=time.monotonic()-t
            if serial_rows is None:
                serial_rows=rows
            error=max(abs(row['best']['metrics'][key]-ref['best']['metrics'][key]) for row,ref in zip(rows,serial_rows)
                for key in ('average_target_overlap','average_final_leakage','worst_final_leakage'))
            results.append(dict(**stats,end_to_end_wall_seconds=wall,root=str(root.relative_to(self.run)),
                maximum_metric_difference_from_serial=error,numerically_equivalent=error<=1e-7,
                candidate_evaluations_per_minute=60*stats['newly_simulated_scalar_evaluations']/wall))
        serial=results[0]['end_to_end_wall_seconds']
        for row in results:
            row['speedup_vs_serial']=serial/row['end_to_end_wall_seconds']
        selected=min((row for row in results if row['numerically_equivalent']),key=lambda row:row['end_to_end_wall_seconds'])
        save(self.run/'parallel_selection_optimized.json',dict(isolated_benchmarks=results,
            selected_isolated_layout=[selected['workers'],selected['BLAS_threads_per_worker']],
            selected_full_layout=original['selected_full_layout'],full_profiles=original['full_profiles'],
            baseline_duration_jobs=jobs,baseline_results_root=selected['root'],
            scheduler_source_sha256=sha(ROOT/'scripts/pulse_pool_optimized.py'),
            policy='Retain initial benchmark; same candidate definitions and numerical kernel. Optimize parent-only file monitoring, not simulated physics. Full concurrency retains separately measured 40 ns profile.',
            baseline_scheduler_end_to_end_seconds=original['isolated_benchmarks'][0]['end_to_end_wall_seconds']))

    def compositions(self):
        import numpy as np
        from scipy.optimize import minimize
        from qldpc_study.dynamics import logical_cnot,map_metrics
        refined=getattr(self,'refined_composition',False)
        single=load(self.run/('single_selection_refined.json' if refined else 'single_selection.json'))
        cz=load(self.run/'cz_selection.json')
        if not single['all_aspirations'] or not cz.get('all_aspirations',False):
            save(self.run/'composition_selection.json',dict(status='BLOCKED_ISOLATED_GATE_FUNCTIONALITY',
                reason='Do not present a two-CNOT sequence as calibrated while isolated gates remain nonfunctional'))
            return
        layout=load(self.run/'parallel_selection.json')['selected_full_layout']
        pool=self.pool(layout,expected=.4)
        try:
            jobs=[dict(kind='pair_CNOT',parameters=dict(kind='pair_CNOT',pair=pair,singles=single['selected'],czs=cz['selected']),
                numerics=numerical_settings(self.plan,levels=11,dt=.025)) for pair in self.plan['intended_pairs']]
            rows=self.stage(pool,'CNOT_01_refined_composition' if refined else 'CNOT_00_composition',jobs,'Reconstruct directed H-CZ-H with finite selected rotations and actual new gate durations; software frames, no state jumps')
            corrected={}
            review={}
            target=logical_cnot(2,0,1)
            bits=np.array([[0,0],[0,1],[1,0],[1,1]])
            for row,pair in zip(rows,self.plan['intended_pairs']):
                result=row['best']
                M=np.array(result['map']['real'])+1j*np.array(result['map']['imag'])
                def objective(angles):
                    matrix=np.exp(-1j*(bits@angles))[:,None]*M
                    return 1-map_metrics(matrix,target)['average_target_overlap']
                fit=minimize(objective,[0.,0.],method='Powell',bounds=[[-np.pi,np.pi],[-np.pi,np.pi]],
                    options=dict(maxfev=60,xtol=1e-7,ftol=1e-11))
                angles=fit.x
                matrix=np.exp(-1j*(bits@angles))[:,None]*M
                metrics=map_metrics(matrix,target)
                key='-'.join(map(str,pair))
                corrected[key]={**cz['selected'][key],'post_CNOT_phase_corrections_rad':angles.tolist()}
                review[key]=dict(before=result['metrics'],after_common_pair_phase_compensation=metrics,
                    additional_output_phase_angles_rad=angles.tolist(),optimizer_success=bool(fit.success),
                    physical_duration_ns=result['physical_duration_ns'],
                    source_result=row['result_path'],isometry_defect=result['isometry_defect'],
                    phase_fit_scope='Classical pair-only output-frame fit using the existing map; no new propagation or arm-specific fit. Same correction will be used in both four-mode arms.',
                    attains_aspirations=attained(dict(metrics=metrics),self.plan))
            save(self.run/('composition_selection_refined.json' if refined else 'composition_selection.json'),dict(status='COMPLETED',selected_singles=single['selected'],
                selected_CZs=corrected,review=review,all_aspirations=all(row['attains_aspirations'] for row in review.values()),
                no_separate_full_control_optimization=True))
        finally:
            pool.close()

    def single_refinement(self):
        previous=load(self.run/'single_selection.json')
        composed=load(self.run/'composition_selection.json')
        if composed.get('all_aspirations',False):
            save(self.run/'single_selection_refined.json',dict(previous,reason='No additional isolated optimization needed after composition',reused_original_selection=True))
            return
        selection=load(self.run/'parallel_selection_optimized.json')
        pool=self.pool(selection['selected_isolated_layout'])
        try:
            jobs=[]
            for key,row in previous['selected'].items():
                p=row['parameters']
                local=model(self.plan,11,22,[p['node']])
                energies=local.modes[0].energies
                beta0=abs(1/(2*math.pi*(energies[2]-2*energies[1])))
                params={**p,'envelope':'sin2','duration_ns':80,'scale':1.,
                    'detuning_MHz':p['detuning_MHz']*(p['duration_ns']/80)**2}
                job=single_job(self.plan,p['node'],p['gate'],80,parameters=params,
                    variables=['scale','drag_ns','detuning_MHz'],bounds=[self.plan['single_qubit']['scale_bounds'],[-2*beta0,2*beta0],self.plan['single_qubit']['detuning_bounds_MHz']],
                    family='composition_leakage_diagnosis_smooth_DRAG_neighborhood')
                job['numerics']=numerical_settings(self.plan,levels=11,dt=.025)
                jobs.append(job)
            rows=self.stage(pool,'SQ_08_composition_feedback',jobs,
                'CNOT leakage narrowly misses 0.1%; test the smooth-envelope plus DRAG neighborhood jointly at an existing 80 ns duration, rather than treating the earlier amplitude-only envelope ranking as universal. Potentially reduces both endpoint discontinuity and schedule duration.')
            selected={}
            validation={}
            for key,row in zip(previous['selected'],rows):
                old=previous['selected'][key]
                best=row['best'] if row['best']['score']<old['score'] else old
                if best is old:
                    selected[key]=old
                    validation[key]=previous['validation'][key]
                    continue
                params=best['parameters']
                jobs=[dict(kind='single_evaluate',parameters=params,numerics=numerical_settings(self.plan,levels=L,dt=.0125)) for L in (9,11)]
                checked=self.stage(pool,'SQ_09_validation_'+key.replace(':','_'),jobs,'Finer time and independent retained-level confirmation of a composition-motivated candidate')
                step=numerical_difference(best,checked[1]['best'],self.plan)
                basis=numerical_difference(checked[0]['best'],checked[1]['best'],self.plan)
                final=checked[1]['best']
                if step['status']=='PASS' and basis['status']=='PASS' and attained(final,self.plan):
                    selected[key]=final
                    validation[key]=dict(time=step,basis=basis,levels=11,dt_ns=.0125,attains_aspirations=True)
                else:
                    selected[key]=old
                    validation[key]=dict(previous['validation'][key],rejected_alternative=dict(time=step,basis=basis,metrics=final['metrics']))
            save(self.run/'single_selection_refined.json',dict(selected=selected,validation=validation,
                parent_selection_sha256=sha(self.run/'single_selection.json'),
                all_aspirations=all(attained(row,self.plan) for row in selected.values()),
                all_numerical_checks_pass=all(row['time']['status']=='PASS' and row['basis']['status']=='PASS' for row in validation.values()),
                reason='One composition-feedback iteration; earlier candidates, successes and regressions preserved'))
        finally:
            pool.close()

    def compositions_refined(self):
        self.refined_composition=True
        self.compositions()

    def full(self):
        from pulse_calibration_worker import compile_context,score
        original=load(self.run/'composition_selection.json')
        refined=load(self.run/'composition_selection_refined.json')
        singles={}
        czs={}
        choices={}
        for pair in self.plan['intended_pairs']:
            key='-'.join(map(str,pair))
            candidates=[('original',original),('composition_feedback',refined)]
            label,chosen=min(candidates,key=lambda item:score(item[1]['review'][key]['after_common_pair_phase_compensation']))
            for gate in ('x_pi','y_half_pi'):
                name=f'{pair[1]}:{gate}'
                singles[name]=chosen['selected_singles'][name]
            czs[key]=chosen['selected_CZs'][key]
            choices[key]=dict(source=label,review=chosen['review'][key])
        # Admit the substantially improved pair gates as selected candidates, while
        # retaining any narrowly missed worst-leakage aspiration. Do not call them
        # fully validated hardware merely because a four-mode comparison is useful.
        if any(choice['review']['after_common_pair_phase_compensation']['average_target_overlap']<.99 or
               choice['review']['after_common_pair_phase_compensation']['average_final_leakage']>.001 for choice in choices.values()):
            save(self.run/'full_review.json',dict(status='BLOCKED_PAIR_FUNCTIONALITY',choices=choices,
                reason='Pair maps do not yet support a useful calibrated four-mode confirmation'))
            return
        kernels=[ROOT/'configs/e5_stationary_acceleration.json',ROOT/'src/qldpc_study/stationary_propagation.py',ROOT/'scripts/pulse_full_worker.py']
        hashes={str(path.relative_to(ROOT)):sha(path) for path in kernels}
        numerical_model=model(self.plan,9,22)
        context,_,events=compile_context(self.plan,singles,czs,[mode.energies[1] for mode in numerical_model.modes])
        jobs=[]
        for dt in (.025,.0125):
            for arm in ('full','no_parasitic'):
                jobs.append(dict(kind='four_confirmation',parameters=dict(arm=arm,singles=singles,czs=czs),
                    numerics=numerical_settings(self.plan,levels=9,dt=dt),stationary_kernel_hashes=hashes))
        registration=self.run/'full_confirmation_registration.json'
        if not registration.exists():
            save(registration,dict(at=datetime.now(timezone.utc).isoformat(),choices=choices,selected_singles=singles,
                selected_CZs=czs,physical_duration_ns=context.end_ns-context.start_ns,absolute_start_ns=context.start_ns,
                absolute_end_ns=context.end_ns,events=events,jobs=jobs,stationary_kernel_hashes=hashes,
                numerical_acceleration=load(ROOT/'configs/e5_stationary_acceleration.json'),
                policy='One shared control set; no separate full/no-parasitic optimization. Pair-derived local corrections frozen. First whole-system job sequential to establish actual method memory, then at most the separately benchmarked two-worker concurrency.',
                outstanding_aspirations={key:choice['review']['attains_aspirations'] for key,choice in choices.items()}))
            for path in kernels:
                target=self.run/'full_numerical_sources'/path.relative_to(ROOT)
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(path.read_bytes())
        else:
            if load(registration)['jobs']!=jobs:
                raise ValueError('Registered full-confirmation controls or kernels changed')
        first_pool=self.pool([1,1],expected=1.)
        try:
            first=self.stage(first_pool,'FULL_00_sequential_memory_confirmation',[jobs[0]],
                'Profile new stationary method on actual D=6561 model and run first selected full-arm confirmation sequentially; independent idle-eigenstate warmup required in worker')
        finally:
            first_pool.close()
        first_result=load(self.run/first[0]['result_path'])
        peak=first_result['worker_peak_RSS_KiB']/1024**2
        selection=load(self.run/'parallel_selection.json')
        layout=selection['selected_full_layout']
        pool=self.pool(layout,expected=max(.5,peak+.2))
        try:
            rest=self.stage(pool,'FULL_01_shared_control_arms_and_time_confirmation',jobs[1:],
                'Identical selected controls in full and no-parasitic arms, dt 0.025 and 0.0125 ns; bounded concurrency admitted from actual first-job RSS plus original full-workload benchmark')
        finally:
            pool.close()
        rows=first+rest
        by={(row['job']['parameters']['arm'],row['job']['numerics']['dt']):row['best'] for row in rows}
        checks={arm:numerical_difference(by[(arm,.025)],by[(arm,.0125)],self.plan) for arm in ('full','no_parasitic')}
        import numpy as np
        from qldpc_study.dynamics import map_difference
        final={arm:by[(arm,.0125)] for arm in ('full','no_parasitic')}
        def M(row):
            return np.array(row['map']['real'])+1j*np.array(row['map']['imag'])
        contrast=map_difference(M(final['no_parasitic']),M(final['full']))
        contrast['interpretation']='Coherent computational-map contrast with shared controls/embedding, not a fault probability, independent matched-marginal channel, or QEC result'
        save(self.run/'full_review.json',dict(status='COMPLETED',choices=choices,selected_control_registration_sha256=sha(registration),
            physical_duration_ns=context.end_ns-context.start_ns,final=final,time_step_checks=checks,
            isometry_guard={arm:'PASS' if row['isometry_defect']<=self.plan['numerics']['isometry_guard'] else 'FAIL' for arm,row in final.items()},
            reaches_aspirations={arm:attained(row,self.plan) for arm,row in final.items()},
            full_vs_no_parasitic=contrast,
            full_retained_level_confirmation='NOT RUN; isolated rotation and pair CZ level checks recorded separately; do not transfer them into a full-map basis PASS',
            old_G5_status='Unchanged; original failed checks preserved',hardware_validation='NOT ESTABLISHED',E6='NOT RUN',QEC='NOT RUN'))


def run_phase(run,phase):
    output={'audit':'audit.json','benchmark':'parallel_selection.json','benchmark_optimized':'parallel_selection_optimized.json','singles':'single_selection.json','cz':'cz_selection.json','compositions':'composition_selection.json','single_refinement':'single_selection_refined.json','compositions_refined':'composition_selection_refined.json','full':'full_review.json'}[phase]
    if (run/output).exists():
        print(json.dumps(dict(phase=phase,status='ALREADY_COMPLETED_VERIFIED_ON_LOAD',output=str(run/output)),indent=2))
        Campaign(run)
        return
    campaign=Campaign(run)
    lock=run/'active_controller.json'
    if lock.exists():
        old=load(lock)
        if Path(f"/proc/{old['pid']}").exists():
            raise RuntimeError('A campaign controller is already active')
        stale=run/'stale_controllers'
        stale.mkdir(exist_ok=True)
        lock.rename(stale/f'{time.time_ns()}.json')
    save(lock,dict(pid=os.getpid(),phase=phase,started_unix=time.time()))
    directory=campaign.events/f'{len(list(campaign.events.iterdir()))+1:04d}_{phase}'
    directory.mkdir(exist_ok=False)
    save(directory/'started.json',dict(phase=phase,unix_time=time.time(),controller_source_sha256=sha(Path(__file__))))
    (directory/'controller.py').write_bytes(Path(__file__).read_bytes())
    optimized=ROOT/'scripts/pulse_pool_optimized.py'
    if optimized.exists():
        (directory/'scheduler.py').write_bytes(optimized.read_bytes())
    for source in (ROOT/'scripts/pulse_full_worker.py',ROOT/'src/qldpc_study/stationary_propagation.py',ROOT/'configs/e5_stationary_acceleration.json'):
        if source.exists():
            (directory/source.name).write_bytes(source.read_bytes())
    started=time.monotonic()
    try:
        getattr(campaign,phase)()
        status=dict(status='PASS',phase=phase)
    except Exception as error:
        import traceback
        (directory/'traceback.txt').write_text(traceback.format_exc())
        status=dict(status='FAIL',phase=phase,error=f'{type(error).__name__}: {error}')
    status.update(wall_seconds=time.monotonic()-started,remaining_campaign_seconds=campaign.remaining())
    save(directory/'completed.json',status)
    lock.rename(directory/'controller_lock_record.json')
    print(json.dumps(status,indent=2))
    if status['status']!='PASS':
        raise SystemExit(1)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['register','audit','benchmark','benchmark_optimized','singles','cz','compositions','single_refinement','compositions_refined','full'])
    parser.add_argument('--run-id',required=True)
    args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*',args.run_id):
        parser.error('Use a simple unique run identifier')
    run=ROOT/'results/pulse_calibration'/args.run_id
    if args.action=='register':
        register(run)
    else:
        run_phase(run,args.action)
