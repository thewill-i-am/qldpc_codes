"""Compact E6 boundary/instrument records with explicit validity decisions."""

import csv
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import numpy as np
from pulse_calibration_worker import ROOT,load,save,sha
from pulse_pool_optimized import inventory


def table(path,rows):
    if not rows:
        return
    fields=list(dict.fromkeys(key for row in rows for key in row))
    with path.open('x',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields)
        writer.writeheader()
        writer.writerows({key:json.dumps(value,sort_keys=True) if isinstance(value,(dict,list)) else value for key,value in row.items()} for row in rows)


def plot(record,kind,review):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(12,4.8),layout='constrained')
    if kind=='boundary':
        labels=[f"{c['job']['arm']} / {c['job']['folds']}" for c in review['cases']]
        axes[0].bar(labels,[max(r['maximum_probability_error'] for r in c['readouts']) for c in review['cases']])
        axes[0].axhline(.001,color='red',linestyle='--')
        axes[0].set(yscale='log',ylabel='Worst unconditional readout error',title='All registered readout hypotheses')
        for i,family in enumerate(('all_levels_to_ground','reset_01_preserve_leaked_block')):
            axes[1].bar(np.arange(4)+(i-.5)*.35,[next(r['maximum_trace_distance'] for r in c['resets'] if r['family']==family) for c in review['cases']],.35,label=family)
        axes[1].set(xticks=range(4),xticklabels=labels,yscale='log',ylabel='Worst post-reset trace distance',title='Surrogate boundary transfer')
        axes[1].axhline(.001,color='red',linestyle='--')
        axes[1].legend(fontsize=7)
        for ax in axes:
            ax.tick_params(axis='x',labelrotation=20)
    else:
        for c in review['cases']:
            labels=f"{c['job']['arm']} / {c['job']['folds']}"
            values=[max(t['uniform_trace_distance_bound'] for t in c['trials'] if t['cutoff']==L) for L in (2,3,4,5)]
            axes[0].plot([2,3,4,5],values,marker='o',label=labels)
        axes[0].axhline(.0008,color='red',linestyle='--')
        axes[0].set(yscale='log',xlabel='Retained data levels per node',ylabel='Uniform truncation trace-distance bound',title='Reference-derived quantum reset instrument',xticks=[2,3,4,5])
        axes[0].legend(fontsize=7)
        labels=[f"{c['job']['arm']} / {c['job']['folds']}" for c in review['cases']]
        axes[1].bar(labels,[c['input_domain_reset_escape']['worst_escape_probability'] for c in review['cases']])
        axes[1].axhline(4e-8,color='red',linestyle='--')
        axes[1].set(yscale='log',ylabel='Worst reset escape from original input domain',title='One-use channel is not automatically composable')
        axes[1].tick_params(axis='x',labelrotation=20)
    for ax in axes:
        ax.grid(axis='y',alpha=.2)
    fig.savefig(record/'overview.png',dpi=170)
    plt.close(fig)


def export(config_path,kind):
    config=load(ROOT/config_path)
    run=ROOT/'results/e6'/config['run_id']
    registration=load(run/'registration.json')
    sources=registration['plan'].get('source_hashes',registration['plan'].get('sources'))
    for name,digest in {**sources,**registration['input_hashes']}.items():
        assert sha(ROOT/name)==digest,name
        assert sha(run/'sources'/name)==digest,name
    review=load(run/'review.json')
    jobs=[]
    for definition in sorted((run/'jobs').glob('*/definition.json')):
        directory=definition.parent
        assert sha(directory/'result.json')==load(directory/'result_digest.json')['sha256']
        row=load(directory/'result.json')
        assert row['job']==load(definition)['job']
        best=row['best']
        file=best['effects_file'] if kind=='boundary' else best['instrument_file']
        digest=best['effects_sha256'] if kind=='boundary' else best['instrument_sha256']
        assert sha(directory/file)==digest
        jobs.append(dict(job=row['job'],worker_seconds=row['worker_wall_seconds'],process_highwater_RSS_MiB=row['worker_peak_RSS_KiB']/1024,
            result_path=str((directory/'result.json').relative_to(run))))
    elapsed=sum(load(p)['wall_seconds'] for p in (run/'sessions').glob('*/completed.json'))
    size,count=inventory(run)
    assert count<=config['limits']['maximum_jobs'] and elapsed<=config['limits']['campaign_wall_seconds']
    assert size<=config['limits']['disk_MiB']*1024**2
    closure=dict(status=review['status'],kind=kind,branch='research/part-6-channel-validation',base_commit='b34ac4ab6dd3a5a211dceaefe51f99d958ee290a',
        jobs=count,active_seconds=elapsed,active_limit_seconds=config['limits']['campaign_wall_seconds'],raw_output_MiB=size/1024**2,
        physical_assumptions='Explicit boundary hypotheses, not measured calibration',accepted_physics_unchanged=True,
        G6='NOT AUTOMATICALLY PASSED; terminal motif, initial input domain and declared boundary scope only',QEC='No Monte Carlo or decoder experiment')
    if kind=='boundary':
        readouts=[r for c in review['cases'] for r in c['readouts']]
        resets=[r for c in review['cases'] for r in c['resets']]
        closure.update(readout_cases=len(readouts),absolute_readout_failures=sum(r['absolute_status']=='FAIL' for r in readouts),
            numerical_readout_failures=sum(r['reference_status']=='FAIL' for r in readouts),reset_state_failures=sum(r['status']=='FAIL' for r in resets),
            reset_reference_failures=sum(r['reference_status']=='FAIL' for r in resets),reset_basis_closure_failures=sum(r['reset_closure_status']=='FAIL' for r in resets),
            largest_fixed_context_marginal_defect=max(t['operational_marginal_defect'] for r in readouts for t in r['fixed_context_product_controls']),
            stop_reason='SURROGATE_BOUNDARY_TRANSFER_LIMITS_RETAINED')
    else:
        precision=load(run/'contrast_precision_review.json')
        selected=precision['working_reference_margin_data_levels']
        chosen=[t for c in review['cases'] for t in c['trials'] if t['cutoff']==selected] if selected else []
        closure.update(selected_data_levels=selected,absolute_selected_data_levels=review['selected_common_data_levels'],
            uniform_contrast_data_levels=precision['uniform_contrast_data_levels'],
            contrast_error_budget=precision['maximum_allowed_contrast_error'],
            maximum_finite_reference_contrast_bound=max(r['finite_reference_contrast_bound'] for r in precision['checks'] if r['cutoff']==selected),
            maximum_working_contrast_bound=max(r['working_combined_bound'] for r in precision['checks'] if r['cutoff']==selected),
            reference_margin_qualification=precision['qualification'],
            maximum_uniform_model_bound=max((t['uniform_trace_distance_bound'] for t in chosen),default=None),
            maximum_reference_probe_variation=max((max(t['reference_time_distance'],t['reference_basis_distance']) for t in chosen),default=None),
            maximum_input_domain_escape=max(c['input_domain_reset_escape']['worst_escape_probability'] for c in review['cases']),
            stop_reason='DECLARED_TERMINAL_INSTRUMENT_VALIDATED_DOMAIN_REUSE_OPEN' if selected else 'NO_OUTPUT_CUTOFF_ADMITTED')
    save(run/'closure.json',closure)
    raw={str(p.relative_to(run)):sha(p) for p in sorted(run.rglob('*')) if p.is_file()}
    save(run/'raw_inventory.json',raw)
    record=ROOT/'docs/experiments'/config['run_id']
    record.mkdir(exist_ok=False)
    for name in [*raw,'raw_inventory.json']:
        if Path(name).suffix=='.npz':
            continue
        target=record/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((run/name).read_bytes())
    table(record/'worker_jobs.csv',jobs)
    if kind=='boundary':
        table(record/'readout_checks.csv',[dict(arm=c['job']['arm'],folds=c['job']['folds'],**r) for c in review['cases'] for r in c['readouts']])
        table(record/'reset_checks.csv',[dict(arm=c['job']['arm'],folds=c['job']['folds'],**r) for c in review['cases'] for r in c['resets']])
        table(record/'contrast_checks.csv',review['contrast_checks'])
    else:
        table(record/'cutoff_checks.csv',[dict(arm=c['job']['arm'],folds=c['job']['folds'],**t) for c in review['cases'] for t in c['trials']])
        table(record/'contrast_precision_checks.csv',precision['checks'])
        library={}
        if selected:
            for c in review['cases']:
                row=load(run/c['result_path'])
                archive=(run/c['result_path']).parent/row['best']['instrument_file']
                arrays={}
                with np.load(archive) as data:
                    for basis in ('Z','X'):
                        arrays['kraus_'+basis]=data[f'{basis}_zero_L{selected}_kraus']
                        for assignment in ('zero','one','unbiased'):
                            arrays['weights_'+assignment]=data[f'{basis}_{assignment}_L{selected}_weights']
                            arrays['loss_'+basis+'_'+assignment]=data[f'{basis}_{assignment}_L{selected}_lost']
                filename=f"instrument_{c['job']['arm']}_fold{c['job']['folds']}.npz"
                np.savez_compressed(record/filename,**arrays)
                key=f"{c['job']['arm']}_fold{c['job']['folds']}"
                library[key]=dict(file=filename,sha256=sha(record/filename),data_levels=selected,
                    reference_levels=9,kraus_index_order='Ancilla isolated levels (X0,X1), lexicographic 9x9',
                    input_domain='Four initial logical qubits in the frozen dressed computational embedding, order X0,D4,X1,D5',
                    output_domain='Two data qudits (D4,D5), two-bit classical ancilla record (X0,X1), and outcome-resolved data-loss flag; reset ancillas implicitly ground',
                    record_order=['00','01','10','11'],boundary='Ideal isolated-level X/Z ancilla readout and complete all-level ground reset',
                    initial_input_domain_closed_after_reset=False,validity=review['scope'],
                    selection='Existing resolved-contrast rule with observed reference-probe margin; original absolute-only L4 decision retained in review.json')
        save(record/'instrument_library.json',library)
    for name in ('scripts/export_e6_boundaries.py','scripts/audit_e6_instrument_precision.py','scripts/verify_e6_boundaries.py','docs/PART_6_BOUNDARY_VALIDATION.md','docs/PART_6_RESET_INSTRUMENTS.md'):
        target=record/'final_workflow_sources'/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes())
    plot(record,kind,review)
    software={}
    if (run/'software_tests.xml').exists():
        suites=ET.parse(run/'software_tests.xml').getroot()
        software={key:sum(int(s.get(key,0)) for s in suites.iter('testsuite')) for key in ('tests','failures','errors','skipped')}
        assert software['tests']==104 and software['failures']==software['errors']==0
    save(record/'delivery_verification.json',dict(status='PASS',scope='Input/job/archive consistency only; scientific failure decisions retained',
        worker_results_verified=count,source_input_hashes_verified=True,limits_verified=True,software_tests=software))
    save(record/'EXPORT_MANIFEST.json',dict(files={str(p.relative_to(record)):sha(p) for p in sorted(record.rglob('*')) if p.is_file()},
        scope='Generated compact evidence; later authored note is outside this manifest. Raw arrays remain ignored with hashes; selected instrument Kraus bundles are included.'))
    print(json.dumps(dict(record=str(record),closure=closure),indent=2))


if __name__=='__main__':
    export('configs/e6_boundary_validation.json','boundary')
    export('configs/e6_reset_instruments.json','instrument')
