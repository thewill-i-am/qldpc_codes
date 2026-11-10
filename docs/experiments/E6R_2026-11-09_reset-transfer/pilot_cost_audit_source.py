"""Supplemental read-only-cost audit and explicit admission closure for E6R."""

from datetime import datetime,timezone
from pathlib import Path
import sys
import time
from pulse_calibration_worker import ROOT,load,save,sha,canonical
sys.path.insert(0,str(ROOT/'src'))
from cz_local_loop_worker import make_local_context


def main():
    started=time.monotonic()
    config=load(ROOT/'configs/e6_reset_transfer.json')
    run=ROOT/'results/e6'/config['run_id']
    registration=load(run/'registration.json')
    plan=registration['plan']
    assert not (run/'review.json').exists()
    for name,digest in {**plan['sources'],**plan['inputs']}.items():
        assert sha(ROOT/name)==digest,name
    results=list((run/'jobs').glob('*/result.json'))
    assert len(results)==1,'This cost-only closure is restricted to the single completed pilot'
    path=results[0]
    pilot=load(path)
    assert pilot['job']['kind']=='transfer_pilot' and pilot['status']=='PASS'
    assert sha(path)==load(path.parent/'result_digest.json')['sha256']
    assert sha(path.parent/pilot['best']['archive'])==pilot['best']['sha256']
    context,_=make_local_context(None,plan['inherited'],plan['inherited']['base_variant'])
    driven=sum(high-low for low,high in zip(context.boundaries(),context.boundaries()[1:])
        if any(low<p.start_ns+p.duration_ns-1e-9 and high>p.start_ns+1e-9 for p in context.microwave))
    previous=sum(load(p)['wall_seconds'] for p in (run/'sessions').glob('*/completed.json'))
    # Both arms run concurrently; conservatively sum the three configuration waves.
    waves=[]
    for levels,dt in config['numerics']['configurations']:
        scale=driven/config['pilot']['duration_ns']*(levels/config['pilot']['levels'])**4*config['pilot']['dt']/dt
        waves.append(dict(levels=levels,dt=dt,scaled_pilot_seconds=pilot['worker_wall_seconds']*scale))
    forecast=config['pilot']['forecast_safety_factor']*sum(w['scaled_pilot_seconds'] for w in waves)
    forecast+=len(waves)*config['pilot']['eigensystem_reserve_seconds_per_job']
    remaining=config['limits']['campaign_wall_seconds']-previous
    assert forecast>remaining,'If affordable, use a separately audited resume adapter instead of this closure'
    supplement=dict(at=datetime.now(timezone.utc).isoformat(),source_sha256=sha(Path(__file__)),
        original_registration_sha256=sha(run/'registration.json'),pilot_result_sha256=sha(path),
        scope='Cost/admission audit only; no new propagation, changed scientific thresholds, source replacement or resource extension.',
        operational_failure='Original controller completed/sealed pilot, then failed in parent context compilation because src was missing from sys.path. Its session/traceback are retained.',
        forecast_correction='Original controller expression omitted pilot_dt/target_dt relative to its base scaling. Audit explicitly scales each configuration by .025/target_dt before applying safety factor two. Frozen controller remains unchanged.')
    save(run/'pilot_cost_audit_registration.json',supplement)
    (run/'pilot_cost_audit_source.py').write_bytes(Path(__file__).read_bytes())
    review=dict(status='PILOT_COST_LIMITATION',jobs_completed=1,second_block_jobs_admitted=0,
        pilot_result_path=str(path.relative_to(run)),pilot_isometry_defect=pilot['best']['isometry_defect'],
        pilot_worker_seconds=pilot['worker_wall_seconds'],driven_duration_ns=driven,configuration_waves=waves,
        corrected_baseline_forecast_seconds=forecast,active_seconds_before_audit=previous,remaining_active_seconds=remaining,
        campaign_limit_seconds=config['limits']['campaign_wall_seconds'],forecast_status='NOT_ADMITTED',
        reference_rank=plan['reference_rank'],initial_model_rank=plan['model_rank'],
        two_block_transfer_status='NOT TESTED',G6='OPEN',
        scope=config['scope'],stopping_reason='Corrected conservative baseline forecast exceeds the registered four-active-hour allowance. Retain pilot, controller failure and input-domain analysis; do not launch a partial unconfirmed family or extend the allowance.',
        qualification='A cost forecast is not observed full-family runtime or evidence of physical/model failure. No end-to-end transfer or convergence claim is made.')
    save(run/'pilot_review.json',review)
    save(run/'review.json',review)
    save(run/'cost_audit_execution.json',dict(wall_seconds=time.monotonic()-started))
    print(review)


if __name__=='__main__':
    main()
