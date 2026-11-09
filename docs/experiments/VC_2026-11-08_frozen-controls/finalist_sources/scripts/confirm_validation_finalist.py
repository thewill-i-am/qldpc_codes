"""Duration-aware admission of the single already-selected composition finalist.

Preserves the original conservative deferral and all resource/accuracy limits.
No additional search family or second finalist is admitted.
"""

import copy
import csv
from datetime import datetime,timezone
import json
from pathlib import Path
import sys
import time

import numpy as np

from pulse_calibration_worker import ROOT,load,save,sha,canonical,map_json,score
from run_validation_followup import Campaign,matrix,comparison

sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.composition_analysis import apply_common_frame
from qldpc_study.dynamics import logical_cnot,map_metrics
from qldpc_study.channel_screen import local_screen,flagged_choi


def candidate_screen(run,selected):
    started=time.monotonic()
    names=['scripts/confirm_validation_finalist.py','src/qldpc_study/channel_screen.py','tests/test_channel_screen.py']
    save(run/'candidate_e6_registration.json',dict(at=datetime.now(timezone.utc).isoformat(),
        source_hashes={name:sha(ROOT/name) for name in names},
        confirmed_candidate_review_sha256=sha(run/'finalist_confirmation_review.json'),
        protocol='Same local one-pass flagged-instrument and Pauli tests as e6_screen_registration.json; all 6^4 product inputs, local X/Z outcomes, absolute tolerance 1e-3 and 20% resolved-contrast check. No BB8 detector/logical or repeated-cycle claim.'))
    registration=load(run/'registration.json')
    U=logical_cnot(4,2,3)@logical_cnot(4,0,1)
    screens={}
    results={}
    channels={}
    for row in selected:
        arm=row['job']['arm']
        M=matrix(row['best'])
        N=U.conj().T@M
        screen=local_screen(N)
        _,instrument=flagged_choi(N)
        identity=canonical(dict(job=row['job'],source=registration['source_signature']))
        archive=run/'jobs'/identity/row['best']['evolution_file']
        assert sha(archive)==row['best']['evolution_sha256']
        with np.load(archive) as data:
            W=data['final_isometry']
            V=data['idle_embedding']
            B=V.conj().T@W
            physical_Q=W.conj().T@W-B.conj().T@B
            declared_Q=np.eye(16)-N.conj().T@N
            instrument['physical_leakage_effect_difference']=float(np.linalg.norm(physical_Q-declared_Q,2))
        screens[arm]=screen
        results[arm]={key:value for key,value in screen.items() if key not in ('reference_probabilities','reduced_probabilities','rows')}
        results[arm]['flagged_instrument_checks']=instrument
        results[arm]['single_pass_absolute_status']='PASS' if screen['maximum_outcome_difference']<=.001 else 'FAIL'
        results[arm]['worst_case_local_input']=max(screen['rows'],key=lambda row:row['maximum_outcome_difference'])
        channels[arm]=dict(error_map=map_json(N),leakage_effect=map_json(declared_Q),job=row['job'],
            archive_sha256=row['best']['evolution_sha256'],insertion_convention='M=Uideal N, pre-ideal error frame',
            validity='Nominal single-pass computational-return/erasure instrument; not a memoryless or BB8 detector/logical channel validation')
        with (run/f'candidate_e6_local_inputs_{arm}.csv').open('x',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=list(screen['rows'][0]))
            writer.writeheader()
            writer.writerows(screen['rows'])
    contrast=abs(screens['full']['reference_probabilities']-screens['no_parasitic']['reference_probabilities'])
    resolved=contrast>.0004
    for arm,screen in screens.items():
        error=abs(screen['reference_probabilities']-screen['reduced_probabilities'])
        results[arm]['resolved_contrast_events']=int(resolved.sum())
        results[arm]['events_failing_twenty_percent_resolved_contrast']=int((resolved & (error>.2*contrast)).sum())
    rejected=any(row['single_pass_absolute_status']=='FAIL' or row['events_failing_twenty_percent_resolved_contrast'] for row in results.values())
    save(run/'candidate_e6_channels.json',channels)
    save(run/'candidate_e6_review.json',dict(status='PAULI_REDUCTION_REJECTED' if rejected else 'LOCAL_SINGLE_PASS_SCREEN_ONLY',
        arms=results,nominal_maximum_reference_contrast=float(contrast.max()),wall_seconds=time.monotonic()-started,
        G6='NOT PASSED: local single-pass evidence only; representative BB8 detector/logical/repeated-context validation absent',
        QEC='NOT RUN',leakage_policy='No state or map renormalization; coherent/state-dependent leakage reference retained'))


def main():
    config=load(ROOT/'configs/e5_validation_followup.json')
    run=ROOT/'results/pulse_calibration'/config['run_id']
    if (run/'finalist_confirmation_review.json').exists():
        print('Completed finalist confirmation already exists')
        return
    registration=load(run/'registration.json')
    composition=load(run/'composition_review.json')
    assert composition['status']=='EXPLORATORY_IMPROVEMENT_NOT_CONFIRMED_RESOURCE_ADMISSION'
    variant=composition['exploratory_selected_variant']
    assert variant=={'smooth_D4':True},'Only this already-selected finalist is registered'
    baseline=load(run/load(run/'05_composition_baseline.json')['results'][0]['result_path'])
    exploratory=load(run/load(run/'06_2_microwave_composition.json')['results'][0]['result_path'])
    dynamic=lambda row:sum(p['duration_ns'] for p in row['best']['microwave'])+sum(2*p['ramp_ns'] for p in row['best']['flux'])
    duration_ratio=dynamic(exploratory)/dynamic(baseline)
    measured_ratio=exploratory['worker_wall_seconds']/baseline['worker_wall_seconds']
    old_analysis=load(run/'e6_screen_review.json')['wall_seconds']
    spent=sum(load(path)['wall_seconds'] for path in (run/'events').glob('*/completed.json'))+old_analysis
    remaining=config['limits']['campaign_wall_seconds']-spent
    estimate=composition['finalist_confirmation_forecast_seconds']*max(duration_ratio,measured_ratio)+120
    source_names=['scripts/confirm_validation_finalist.py','src/qldpc_study/composition_analysis.py','src/qldpc_study/channel_screen.py','tests/test_channel_screen.py']
    supplement=dict(at=datetime.now(timezone.utc).isoformat(),variant=variant,
        original_deferral_sha256=sha(run/'composition_review.json'),baseline_screen_sha256=sha(run/'e6_screen_review.json'),
        source_hashes={name:sha(ROOT/name) for name in source_names},
        original_forecast_seconds=composition['finalist_confirmation_forecast_seconds'],dynamic_duration_ratio=duration_ratio,
        measured_exploratory_runtime_ratio=measured_ratio,forecast_seconds=estimate,remaining_active_seconds=remaining,
        forecast_policy='Use the larger of observed runtime and exact driven/ramp-duration ratios; retain original 5% margin and add 120 seconds fresh-model/startup allowance. Reserve a further 60 seconds for the candidate E6 screen.',
        budget='UNCHANGED: at most 32 total jobs, four active hours, existing memory/disk limits; one selected finalist only',
        scientific_thresholds='UNCHANGED; no raw result or earlier deferral overwritten',
        phase_policy='Freeze the exploratory full-arm common output angles for both fine/basis arms; no arm-specific fit')
    if not (run/'finalist_registration.json').exists():
        save(run/'finalist_registration.json',supplement)
        for name in source_names:
            target=run/'finalist_sources'/name
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes((ROOT/name).read_bytes())
    else:
        for name,digest in load(run/'finalist_registration.json')['source_hashes'].items():
            assert sha(ROOT/name)==digest,name
    if estimate+60>remaining:
        print('Duration-aware forecast still exceeds remaining budget; no jobs admitted')
        return
    campaign=Campaign(run,registration)
    campaign.deadline-=old_analysis+60
    events=run/'events'
    event=events/f'{len(list(events.iterdir()))+1:04d}_finalist'
    event.mkdir()
    (event/'controller.py').write_bytes(Path(__file__).read_bytes())
    save(event/'started.json',dict(at=datetime.now(timezone.utc).isoformat(),action='confirm_one_duration_adjusted_finalist'))
    status='PASS'
    error=None
    try:
        fine=campaign.batch('07_finalist_confirmation',[campaign.job(arm,levels=levels,dt=.0125,variant=variant)
            for levels in (9,11) for arm in ('full','no_parasitic')])
        finer=campaign.batch('08_finalist_time',[campaign.job(arm,dt=.00625,variant=variant) for arm in ('full','no_parasitic')])
        angles=next(row['fit']['angles_rad'] for row in load(run/'composition_frame_fits.json') if row['job']['variant']==variant)
        U=logical_cnot(4,2,3)@logical_cnot(4,0,1)
        def apply(row):
            result=copy.deepcopy(row)
            changed=apply_common_frame(matrix(row['best']),angles)
            result['best'].update(corrected_map=map_json(changed),metrics=map_metrics(changed,U),
                score=score(map_metrics(changed,U)),additional_common_output_angles_rad=angles,
                derived_map_policy='Same frozen coarse full-arm output correction in both fine/basis arms; raw evolution archives unchanged')
            return result
        fine=[apply(row) for row in fine]
        finer=[apply(row) for row in finer]
        checks={}
        for arm in ('full','no_parasitic'):
            pair=[row for row in fine if row['job']['arm']==arm]
            last=next(row for row in finer if row['job']['arm']==arm)
            checks[arm]=dict(basis=comparison(pair[0],pair[1],campaign.plan),time=comparison(pair[0],last,campaign.plan))
        numeric=all(test['status']=='PASS' for tests in checks.values() for test in tests.values()) and max(row['best']['isometry_defect'] for row in fine+finer)<=config['numerics']['isometry_guard']
        reference=load(run/'numerical_review.json')['selected']
        old=next(row for row in reference if row['job']['arm']=='full')
        new=next(row for row in finer if row['job']['arm']=='full')
        improved=new['best']['score']<old['best']['score']-1e-4
        result=dict(status='CONFIRMED_IMPROVEMENT' if numeric and improved else 'FINALIST_REJECTED',
            numerical_pass=numeric,improves_frozen_reference=improved,checks=checks,additional_common_output_angles_rad=angles,
            selected=finer if numeric and improved else reference,
            aspirations={row['job']['arm']:bool(row['best']['metrics']['average_target_overlap']>=.99 and row['best']['metrics']['average_final_leakage']<=.001 and row['best']['metrics']['worst_final_leakage']<=.001) for row in finer},
            provenance='Supplemental duration-aware admission; original conservative deferral and baseline E6 screen retained')
        save(run/'finalist_confirmation_review.json',result)
    except Exception as exc:
        import traceback
        status='FAIL'
        error=f'{type(exc).__name__}: {exc}'
        (event/'traceback.txt').write_text(traceback.format_exc())
        raise
    finally:
        if campaign.pool is not None:
            campaign.pool.close()
        save(event/'completed.json',dict(status=status,error=error,wall_seconds=time.monotonic()-campaign.started))
    if result['status']=='CONFIRMED_IMPROVEMENT':
        spent=sum(load(path)['wall_seconds'] for path in events.glob('*/completed.json'))+old_analysis
        if spent+60<=config['limits']['campaign_wall_seconds']:
            candidate_screen(run,result['selected'])
        else:
            save(run/'candidate_e6_resource_stop.json',dict(status='NOT RUN',reason='Registered active allowance reserved for analysis exhausted'))
    print(json.dumps({key:value for key,value in result.items() if key!='selected'},indent=2),flush=True)


if __name__=='__main__':
    main()
