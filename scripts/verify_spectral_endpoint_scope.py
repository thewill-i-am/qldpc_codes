"""Audit the narrow endpoint claim while explicitly retaining state failures."""

from pathlib import Path
import re
import sys
import numpy as np
import stim

from pulse_calibration_worker import ROOT,load,sha
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.dynamics import logical_cnot
from qldpc_study.clifford_context import CliffordContext


def M(values):
    return np.array(values['real'])+1j*np.array(values['imag'])


def main():
    config=load(ROOT/'configs/e6_spectral_closure.json')
    run=ROOT/'results/pulse_calibration'/config['run_id']
    record=ROOT/'docs/experiments'/config['run_id']
    manifest=load(record/'EXPORT_MANIFEST.json')['files']
    for name,digest in manifest.items():
        assert sha(record/name)==digest,name
    raw=load(record/'raw_inventory.json')
    for name,digest in raw.items():
        assert sha(run/name)==digest,name
    registration=load(run/'registration.json')
    for name,digest in {**registration['source_hashes'],**registration['input_hashes'],**registration['plan']['kernel_hashes']}.items():
        assert sha(ROOT/name)==digest,name
    original=load(record/'review.json')
    assert original['status']=='SPECTRAL_REDUCTION_NOT_VALIDATED' and not original['selected']
    assert all(row['validation']=='FAIL' for row in original['trials'])
    context=load(record/'diagnostic_bb8_context_review.json')
    assert context['memory_model_context_status']=='PASS_SCOPED_EVENTS'
    maximum=0.0
    for row in context['contexts']:
        errors=np.array([abs(a['probability']-b['probability']) for a,b in zip(row['exact'],row['quantum_memory_model'])])
        assert abs(float(errors.max())-row['memory_model_maximum_event_difference'])<1e-12
        assert row['memory_model_relative_contrast_failures']==0 and row['memory_model_contrast_prediction_failures']==0
        assert errors.max()<=.001
        maximum=max(maximum,float(errors.max()))
    # Independently rebuild the response for a worst-case BB8 layout from the
    # stored frozen circuit and candidate/reference maps, including tensor IDs.
    case=max(context['contexts'],key=lambda row:row['memory_model_maximum_event_difference'])
    compiled=CliffordContext(stim.Circuit(case['source_circuit']))
    selected=load(run/'selected_reference.json')
    references=load(run/selected['finest_results'][case['arm']])
    candidates=load(run/'diagnostic_memory_model_review.json')['selected']
    predicted=load(run/candidates[case['arm']])
    k=case['gate_folds']
    U=logical_cnot(4,2,3)@logical_cnot(4,0,1)
    target=np.linalg.matrix_power(U,k)
    exact=compiled.events(target.conj().T@M(references['best']['cycles'][k-1]['map']),len(compiled.detectors))
    approximate=compiled.events(target.conj().T@M(predicted['best']['cycles'][k-1]['map']),len(compiled.detectors))
    recomputed=max(abs(a['probability']-b['probability']) for a,b in zip(exact,approximate))
    assert abs(recomputed-maximum)<1e-12
    bundles=load(record/'endpoint_surrogates.json')
    assert len(bundles)==2 and not load(record/'portable_memory_models.json')
    for arm,entry in bundles.items():
        assert entry['full_state_validation']=='FAIL'
        assert sha(record/entry['file'])==entry['sha256']
        source=load(run/candidates[arm])
        archive=(run/candidates[arm]).parent/source['best']['model_file']
        assert sha(archive)==source['best']['model_sha256']
        with np.load(record/entry['file']) as bundle,np.load(archive) as physical:
            for key in bundle.files:
                assert np.array_equal(bundle[key],physical[key]),key
            initial=bundle['input_coefficients']
            assert np.linalg.norm(initial.conj().T@initial-np.eye(16),2)<1e-10
    local=load(record/'local_IC_contrast_review.json')
    assert local['all_absolute_pass'] and not local['all_relative_pass']
    assert sum(row['contrast_failures'] for row in local['cycles'])==5
    closure=load(record/'closure.json')
    assert closure['shared_jobs']<=24 and closure['shared_active_seconds']<=21600 and closure['shared_raw_MiB']<=500
    links=0
    for path in (record/'note.md',ROOT/'docs/reviews/NAVNIL_ML_SC_2026-11-09/README.md'):
        if path.exists():
            for name in re.findall(r'\]\(([^)]+)\)',path.read_text()):
                assert (path.parent/name).resolve().exists(),(str(path),name)
                links+=1
    print(__import__('json').dumps(dict(status='PASS',scope='Endpoint evidence audit; not general-state or hardware validation',
        compact_files_verified=len(manifest),raw_files_verified=len(raw),BB8_contexts_verified=len(context['contexts']),
        maximum_registered_event_error=maximum,worst_context_independently_recomputed=True,
        endpoint_operator_bundles_verified=len(bundles),full_state_failures_preserved=True,generic_relative_failures_preserved=5,
        shared_original_resource_limits_verified=True,report_links_verified=links),indent=2))


if __name__=='__main__':
    main()
