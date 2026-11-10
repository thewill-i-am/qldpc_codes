"""Independent readback of E6R domain selection, pilot and non-admission."""

import hashlib
import json
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1]


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    record=ROOT/'docs/experiments/E6R_2026-11-09_reset-transfer'
    manifest=load(record/'EXPORT_MANIFEST.json')['files']
    for name,digest in manifest.items():
        assert sha(record/name)==digest,name
    run=ROOT/'results/e6'/record.name
    for name,digest in load(record/'raw_inventory.json').items():
        assert sha(run/name)==digest,name
    registration=load(record/'registration.json')
    plan=registration['plan']
    config=plan['config']
    for name,digest in {**plan['sources'],**plan['inputs']}.items():
        assert sha(record/'sources'/name)==digest,name
    with np.load(record/'reachable_data_basis.npz') as data:
        Q=data['basis']
    assert np.linalg.norm(Q.conj().T@Q-np.eye(81),2)<1e-12
    domain=load(record/'input_domain_review.json')
    checked=0
    bounds={}
    for job in registration['jobs']:
        source=ROOT/job['first_result']
        assert sha(source)==plan['inputs'][job['first_result']]
        item=load(source)['best']['archives'][0]
        archive=source.parent/item['file']
        assert sha(archive)==item['sha256']
        n=job['levels']
        with np.load(archive) as data:
            # Unconditional ancilla trace is independent of readout rotation.
            K=data['states'].reshape(n,n,n,n,16).transpose(0,2,1,3,4).reshape(n*n,n*n,16)
        padded=np.zeros((n,n,81),complex)
        padded[:9,:9]=Q.reshape(9,9,81)
        padded=padded.reshape(n*n,81)
        for rank in config['reference_input_ranks']:
            projection=padded[:,:rank]@padded[:,:rank].conj().T
            residual=K-np.einsum('de,aei->adi',projection,K,optimize=True)
            effect=np.einsum('adi,adj->ij',residual.conj(),residual,optimize=True)
            pmax=max(0.,float(np.linalg.eigvalsh((effect+effect.conj().T)/2)[-1]))
            bound=np.sqrt(pmax)+pmax
            row=next(r for r in domain['checks'] if r['arm']==job['arm'] and r['role']==job['role'] and r['rank']==rank)
            assert abs(bound-row['bound'])<1e-12
            bounds[rank]=max(bounds.get(rank,0),bound)
            checked+=1
    assert min(r for r,v in bounds.items() if v<=config['reference_input_bound'])==domain['reference_rank']==25
    assert min(r for r,v in bounds.items() if v<=config['model_input_bound'])==domain['initial_model_rank']==20
    review=load(record/'review.json')
    result_path=record/review['pilot_result_path']
    row=load(result_path)
    assert row['job']['kind']=='transfer_pilot' and row['job']['duration_ns']==40
    assert sha(result_path)==load(result_path.parent/'result_digest.json')['sha256']
    archive=result_path.parent/row['best']['archive']
    assert sha(archive)==row['best']['sha256']
    with np.load(archive) as data:
        W=data['states']
        prepared=data['prepared_states'].reshape(9,9,9,9,25)
        input_basis=data['input_basis'].reshape(9,9,25)
        expected=np.zeros_like(prepared)
        for a in (0,1):
            for b in (0,1):
                expected[a,:,b,:,:]=input_basis/2
        assert np.max(abs(prepared-expected))<1e-14
        defect=float(np.linalg.norm(W.conj().T@W-np.eye(25),2))
        assert defect<1e-9 and abs(defect-review['pilot_isometry_defect'])<1e-14
    forecast=0.
    for n,dt in config['numerics']['configurations']:
        forecast+=row['worker_wall_seconds']*(review['driven_duration_ns']/40)*(n/9)**4*(.025/dt)
    forecast=forecast*2+3*900
    assert abs(forecast-review['corrected_baseline_forecast_seconds'])<1e-8
    assert forecast>review['remaining_active_seconds']
    assert review['status']=='PILOT_COST_LIMITATION' and review['two_block_transfer_status']=='NOT TESTED'
    assert len(list((record/'jobs').glob('*/definition.json')))==1
    session=load(next((record/'sessions').glob('*/completed.json')))
    assert session['status']=='FAIL' and 'ModuleNotFoundError' in session['error']
    assert load(record/'delivery_verification.json')['software_tests']['tests']==107
    print(json.dumps(dict(status='PASS',sealed_files=len(manifest),input_domain_effects_recomputed=checked,
        pilot_isometry_defect=defect,corrected_forecast_seconds=forecast,
        scientific_status='Two-block transfer NOT TESTED; one pilot and cost-limited closure only'),indent=2))


if __name__=='__main__':
    main()
