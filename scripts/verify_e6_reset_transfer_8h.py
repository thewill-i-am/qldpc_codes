"""Independent source-tensor/effect readback of E6R2; no new propagation."""

import hashlib
import json
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1]


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ancilla_slices(W,n):
    H=np.eye(n)
    H[:2,:2]=np.array([[1,1],[1,-1]])/np.sqrt(2)
    rotated=np.einsum('ai,ijklq,ck->ajclq',H,W.reshape(n,n,n,n,-1),H,optimize=True)
    return rotated.transpose(0,2,1,3,4).reshape(n*n,n*n,-1)


def weights(n):
    p=np.r_[0.,1.,np.full(n-2,.5)]
    return np.array([np.outer(p if a else 1-p,p if b else 1-p).ravel() for a in range(2) for b in range(2)])


def independent(case,run,Q,rank,cutoff):
    job=case['job']
    n=job['levels']
    source=ROOT/job['first_result']
    source_row=load(source)
    archive=source_row['best']['archives'][0]
    path=source.parent/archive['file']
    assert sha(path)==archive['sha256']
    with np.load(path) as data:
        K1=ancilla_slices(data['states'],n)
    result_path=run/case['result_path']
    result=load(result_path)
    archive=result_path.parent/result['best']['archive']
    assert sha(archive)==result['best']['sha256']
    with np.load(archive) as data:
        W=data['states'][:,:rank]
    padded=np.zeros((n,n,rank),complex)
    padded[:9,:9]=Q[:,:rank].reshape(9,9,rank)
    basis=padded.reshape(n*n,rank)
    A=np.array([basis.conj().T@K for K in K1])
    residual=K1-np.array([basis@a for a in A])
    w=weights(n)
    first_lost=np.array([sum(weight*(r.conj().T@r) for weight,r in zip(row,residual)) for row in w])
    K2=ancilla_slices(W,n)
    indices=np.array([a*n+b for a in range(cutoff) for b in range(cutoff)])
    small=K2[:,indices,:]
    per_record=[]
    output_record=[]
    for row in w:
        per_record.append(sum(weight*(K.conj().T@K) for weight,K in zip(row,K2)))
        output_record.append(sum(weight*(K.conj().T@K-S.conj().T@S) for weight,K,S in zip(row,K2,small)))
    joint=np.empty((4,4,16,16),complex)
    second=np.empty_like(joint)
    for c in range(4):
        for e in range(4):
            joint[c,e]=sum(weight*(a.conj().T@per_record[e]@a) for weight,a in zip(w[c],A))
            second[c,e]=sum(weight*(a.conj().T@output_record[e]@a) for weight,a in zip(w[c],A))
    def bound(effect):
        p=max(0.,float(np.linalg.eigvalsh((effect+effect.conj().T)/2)[-1]))
        return np.sqrt(p)+p
    return dict(A=A,K2=small,w1=w,w2=w,first_lost=first_lost,second_lost=second,joint=joint,indices=indices),bound(first_lost.sum(axis=0))+bound(second.sum(axis=(0,1)))


def verify(record):
    run=ROOT/'results/e6'/record.name
    manifest=load(record/'EXPORT_MANIFEST.json')['files']
    for name,digest in manifest.items():
        assert sha(record/name)==digest,name
    for name,digest in load(record/'raw_inventory.json').items():
        assert sha(run/name)==digest,name
    registration=load(record/'registration.json')
    plan=registration['plan']
    for name,digest in {**plan['sources'],**plan['inputs']}.items():
        if Path(name).suffix!='.npz':
            assert sha(record/'sources'/name)==digest,name
        assert sha(ROOT/name)==digest,name
    review=load(record/'review.json')
    closure=load(record/'closure.json')
    assert closure['resource_status']=='PASS'
    admission=load(record/'pilot_admission.json')
    assert admission['status']=='ADMIT' and admission['corrected_forecast_seconds']+admission['analysis_reserve_seconds']<28800
    with np.load(record/'reachable_data_basis.npz') as data:
        Q=data['basis']
    assert np.linalg.norm(Q.conj().T@Q-np.eye(81),2)<1e-12
    completed=0
    for result_path in (run/'jobs').glob('*/result.json'):
        row=load(result_path)
        assert sha(result_path)==load(result_path.parent/'result_digest.json')['sha256']
        archive=result_path.parent/row['best']['archive']
        assert sha(archive)==row['best']['sha256']
        with np.load(archive) as data:
            W=data['states']
            defect=float(np.linalg.norm(W.conj().T@W-np.eye(W.shape[1]),2))
        assert abs(defect-row['best']['isometry_defect'])<1e-12
        completed+=1
    assert completed==closure['successful_jobs']
    library=load(record/'instrument_library.json')
    checks=0
    if review['status']=='PASS_DECLARED_TWO_BLOCK_TRANSFER':
        assert len(library)==2 and review['relative_contrast_failures']==0
        assert review['time_status']==review['basis_status']=='PASS'
        candidate=review['selected']
        allowed=plan['config']['acceptance']['relative_fraction']*plan['config']['acceptance']['resolved_contrast_floor']
        assert candidate['working_contrast_bound']<=allowed
        for arm,entry in library.items():
            assert sha(record/entry['file'])==entry['sha256']
            case=next(c for c in review['cases'] if c['job']['arm']==arm and c['job']['role']==review['reference_role'])
            arrays,bound=independent(case,run,Q,candidate['rank'],candidate['cutoff'])
            with np.load(record/entry['file']) as data:
                for key,value in arrays.items():
                    assert np.max(abs(value-data[key]))<2e-9,key
            assert abs(bound-candidate['arms'][arm]['total_bound'])<2e-9
            normalization=arrays['joint'].sum(axis=(0,1))+arrays['first_lost'].sum(axis=0)
            assert np.linalg.norm(normalization-np.eye(16),2)<1e-9
            assert min(np.linalg.eigvalsh(e).min() for e in arrays['first_lost'])>=-1e-9
            assert min(np.linalg.eigvalsh(e).min() for e in arrays['second_lost'].reshape(16,16,16))>=-1e-9
            checks+=1
    else:
        assert not library,'A failed/incomplete scientific family must not export an admitted library'
    result=dict(status='PASS',scientific_status=review['status'],sealed_files=len(manifest),
        successful_job_isometries_recomputed=completed,independent_composite_instruments_recomputed=checks,
        scope='Artifact/resource decisions and source-derived composite effects; not new propagation or hardware validation')
    print(json.dumps(result,indent=2),flush=True)
    return result


if __name__=='__main__':
    verify(ROOT/'docs/experiments'/load(ROOT/'configs/e6_reset_transfer_8h.json')['run_id'])
