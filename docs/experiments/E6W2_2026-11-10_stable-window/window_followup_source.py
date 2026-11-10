"""Descriptive robustness and cumulative closure without modifying sealed E6W records."""

from pathlib import Path
import time
import numpy as np
from pulse_calibration_worker import ROOT,load,save,sha


def main():
    started=time.monotonic()
    extra=load(ROOT/'configs/e6_window_retry.json')
    run=ROOT/'results/e6'/extra['run_id']; record=ROOT/'docs/experiments'/run.name
    registration=load(record/'registration.json'); review=load(record/'review.json'); closure=load(record/'closure.json')
    assert review['status'].startswith('PASS_DECLARED_WINDOW_ALGEBRA')
    assert not (record/'window_followup_review.json').exists()
    robust=[]; cq_sensitivity=[]
    for basis in ('x','z'):
        for arm in ('full','no_parasitic'):
            windows=[w for w in review['windows'] if w['job']['basis']==basis]
            cases=[next(c for c in w['cases'] if c['arm']==arm and c['role']=='reference') for w in windows]
            differences=np.array([[a['probability']-b['probability'] for a,b in zip(c['events']['reference'],c['events']['independent'])] for c in cases])
            stable=(differences.min(axis=0)*differences.max(axis=0))>0
            minimum=np.min(abs(differences),axis=0)*stable
            index=int(np.argmax(minimum))
            robust.append(dict(basis=basis,arm=arm,event=cases[0]['events']['reference'][index]['event'],
                minimum_absolute_correlation_difference=float(minimum[index]),
                minimum_signed_difference=float(differences[:,index].min()),maximum_signed_difference=float(differences[:,index].max()),
                qualification='Descriptive strongest sign-stable event among all registered events, across the six registered extension/readout hypotheses. Not a decoded logical rate or confirmation of hardware truth.'))
            outputs=[]
            for w,c in zip(windows,cases):
                i=w['cases'].index(c); row=load(run/w['result_path'])
                with np.load((run/w['result_path']).parent/row['best']['archive']) as data:
                    outputs.append(data[f'case{i}_reference'])
            spread=max(float(.5*abs(np.linalg.eigvalsh(a-b)).sum()) for i,a in enumerate(outputs) for b in outputs[:i])
            cq_sensitivity.append(dict(basis=basis,arm=arm,maximum_cq_trace_distance_between_hypotheses=spread))
    margin=max(sum(max(n['maximum_event_difference'],n['cq_distance']) for n in w['numerics']) for w in review['windows'])
    prior=registration['prior_active_seconds']; current=closure['active_seconds']
    elapsed=time.monotonic()-started
    result=dict(status=review['status'],prior_active_seconds=prior,retry_active_seconds=current,followup_seconds=elapsed,
        cumulative_active_seconds=prior+current+elapsed,cumulative_definition_count=registration['prior_definitions']+closure['defined_jobs'],
        active_limit_seconds=3600,definition_limit=24,
        maximum_model_event_error=max(c['local_flag_maximum_event_error'] for w in review['windows'] for c in w['cases']),
        maximum_model_cq_distance=max(c['local_flag_cq_distance'] for w in review['windows'] for c in w['cases']),
        maximum_reference_event_variation=max(n['maximum_event_difference'] for w in review['windows'] for n in w['numerics']),
        maximum_reference_cq_variation=max(n['cq_distance'] for w in review['windows'] for n in w['numerics']),
        maximum_paired_observed_reference_margin=margin,working_contrast_budget=.00008,
        population_failures=review['population_failures'],full_state_lower_bound_failures=review['full_state_lower_bound_failures'],
        maximum_population_event_error=max(c['population_maximum_event_error'] for w in review['windows'] for c in w['cases']),
        maximum_pair_marginal_defect=max(c['operational_pair_marginal_error'] for p in review['processes'] for c in p['checks']['contexts']),
        maximum_comp_leak_coherence_lower_bound=max(c['intersector_trace_distance_lower_bound'] for p in review['processes'] for c in p['checks']['contexts']),
        descriptive_robust_correlation_events=robust,conditional_data_sensitivity=cq_sensitivity,
        parent_manifest_sha256=sha(record/'EXPORT_MANIFEST.json'),G6='OPEN: uncalibrated dressed-coordinate codec and external leakage-response hypotheses; full-state claim rejected by witness')
    assert result['cumulative_active_seconds']<=3600 and result['cumulative_definition_count']<=24
    save(record/'window_followup_review.json',result)
    (record/'window_followup_source.py').write_bytes(Path(__file__).read_bytes())
    save(record/'FOLLOWUP_MANIFEST.json',dict(files={name:sha(record/name) for name in ('window_followup_review.json','window_followup_source.py')},
        parent_manifest_sha256=sha(record/'EXPORT_MANIFEST.json')))
    print(result)


if __name__=='__main__': main()
