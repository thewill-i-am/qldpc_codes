"""Additional fixed-control/input and numerical-resolution certificate for E8A."""

from pathlib import Path
import json
import sys
import numpy as np
from pulse_calibration_worker import ROOT,load,sha,save
from verify_e8_coupling import verify
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.window_interface import FLAGS,apply_channels,pair_channels,density


def audit(record):
    base=verify(record); run=ROOT/'results/e8'/record.name
    registration=load(record/'registration.json'); plan=registration['plan']; review=load(record/'review.json')
    physical_checks=0; maximum_isometry=0.
    for path in (run/'jobs').glob('*/result.json'):
        row=load(path); item=row['best']['archives'][0]
        assert sha(path.parent/item['file'])==item['sha256']
        n=row['job']['numerics']['levels']; source=ROOT/plan['source_embeddings'][str(n)]
        nominal=load(source.parents[2]/'result.json')
        for key in ('microwave','flux','frames','output_calibration_angles_rad','physical_duration_ns'):
            assert row['best'][key]==nominal['best'][key],key
        with np.load(path.parent/item['file']) as data,np.load(source) as reference:
            assert np.array_equal(data['embedding'],reference['embedding'])
            W=data['states']; error=float(np.linalg.norm(W.conj().T@W-np.eye(16),2))
            assert error<=1e-9 and abs(error-row['best']['isometry_defect'])<1e-12
            maximum_isometry=max(maximum_isometry,error)
        physical_checks+=1
    nominal=registration['coefficient_reports'][-1]
    diagonal=np.diag(np.array(nominal['inverse_F_inverse'])); intended=np.array(nominal['couplings_GHz'])
    for report in registration['coefficient_reports']:
        inverse=np.array(report['inverse_F_inverse']); coupling=np.array(report['couplings_GHz'])
        assert np.array_equal(np.diag(inverse),diagonal) and np.linalg.eigvalsh(inverse).min()>0
        for i,j in ((0,1),(2,3)): assert coupling[i,j]==intended[i,j]
        for i,j in ((0,2),(0,3),(1,2),(1,3)):
            assert coupling[i,j]==report['scale']*intended[i,j]
    marginal_error=0.; marginal_checks=0
    for process in review['processes']:
        with np.load(ROOT/process['archive']) as data:
            J=[data['J_'+''.join(map(str,f))] for f in FLAGS]
            for basis in ('x','z'):
                rho=data[basis+'_rho']; full=density(apply_channels(J,rho)).reshape(9,9,9,9)
                shaped=rho.reshape(4,4,4,4); sigma=[np.trace(shaped,axis1=1,axis2=3),np.trace(shaped,axis1=0,axis2=2)]
                pair,_=pair_channels(J,*sigma)
                actual=[np.trace(full,axis1=1,axis2=3),np.trace(full,axis1=0,axis2=2)]
                for p,sigma_i,target in zip(pair,sigma,actual):
                    error=float(np.linalg.norm(np.einsum('oipj,ij->op',p,sigma_i,optimize=True)-target,2))
                    assert error<=1e-9; marginal_error=max(marginal_error,error); marginal_checks+=1
    for check in review['numerical_checks']:
        rows=[r for r in review['rates'] if r['scale']==check['scale'] and all(r[k]==check[k] for k in ('basis','bridge','leaked_one'))]
        role='finer' if any(r['role']=='finer' for r in rows) else 'reference'
        fine=next(r for r in rows if r['role']==role); time=next(r for r in rows if r['role']==('reference' if role=='finer' else 'time'))
        higher=next(r for r in rows if r['role']=='basis'); coarse=next(r for r in rows if r['role']=='time'); arm=check['arm']
        assert abs(abs(fine[arm]-time[arm])-check['time_difference'])<1e-13
        assert abs(abs(higher[arm]-coarse[arm])-check['basis_difference'])<1e-13
    nonlinearity=[]
    for row in review['selected']:
        if row['scale'] in (0.,1.): continue
        endpoints=[next(r['exact_finite_model_rate'] for r in review['selected'] if r['scale']==s and all(r[k]==row[k] for k in ('basis','bridge','leaked_one','arm'))) for s in (0.,1.)]
        difference=row['exact_finite_model_rate']-((1-row['scale'])*endpoints[0]+row['scale']*endpoints[1])
        nonlinearity.append(dict(scale=row['scale'],basis=row['basis'],bridge=row['bridge'],leaked_one=row['leaked_one'],arm=row['arm'],departure_from_endpoint_secant=difference))
    result=dict(status='PASS',scientific_status=review['status'],source_commit=registration['source_commit'],
        fixed_control_and_input_checks=physical_checks,maximum_isometry_defect=maximum_isometry,
        operational_pair_marginal_checks=marginal_checks,maximum_pair_marginal_defect=marginal_error,
        numerical_comparisons_recomputed=len(review['numerical_checks']),
        descriptive_maximum_secant_departure=max(nonlinearity,key=lambda x:abs(x['departure_from_endpoint_secant'])),
        admitted_factor_two_points=review['factor_two_points'],
        physical_geometry_inference=False,original_monte_carlo_cohorts_changed=False,
        qualification='Fixed-control Hamiltonian parameter study; observed numerical variation is not a rigorous hardware uncertainty interval. Secant departure is descriptive over the registered grid.')
    target=record/'FOLLOWUP_REVIEW.json'
    if not target.exists():
        save(target,result)
        (record/'followup_source.py').write_bytes(Path(__file__).read_bytes())
        save(record/'FOLLOWUP_MANIFEST.json',dict(files={name:sha(record/name) for name in ('FOLLOWUP_REVIEW.json','followup_source.py')},parent_manifest_sha256=sha(record/'EXPORT_MANIFEST.json')))
    else:
        manifest=load(record/'FOLLOWUP_MANIFEST.json')
        assert manifest['parent_manifest_sha256']==sha(record/'EXPORT_MANIFEST.json')
        for name,digest in manifest['files'].items(): assert sha(record/name)==digest,name
        assert load(target)==result
    print(json.dumps(result,indent=2)); return result


if __name__=='__main__': audit(ROOT/'docs/experiments'/load(ROOT/'configs/e8_coupling_sweep.json')['run_id'])
