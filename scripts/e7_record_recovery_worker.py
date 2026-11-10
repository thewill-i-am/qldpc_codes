"""Independent reference-record correction and fixed-stage packaging adapter."""

from pathlib import Path
import copy
import os
import numpy as np
from pulse_calibration_worker import ROOT,load,save,sha,canonical
import e7_pilot_worker as legacy
import e6_window_worker as window_worker
from qldpc_study.window_record_alignment import evaluate

_BASE_RUN=legacy.run_job
_BASE_SAMPLE=legacy.sampling_job
_BASE_VALIDATION=legacy.validation_job


def corrected_reference(job,plan,attempt):
    source=load(ROOT/plan['original_window_review'])
    source_registration=load(ROOT/'results/e6/E6W2_2026-11-10_stable-window/registration.json')
    window_worker.evaluate=evaluate
    windows=[]
    for i,old in enumerate(source['windows']):
        directory=attempt/f'context_{i:02d}'; directory.mkdir()
        result=window_worker.window(old['job'],source_registration['plan'],directory)
        review=load(directory/'window_review.json')
        assert all(c['local_flags_status']=='PASS' for c in review['cases'])
        assert all(n['status']=='PASS' for n in review['numerics'])
        assert not any(c['relative_failures'] for c in review['contrasts'] if c['model']=='local_flags')
        windows.append(dict(**review,archive=str((directory/'window_outputs.npz').relative_to(ROOT)),
            archive_sha256=result['sha256'],source_old_review=old['review_path']))
    corrected=dict(status='PASS_CORRECTED_RECORD_ALIGNED_WINDOW',windows=windows,processes=source['processes'],
        scope=source['scope'],supersedes='E6W2 cross-sector detector/CQ predictions only; physical process and pair-channel artifacts unchanged',
        algorithm='Independent original multilevel/sector Heisenberg contraction with semantic measurement-index remapping, not the E7 sampler')
    root=ROOT/plan['window_review']
    save(root,corrected); save(root.with_name('corrected_window_review_digest.json'),dict(sha256=sha(root)))
    file=attempt/'corrected_reference.npz'; np.savez_compressed(file,contexts=np.arange(12))
    return dict(archive=file.name,sha256=sha(file),corrected_reference=str(root.relative_to(ROOT)),
        corrected_reference_sha256=sha(root),contexts=12,status='PASS')


def validation(job,plan,attempt):
    path=ROOT/plan['window_review']
    assert sha(path)==load(path.with_name('corrected_window_review_digest.json'))['sha256']
    return _BASE_VALIDATION(job,plan,attempt)


def sampling(job,plan,attempt):
    if job['kind']=='reference_correction': return corrected_reference(job,plan,attempt)
    if job['kind']!='combined': return _BASE_SAMPLE(job,plan,attempt)
    signature=canonical(plan); run=ROOT/'results/e7'/plan['config']['run_id']; stages=[]
    for subjob in job['sub_jobs']:
        directory=attempt/f"stage_{subjob['target']}"; directory.mkdir()
        best=_BASE_SAMPLE(subjob,plan,directory)
        identity=canonical(dict(job=subjob,source=signature)); alias=run/'jobs'/identity
        alias.mkdir(exist_ok=False)
        target=alias/'stage_samples.npz'; target.write_bytes((directory/best['archive']).read_bytes())
        stage_best=dict(best,archive=target.name,sha256=sha(target))
        stage_best['review']='stage_review.json'
        (alias/'stage_review.json').write_bytes((directory/best['review']).read_bytes())
        stage_best['review_sha256']=sha(alias/'stage_review.json')
        result=dict(status='PASS',job=subjob,best=stage_best,source_signature=signature,pid=os.getpid(),history=[],cache_hits=0,
            worker_wall_seconds=0.,stage_view=True,
            provenance='Scientific-stage view of one registered combined worker; no additional sampling or discarded shots',
            combined_definition=canonical(dict(job=job,source=signature)))
        save(alias/'result.json',result); save(alias/'result_digest.json',dict(sha256=sha(alias/'result.json')))
        stages.append(dict(target=subjob['target'],result_path=str((alias/'result.json').relative_to(ROOT)),
            shots=sum(r['shots'] for r in best['rows'])))
    file=attempt/'combined_index.npz'; np.savez_compressed(file,targets=np.array([s['target'] for s in stages]))
    save(attempt/'combined_review.json',dict(job=job,stages=stages,qualification='Original fixed seeds, target sizes and stage data retained; administrative packaging only.'))
    return dict(archive=file.name,sha256=sha(file),review='combined_review.json',review_sha256=sha(attempt/'combined_review.json'),stages=stages)


def run_job(payload):
    legacy.validation_job=validation
    legacy.sampling_job=sampling
    return _BASE_RUN(payload)
