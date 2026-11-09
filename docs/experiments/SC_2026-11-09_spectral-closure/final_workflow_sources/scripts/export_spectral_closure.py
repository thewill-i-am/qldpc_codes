"""Close the spectral successor without rewriting the failed ML experiment."""

import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import numpy as np

from pulse_calibration_worker import ROOT,load,save,sha
from pulse_pool_optimized import inventory
from export_memory_loop import table,plot


def main():
    config=load(ROOT/'configs/e6_spectral_closure.json')
    run=ROOT/'results/pulse_calibration'/config['run_id']
    parent=ROOT/'results/pulse_calibration'/config['parent']
    registration=load(run/'registration.json')
    for name,digest in {**registration['source_hashes'],**registration['input_hashes'],**registration['plan']['kernel_hashes']}.items():
        assert sha(ROOT/name)==digest,name
    fix=load(run/'implementation_fix_registration.json')
    assert sha(ROOT/'scripts/spectral_closure_metadata_fix.py')==fix['corrected_dispatch_sha256']
    review=load(run/'review.json')
    contexts=load(run/'bb8_context_review.json')
    temporal=load(run/'temporal_memory_review.json')
    diagnostic=load(run/'observable_diagnostic_review.json') if (run/'observable_diagnostic_review.json').exists() else dict(wall_seconds=0)
    endpoint_context=load(run/'diagnostic_bb8_context_review.json') if diagnostic.get('context_data') else contexts
    endpoint_temporal=load(run/'diagnostic_temporal_memory_review.json') if diagnostic.get('temporal_data') else temporal
    local_input=load(run/'local_IC_contrast_review.json') if (run/'local_IC_contrast_review.json').exists() else dict(wall_seconds=0)
    sessions=[load(p) for p in sorted((run/'sessions').glob('*/completed.json'))]
    active=sum(p['wall_seconds'] for p in sessions)+contexts.get('wall_seconds',0)+temporal.get('wall_seconds',0)+diagnostic.get('wall_seconds',0)+local_input.get('wall_seconds',0)
    parent_closure=load(parent/'closure.json')
    parent_size,parent_jobs=inventory(parent)
    size,jobs=inventory(run)
    total_active=parent_closure['active_seconds']+active
    assert total_active<=config['shared_series_limits']['active_seconds']
    assert parent_jobs+jobs<=config['shared_series_limits']['maximum_jobs']
    assert (size+parent_size)/1024**2<=config['shared_series_limits']['disk_MiB']
    workers=[]
    verified_states=0
    for definition in sorted((run/'jobs').glob('*/definition.json')):
        directory=definition.parent
        assert sha(directory/'result.json')==load(directory/'result_digest.json')['sha256']
        row=load(directory/'result.json')
        assert row['job']==load(definition)['job']
        best=row['best']
        workers.append(dict(arm=row['job']['arm'],basis_rank=best['training']['rank'],validation=best['validation'],
            legacy_worker_seconds=row['worker_wall_seconds'],pretraining_seconds=best['training']['pretraining_seconds'],
            process_highwater_RSS_MiB=row['worker_peak_RSS_KiB']/1024,isometry_defect=best['isometry_defect']))
        if 'model_file' not in best:
            continue
        artifact=directory/best['model_file']
        assert sha(artifact)==best['model_sha256']
        reference_path=run/row['job']['reference_result']
        assert sha(reference_path)==row['job']['reference_sha256']
        reference=load(reference_path)
        with np.load(artifact) as data:
            basis=data['basis']
            assert np.linalg.norm(basis.conj().T@basis-np.eye(basis.shape[1]),2)<1e-10
            for index,comparison in enumerate(best['comparisons']):
                predicted=basis@data['cycle_coefficients'][index]
                archived=reference['best']['archives'][index]
                assert sha(reference_path.parent/archived['file'])==archived['sha256']
                with np.load(reference_path.parent/archived['file']) as full:
                    W=full['states']
                phase=np.exp(-1j*np.angle(np.trace(W.conj().T@predicted)))
                error=float(np.linalg.norm(W-predicted*phase,2))
                assert abs(error-comparison['state_operator_error'])<1e-10
                verified_states+=1
    closure=dict(status='SPECTRAL_SUCCESSOR_COMPLETED',basis_method=review['status'],memory_context=contexts.get('memory_model_context_status'),
        endpoint_context=endpoint_context.get('memory_model_context_status'),full_state_failure_preserved=review['status']!='PASS_SCOPED_SPECTRAL_MEMORY',
        generic_local_input_absolute=local_input.get('all_absolute_pass'),generic_local_input_relative=local_input.get('all_relative_pass'),
        Pauli_context=contexts['status'],G6=contexts['G6'],parent_snapshot_family='FAILED_AND_PRESERVED',
        successor_active_seconds=active,shared_active_seconds=total_active,shared_active_limit_seconds=21600,
        successor_jobs=jobs,shared_jobs=jobs+parent_jobs,shared_job_limit=24,shared_raw_MiB=(size+parent_size)/1024**2,shared_raw_limit_MiB=500,
        stop_reason='SCOPED_SPECTRAL_MEMORY_VALIDATED' if len(review['selected'])==2 and contexts.get('memory_model_context_status')=='PASS_SCOPED_EVENTS' else
            ('REGISTERED_ENDPOINT_AGREEMENT_WITH_FULL_STATE_FAILURE_RETAINED' if endpoint_context.get('memory_model_context_status')=='PASS_SCOPED_EVENTS' else 'SPECTRAL_OR_CONTEXT_LIMITATION_RETAINED'),
        accepted_physics_unchanged=True,criteria_unchanged=True,QEC='No Monte Carlo or decoded logical-risk run',hardware_validation='NOT ESTABLISHED')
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
    table(record/'worker_jobs.csv',workers)
    checks=[]
    portable={}
    for trial in review['trials']:
        for item in trial['comparisons']:
            checks.append(dict(arm=trial['arm'],rank=trial['rank'],**item))
    table(record/'model_checks.csv',checks)
    for arm,relative in review['selected'].items():
        row=load(run/relative)
        artifact=(run/relative).parent/row['best']['model_file']
        filename=f'quantum_memory_{arm}.npz'
        keys=('idle_energies','cosine_operators','charge_operators','EJ_GHz','n01','f01_GHz','input_coefficients')
        with np.load(artifact) as data:
            np.savez_compressed(record/filename,**{key:data[key] for key in keys})
        reference=load(run/row['job']['reference_result'])['best']
        start=min(p['start_ns'] for p in reference['microwave'])
        portable[arm]=dict(file=filename,sha256=sha(record/filename),rank=row['best']['training']['rank'],
            start_ns=start,end_ns=start+reference['physical_duration_ns'],microwave=reference['microwave'],flux=reference['flux'],frames=reference['frames'],
            output_calibration_angles_rad=reference['output_calibration_angles_rad'],node_order=['X0','D4','X1','D5'],support_Stim_ids=[8,4,9,5],
            validity='Selected nominal controls, one/three uninterrupted blocks and declared instrumented BB8 X/Z contexts. Not an absorbing or stationary Pauli channel, not unconditional hardware readout/reset validation.')
    save(record/'portable_memory_models.json',portable)
    endpoint={}
    if diagnostic.get('registered_BB8_endpoint_agreement')=='PASS_SCOPED_EVENTS':
        candidates=load(run/'diagnostic_memory_model_review.json')['selected']
        for arm,relative in candidates.items():
            row=load(run/relative)
            artifact=(run/relative).parent/row['best']['model_file']
            filename=f'endpoint_surrogate_{arm}.npz'
            keys=('idle_energies','cosine_operators','charge_operators','EJ_GHz','n01','f01_GHz','input_coefficients')
            with np.load(artifact) as data:
                np.savez_compressed(record/filename,**{key:data[key] for key in keys})
            reference=load(run/row['job']['reference_result'])['best']
            start=min(p['start_ns'] for p in reference['microwave'])
            endpoint[arm]=dict(file=filename,sha256=sha(record/filename),rank=row['best']['training']['rank'],
                full_state_validation='FAIL',readout_validation='PASS_FOR_REGISTERED_BB8_ENDPOINT_CONTEXTS',
                generic_local_absolute='PASS' if local_input.get('all_absolute_pass') else 'NOT VALIDATED',
                generic_local_relative='PASS' if local_input.get('all_relative_pass') else 'FAIL',
                generic_contrast_failures=sum(row['contrast_failures'] for row in local_input.get('cycles',[])),
                start_ns=start,end_ns=start+reference['physical_duration_ns'],microwave=reference['microwave'],flux=reference['flux'],frames=reference['frames'],
                output_calibration_angles_rad=reference['output_calibration_angles_rad'],node_order=['X0','D4','X1','D5'],support_Stim_ids=[8,4,9,5],
                validity='Endpoint surrogate only: same nominal controls and instrumented BB8 X/Z contexts at one/three gate folds, with absolute/relative checks. Generic product-input X/Z absolute checks pass but paired relative checks fail five events at three blocks. Not a general physical-state simulator, stationary channel, or hardware/unconditional logical-risk model.')
    save(record/'endpoint_surrogates.json',endpoint)
    for name in ('scripts/run_spectral_closure.py','scripts/export_spectral_closure.py','scripts/spectral_contexts.py','scripts/spectral_closure_metadata_fix.py','scripts/diagnose_spectral_observables.py','scripts/analyze_spectral_ic_contrast.py','docs/SPECTRAL_CLOSURE_PROTOCOL.md'):
        target=record/'final_workflow_sources'/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes())
    plot(record,load(parent/'reduction_decomposition.json'),endpoint_temporal,review,endpoint_context,
        suptitle='Endpoint-only empirical agreement; the stronger physical-state reconstruction criterion FAILED')
    suites=ET.parse(run/'software_tests.xml').getroot().findall('testsuite')
    tests={key:sum(int(s.attrib.get(key,0)) for s in suites) for key in ('tests','failures','errors','skipped')}
    assert tests['failures']==tests['errors']==0
    save(record/'delivery_verification.json',dict(status='PASS',scope='Artifact/numerical readback consistency; original scientific limitations retained',tests=tests,
        complete_model_states_recomputed=verified_states,portable_general_model_bundles=len(portable),endpoint_only_bundles=len(endpoint),shared_resource_limits_verified=True,
        model_definitions=len(workers),failed_metadata_and_launch_attempts_preserved=True))
    save(record/'EXPORT_MANIFEST.json',dict(files={str(p.relative_to(record)):sha(p) for p in sorted(record.rglob('*')) if p.is_file()},
        qualification='Generated evidence; later authored note is outside this manifest. ML remains closed and unchanged. Bulk basis/reference NPZ remain ignored; selected reduced operators are included.'))
    print(json.dumps(dict(record=str(record),closure=closure),indent=2))


if __name__=='__main__':
    main()
