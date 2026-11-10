"""Read-only coupling-grid seals and source-density decoded-rate audit."""

import json
import sys
import numpy as np
from pulse_calibration_worker import ROOT,load,sha
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.window_interface import FLAGS,apply_channels,pair_channels,split_density


def verify(record):
    run=ROOT/'results/e8'/record.name; manifest=load(record/'EXPORT_MANIFEST.json')['files']
    for name,digest in manifest.items(): assert sha(record/name)==digest,name
    for name,digest in load(record/'raw_inventory.json').items(): assert sha(run/name)==digest,name
    registration=load(record/'registration.json'); plan=registration['plan']
    for name,digest in {**plan['sources'],**plan['inputs']}.items(): assert sha(ROOT/name)==digest,name
    review=load(record/'review.json'); assert load(record/'closure.json')['resource_status']=='PASS'
    checks=0
    for process in review.get('processes',[]):
        archive=ROOT/process['archive']; assert sha(archive)==process['sha256']
        with np.load(archive) as data:
            J=[data['J_'+''.join(map(str,f))] for f in FLAGS]
            norm=sum(np.einsum('oioj->ji',j) for j in J)
            assert np.linalg.norm(norm-np.eye(16),2)<1e-9
            for basis in ('x','z'):
                rho=data[basis+'_rho']; blocks=apply_channels(J,rho); shaped=rho.reshape(4,4,4,4)
                sigma=[np.trace(shaped,axis1=1,axis2=3),np.trace(shaped,axis1=0,axis2=2)]
                pair,_=pair_channels(J,*sigma)
                independent=split_density(np.kron(*[np.einsum('oipj,ij->op',p,s,optimize=True) for p,s in zip(pair,sigma)]))
                for context in plan['risk_contexts']:
                    if context['basis']!=basis: continue
                    with np.load(ROOT/context['archive']) as old:
                        effects=[old[f'effect_s{i}'] for i in range(16)]
                    actual={}
                    for arm,states in (('correlated',blocks),('matched_independent',independent)):
                        mass=sum(np.trace(r).real for r in states)
                        actual[arm]=float(sum(np.trace(r@f).real for r,f in zip(states,effects))/mass)
                    row=next(r for r in review['rates'] if r['scale']==process['scale'] and r['role']==process['role'] and all(r[k]==context[k] for k in ('basis','bridge','leaked_one')))
                    assert all(abs(actual[a]-row[a])<1e-12 for a in actual)
                    checks+=2
    for row in review.get('selected',[]):
        denominator=next(r['exact_finite_model_rate'] for r in review['selected'] if r['scale']==0 and all(r[k]==row[k] for k in ('basis','bridge','leaked_one','arm')))
        assert abs(row['ratio_to_physical_zero']-row['exact_finite_model_rate']/denominator)<1e-12
    result=dict(status='PASS',scientific_status=review['status'],sealed_files=len(manifest),decoded_rates_recomputed=checks,
        source_commit=registration['source_commit'],scope='Conditional fixed-control Hamiltonian coefficients only; no geometry/spacing or hardware calibration inference')
    print(json.dumps(result,indent=2),flush=True); return result


if __name__=='__main__': verify(ROOT/'docs/experiments'/load(ROOT/'configs/e8_coupling_sweep.json')['run_id'])
