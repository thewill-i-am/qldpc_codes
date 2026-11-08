"""Registered Part 5 static/control/dynamics workflow; no EM or QEC execution."""

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import sys
import time

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from qldpc_study.hamiltonian import TransmonSystem
from qldpc_study.controls import (calibrate_rotations, select_flux_controls, flux_scan,
                                  compile_schedule, single_cz_context)
from qldpc_study.dynamics import Propagator, map_difference
from run_e2_smoke import execute, write_once

PLAN = ROOT/'configs/e5_dynamics.json'


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def json_map(value):
    return dict(real=value.real.tolist(), imag=value.imag.tolist())


def verify_accepted(plan):
    artifact = load(ROOT/plan['em_artifact'])
    if artifact['status'] != 'OWNER_ACCEPTED_FINAL' or artifact['terminal_order'] != plan['node_order']:
        raise ValueError('Expected the accepted node-ordered nominal matrix')
    for key in ('source_result', 'acceptance_record', 'physics_contract', 'static_circuit_contract'):
        if sha(ROOT/artifact[key]) != artifact[key+'_sha256']:
            raise ValueError(f'Accepted EM artifact provenance changed: {key}')
    original = load(ROOT/artifact['source_result'])
    if original['matrix']['C_F'] != artifact['C_F']:
        raise ValueError('Accepted matrix differs from original extraction')
    contract = yaml.safe_load((ROOT/plan['hardware_contract']).read_text())
    if [contract['electrical']['EJmax_over_h']['value'][name] for name in plan['node_order']] != plan['EJmax_over_h_GHz']:
        raise ValueError('EJ inputs differ from the declared inherited assumptions')
    if plan['CJ_total_fF'] != [0]*4 or plan['idle_flux_Phi0'] != [0]*4:
        raise ValueError('This registered experiment requires the inherited zero-CJ/idle-flux approximation')
    return artifact


def model(plan, levels, cutoff=18, arm='full'):
    artifact = verify_accepted(plan)
    return TransmonSystem(artifact['C_F'], plan['EJmax_over_h_GHz'], levels, cutoff,
        plan['intended_pairs'] if arm == 'no_parasitic' else None)


def verify_run(run):
    registration = load(run/'registration.json')
    for name,digest in registration['source_hashes'].items():
        if sha(ROOT/name) != digest:
            raise ValueError(f'Registered source changed: {name}')
    return registration['plan']


def register(run):
    plan = load(PLAN)
    verify_accepted(plan)
    run.mkdir(parents=True, exist_ok=False)
    (run/'cases').mkdir()
    sources = [PLAN, ROOT/plan['em_artifact'], ROOT/plan['hardware_contract'], ROOT/plan['schedule'],
        ROOT/'docs/PART_5_HAMILTONIAN_DYNAMICS.md', Path(__file__).resolve(),
        *sorted((ROOT/'src/qldpc_study').glob('*.py')), ROOT/'scripts/run_e2_smoke.py']
    artifact = load(ROOT/plan['em_artifact'])
    sources += [ROOT/artifact[key] for key in ('source_result', 'acceptance_record', 'physics_contract')]
    for path in sources:
        target = run/'sources'/path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())
    write_once(run/'registration.json', dict(at=datetime.now(timezone.utc).isoformat(),
        registered_before_physical_context_dynamics=True, plan=plan,
        source_hashes={str(path.relative_to(ROOT)):sha(path) for path in sources},
        environment=dict(python=sys.executable, packages={name:importlib.metadata.version(name) for name in ('numpy','scipy','PyYAML')}),
        EM_scope='Owner-accepted fixed input; old numerical G4 statuses remain historical',
        scope='Four-node coherent model only; no new EM or QEC run'))
    print(json.dumps(dict(registered=str(run), scope=plan['scope']),indent=2))


def static_stage(run, plan):
    models = {}
    for levels in plan['basis']['retained_levels']:
        system = model(plan,levels)
        report = system.static_report()
        models[str(levels)] = report
    cutoff = model(plan,plan['basis']['confirmation_levels'],22).static_report()
    scan = flux_scan(model(plan,plan['basis']['primary_levels']),plan['intended_pairs'])
    write_once(run/'static.json',dict(models=models,charge_cutoff_22=cutoff,pair_flux_scans=scan,
        qualification='Idle basis stability and candidate crossing locations, not scheduled gate validation'))


def calibration_stage(run, plan):
    system = model(plan,plan['basis']['primary_levels'])
    rotations = calibrate_rotations(system,[1,3],plan['controls'],plan['basis']['confirmation_levels'])
    flux = select_flux_controls(system,plan['intended_pairs'],plan['controls'])
    write_once(run/'controls.json',dict(rotations=rotations,flux=flux,
        physics_and_durations_fixed=True,gate_validity='Candidate control quality must be judged from the resulting maps; optimization is not proof of gate functionality'))


def case_id(context,arm,levels,dt,cutoff):
    return f'{context}_{arm}_L{levels}_dt{dt:g}_N{cutoff}'.replace('.','p')


def case_stage(run, plan, job):
    context_name, arm, levels, dt, cutoff = job['context'],job['arm'],job['levels'],job['dt'],job['cutoff']
    directory = run/'cases'/case_id(context_name,arm,levels,dt,cutoff)
    directory.mkdir(parents=True,exist_ok=False)
    write_once(directory/'job.json',job)
    full = model(plan,levels,cutoff)
    embedding = full.computational_embedding()['embedding']
    actual = full if arm == 'full' else model(plan,levels,cutoff,arm)
    controls = load(run/'controls.json')
    if context_name == 'sequence':
        context,target,schedule = compile_schedule(load(ROOT/plan['schedule']),
            yaml.safe_load((ROOT/plan['hardware_contract']).read_text()),controls['flux'],controls['rotations'],
            [mode.energies[1] for mode in full.modes],plan['controls'])
    else:
        pair = [0,1] if context_name == 'cz01' else [2,3] if context_name == 'cz23' else None
        if pair is None:
            raise ValueError('Unknown physical operation context')
        context,target = single_cz_context(pair,controls['flux']['-'.join(map(str,pair))])
        schedule = dict(start_ns=context.start_ns,end_ns=context.end_ns,flux=[asdict(p) for p in context.flux],
            frames=[dict(time_ns=t,angles_rad=a) for t,a in context.frames])
    result = Propagator(actual).evolve(context,dt,embedding,target,plan['numerics']['sample_interval_ns'])
    np.savez_compressed(directory/'evolution.npz', computational_map=result['map'],
        raw_map=result['raw_map'], final_isometry=result['final_states'],
        target=target, ideal_relative_error_map=target.conj().T@result['map'], idle_embedding=embedding)
    report = {key:value for key,value in result.items() if key not in ('map','raw_map','final_states')}
    report.update(job=job, schedule=schedule, computational_map=json_map(result['map']),
        numerical_isometry_check='PASS' if result['propagated_isometry_defect'] <= plan['acceptance']['unitarity_defect'] else 'FAIL',
        gate_functionality='PASS' if result['metrics']['average_target_overlap'] >= plan['acceptance']['gate_average_overlap_minimum'] and
            result['metrics']['worst_final_leakage'] <= plan['acceptance']['gate_worst_final_leakage_maximum'] else 'FAIL',
        reference_frame='Local isolated idle precession removed, with the full-arm idle dressed embedding identical in both arms',
        raw_evolution_sha256=sha(directory/'evolution.npz'))
    write_once(directory/'result.json',report)
    print(json.dumps(dict(case=directory.name,metrics=result['metrics'],isometry_defect=result['propagated_isometry_defect']),indent=2))


def read_case(run,context,arm,levels,dt,cutoff=18):
    directory = run/'cases'/case_id(context,arm,levels,dt,cutoff)
    row = load(directory/'result.json')
    M = np.array(row['computational_map']['real'])+1j*np.array(row['computational_map']['imag'])
    return row,M


def compare_cases(run, a, b, plan):
    first,ma = read_case(run,*a)
    second,mb = read_case(run,*b)
    diff = map_difference(ma,mb)
    diff['worst_final_leakage_difference'] = abs(first['metrics']['worst_final_leakage']-second['metrics']['worst_final_leakage'])
    diff['sampled_intermediate_leakage_difference'] = abs(first['peak_sampled_instantaneous_leakage']-second['peak_sampled_instantaneous_leakage'])
    diff['status'] = 'PASS' if diff['global_phase_aligned_operator_norm'] <= plan['acceptance']['dynamics_map_operator_norm'] and diff['worst_final_leakage_difference'] <= plan['acceptance']['leakage_absolute_difference'] else 'FAIL'
    diff['reference'] = case_id(*a)
    diff['compared'] = case_id(*b)
    return diff


def run_all(run):
    plan = verify_run(run)
    started = time.monotonic()
    commands = []
    def launch(stage,job=None):
        if time.monotonic()-started >= plan['limits']['campaign_active_seconds']-60:
            raise RuntimeError('Registered campaign time exhausted')
        index = len(commands)
        name = f'{index:02d}_{stage}'
        record = dict(stage=stage,job=job,at=datetime.now(timezone.utc).isoformat())
        write_once(run/(name+'.decision.json'),record)
        command = [sys.executable,str(Path(__file__).resolve()),'_worker','--run-id',run.name,'--stage',stage]
        if job is not None:
            command += ['--job',json.dumps(job)]
        allowed = min(plan['limits']['seconds_per_stage'],plan['limits']['campaign_active_seconds']-(time.monotonic()-started)-30)
        result = execute(run,name,command,ROOT,allowed)
        commands.append(result)
        if result['status'] != 'PASS':
            raise RuntimeError(f'{name} failed; preserve registered decision and logs')
        if sum(p.stat().st_size for p in run.rglob('*') if p.is_file()) > plan['limits']['disk_MiB']*1024**2:
            raise RuntimeError('Registered disk budget exceeded')
    try:
        launch('static')
        launch('calibration')
        contexts = ['cz01','cz23','sequence']
        arms = ['full','no_parasitic']
        L = plan['basis']['primary_levels']
        high = plan['basis']['confirmation_levels']
        coarse = plan['numerics']['primary_dt_ns']
        fine = plan['numerics']['confirmation_dt_ns']
        for dt in [coarse,fine]:
            for context in contexts:
                for arm in arms:
                    launch('case',dict(context=context,arm=arm,levels=L,dt=dt,cutoff=18))
        time_checks = [compare_cases(run,(c,a,L,coarse,18),(c,a,L,fine,18),plan) for c in contexts for a in arms]
        history = [dict(coarse_dt=coarse,fine_dt=fine,checks=time_checks)]
        if any(row['status'] != 'PASS' for row in time_checks):
            coarse,fine = fine,plan['numerics']['conditional_finer_dt_ns']
            for context in contexts:
                for arm in arms:
                    launch('case',dict(context=context,arm=arm,levels=L,dt=fine,cutoff=18))
            time_checks = [compare_cases(run,(c,a,L,coarse,18),(c,a,L,fine,18),plan) for c in contexts for a in arms]
            history.append(dict(coarse_dt=coarse,fine_dt=fine,checks=time_checks))
        write_once(run/'time_step_review.json',dict(history=history,selected_dt_ns=fine,
            status='PASS' if all(row['status']=='PASS' for row in time_checks) else 'FAIL'))
        for dt in [coarse,fine]:
            for context in contexts:
                for arm in arms:
                    launch('case',dict(context=context,arm=arm,levels=high,dt=dt,cutoff=18))
        high_time_checks = [compare_cases(run,(c,a,high,coarse,18),(c,a,high,fine,18),plan) for c in contexts for a in arms]
        for context in contexts:
            for arm in arms:
                launch('case',dict(context=context,arm=arm,levels=high,dt=fine,cutoff=22))
        basis = [compare_cases(run,(c,a,L,fine,18),(c,a,high,fine,18),plan) for c in contexts for a in arms]
        charge = [compare_cases(run,(c,a,high,fine,18),(c,a,high,fine,22),plan) for c in contexts for a in arms]
        controls = []
        for context in contexts:
            for arm in arms:
                row,_ = read_case(run,context,arm,high,fine,22)
                controls.append(dict(context=context,arm=arm,metrics=row['metrics'],gate_functionality=row['gate_functionality'],
                    sampled_intermediate_leakage=row['peak_sampled_instantaneous_leakage']))
        arm_differences = [compare_cases(run,(c,'no_parasitic',high,fine,22),(c,'full',high,fine,22),plan) for c in contexts]
        # These are physical-control contrasts, not numerical convergence checks.
        for row in arm_differences:
            row.pop('status',None)
            row['scope'] = 'Full-versus-no-parasitic deterministic coherent-map contrast; not a matched-marginal control or a numerical error'
        static = load(run/'static.json')
        l4,l5 = [static['models'][str(level)]['lambda_over_2pi_Hz'] for level in (4,5)]
        l9,n22 = static['models']['9']['lambda_over_2pi_Hz'],static['charge_cutoff_22']['lambda_over_2pi_Hz']
        static_phase = 2*np.pi*60e-9*(max(abs(l5[key]-l4[key]) for key in l5)+max(abs(l9[key]-n22[key]) for key in l9))
        static_check = dict(phase_difference_rad=static_phase,
            minimum_assignment_weight=min(row['minimum_assignment_weight'] for row in static['models'].values()),
            status='PASS' if static_phase <= plan['acceptance']['conditional_static_phase_rad'] and
                min(row['minimum_assignment_weight'] for row in static['models'].values()) >= plan['acceptance']['minimum_idle_assignment_weight'] else 'FAIL')
        isometries = [load(path)['numerical_isometry_check'] for path in (run/'cases').glob('*/result.json')]
        numerical = all(row['status']=='PASS' for row in [*time_checks,*high_time_checks,*basis,*charge]) and all(value=='PASS' for value in isometries) and static_check['status']=='PASS'
        summary = dict(status='COMPLETED',numerical_dynamics='PASS' if numerical else 'FAIL',
            time_step_checks=time_checks,high_level_time_step_checks=high_time_checks,basis_checks=basis,charge_cutoff_checks=charge,
            static_checks=static_check,all_propagated_isometries_pass=all(value=='PASS' for value in isometries),
            operation_metrics=controls,full_vs_no_parasitic=arm_differences,
            gate_functionality='PASS' if all(row['gate_functionality']=='PASS' for row in controls) else 'FAIL',
            G5='CONDITIONAL_LUMPED_MODEL_NUMERICAL_VALIDATION' if numerical else 'NUMERICAL_VALIDATION_BLOCKED',
            physical_gate_validation='NOT ESTABLISHED', E6='NOT RUN', QEC='NOT RUN',
            limitations=['Finite closed-system lumped model; omitted distributed/package modes not independently bounded',
                'No measured controls, dielectric loss, T1/Tphi, loading or fabrication calibration',
                'Single nominal local motif; not all BB8 edges or repeated rounds',
                'Gate failure does not imply a failed Hamiltonian implementation'])
    except Exception as error:
        summary = dict(status='FAILED_OR_RESOURCE_LIMIT',error=str(error),G5='NOT ESTABLISHED',E6='NOT RUN',QEC='NOT RUN')
    summary.update(commands=commands,active_seconds=time.monotonic()-started,
        source_hashes_preserved=verify_run(run) is not None)
    write_once(run/'summary.json',summary)
    write_once(run/'raw_inventory.json',{str(p.relative_to(run)):sha(p) for p in sorted(run.rglob('*')) if p.is_file()})
    print(json.dumps({key:summary.get(key) for key in ('status','numerical_dynamics','gate_functionality','G5','error','active_seconds')},indent=2))
    if summary['status'] != 'COMPLETED':
        raise SystemExit(1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['register','run','_worker'])
    parser.add_argument('--run-id',required=True)
    parser.add_argument('--stage',choices=['static','calibration','case'])
    parser.add_argument('--job')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*',args.run_id):
        parser.error('Use a simple unique run identifier')
    run = ROOT/'results/e5'/args.run_id
    if args.action == 'register':
        register(run)
    elif args.action == 'run':
        if (run/'summary.json').exists():
            raise FileExistsError('Registered experiment already closed; use a new identifier')
        write_once(run/'execution_started.json',dict(at=datetime.now(timezone.utc).isoformat()))
        run_all(run)
    else:
        plan = verify_run(run)
        if args.stage == 'static':
            static_stage(run,plan)
        elif args.stage == 'calibration':
            calibration_stage(run,plan)
        elif args.stage == 'case':
            case_stage(run,plan,json.loads(args.job))
        else:
            parser.error('--stage is required for a worker')
