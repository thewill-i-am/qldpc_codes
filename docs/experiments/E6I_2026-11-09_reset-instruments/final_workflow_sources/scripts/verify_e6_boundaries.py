"""Read-only E6 delivery audit; independent tensor contractions, no propagation."""

import csv
import hashlib
import json
from pathlib import Path
import time
import numpy as np

ROOT=Path(__file__).resolve().parents[1]


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def close(a,b,tolerance=2e-9):
    assert np.max(np.abs(np.asarray(a)-np.asarray(b)))<=tolerance


def kraus(W,basis):
    n=round(W.shape[0]**.25)
    H=np.eye(n)
    if basis=='X':
        H[:2,:2]=np.array([[1,1],[1,-1]])/np.sqrt(2)
    rotated=np.einsum('ai,ijklq,ck->ajclq',H,W.reshape(n,n,n,n,16),H,optimize=True)
    return rotated.transpose(0,2,1,3,4).reshape(n*n,n*n,16)


def reference(job):
    path=ROOT/job['reference_result']
    assert sha(path)==job['reference_sha256']
    item=load(path)['best']['archives'][job['folds']-1]
    archive=path.parent/item['file']
    assert sha(archive)==item['sha256']
    with np.load(archive) as data:
        return data['states'],data['embedding']


def verify(record):
    manifest=load(record/'EXPORT_MANIFEST.json')['files']
    for name,digest in manifest.items():
        assert sha(record/name)==digest,name
    config=load(record/'registration.json')['plan']['config']
    run=ROOT/'results/e6'/config['run_id']
    for name,digest in load(record/'raw_inventory.json').items():
        assert sha(run/name)==digest,name
    registration=load(record/'registration.json')
    sources=registration['plan'].get('source_hashes',registration['plan'].get('sources'))
    for name,digest in {**sources,**registration['input_hashes']}.items():
        assert sha(record/'sources'/name)==digest,name
    review=load(record/'review.json')
    checks=0
    if (record/'instrument_library.json').exists():
        precision=load(record/'contrast_precision_review.json')
        audit_registration=load(record/'contrast_precision_registration.json')
        assert sha(record/'review.json')==audit_registration['original_review_sha256']
        allowed=audit_registration['relative_fraction']*audit_registration['resolution_floor']
        close(allowed,8e-5,1e-15)
        for r in precision['checks']:
            pair=[next(t for t in c['trials'] if all(t[k]==r[k] for k in ('basis','assignment','cutoff'))) for c in review['cases'] if c['job']['folds']==r['folds']]
            bound=sum(t['uniform_trace_distance_bound'] for t in pair)
            margin=bound+sum(t['reference_time_distance']+t['reference_basis_distance'] for t in pair)+2e-9
            close(bound,r['finite_reference_contrast_bound'],1e-15)
            close(margin,r['working_combined_bound'],1e-15)
            assert r['finite_reference_status']==('PASS' if bound<=allowed else 'FAIL')
            assert r['observed_margin_status']==('PASS' if margin<=allowed and all(t['status']=='PASS' for t in pair) else 'FAIL')
        accepted=[L for L in config['data_levels'] if all(r['observed_margin_status']=='PASS' for r in precision['checks'] if r['cutoff']==L)]
        assert min(accepted)==precision['working_reference_margin_data_levels']==5
        assert review['selected_common_data_levels']==4
        library=load(record/'instrument_library.json')
        for case in review['cases']:
            job=case['job']
            entry=library[f"{job['arm']}_fold{job['folds']}"]
            file=record/entry['file']
            assert sha(file)==entry['sha256']
            assert not entry['initial_input_domain_closed_after_reset']
            W,V=reference(job)
            L=entry['data_levels']
            indices=[9*a+b for a in range(L) for b in range(L)]
            Kz=kraus(W,'Z')
            ground=V.reshape(9,9,9,9,16)[0,:,0,:,:].reshape(81,16)
            overlaps=np.einsum('di,adj->aij',ground.conj(),Kz,optimize=True)
            escape=np.einsum('adi,adj->ij',Kz.conj(),Kz)-np.einsum('aki,akj->ij',overlaps.conj(),overlaps)
            close(np.linalg.eigvalsh((escape+escape.conj().T)/2)[-1],case['input_domain_reset_escape']['worst_escape_probability'])
            with np.load(file) as data:
                for basis in ('Z','X'):
                    K=kraus(W,basis)
                    small=K[:,indices,:]
                    close(small,data['kraus_'+basis])
                    for assignment,p in config['leaked_bit_assignments'].items():
                        p1=np.r_[0.,1.,np.full(7,p)]
                        weights=np.array([np.outer(p1 if a else 1-p1,p1 if b else 1-p1).ravel() for a in range(2) for b in range(2)])
                        close(weights,data['weights_'+assignment])
                        close(weights.sum(axis=0),np.ones(81))
                        lost=data['loss_'+basis+'_'+assignment]
                        total=np.einsum('adi,adj->aij',K.conj(),K)
                        kept=np.einsum('adi,adj->aij',small.conj(),small)
                        close(lost,np.einsum('ca,aij->cij',weights,total-kept))
                        assert min(np.linalg.eigvalsh(effect).min() for effect in lost)>=-1e-9
                        normalization=np.einsum('ca,aij->ij',weights,kept)+lost.sum(axis=0)
                        close(normalization,np.eye(16),1e-9)
                        pmax=max(0.,float(np.linalg.eigvalsh(lost.sum(axis=0))[-1]))
                        trial=next(t for t in case['trials'] if t['basis']==basis and t['assignment']==assignment and t['cutoff']==L)
                        close(np.sqrt(pmax)+pmax,trial['uniform_trace_distance_bound'])
                        # Direct unnormalized quantum-record application on a mixed input.
                        rng=np.random.default_rng(6009)
                        A=rng.normal(size=(16,5))+1j*rng.normal(size=(16,5))
                        rho=A@A.conj().T/np.linalg.norm(A)**2
                        distance=0.
                        trace=0.
                        for weight,effect in zip(weights,lost):
                            exact=np.einsum('a,adi,ij,aej->de',weight,K,rho,K.conj(),optimize=True)
                            output=np.einsum('a,adi,ij,aej->de',weight,small,rho,small.conj(),optimize=True)
                            flag=np.trace(effect@rho).real
                            padded=np.zeros_like(exact)
                            padded[np.ix_(indices,indices)]=output
                            distance+=.5*(np.abs(np.linalg.eigvalsh(exact-padded)).sum()+abs(flag))
                            trace+=np.trace(output).real+flag
                        close(trace,1.,1e-9)
                        assert distance<=trial['uniform_trace_distance_bound']+1e-9
                        checks+=1
        software=load(record/'delivery_verification.json')['software_tests']
        assert software['tests']==104 and software['failures']==software['errors']==0
    else:
        for case in review['cases']:
            result_path=Path(case['result_path'])
            result=load(record/result_path)
            archive=run/result_path.parent/result['best']['effects_file']
            assert sha(archive)==result['best']['effects_sha256']
            with np.load(archive) as data:
                for key in data.files:
                    effects=data[key]
                    close(effects.sum(axis=0),np.eye(16),1e-9)
                    assert min(np.linalg.eigvalsh(e).min() for e in effects)>=-1e-9
                    checks+=1
            attempt=record/result_path.parent/Path(result['best']['effects_file']).parent
            with (attempt/'reset_inputs.csv').open() as stream:
                rows=list(csv.DictReader(stream))
            for reset in case['resets']:
                maximum=max(float(r['trace_distance']) for r in rows if r['family']==reset['family'])
                close(maximum,reset['maximum_trace_distance'],1e-14)
                assert reset['status']==('PASS' if maximum<=.001 else 'FAIL')
        assert sum(r['status']=='FAIL' for c in review['cases'] for r in c['resets'])==4
    return dict(record=record.name,sealed_files=len(manifest),independent_operator_checks=checks,status='PASS')


if __name__=='__main__':
    started=time.monotonic()
    results=[verify(ROOT/'docs/experiments'/run) for run in ('E6B_2026-11-09_readout-reset','E6I_2026-11-09_reset-instruments')]
    print(json.dumps(dict(results=results,seconds=time.monotonic()-started,
        scope='Seals, POVM positivity/normalization, saved reset-probe readback, independent reference-to-Kraus contractions, CP/TP effects, mixed-input application, paired precision bounds and input-domain escape. No new propagation or hardware validation.'),indent=2))
