"""Verify and export the bounded follow-up, preserving raw arrays by hash."""

import csv
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

from pulse_calibration_worker import ROOT,load,save,sha,canonical
from pulse_pool_optimized import inventory
from pulse_calibration_pool import hardware_profile

sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.dynamics import map_metrics,map_difference
from qldpc_study.composition_analysis import apply_common_frame


def table(path,rows):
    if not rows:
        return
    fields=list(dict.fromkeys(key for row in rows for key in row))
    with path.open('x',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields)
        writer.writeheader()
        writer.writerows({key:json.dumps(value,sort_keys=True) if isinstance(value,(dict,list)) else value for key,value in row.items()} for row in rows)


def plot(record,jobs,composition,e6,parent):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,3,figsize=(15,4.8),layout='constrained')
    old=load(parent/'full_review.json')
    axes[0].plot([.025,.0125],[9.850444308959719e-10,old['final']['full']['isometry_defect']],marker='o',label='Parent kernel, L9 full')
    rows=sorted([row for row in jobs if row.get('kernel')=='fused' and row.get('arm')=='full' and row.get('levels')==9 and row.get('variant')=='{}'],key=lambda row:row['dt_ns'])
    if rows:
        axes[0].plot([row['dt_ns'] for row in rows],[row['isometry_defect'] for row in rows],marker='o',label='Fused kernel, L9 full')
    axes[0].axhline(1e-9,color='red',linestyle='--',label='Unchanged guard')
    axes[0].set(xscale='log',yscale='log',xlabel='Maximum dt (ns)',ylabel='Propagated isometry defect',title='Same frozen physical controls')
    axes[0].legend(fontsize=8)
    candidates=composition.get('candidates',[])
    if candidates:
        values=[composition['baseline']['worst_final_leakage']]+[row['metrics']['worst_final_leakage'] for row in candidates]
        axes[1].bar(range(len(values)),100*np.array(values),color=['#888888']+['#2878b5']*len(candidates))
        axes[1].set(xticks=range(len(values)),xticklabels=['Base']+[str(i+1) for i in range(len(candidates))],ylabel='Worst final leakage (%)',xlabel='Candidate order in composition_candidates.csv',title='L7 exploratory full-model composition\nNot a numerical confirmation')
        axes[1].axhline(.1,color='red',linestyle='--')
    else:
        axes[1].text(.5,.5,composition['status'],ha='center',va='center',wrap=True)
        axes[1].set_title('Composition status')
    if 'arms' in e6:
        arms=list(e6['arms'])
        axes[2].bar(arms,[100*e6['arms'][arm]['maximum_outcome_difference'] for arm in arms],color='#c83f49')
        axes[2].axhline(.1,color='black',linestyle='--',label='0.1% absolute tolerance')
        axes[2].set(ylabel='Maximum absolute outcome discrepancy (%)',title='Local single-pass Pauli reduction screen\nAll product inputs, local X/Z outputs')
        axes[2].legend(fontsize=8)
    else:
        axes[2].text(.5,.5,e6['status'],ha='center',va='center')
        axes[2].set_title('E6 status')
    for ax in axes:
        ax.grid(alpha=.2,axis='y')
    fig.savefig(record/'followup_overview.png',dpi=170)
    plt.close(fig)


def main():
    config=load(ROOT/'configs/e5_validation_followup.json')
    run=ROOT/'results/pulse_calibration'/config['run_id']
    registration=load(run/'registration.json')
    for name,digest in {**registration['input_hashes'],**registration['plan']['kernel_hashes']}.items():
        assert sha(ROOT/name)==digest,name
        assert sha(run/'sources'/name)==digest,('initial source snapshot',name)
    for filename,field in (('fused_numerical_registration.json','source_hashes'),
        ('composition_registration.json','source_hashes'),('e6_screen_registration.json','sources'),
        ('finalist_registration.json','source_hashes'),('candidate_e6_registration.json','source_hashes')):
        if (run/filename).exists():
            for name,digest in load(run/filename)[field].items():
                assert sha(ROOT/name)==digest,(filename,name)
    parent=ROOT/'docs/experiments'/config['parent']
    for name,digest in load(parent/'EXPORT_MANIFEST.json')['files'].items():
        assert sha(parent/name)==digest,name
    definitions=sorted((run/'jobs').glob('*/definition.json'))
    jobs=[]
    archives={}
    prefixes=[]
    controls_by_variant={}
    frozen=load(parent/'full_review.json')['final']['full']
    for path in definitions:
        definition=load(path)
        directory=path.parent
        if not (directory/'result_digest.json').exists():
            jobs.append(dict(job_id=directory.name,status='INCOMPLETE',**definition['job']))
            continue
        row=load(directory/'result.json')
        assert sha(directory/'result.json')==load(directory/'result_digest.json')['sha256']
        assert row['job']==definition['job'] and row['source_signature']==definition['source_signature']
        best=row['best']
        job=row['job']
        signature=canonical({key:best[key] for key in ('microwave','flux','frames','events','duration_ns')})
        variant=canonical(job['variant'])
        assert controls_by_variant.setdefault(variant,signature)==signature,'Physical controls changed with numerical configuration'
        if not job['variant']:
            for key in ('microwave','flux','frames','events'):
                assert best[key]==frozen[key],key
        for pulse in best['microwave']:
            carrier=next(item['carrier_GHz'] for item in frozen['microwave'] if item['node']==pulse['node'])
            assert pulse['carrier_GHz']==carrier,'Physical carrier changed with basis or candidate'
        archive=directory/best['evolution_file']
        assert sha(archive)==best['evolution_sha256']
        for name,digest in job.get('numerical_variant_hashes',{}).items():
            assert sha(ROOT/name)==digest,name
        with np.load(archive) as saved:
            M=saved['corrected_map']
            target=saved['target']
            W=saved['final_isometry']
            V=saved['idle_embedding']
            assert np.max(abs(saved['raw_map']-V.conj().T@W))<1e-12
            metrics=map_metrics(M,target)
            assert max(abs(value-best['metrics'][key]) for key,value in metrics.items() if isinstance(value,float))<1e-12
            defect=float(np.linalg.norm(W.conj().T@W-np.eye(16),2))
            assert abs(defect-best['isometry_defect'])<1e-12
            archives[directory.name]=dict(embedding=V.copy(),target=target.copy())
        jobs.append(dict(job_id=directory.name,status=row['status'],arm=job['arm'],kernel=job.get('kernel','stable'),
            levels=job['numerics']['levels'],dt_ns=job['numerics']['dt'],variant=json.dumps(job['variant'],sort_keys=True),
            **best['metrics'],isometry_defect=best['isometry_defect'],worker_seconds=row['worker_wall_seconds'],
            worker_highwater_RSS_MiB=row['worker_peak_RSS_KiB']/1024,duration_ns=best['duration_ns']))
        bounds=sorted(set([min(p['start_ns'] for p in best['microwave']),
            max(frame['time_ns'] for frame in best['frames'])]+[p['start_ns']+offset for p in best['microwave'] for offset in (0,p['duration_ns'])]+
            [p['start_ns']+offset for p in best['flux'] for offset in (0,p['ramp_ns'],p['ramp_ns']+p['hold_ns'],2*p['ramp_ns']+p['hold_ns'])]+
            [frame['time_ns'] for frame in best['frames']]))
        # External-idle boundary is also explicit in the event ledger.
        for event in best['events']:
            bounds.extend(event[key] for key in ('external_slot_local_idle_start_ns','external_slot_local_idle_end_ns') if key in event)
        bounds=sorted(set(bounds))
        for i,item in enumerate(best['prefix']):
            prefixes.append(dict(job_id=directory.name,arm=job['arm'],levels=job['numerics']['levels'],dt_ns=job['numerics']['dt'],
                segment_index=i+1,**item,derived_endpoint_ns=bounds[i+1] if len(bounds)==len(best['prefix'])+1 else None))
    # Verify common physical controls/embedding at every paired configuration.
    paired=0
    rows_by_key={}
    for path in definitions:
        if not (path.parent/'result_digest.json').exists():
            continue
        row=load(path.parent/'result.json')
        job=row['job']
        key=canonical({key:value for key,value in job.items() if key!='arm'})
        rows_by_key.setdefault(key,{})[job['arm']]=(path.parent.name,row)
    for pair in rows_by_key.values():
        if len(pair)!=2:
            continue
        (aid,a),(bid,b)=pair.values()
        for field in ('microwave','flux','frames','events','duration_ns'):
            assert a['best'][field]==b['best'][field],field
        for field in ('embedding','target'):
            assert np.max(abs(archives[aid][field]-archives[bid][field]))<1e-12
        paired+=1
    numerical=load(run/'numerical_review.json') if (run/'numerical_review.json').exists() else dict(status='INCOMPLETE')
    composition=load(run/'composition_review.json') if (run/'composition_review.json').exists() else dict(status='INCOMPLETE')
    baseline_e6=load(run/'e6_screen_review.json') if (run/'e6_screen_review.json').exists() else dict(status='NOT RUN')
    finalist=load(run/'finalist_confirmation_review.json') if (run/'finalist_confirmation_review.json').exists() else dict(status='NOT CONFIRMED')
    candidate_e6=load(run/'candidate_e6_review.json') if (run/'candidate_e6_review.json').exists() else dict(status='NOT RUN')
    improved=finalist['status']=='CONFIRMED_IMPROVEMENT'
    e6=candidate_e6 if improved else baseline_e6
    admission=load(run/'e6_admission.json') if (run/'e6_admission.json').exists() else dict(status='NOT ADMITTED')
    selected=finalist['selected'] if improved else admission.get('selected',numerical.get('selected',[]))
    for row in selected:
        identity=canonical(dict(job=row['job'],source=registration['source_signature']))
        with np.load(run/'jobs'/identity/row['best']['evolution_file']) as saved:
            M=saved['corrected_map']
            if 'additional_common_output_angles_rad' in row['best']:
                M=apply_common_frame(M,row['best']['additional_common_output_angles_rad'])
            expected=np.array(row['best']['corrected_map']['real'])+1j*np.array(row['best']['corrected_map']['imag'])
            assert np.max(abs(M-expected))<1e-12
            actual=map_metrics(M,saved['target'])
            assert max(abs(value-row['best']['metrics'][key]) for key,value in actual.items() if isinstance(value,float))<1e-12
            raw_metrics=map_metrics(saved['corrected_map'],saved['target'])
            for key in ('average_final_leakage','worst_final_leakage'):
                assert abs(actual[key]-raw_metrics[key])<1e-12
    active=sum(load(path)['wall_seconds'] for path in (run/'events').glob('*/completed.json'))
    active+=baseline_e6.get('wall_seconds',0)+candidate_e6.get('wall_seconds',0)
    if not (run/'hardware_at_delivery.json').exists():
        hardware=hardware_profile()
        hardware['scope']='Read-only environment snapshot at delivery; explicit worker threads/limits are also recorded in source, definitions and scheduler results'
        save(run/'hardware_at_delivery.json',hardware)
    size,count=inventory(run)
    peaks=[load(path)['performance']['sampled_peak_parent_plus_workers_RSS_bytes'] for path in run.glob('*.json') if 'performance' in load(path)]
    selected_maps={row['job']['arm']:np.array(row['best']['corrected_map']['real'])+1j*np.array(row['best']['corrected_map']['imag']) for row in selected}
    contrast=map_difference(selected_maps['no_parasitic'],selected_maps['full']) if len(selected_maps)==2 else None
    closure=dict(status='COMPLETED_BOUNDED_FOLLOWUP',numerical_status=numerical['status'],composition_status=finalist['status'] if finalist['status']!='NOT CONFIRMED' else composition['status'],
        initial_composition_status=composition['status'],finalist_confirmation_status=finalist['status'],baseline_E6_status=baseline_e6['status'],
        E6_status=e6['status'],G6=e6.get('G6','NOT PASSED'),worker_jobs=count,maximum_jobs=config['limits']['maximum_jobs'],
        active_seconds=active,active_limit_seconds=config['limits']['campaign_wall_seconds'],raw_output_MiB=size/1024**2,
        active_limit_status='WITHIN_REGISTERED_LIMIT' if active<=config['limits']['campaign_wall_seconds'] else 'EXCEEDED_RECORDED_NO_EXTENSION',
        maximum_sampled_parent_plus_workers_RSS_MiB=max(peaks,default=0)/1024**2,
        maximum_worker_lifetime_highwater_RSS_MiB=max((row.get('worker_highwater_RSS_MiB',0) for row in jobs),default=0),
        resource_admission_stop=None if improved else composition.get('reason'),initial_resource_deferral=composition.get('reason'),
        termination_reason='SELECTED_PAULI_REDUCTION_REJECTED' if e6['status']=='PAULI_REDUCTION_REJECTED' else 'SCOPED_COMPLETION_OR_RESOURCE_LIMIT_WITH_RETAINED_LIMITATIONS',
        selected_aspirations={row['job']['arm']:bool(row['best']['metrics']['average_target_overlap']>=.99 and row['best']['metrics']['average_final_leakage']<=.001 and row['best']['metrics']['worst_final_leakage']<=.001) for row in selected},
        selected_full_control_map_contrast=contrast,contrast_scope='Coherent map contrast only, not a correlated-fault probability or matched-marginal noise comparison',
        accepted_physics_unchanged=True,historical_failures_preserved=True,hardware_validation='NOT ESTABLISHED',QEC='NOT RUN')
    assert count<=config['limits']['maximum_jobs']
    assert size<=config['limits']['disk_MiB']*1024**2
    save(run/'closure.json',closure)
    for folder,name in (('0001_all','transition_validation_kernel.py'),('0002_all','transition_validation_composition.py')):
        source=Path('/tmp/opencode')/name
        if source.exists() and (run/'events'/folder).exists():
            (run/'events'/folder/'administrative_transition.py').write_bytes(source.read_bytes())
    raw={str(path.relative_to(run)):sha(path) for path in sorted(run.rglob('*')) if path.is_file()}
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
    table(record/'segment_leakage.csv',prefixes)
    checks=[]
    for category in ('initial_time_checks','final_time_checks','basis_checks'):
        for arm,row in numerical.get(category,{}).items():
            checks.append(dict(category=category,arm=arm,**row))
    for arm,tests in finalist.get('checks',{}).items():
        for category,row in tests.items():
            checks.append(dict(category='finalist_'+category,arm=arm,**row))
    table(record/'numerical_checks.csv',checks)
    table(record/'selected_metrics.csv',[dict(arm=row['job']['arm'],levels=row['job']['numerics']['levels'],dt_ns=row['job']['numerics']['dt'],
        variant=json.dumps(row['job']['variant'],sort_keys=True),**row['best']['metrics'],isometry_defect=row['best']['isometry_defect']) for row in selected])
    table(record/'composition_candidates.csv',composition.get('candidates',[]))
    suites=ET.parse(run/'software_tests.xml').getroot().findall('testsuite')
    tests={key:sum(int(suite.attrib.get(key,0)) for suite in suites) for key in ('tests','failures','errors','skipped')}
    assert tests['tests']>0 and tests['failures']==tests['errors']==0,tests
    save(record/'delivery_verification.json',dict(status='PASS',scope='Saved artifact/map consistency and software checks only; recorded scientific failures retained',software_tests=tests,
        raw_job_definitions=len(definitions),completed_arrays_verified=len(archives),paired_shared_control_configurations_verified=paired,
        parent_export_hashes_verified=len(load(parent/'EXPORT_MANIFEST.json')['files']),
        selected_derived_frames_verified=len(selected),physical_carriers_and_controls_frozen_across_numerics=True,
        selected_frame_leakage_invariance_verified=True,accepted_inputs_and_kernels_unchanged=True))
    for name in ('scripts/export_validation_followup.py','scripts/run_validation_followup.py','scripts/screen_e6_followup.py','scripts/confirm_validation_finalist.py',
        'src/qldpc_study/channel_screen.py','src/qldpc_study/composition_analysis.py','tests/test_channel_screen.py','tests/test_composition_analysis.py'):
        target=record/'final_workflow_sources'/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes())
    plot(record,jobs,composition,e6,parent)
    save(record/'EXPORT_MANIFEST.json',dict(files={str(path.relative_to(record)):sha(path) for path in sorted(record.rglob('*')) if path.is_file()},
        scope='Generated evidence export; later authored note.md is outside this manifest. Raw NPZ remain ignored, anchored by raw_inventory.json.'))
    print(json.dumps(dict(record=str(record),closure=closure,completed_jobs=len(archives),paired_configurations=paired),indent=2))


if __name__=='__main__':
    main()
