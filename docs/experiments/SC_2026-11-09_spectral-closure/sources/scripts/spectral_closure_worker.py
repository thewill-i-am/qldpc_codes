"""One closure-enriched successor basis per arm; old ML methods stay sealed."""

import os
from pathlib import Path
import resource
import sys
import time

from pulse_calibration_worker import ROOT,model,load,save,sha


def run_spectral(payload):
    sys.path.insert(0,str(ROOT/'src'))
    import numpy as np
    import qldpc_study.coherent_memory_model as implementation
    from qldpc_study.spectral_closure import spectral_basis
    from memory_model_worker import run_projected
    job=payload['job']
    plan=payload['plan']
    for name,digest in {**plan['kernel_hashes'],**job['model_source_hashes']}.items():
        assert sha(ROOT/name)==digest,name
    directory=Path(payload['directory'])
    started=time.monotonic()
    pretraining=directory/'pretraining_attempts'
    pretraining.mkdir(exist_ok=True)
    pretraining=pretraining/f'{len(list(pretraining.iterdir()))+1:04d}'
    pretraining.mkdir()
    save(pretraining/'started.json',dict(pid=os.getpid(),job=job))
    reference_path=Path(payload['run'])/job['reference_result']
    assert sha(reference_path)==job['reference_sha256']
    reference=load(reference_path)
    base=reference_path.parent
    with np.load(base/reference['best']['archives'][0]['file']) as archive:
        V=archive['embedding']
    checkpoint=base/reference['best']['checkpoint_directory']
    files=sorted(checkpoint.glob('checkpoint_*.npz'))
    snapshots=[]
    for path in files:
        with np.load(path) as data:
            snapshots.append(data['states'])
    times=[row['time_ns'] for row in reference['best']['diagnostics']]
    assert len(times)==len(snapshots)
    system=model(plan['physical_plan'],9,22,arm=job['arm'])
    Q,training=spectral_basis(system,V,snapshots,times,reference['best']['flux'],plan['spectral_study'])
    training['pretraining_seconds']=time.monotonic()-started
    training['source_snapshots']={str(path.relative_to(base)):sha(path) for path in files}
    save(pretraining/'training.json',training)
    if Q.shape[1]>plan['spectral_study']['maximum_basis_dimension']:
        attempts=directory/'attempts'
        attempts.mkdir(exist_ok=True)
        attempt=attempts/f'{len(list(attempts.iterdir()))+1:04d}'
        attempt.mkdir()
        result=dict(status='PASS',job=job,source_signature=payload['source_signature'],pid=os.getpid(),history=[],cache_hits=0,
            best=dict(validation='NOT_ADMITTED_RESOURCE_RANK',training=training,cycles=[],comparisons=[],
                metrics=dict(basis_dimension=Q.shape[1]),isometry_defect=None),
            worker_wall_seconds=time.monotonic()-started,worker_peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        save(attempt/'result.json',result)
        save(directory/'result.json',result)
        save(directory/'result_digest.json',dict(sha256=sha(directory/'result.json')))
        return result
    original=implementation.training_basis
    implementation.training_basis=lambda embedding,states,rank:(Q,training)
    try:
        result=run_projected(payload)
    finally:
        implementation.training_basis=original
    # Parent batch/session wall time includes pretraining. Its separate duration
    # is in the sealed training record; the legacy worker timer starts afterward.
    return result
