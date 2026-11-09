"""Verify continuous references/reduced memories and export compact evidence."""

import csv
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import numpy as np

from pulse_calibration_worker import ROOT,load,save,sha
from pulse_pool_optimized import inventory
from pulse_calibration_pool import hardware_profile
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.dynamics import map_metrics,map_difference


def table(path,rows):
    if not rows:
        return
    fields=list(dict.fromkeys(key for row in rows for key in row))
    with path.open('x',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields)
        writer.writeheader()
        writer.writerows({key:json.dumps(value,sort_keys=True) if isinstance(value,(dict,list)) else value for key,value in row.items()} for row in rows)


def plot(record,decomposition,temporal,memory,contexts,suptitle=None):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(2,2,figsize=(13,9),layout='constrained')
    ax=axes[0,0]
    names=['remove_coherence_keep_exact_loss','keep_coherence_uniform_loss','Pauli_twirl_original_N']
    for i,arm in enumerate(('full','no_parasitic')):
        values=[decomposition[arm]['models'][name]['maximum_outcome_difference']*100 for name in names]
        ax.bar(np.arange(3)+(i-.5)*.35,values,.35,label=arm)
    ax.set(xticks=range(3),xticklabels=['Remove coherence','Uniformize loss','Original Pauli twirl'],ylabel='Maximum probability difference (%)',title='CP diagnostic counterfactuals\nNon-additive, different worst inputs')
    ax.legend(fontsize=8)
    ax=axes[0,1]
    for arm,data in temporal.get('arms',{}).items():
        points=data['cycles']
        ax.plot([p['cycle'] for p in points],[100*p['metrics']['average_final_leakage'] for p in points],marker='o',label=arm+' average')
        ax.plot([p['cycle'] for p in points],[100*p['metrics']['worst_final_leakage'] for p in points],marker='x',linestyle='--',label=arm+' worst')
    ax.set(xlabel='Continuous gate-block repetitions',ylabel='Final dressed-computational leakage (%)',title='Full multilevel state retained\nGate blocks, not syndrome rounds',xticks=[1,2,3])
    ax.legend(fontsize=8)
    ax=axes[1,0]
    for arm in ('full','no_parasitic'):
        trials=[p for p in memory.get('trials',[]) if p['arm']==arm]
        if trials:
            values=[max(c.get('state_operator_error',c.get('minimum_state_error',0)) for c in p['comparisons']) for p in trials]
            ax.plot([p['rank'] for p in trials],values,marker='o',label=arm)
    ax.axhline(.0002,color='red',linestyle='--')
    ax.set(yscale='log',xlabel='First-cycle-trained model rank',ylabel='Maximum state operator error / lower bound',title='Later-cycle quantum-memory prediction\nIsometry and map guards checked separately')
    if memory.get('trials'):
        ax.legend(fontsize=8)
    ax=axes[1,1]
    for i,arm in enumerate(('full','no_parasitic')):
        rows=[p for p in contexts.get('contexts',[]) if p['arm']==arm]
        if rows:
            fields=['maximum_event_difference','polar_model_maximum_event_difference','memory_model_maximum_event_difference']
            values=[max((r.get(field,float('nan')) for r in rows),default=float('nan')) for field in fields]
            ax.bar(np.arange(3)+(i-.5)*.35,values,.35,label=arm)
    ax.axhline(.001,color='red',linestyle='--')
    ax.set(xticks=range(3),xticklabels=['Pauli','Polar + exact loss','Quantum memory'],ylabel='Maximum absolute event discrepancy',title='Instrumented BB8 X/Z contexts\nJoint-return events and erasure flag')
    if contexts.get('contexts'):
        ax.legend(fontsize=8)
    for ax in axes.flat:
        ax.grid(axis='y',alpha=.2)
    if suptitle:
        fig.suptitle(suptitle,fontsize=12)
    fig.savefig(record/'memory_loop_overview.png',dpi=170)
    plt.close(fig)


def main():
    config=load(ROOT/'configs/e6_memory_loop.json')
    run=ROOT/'results/pulse_calibration'/config['run_id']
    registration=load(run/'registration.json')
    for name,digest in {**registration['input_hashes'],**registration['plan']['kernel_hashes']}.items():
        assert sha(ROOT/name)==digest,name
        assert sha(run/'sources'/name)==digest,('snapshot',name)
    for filename in ('decomposition_registration.json','calibration_registration.json','memory_model_registration.json','context_registration.json','temporal_analysis_registration.json'):
        if (run/filename).exists():
            for name,digest in load(run/filename)['sources'].items():
                assert sha(ROOT/name)==digest,(filename,name)
    jobs=[]
    cycles=[]
    model_checks=[]
    physical_archives=0
    model_archives=0
    controls={}
    pairs={}
    for definition_path in sorted((run/'jobs').glob('*/definition.json')):
        directory=definition_path.parent
        definition=load(definition_path)
        if not (directory/'result_digest.json').exists():
            jobs.append(dict(job_id=directory.name,status='INCOMPLETE',kind=definition['job']['kind']))
            continue
        assert sha(directory/'result.json')==load(directory/'result_digest.json')['sha256']
        row=load(directory/'result.json')
        assert row['job']==definition['job'] and row['source_signature']==definition['source_signature']
        job=row['job']
        best=row['best']
        jobs.append(dict(job_id=directory.name,status=row['status'],kind=job['kind'],arm=job['arm'],numerics=job.get('numerics'),
            variant=job.get('variant',{}),rank=job.get('rank'),metrics=best['metrics'],isometry_defect=best['isometry_defect'],
            model_validation=best.get('validation'),worker_seconds=row['worker_wall_seconds'],worker_highwater_RSS_MiB=row['worker_peak_RSS_KiB']/1024))
        if job['kind']=='memory':
            key=json.dumps(dict(variant=job.get('variant',{}),angles=job.get('extra_output_angles',registration['plan']['base_extra_angles'])),sort_keys=True)
            signature={name:best[name] for name in ('microwave','flux','frames','output_calibration_angles_rad','physical_duration_ns')}
            assert controls.setdefault(key,signature)==signature,'Controls changed across numerical configurations or arms'
            pair_key=json.dumps(dict(numerics=job['numerics'],cycles=job['cycles'],control=key),sort_keys=True)
            pairs.setdefault(pair_key,{})[job['arm']]=(directory,best)
            for item,archive in zip(best['cycles'],best['archives']):
                path=directory/archive['file']
                assert sha(path)==archive['sha256']
                with np.load(path) as data:
                    W,V=data['states'],data['embedding']
                    actual=map_metrics(data['computational_map'],data['target'])
                    assert max(abs(value-item['metrics'][key]) for key,value in actual.items() if isinstance(value,float))<1e-12
                    assert np.max(abs(V.conj().T@W-data['raw_map']))<1e-12
                    defect=float(np.linalg.norm(W.conj().T@W-np.eye(16),2))
                    assert abs(defect-item['isometry_defect'])<1e-12
                physical_archives+=1
                cycles.append(dict(job_id=directory.name,arm=job['arm'],levels=job['numerics']['levels'],dt_ns=job['numerics']['dt'],
                    variant=job['variant'],cycle=item['cycle'],**item['metrics'],isometry_defect=item['isometry_defect']))
        elif 'model_file' in best:
            path=directory/best['model_file']
            assert sha(path)==best['model_sha256']
            reference_path=run/job['reference_result']
            assert sha(reference_path)==job['reference_sha256']
            reference=load(reference_path)
            with np.load(path) as data:
                Q=data['basis']
                assert np.linalg.norm(Q.conj().T@Q-np.eye(Q.shape[1]),2)<1e-10
                for index,check in enumerate(best['comparisons']):
                    model_state=Q@data['cycle_coefficients'][index]
                    archive=reference['best']['archives'][index]
                    with np.load(reference_path.parent/archive['file']) as physical:
                        W=physical['states']
                    phase=np.exp(-1j*np.angle(np.trace(W.conj().T@model_state)))
                    error=float(np.linalg.norm(W-model_state*phase,2))
                    assert abs(error-check['state_operator_error'])<1e-10
                    values=best['cycles'][index]['map']
                    encoded=np.array(values['real'])+1j*np.array(values['imag'])
                    assert np.max(abs(data['cycle_maps'][index]-encoded))<1e-12
                    model_checks.append(dict(job_id=directory.name,arm=job['arm'],rank=job['rank'],**check))
            model_archives+=1
        elif job['kind']=='projected_memory':
            for check in best.get('comparisons',[]):
                model_checks.append(dict(job_id=directory.name,arm=job['arm'],rank=job['rank'],**check))
    paired=0
    for group in pairs.values():
        if len(group)!=2:
            continue
        (adir,a),(bdir,b)=group.values()
        with np.load(adir/a['archives'][0]['file']) as left,np.load(bdir/b['archives'][0]['file']) as right:
            assert np.max(abs(left['embedding']-right['embedding']))<1e-12
            assert np.array_equal(left['target'],right['target'])
        paired+=1
    repetition=load(run/'repetition_review.json') if (run/'repetition_review.json').exists() else dict(status='INCOMPLETE')
    calibration=load(run/'calibration_review.json') if (run/'calibration_review.json').exists() else dict(status='INCOMPLETE')
    memory=load(run/'memory_model_review.json') if (run/'memory_model_review.json').exists() else dict(status='NOT RUN')
    contexts=load(run/'bb8_context_review.json') if (run/'bb8_context_review.json').exists() else dict(status='NOT RUN')
    temporal=load(run/'temporal_memory_review.json') if (run/'temporal_memory_review.json').exists() else dict(wall_seconds=0)
    active=sum(load(path)['wall_seconds'] for path in (run/'sessions').glob('*/completed.json'))+contexts.get('wall_seconds',0)+temporal.get('wall_seconds',0)
    if not (run/'hardware_at_delivery.json').exists():
        environment=hardware_profile()
        environment['scope']='Read-only delivery environment snapshot; numerical workers used the frozen one-thread initializer and registered process limits'
        save(run/'hardware_at_delivery.json',environment)
    size,count=inventory(run)
    assert count<=config['limits']['maximum_jobs']
    assert size<=config['limits']['disk_MiB']*1024**2
    peaks=[load(p)['performance']['sampled_peak_parent_plus_workers_RSS_bytes'] for p in run.glob('*.json') if 'performance' in load(p)]
    if repetition['status']=='PASS' and memory['status']=='PASS_SCOPED_MEMORY_MODEL' and contexts.get('memory_model_context_status')=='PASS_SCOPED_EVENTS':
        reason='SCOPED_COHERENT_MEMORY_REDUCTION_VALIDATED'
    elif repetition['status']!='PASS':
        reason='REPEATED_REFERENCE_NUMERICS_UNRESOLVED'
    else:
        reason='RETAINED_REDUCTION_OR_CONTEXT_LIMITATION'
    targets={}
    if (run/'selected_reference.json').exists():
        selected=load(run/'selected_reference.json')
        for arm,relative in selected.get('finest_results',{}).items():
            metrics=load(run/relative)['best']['cycles'][0]['metrics']
            targets[arm]=bool(metrics['average_target_overlap']>=.99 and metrics['average_final_leakage']<=.001 and metrics['worst_final_leakage']<=.001)
    closure=dict(status='BOUNDED_MEMORY_LOOP_COMPLETED',calibration=calibration['status'],repeated_numerics=repetition['status'],
        memory_model=memory['status'],Pauli_context=contexts['status'],memory_context=contexts.get('memory_model_context_status','NOT RUN'),
        original_targets=targets,G6=contexts.get('G6','NOT PASSED'),
        worker_jobs=count,maximum_jobs=config['limits']['maximum_jobs'],active_seconds=active,active_limit_seconds=config['limits']['campaign_wall_seconds'],
        active_limit_status='WITHIN_LIMIT' if active<=config['limits']['campaign_wall_seconds'] else 'EXCEEDED_RECORDED_NO_EXTENSION',
        raw_output_MiB=size/1024**2,stop_reason=reason,maximum_sampled_parent_and_workers_RSS_MiB=max(peaks,default=0)/1024**2,
        accepted_physics_unchanged=True,earlier_results_preserved=True,QEC='No Monte Carlo or decoded logical-risk experiment',hardware_validation='NOT ESTABLISHED')
    save(run/'closure.json',closure)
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
    table(record/'physical_cycles.csv',cycles)
    table(record/'memory_model_checks.csv',model_checks)
    table(record/'repeated_numerical_checks.csv',repetition.get('checks',[]))
    context_rows=[]
    for row in contexts.get('contexts',[]):
        context_rows.append({key:value for key,value in row.items() if key not in ('exact','Pauli','quantum_memory_model','remove_coherence_keep_state_dependent_loss','source_circuit')})
    table(record/'context_checks.csv',context_rows)
    portable={}
    for arm,relative in memory.get('selected',{}).items():
        row=load(run/relative)
        directory=(run/relative).parent
        artifact=directory/row['best']['model_file']
        assert sha(artifact)==row['best']['model_sha256']
        filename=f'quantum_memory_{arm}.npz'
        keys=('idle_energies','cosine_operators','charge_operators','EJ_GHz','n01','f01_GHz','input_coefficients')
        with np.load(artifact) as data:
            np.savez_compressed(record/filename,**{key:data[key] for key in keys})
        reference=load(run/row['job']['reference_result'])
        best=reference['best']
        start=min(p['start_ns'] for p in best['microwave'])
        portable[arm]=dict(file=filename,sha256=sha(record/filename),rank=row['job']['rank'],
            start_ns=start,end_ns=start+best['physical_duration_ns'],microwave=best['microwave'],flux=best['flux'],
            frames=best['frames'],output_calibration_angles_rad=best['output_calibration_angles_rad'],
            support_Stim_ids=[8,4,9,5],node_order=['X0','D4','X1','D5'],ideal_CNOT_pairs=[[0,1],[2,3]],
            raw_model_sha256=row['best']['model_sha256'],
            validity='Selected nominal waveforms, one/three uninterrupted gate blocks and declared instrumented readout; this is a stateful quantum memory, not a stationary Pauli/erasure channel')
    save(record/'portable_memory_models.json',portable)
    suites=ET.parse(run/'software_tests.xml').getroot().findall('testsuite')
    tests={key:sum(int(s.attrib.get(key,0)) for s in suites) for key in ('tests','failures','errors','skipped')}
    assert tests['failures']==tests['errors']==0
    save(record/'delivery_verification.json',dict(status='PASS',scope='Evidence/readback consistency, not a hardware or unconditional G6 certificate',
        tests=tests,completed_jobs=sum(row['status']=='PASS' for row in jobs),physical_archives=physical_archives,model_archives=model_archives,
        physical_metrics_and_isometries_recomputed=True,model_full_state_errors_recomputed=True,initial_inputs_and_snapshots_preserved=True,
        paired_embeddings_targets_verified=paired,physical_controls_frozen_across_numerics_and_arms=True))
    for name in ('scripts/run_memory_loop.py','scripts/export_memory_loop.py','scripts/analyze_memory_loop.py','scripts/validate_memory_contexts.py',
        'src/qldpc_study/coherent_memory_model.py','src/qldpc_study/clifford_context.py','src/qldpc_study/reduction_diagnostics.py',
        'docs/COHERENT_MEMORY_LOOP_PROTOCOL.md'):
        target=record/'final_workflow_sources'/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes())
    plot(record,load(run/'reduction_decomposition.json'),temporal,memory,contexts)
    save(record/'EXPORT_MANIFEST.json',dict(files={str(path.relative_to(record)):sha(path) for path in sorted(record.rglob('*')) if path.is_file()},
        qualification='Generated evidence only; later authored note is outside this manifest. NPZ remain ignored and are anchored by raw_inventory.json. Small frozen input JSON under sources/results is intentional provenance.'))
    print(json.dumps(dict(record=str(record),closure=closure,physical_archives=physical_archives,model_archives=model_archives),indent=2))


if __name__=='__main__':
    main()
