"""Tie output cutoff to the existing absolute and resolved-contrast budgets."""

from datetime import datetime,timezone
from pathlib import Path
import sys
import time
from pulse_calibration_worker import ROOT,load,save,sha


def main():
    started=time.monotonic()
    config=load(ROOT/'configs/e6_reset_instruments.json')
    run=ROOT/'results/e6'/config['run_id']
    boundary=load(ROOT/'configs/e6_boundary_validation.json')
    fraction=boundary['acceptance']['relative_contrast_fraction']
    floor=boundary['acceptance']['resolved_contrast_floor']
    allowed=fraction*floor
    save(run/'contrast_precision_registration.json',dict(at=datetime.now(timezone.utc).isoformat(),
        script_sha256=sha(Path(__file__)),original_review_sha256=sha(run/'review.json'),
        contract_sha256=sha(ROOT/'docs/HARDWARE_CONTRACT.md'),relative_fraction=fraction,resolution_floor=floor,
        required_contrast_error=allowed,
        policy='Original absolute-cutoff selection remains unchanged. Apply the existing stronger correlation-contrast requirement to the same tested cutoffs; no new trajectory, physical hypothesis selection or tolerance relaxation.',
        proof='For the same input/effect, contrast prediction error is at most the sum of arm-wise output trace-distance bounds. A bound <=.2*4e-4 suffices for any finite-reference contrast above 4e-4. Observed reference variation is separately a probe-based numerical margin, not a certified continuum bound.'))
    review=load(run/'review.json')
    rows=[]
    for fold in (1,3):
        pair={case['job']['arm']:case for case in review['cases'] if case['job']['folds']==fold}
        for trial in pair['full']['trials']:
            other=next(t for t in pair['no_parasitic']['trials'] if all(t[key]==trial[key] for key in ('basis','assignment','cutoff')))
            model=trial['uniform_trace_distance_bound']+other['uniform_trace_distance_bound']
            observed=sum(t['reference_time_distance']+t['reference_basis_distance'] for t in (trial,other))
            combined=model+observed+2e-9
            rows.append(dict(folds=fold,basis=trial['basis'],assignment=trial['assignment'],cutoff=trial['cutoff'],
                finite_reference_contrast_bound=model,observed_reference_probe_path=observed,working_combined_bound=combined,
                finite_reference_status='PASS' if model<=allowed else 'FAIL',
                observed_margin_status='PASS' if combined<=allowed and trial['status']==other['status']=='PASS' else 'FAIL'))
    model_cuts=[L for L in config['data_levels'] if all(r['finite_reference_status']=='PASS' for r in rows if r['cutoff']==L)]
    working_cuts=[L for L in config['data_levels'] if all(r['observed_margin_status']=='PASS' for r in rows if r['cutoff']==L)]
    result=dict(absolute_selected_data_levels=review['selected_common_data_levels'],
        uniform_contrast_data_levels=min(model_cuts) if model_cuts else None,
        working_reference_margin_data_levels=min(working_cuts) if working_cuts else None,
        maximum_allowed_contrast_error=allowed,checks=rows,wall_seconds=time.monotonic()-started,
        qualification='Uniform model bound is rigorous relative to finite reference; numerical-reference margin is observed on declared probes. Physical hardware/reset truth and round-input compatibility remain open.')
    save(run/'contrast_precision_review.json',result)
    print({key:value for key,value in result.items() if key!='checks'})


if __name__=='__main__':
    main()
