"""Read-only cumulative budget, array-reuse and exact-factorization audit."""

import json
import numpy as np
from pulse_calibration_worker import ROOT,load,sha
from verify_e6_reset_transfer_8h import verify


def verify_recovery(record):
    result=verify(record)
    for name,digest in load(record/'RECOVERY_MANIFEST.json')['files'].items():
        assert sha(record/name)==digest,name
    aggregate=load(record/'AGGREGATE_CLOSURE.json')
    assert aggregate['status']=='PASS' and aggregate['cumulative_active_seconds']<=28800
    assert aggregate['cumulative_conservative_definitions']<=12
    registration=load(record/'registration.json')
    assert registration['plan']['limits']['campaign_wall_seconds']==28800-aggregate['prior_active_seconds']
    run=ROOT/'results/e6'/record.name
    controls=0
    imported=0
    validation=0
    for path in (run/'jobs').glob('*/result.json'):
        row=load(path)
        if row.get('reused_from'):
            source=load(ROOT/row['reused_from'])
            assert row['worker_wall_seconds']==0
            assert row['best']['sha256']==source['best']['sha256']
            imported+=1
        if row['job']['kind']=='factorized_validation':
            check=row['best']['validation']
            assert check['status']=='PASS' and check['Hamiltonian_Frobenius_difference']<=1e-10
            archive=path.parent/row['best']['archive']
            with np.load(archive.parent/'factorization_validation.npz') as data:
                assert np.linalg.norm(data['direct']-data['same_split'],2)<=2e-9
            validation+=1
        if row['job']['arm']=='no_parasitic':
            with np.load(path.parent/row['best']['archive']) as data:
                U,V=data['pair01'],data['pair23']
                initial=data['prepared_states']
                n=U.shape[0]
                reconstructed=np.einsum('ai,bj,ijr->abr',U,V,initial.reshape(n,n,-1),optimize=True).reshape(initial.shape)
                assert np.max(abs(reconstructed-data['states']))<1e-12
                assert np.linalg.norm(U.conj().T@U-np.eye(n),2)<1e-9
                assert np.linalg.norm(V.conj().T@V-np.eye(n),2)<1e-9
            controls+=1
    assert imported==2 and validation==1
    result.update(cumulative_active_seconds=aggregate['cumulative_active_seconds'],
        exact_reused_full_arm_results=imported,factorized_state_reconstructions=controls,full_size_factorization_validation='PASS')
    print(json.dumps(result,indent=2),flush=True)
    return result


if __name__=='__main__':
    verify_recovery(ROOT/'docs/experiments'/load(ROOT/'configs/e6_reset_transfer_recovery.json')['run_id'])
