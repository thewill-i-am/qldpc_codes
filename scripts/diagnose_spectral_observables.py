"""Restricted readout checks of fixed candidates that failed full-state tests.

No full-state admission is granted or overwritten. This implements the declared
separation between physical-state reconstruction and endpoint observables.
"""

from pathlib import Path
import sys
import time
from pulse_calibration_worker import ROOT,load,save,sha


def main():
    started=time.monotonic()
    config=load(ROOT/'configs/e6_spectral_closure.json')
    run=ROOT/'results/pulse_calibration'/config['run_id']
    review=load(run/'review.json')
    candidates={}
    for trial in review['trials']:
        row=load(run/trial['result_path'])
        if row['best'].get('cycles') and row['best']['isometry_defect']<=1e-9:
            candidates[trial['arm']]=trial['result_path']
    save(run/'diagnostic_memory_model_review.json',dict(status='DIAGNOSTIC_ENDPOINT_ONLY_FULL_STATE_NOT_ADMITTED',selected=candidates,
        original_full_state_review_sha256=sha(run/'review.json'),
        scope='Fixed candidate maps; same predeclared input/readout contexts and tolerances. No fitting, threshold relaxation, or general-state admission.'))
    save(run/'observable_diagnostic_registration.json',dict(at_seconds_start=started,
        sources={name:sha(ROOT/name) for name in ('scripts/diagnose_spectral_observables.py','scripts/validate_memory_contexts.py','scripts/analyze_memory_loop.py')},
        policy='Retain full-state FAIL; empirically test only already-declared endpoint/flag observables. Report narrow agreement separately from the failed stronger state criterion.'))
    import validate_memory_contexts as context
    original=context.load
    context.load=lambda path:config if Path(path)==ROOT/'configs/e6_memory_loop.json' else original(path)
    sys.argv=[str(context.__file__),'--model-review','diagnostic_memory_model_review.json','--tag','diagnostic_']
    context.main()
    import analyze_memory_loop as temporal
    old_load=temporal.load
    old_save=temporal.save
    def routed_load(path):
        if Path(path)==ROOT/'configs/e6_memory_loop.json':
            return config
        if Path(path)==run/'memory_model_review.json':
            return old_load(run/'diagnostic_memory_model_review.json')
        return old_load(path)
    def routed_save(path,data):
        path=Path(path)
        if path.name in ('temporal_analysis_registration.json','temporal_memory_review.json'):
            path=path.with_name('diagnostic_'+path.name)
        return old_save(path,data)
    temporal.load=routed_load
    temporal.save=routed_save
    temporal.main()
    result=load(run/'diagnostic_bb8_context_review.json')
    save(run/'observable_diagnostic_review.json',dict(wall_seconds=time.monotonic()-started,
        registered_BB8_endpoint_agreement=result['memory_model_context_status'],
        full_state_status='FAIL_PRESERVED',model_admission='NO_GENERAL_STATE_OR_UNCONDITIONAL_HARDWARE_ADMISSION',
        context_data='diagnostic_bb8_context_review.json',temporal_data='diagnostic_temporal_memory_review.json'))
    print(result['memory_model_context_status'])


if __name__=='__main__':
    main()
