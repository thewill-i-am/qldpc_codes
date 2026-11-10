"""Independent stricter-library effects, two-record events and worst-probe readback."""

import itertools
import json
import numpy as np
from pulse_calibration_worker import ROOT,load,sha
from verify_e6_reset_transfer_8h import independent
from verify_e6_reset_transfer_recovery import verify_recovery


def inputs():
    one=[np.array([1,0]),np.array([0,1]),np.array([1,1])/np.sqrt(2),np.array([1,-1])/np.sqrt(2),
        np.array([1,1j])/np.sqrt(2),np.array([1,-1j])/np.sqrt(2)]
    def tensor(parts):
        result=np.array([1.])
        for part in parts:
            result=np.kron(result,part)
        return result
    all_inputs=np.column_stack([tensor(parts) for parts in itertools.product(one,repeat=4)])
    probes=np.column_stack([np.eye(16),*[tensor([one[2],a,one[2],b]) for a,b in itertools.product(one,repeat=2)]])
    return all_inputs,probes


def apply(arrays,psi):
    v=arrays['A']@psi
    densities=[]
    for row in arrays['w1']:
        intermediate=sum(weight*np.outer(a,a.conj()) for weight,a in zip(row,v))
        branches=np.array([K@intermediate@K.conj().T for K in arrays['K2']])
        densities.append(np.tensordot(arrays['w2'],branches,axes=(1,0)))
    return np.array(densities),np.einsum('i,cij,j->c',psi.conj(),arrays['first_lost'],psi).real,np.einsum('i,ceij,j->ce',psi.conj(),arrays['second_lost'],psi).real


def verify_strict(record):
    verify_recovery(record)
    manifest=load(record/'DOMAIN_BUDGET_MANIFEST.json')
    assert sha(record/'EXPORT_MANIFEST.json')==manifest['parent_export_manifest_sha256']
    assert sha(record/'RECOVERY_MANIFEST.json')==manifest['parent_recovery_manifest_sha256']
    for name,digest in manifest['files'].items():
        assert sha(record/name)==digest,name
    registration=load(record/'registration.json')
    config=registration['plan']['config']
    base=load(record/'review.json')
    review=load(record/'domain_budget_review.json')
    admissible=[r for r in base['trials'] if r['absolute_status']==r['contrast_status']=='PASS' and all(a['input_bound']<=config['model_input_bound'] for a in r['arms'].values())]
    chosen=min(admissible,key=lambda r:(r['rank'],r['cutoff']))
    assert chosen==review['delivery_recommended_selection']
    assert chosen['rank']==20 and chosen['cutoff']==5
    assert review['original_initial_input_target_status']=='FAIL' and base['selected']['rank']==16
    with np.load(record/'reachable_data_basis.npz') as data:
        Q=data['basis']
    run=ROOT/'results/e6'/record.name
    ensemble,probes=inputs()
    library=load(record/'domain_budget_instrument_library.json')
    predictions={}
    references={}
    quantum_checks=0
    for arm,entry in library.items():
        case=next(c for c in base['cases'] if c['job']['arm']==arm and c['job']['role']==base['reference_role'])
        arrays,bound=independent(case,run,Q,chosen['rank'],chosen['cutoff'])
        reference,_=independent(case,run,Q,registration['plan']['reference_rank'],9)
        assert sha(record/entry['file'])==entry['sha256']
        with np.load(record/entry['file']) as data:
            for key in arrays:
                assert np.max(abs(arrays[key]-data[key]))<2e-9,key
        assert abs(bound-chosen['arms'][arm]['total_bound'])<2e-9
        def event_prob(A):
            joint=np.einsum('is,ceij,js->sce',ensemble.conj(),A['joint'],ensemble,optimize=True).real.reshape(1296,16)
            first=np.einsum('is,cij,js->sc',ensemble.conj(),A['first_lost'],ensemble,optimize=True).real
            return np.column_stack([joint,first])
        predictions[arm]=event_prob(arrays)
        references[arm]=event_prob(reference)
        check=next(c for c in review['direct_validation'] if c['arm']==arm)
        witness=int(np.argmax(check['quantum_probe_distances']))
        a,fa,sa=apply(reference,probes[:,witness])
        b,fb,sb=apply(arrays,probes[:,witness])
        padded=np.zeros_like(a)
        idx=arrays['indices']
        padded[:,:,idx[:,None],idx[None,:]]=b
        distance=.5*(abs(np.linalg.eigvalsh(a-padded)).sum()+abs(fa-fb).sum()+abs(sa-sb).sum())
        assert abs(distance-check['maximum_quantum_record_distance'])<2e-10
        quantum_checks+=1
    contrast=references['full']-references['no_parasitic']
    error=predictions['full']-predictions['no_parasitic']-contrast
    resolved=abs(contrast)>=config['acceptance']['resolved_contrast_floor']
    failures=int(np.count_nonzero(resolved & (abs(error)>config['acceptance']['relative_fraction']*abs(contrast))))
    assert failures==review['relative_contrast_failures']==0
    assert abs(float(abs(error).max())-review['maximum_direct_contrast_error'])<2e-10
    assert review['cumulative_owner_active_seconds']<=28800
    result=dict(status='PASS',strict_input_rank=20,strict_output_levels=5,independent_worst_quantum_probes=quantum_checks,
        product_inputs_checked=1296,relative_contrast_failures=failures,cumulative_active_seconds=review['cumulative_owner_active_seconds'],
        qualification='Read-only scientific artifact audit; full G6 remains open outside the declared ideal two-motif interface.')
    print(json.dumps(result,indent=2))
    return result


if __name__=='__main__':
    verify_strict(ROOT/'docs/experiments'/load(ROOT/'configs/e6_reset_transfer_recovery.json')['run_id'])
