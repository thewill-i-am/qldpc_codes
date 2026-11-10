"""Cumulative/stage-view audit and semantic-reference comparison for E7R."""

import json
import numpy as np
from pulse_calibration_worker import ROOT,load,sha,canonical
from verify_e7_pilot import verify


def main():
    record=ROOT/'docs/experiments'/load(ROOT/'configs/e7_record_recovery.json')['run_id']
    result=verify(record)
    manifest=load(record/'RECOVERY_MANIFEST.json')
    assert manifest['parent_manifest_sha256']==sha(record/'EXPORT_MANIFEST.json')
    for name,digest in manifest['files'].items(): assert sha(record/name)==digest,name
    resource=load(record/'RECOVERY_CLOSURE.json'); registration=load(record/'registration.json')
    assert resource['cumulative_active_seconds']<=7200 and resource['cumulative_worker_definitions']==41
    assert resource['scientific_stage_views']==28 and resource['reused_decoder_tables']==2
    run=ROOT/'results/e7'/record.name
    corrected=record/'corrected_window_review.json'
    assert sha(corrected)==load(record/'corrected_window_review_digest.json')['sha256']
    windows=load(corrected)['windows']; assert len(windows)==12
    comparisons=0
    for w in windows:
        archive=ROOT/w['archive']; assert sha(archive)==w['archive_sha256']
        with np.load(archive) as data:
            for i,c in enumerate(w['cases']):
                rho=data[f'case{i}_reference']; reduced=data[f'case{i}_local_flags']
                assert np.linalg.eigvalsh(rho).min()>=-1e-9
                distance=.5*abs(np.linalg.eigvalsh(rho-reduced)).sum()
                assert abs(distance-c['local_flag_cq_distance'])<1e-13
                assert distance<=.001
                comparisons+=1
    views=0
    for stage in registration['sampling_stages']:
        for job in stage['jobs']:
            path=run/'jobs'/canonical(dict(job=job,source=registration['source_signature']))/'result.json'
            row=load(path); assert row['stage_view'] and row['worker_wall_seconds']==0
            assert not (path.parent/'definition.json').exists()
            combined=run/'jobs'/row['combined_definition']/'result.json'
            assert combined.exists() and (combined.parent/'definition.json').exists()
            views+=1
    assert views==28
    imported=0
    for job in registration['decoder_jobs']:
        path=run/'jobs'/canonical(dict(job=job,source=registration['source_signature']))/'result.json'; row=load(path)
        original=load(ROOT/row['reused_from'])
        assert row['best']['sha256']==original['best']['sha256'] and row['worker_wall_seconds']==0
        imported+=1
    result.update(cumulative_active_seconds=resource['cumulative_active_seconds'],cumulative_worker_definitions=41,
        unchanged_decoder_imports=imported,scientific_stage_views=views,corrected_quantum_record_readbacks=comparisons,
        reference_predictions_superseded='E6W2 cross-sector event/CQ numbers; physical Choi and marginal artifacts unchanged')
    print(json.dumps(result,indent=2))


if __name__=='__main__': main()
