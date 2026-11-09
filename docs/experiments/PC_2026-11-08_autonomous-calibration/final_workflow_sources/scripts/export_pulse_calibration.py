"""Compact calibration records, complete trial tables, selected controls and figures."""

import argparse
import csv
import json
from pathlib import Path

from pulse_calibration_worker import load,save,sha

ROOT=Path(__file__).resolve().parents[1]


def csv_table(path,rows,replace=False):
    if not rows:
        return
    keys=list(dict.fromkeys(key for row in rows for key in row))
    with path.open('w' if replace else 'x',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)


def operation(parameters):
    if 'node' in parameters:
        return f"{['X0','D4','X1','D5'][parameters['node']]}:{parameters['gate']}"
    if 'pair' in parameters:
        gate='CNOT' if parameters.get('kind')=='pair_CNOT' else 'CZ'
        return '--'.join(['X0','D4','X1','D5'][i] for i in parameters['pair'])+':'+gate
    return 'two_CNOT_sequence'


def flatten(best,job):
    p=best.get('parameters',job.get('parameters',{}))
    metrics=best.get('metrics',{})
    return dict(operation=operation(p),kind=job['kind'],family=job.get('family','evaluation'),
        levels=job['numerics']['levels'],cutoff=job['numerics']['cutoff'],dt_ns=job['numerics']['dt'],
        duration_ns=best.get('physical_duration_ns',best.get('duration_ns',p.get('duration_ns'))),
        envelope=p.get('envelope',p.get('shape')),scale=p.get('scale'),drag_ns=p.get('drag_ns'),
        detuning_MHz=p.get('detuning_MHz'),phase_offset_rad=p.get('phase_offset'),
        amplitude_Phi0=p.get('amplitude'),ramp_ns=p.get('ramp_ns'),hold_ns=p.get('hold_ns'),
        average_target_overlap=metrics.get('average_target_overlap'),
        average_final_leakage=metrics.get('average_final_leakage'),worst_final_leakage=metrics.get('worst_final_leakage'),
        score=best.get('score'),conditional_phase_rad=best.get('conditional_phase_rad'),
        conditional_phase_error_rad=best.get('conditional_phase_error_rad'),
        coherent_error_angle_rad=best.get('coherent',{}).get('polar_coherent_error_angle_rad'),
        isometry_defect=best.get('isometry_defect'))


def pulse_rows(controls,scope):
    rows=[]
    for key,row in controls.items():
        rows.append(dict(scope=scope,**flatten(row,dict(kind='single_selected',numerics=dict(levels=11,cutoff=22,dt=.0125)))))
    return rows


def plot(record,run):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    old=load(ROOT/'docs/experiments/E5_2026-11-08_nominal-dynamics-02/summary.json')
    new=load(run/'common_phase_review.json')
    bench=load(run/'parallel_selection_optimized.json')
    fig,axes=plt.subplots(1,3,figsize=(15,4.7),layout='constrained')
    arms=['full','no_parasitic']
    for i,arm in enumerate(arms):
        baseline=next(row for row in old['operation_metrics'] if row['context']=='sequence' and row['arm']==arm)['metrics']
        final=new['arms'][arm]['after_common_postsequence_phase_compensation']
        axes[0].bar(i-.18,100*baseline['average_final_leakage'],width=.36,color='#c83f49',label='Original E5' if i==0 else None)
        axes[0].bar(i+.18,100*final['average_final_leakage'],width=.36,color='#2878b5',label='Calibrated, shared phases' if i==0 else None)
        axes[1].bar(i-.18,100*baseline['average_target_overlap'],width=.36,color='#c83f49')
        axes[1].bar(i+.18,100*final['average_target_overlap'],width=.36,color='#2878b5')
    axes[0].set(xticks=[0,1],xticklabels=arms,yscale='log',ylabel='Average final leakage (%)',title='Large coherent-model improvement\nDifferent pulse durations/control-frame variant')
    axes[0].legend(fontsize=8)
    axes[1].set(xticks=[0,1],xticklabels=arms,ylabel='Average target overlap (%)',ylim=(0,105),title='Two-CNOT target, all 16 inputs\nNo leakage renormalization')
    layouts=[f"{row['workers']}×{row['BLAS_threads_per_worker']}" for row in bench['isolated_benchmarks']]
    axes[2].bar(layouts,[row['speedup_vs_serial'] for row in bench['isolated_benchmarks']],color='#469b62')
    axes[2].set(xlabel='Workers × BLAS threads',ylabel='Measured end-to-end speedup',title='Same 12 isolated calibration jobs\nOptimized disk monitor; one observation/layout')
    for ax in axes:
        ax.grid(alpha=.2,axis='y')
    fig.suptitle('Autonomous calibration: accepted physics fixed; full-sequence numerical/aspiration failures remain',fontsize=12)
    fig.savefig(record/'calibration_overview.png',dpi=170)
    plt.close(fig)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id',required=True)
    parser.add_argument('--refresh-derived',action='store_true',help='Verify existing export seal, then refresh derived export tables and source snapshots only')
    args=parser.parse_args()
    if Path(args.run_id).name!=args.run_id:
        parser.error('Use a simple identifier')
    run=ROOT/'results/pulse_calibration'/args.run_id
    record=ROOT/'docs/experiments'/args.run_id
    if args.refresh_derived:
        for name,digest in load(record/'EXPORT_MANIFEST.json')['files'].items():
            if sha(record/name)!=digest:
                raise ValueError(f'Existing export changed: {name}')
    def write_csv(path,rows):
        csv_table(path,rows,replace=args.refresh_derived)
    def save_derived(path,data):
        if args.refresh_derived:
            with path.open('w') as stream:
                json.dump(data,stream,indent=2,allow_nan=False)
                stream.write('\n')
        else:
            save(path,data)
    registration=load(run/'registration.json')
    for name,digest in registration['input_hashes'].items():
        if sha(ROOT/name)!=digest:
            raise ValueError(f'Registered accepted input/kernel changed: {name}')
    closure=load(run/'closure.json')
    definitions=sorted(run.rglob('definition.json'))
    jobs=[]
    scalars=[]
    for path in definitions:
        directory=path.parent
        definition=load(path)
        row=load(directory/'result.json')
        if row['job']!=definition['job'] or row['source_signature']!=definition['source_signature']:
            raise ValueError('Completed job/input mismatch')
        if sha(directory/'result.json')!=load(directory/'result_digest.json')['sha256']:
            raise ValueError('Completed job digest mismatch')
        if row['status']!='PASS':
            raise ValueError('An unclassified failed job must remain explicit')
        root=str(path.relative_to(run)).split('/')[0]
        purpose='benchmark' if root.startswith('benchmark') else 'calibration_or_confirmation'
        jobs.append(dict(job_id=directory.name,relative_path=str(directory.relative_to(run)),purpose=purpose,
            **flatten(row['best'],row['job']),worker_seconds=row['worker_wall_seconds'],worker_pid=row['pid'],
            process_highwater_RSS_MiB=row['worker_peak_RSS_KiB']/1024,
            scalar_history_length=len(row.get('history',[])),cache_hits=row.get('cache_hits',0),
            optimizer_success=row['best'].get('optimizer_success'),
            scope='Execution PASS is separate from gate/numerical validation'))
        for evaluation in sorted((directory/'evaluations').glob('*.json')):
            point=load(evaluation)
            scalars.append(dict(job_id=directory.name,purpose=purpose,evaluation_id=evaluation.stem,
                **flatten(point,row['job']),evaluation_seconds=point.get('evaluation_seconds')))
    if len(jobs)!=closure['defined_worker_jobs']:
        raise ValueError('Job ledger disagrees with closure')
    selected_single=load(run/'single_selection_refined.json')
    selected_cz=load(run/'cz_selection.json')
    executed=load(run/'full_confirmation_registration.json')
    final=load(run/'full_review.json')
    phases=load(run/'common_phase_review.json')
    benchmark=load(run/'parallel_selection_optimized.json')
    iterations=[]
    for path in sorted((run/'iterations').glob('*.json')):
        if '.decision.' in path.name or '.diagnosis.' in path.name:
            continue
        data=load(path)
        for row in data.get('results',[]):
            job=row.get('job')
            if job is None:
                job=load(run/row['result_path'])['job']
            iterations.append(dict(iteration=path.stem,reason=data.get('reason','Registered baseline/confirmation'),
                source_result=row['result_path'],**flatten(row['best'],job)))
    numerical=[]
    for selection_name in ('single_selection.json','single_selection_refined.json','cz_selection.json'):
        data=load(run/selection_name)
        for name,row in data['validation'].items():
            for kind in ('time','basis'):
                numerical.append(dict(source=selection_name,operation=name,comparison=kind,**row[kind]))
    for arm,row in final['time_step_checks'].items():
        numerical.append(dict(source='full_review.json',operation='sequence_'+arm,comparison='time',**row))
    # Restore explicit initial coarse validation outcomes from the preserved maps;
    # final-selection summaries retain the later check, not an overwritten PASS.
    original_selection=load(run/'single_selection.json')
    for key,selected in original_selection['selected'].items():
        checked=load(run/'iterations'/('06_validation_'+key.replace(':','_')+'.json'))['results']
        matching=[]
        for path in sorted((run/'iterations').glob('0[0-5]*.json')):
            if '.decision.' in path.name:
                continue
            for candidate in load(path).get('results',[]):
                if candidate['best']['parameters']==selected['parameters']:
                    matching.append(candidate)
        if matching:
            from run_pulse_calibration import numerical_difference
            initial=numerical_difference(matching[-1]['best'],checked[0]['best'],registration['plan'])
            numerical.append(dict(source='derived_from_preserved_initial_validation_maps',operation=key,comparison='initial_dt_0.05_to_0.025',**initial))
    full_metrics=[]
    old=load(ROOT/'docs/experiments/E5_2026-11-08_nominal-dynamics-02/summary.json')
    for row in old['operation_metrics']:
        if row['context']=='sequence':
            full_metrics.append(dict(variant='original_E5',arm=row['arm'],duration_ns=450,dimension=16,**row['metrics']))
    for arm,row in final['final'].items():
        full_metrics.append(dict(variant='calibrated_pair_derived_frames',arm=arm,duration_ns=final['physical_duration_ns'],dimension=16,**row['metrics']))
        full_metrics.append(dict(variant='calibrated_plus_ONE_shared_postsequence_phase_fit',arm=arm,
            duration_ns=final['physical_duration_ns'],dimension=16,**phases['arms'][arm]['after_common_postsequence_phase_compensation']))
    spectator=[]
    for arm,row in phases['arms'].items():
        for item in row['spectators']:
            spectator.append(dict(arm=arm,pair='-'.join(map(str,item['pair'])),spectator_input_bits=''.join(map(str,item['spectator_input_bits'])),
                **{key:value for key,value in item.items() if key not in ('pair','spectator_input_bits')}))
    schedule=[]
    source=final['final']['full']
    for item in source['microwave']:
        offsets=sum(frame['angles_rad'][item['node']] for frame in source['frames'] if frame['time_ns']<=item['start_ns'])
        schedule.append(dict(kind='microwave',node=item['node'],start_ns=item['start_ns'],end_ns=item['start_ns']+item['duration_ns'],
            carrier_frame_offset_rad=offsets,**{key:value for key,value in item.items() if key not in ('node','start_ns')}))
    for item in source['flux']:
        schedule.append(dict(kind='flux',node=item['node'],start_ns=item['start_ns'],end_ns=item['start_ns']+2*item['ramp_ns']+item['hold_ns'],
            amplitude_Phi0=item['amplitude'],ramp_ns=item['ramp_ns'],hold_ns=item['hold_ns']))
    for frame in source['frames']:
        schedule.append(dict(kind='software_frame',start_ns=frame['time_ns'],angles_rad=json.dumps(frame['angles_rad'])))
    schedule.append(dict(kind='common_postsequence_reported_frame',start_ns=source['absolute_end_ns'],angles_rad=json.dumps(phases['angles_rad'])))
    benchmarks=[]
    for file in ('parallel_selection.json','parallel_selection_optimized.json'):
        data=load(run/file)
        for item in data['isolated_benchmarks']:
            benchmarks.append(dict(source=file,workload='same_12_isolated_calibrations',workers=item['workers'],threads=item['BLAS_threads_per_worker'],
                wall_seconds=item['end_to_end_wall_seconds'],speedup=item['speedup_vs_serial'],
                scalar_evaluations_per_minute=item['candidate_evaluations_per_minute'],
                peak_parent_and_workers_RSS_MiB=item['sampled_peak_parent_plus_workers_RSS_bytes']/1024**2,
                estimated_overhead_seconds=item['estimated_startup_scheduling_IO_seconds'],numerically_equivalent=item['numerically_equivalent']))
    for item in benchmark['full_profiles']:
        benchmarks.append(dict(source='parallel_selection.json',workload='two_40ns_four_mode_idle_profiles_original_split_kernel',workers=item['workers'],threads=item['BLAS_threads_per_worker'],
            wall_seconds=item['end_to_end_wall_seconds'],speedup=item['speedup_vs_serial'],scalar_evaluations_per_minute=None,
            peak_parent_and_workers_RSS_MiB=item['sampled_peak_parent_plus_workers_RSS_bytes']/1024**2,
            estimated_overhead_seconds=item['estimated_startup_scheduling_IO_seconds'],numerically_equivalent='Independent full-kernel warmup also recorded for actual confirmations'))
    stages=sorted((run/'phase_events').glob('*/completed.json'))
    resource=dict(closure=closure,phase_results=[load(path) for path in stages],
        total_worker_job_wall_seconds=sum(row['worker_seconds'] for row in jobs),
        maximum_worker_process_highwater_RSS_MiB=max(row['process_highwater_RSS_MiB'] for row in jobs),
        maximum_sampled_parent_plus_workers_RSS_MiB=max([row['peak_parent_and_workers_RSS_MiB'] for row in benchmarks]+
            [load(path)['performance']['sampled_peak_parent_plus_workers_RSS_bytes']/1024**2 for path in (run/'iterations').glob('*.json') if 'performance' in load(path)]),
        worker_definitions=len(jobs),unique_deterministic_job_ids=len(set(row['job_id'] for row in jobs)),
        benchmark_worker_definitions=sum(row['purpose']=='benchmark' for row in jobs),
        nonbenchmark_worker_definitions=sum(row['purpose']!='benchmark' for row in jobs),
        actual_cached_scalar_evaluation_files=len(scalars),
        note='Worker highwater is process lifetime, not per-job incremental peak; sampled RSS may count shared pages more than once. Wall totals across workers are not elapsed campaign wall time.')
    if (run/'resource_review.json').exists():
        if load(run/'resource_review.json')!=resource:
            raise ValueError('Existing resource review disagrees with export')
    else:
        save(run/'resource_review.json',resource)
    if (run/'raw_inventory.json').exists():
        raw_inventory=load(run/'raw_inventory.json')
    else:
        raw_inventory={str(path.relative_to(run)):sha(path) for path in sorted(run.rglob('*')) if path.is_file()}
        save(run/'raw_inventory.json',raw_inventory)
    record=ROOT/'docs/experiments'/args.run_id
    record.mkdir(exist_ok=True)
    if any(record.iterdir()) and not args.refresh_derived:
        raise ValueError('Refusing to overwrite a nonempty experiment record')
    for name in sorted([*raw_inventory,'raw_inventory.json']):
        path=run/name
        if path.suffix=='.npz' or 'evaluations' in Path(name).parts:
            continue
        target=record/path.relative_to(run)
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(path.read_bytes())
    write_csv(record/'calibration_history.csv',scalars)
    write_csv(record/'worker_jobs.csv',jobs)
    write_csv(record/'major_iterations.csv',iterations)
    write_csv(record/'numerical_checks.csv',numerical)
    write_csv(record/'best_isolated_pulses.csv',pulse_rows(selected_single['selected'],'Best isolated finalist, not necessarily the executed full-sequence pulse'))
    write_csv(record/'executed_sequence_pulses.csv',pulse_rows(executed['selected_singles'],'Actual shared full/control sequence pulse selected from pair CNOT composition'))
    write_csv(record/'full_sequence_metrics.csv',full_metrics)
    write_csv(record/'spectator_diagnostics.csv',spectator)
    write_csv(record/'actual_schedule.csv',schedule)
    write_csv(record/'parallel_benchmarks.csv',benchmarks)
    save_derived(record/'selected_controls.json',dict(best_isolated=selected_single,selected_pair_CZ=selected_cz,
        actually_executed_full_confirmation=executed,one_common_postsequence_phase_fit=phases,
        warning='Final frame fit does not reduce leakage or alter physical states. Same correction is applied to both arms. No hardware validation or independent held-out fidelity claim.'))
    analysis_sources=[Path(__file__),ROOT/'scripts/analyze_pulse_calibration.py',ROOT/'scripts/run_pulse_calibration.py',
        ROOT/'scripts/pulse_pool_optimized.py',ROOT/'scripts/pulse_full_worker.py',ROOT/'src/qldpc_study/stationary_propagation.py',
        ROOT/'tests/test_pulse_calibration.py',ROOT/'tests/test_stationary_propagation.py']
    for path in analysis_sources:
        target=record/'final_workflow_sources'/path.relative_to(ROOT)
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(path.read_bytes())
    plot(record,run)
    save_derived(record/'EXPORT_MANIFEST.json',dict(source_run=str(run.relative_to(ROOT)),
        files={str(path.relative_to(record)):sha(path) for path in sorted(record.rglob('*')) if path.is_file() and path.name not in ('EXPORT_MANIFEST.json','note.md','delivery_verification.json')},
        note='All completed-job records/history and scalar trial tables; raw NPZ/per-trial caches remain ignored with raw inventory hashes. Later note.md/verification are outside this manifest.'))
    print(json.dumps(dict(record=str(record),resources=resource),indent=2))


if __name__=='__main__':
    main()
