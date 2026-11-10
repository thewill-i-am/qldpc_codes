"""Pointwise decoded rates and numerical admission for the physical H sweep."""

from pathlib import Path
import csv
import json
import sys
import numpy as np
from pulse_calibration_worker import ROOT,load,save,sha,canonical
from pulse_pool_optimized import inventory
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.window_codec_stable import port_states
from qldpc_study.window_interface import FLAGS,channels,apply_channels,pair_channels,split_density


def decoded(blocks,effects):
    mass=float(sum(np.trace(r).real for r in blocks)); assert abs(mass-1)<1e-9
    return float(sum(np.trace(r@F).real for r,F in zip(blocks,effects))/mass)


def analyze(run,registration,rows,label):
    plan=registration['plan']; config=plan['config']; records=[]; rates=[]
    contexts=[]
    for item in plan['risk_contexts']:
        with np.load(ROOT/item['archive']) as data: effects=[data[f'effect_s{i}'] for i in range(16)]
        contexts.append((item,effects))
    processes=[]
    for endpoint in plan['endpoints']:
        processes.append(dict(scale=endpoint['scale'],role=endpoint['role'],archive=ROOT/endpoint['archive'],source='REUSED_ENDPOINT'))
    for row in rows:
        identity=canonical(dict(job=row['job'],source=registration['source_signature'])); path=run/'jobs'/identity
        assert sha(path/'result.json')==load(path/'result_digest.json')['sha256']
        item=row['best']['archives'][0]; file=path/item['file']; assert sha(file)==item['sha256']
        n=row['job']['numerics']['levels']
        with np.load(file) as data:
            W,V,M=data['states'],data['embedding'],data['computational_map']
        port,checks=port_states(W,V,M,n); J,cp=channels(port,n)
        output=path/f"channel_{label}.npz"
        arrays={'J_'+''.join(map(str,f)):block for f,block in zip(FLAGS,J)}
        with np.load(ROOT/next(e['archive'] for e in plan['endpoints'] if e['scale']==1 and e['role']==row['job']['role'].replace('finer','reference'))) as reference:
            for basis in ('x','z'): arrays[basis+'_rho']=reference[basis+'_rho']
        if not output.exists(): np.savez_compressed(output,**arrays)
        processes.append(dict(scale=row['job']['scale'],role=row['job']['role'],archive=output,source='NEW_FULL_H',codec=checks,channel=cp,
            isometry_defect=row['best']['isometry_defect']))
    for process in processes:
        with np.load(process['archive']) as data:
            J=[data['J_'+''.join(map(str,f))] for f in FLAGS]
            by_basis={}
            for basis in ('x','z'):
                rho=data[basis+'_rho']; raw=apply_channels(J,rho)
                shaped=rho.reshape(4,4,4,4)
                sigma=[np.trace(shaped,axis1=1,axis2=3),np.trace(shaped,axis1=0,axis2=2)]
                pair,checks=pair_channels(J,*sigma)
                pair_states=[np.einsum('oipj,ij->op',P,S,optimize=True) for P,S in zip(pair,sigma)]
                independent=split_density(np.kron(*pair_states)); by_basis[basis]=(raw,independent)
                assert all(c['trace_preservation_defect']<1e-9 for c in checks)
            for context,effects in contexts:
                raw,independent=by_basis[context['basis']]
                rates.append(dict(scale=process['scale'],role=process['role'],basis=context['basis'],bridge=context['bridge'],
                    leaked_one=context['leaked_one'],correlated=decoded(raw,effects),matched_independent=decoded(independent,effects),
                    source=process['source']))
        records.append({**process,'archive':str(process['archive'].relative_to(ROOT)),'sha256':sha(process['archive'])})
    checks=[]
    for scale in config['scales']:
        for context,_ in contexts:
            subset=[r for r in rates if r['scale']==scale and all(r[k]==context[k] for k in ('basis','bridge','leaked_one'))]
            chosen='finer' if any(r['role']=='finer' for r in subset) else 'reference'
            a=next(r for r in subset if r['role']==chosen)
            time=next(r for r in subset if r['role']==('reference' if chosen=='finer' else 'time'))
            coarse=next(r for r in subset if r['role']=='time'); higher=next(r for r in subset if r['role']=='basis')
            for arm in ('correlated','matched_independent'):
                te=abs(a[arm]-time[arm]); be=abs(higher[arm]-coarse[arm])
                checks.append(dict(scale=scale,basis=context['basis'],bridge=context['bridge'],leaked_one=context['leaked_one'],arm=arm,
                    time_difference=te,basis_difference=be,time_status='PASS' if te<=.0002 else 'FAIL',basis_status='PASS' if be<=.0002 else 'FAIL'))
    selected=[]
    for scale in config['scales']:
        for context,_ in contexts:
            values=[r for r in rates if r['scale']==scale and all(r[k]==context[k] for k in ('basis','bridge','leaked_one'))]
            role='finer' if any(r['role']=='finer' for r in values) else 'reference'
            point=next(r for r in values if r['role']==role)
            control=next(r for r in rates if r['scale']==0 and r['role']=='reference' and all(r[k]==context[k] for k in ('basis','bridge','leaked_one')))
            for arm in ('correlated','matched_independent'):
                ratio=point[arm]/control[arm]
                point_check=next(c for c in checks if c['scale']==scale and c['arm']==arm and all(c[k]==context[k] for k in ('basis','bridge','leaked_one')))
                zero_check=next(c for c in checks if c['scale']==0 and c['arm']==arm and all(c[k]==context[k] for k in ('basis','bridge','leaked_one')))
                margin=sum(c['time_difference']+c['basis_difference'] for c in (point_check,zero_check))
                delta=point[arm]-control[arm]
                contrast_status='BELOW_DECLARED_FLOOR' if abs(delta)<config['admission']['resolved_contrast_floor'] else (
                    'WORKING_NUMERICALLY_RESOLVED' if margin<=config['admission']['contrast_fraction']*abs(delta) else 'REFERENCE_MARGIN_LIMITATION')
                selected.append(dict(scale=scale,basis=context['basis'],bridge=context['bridge'],leaked_one=context['leaked_one'],arm=arm,
                    exact_finite_model_rate=point[arm],ratio_to_physical_zero=ratio,
                    ratio_to_ideal_baseline=point[arm]/context['ideal_baseline_rate'],
                    difference_from_physical_zero=delta,observed_contrast_reference_margin=margin,contrast_status=contrast_status,
                    factor_two_observed=ratio>=2,
                    admitted=all(c['time_status']==c['basis_status']=='PASS' for c in checks if c['scale']==scale)))
    endpoint_error=0.
    previous=load(ROOT/plan['source_e7_review'])
    for r in selected:
        if r['scale'] not in (0,1): continue
        arm=('full' if r['scale']==1 else 'no_parasitic')
        if r['arm']=='matched_independent': arm='independent_'+arm
        expected=next(s['exact_finite_model_rate'] for s in previous['summary'] if s['arm']==arm and all(s[k]==r[k] for k in ('basis','bridge','leaked_one')))
        endpoint_error=max(endpoint_error,abs(expected-r['exact_finite_model_rate']))
    assert endpoint_error<=config['admission']['endpoint_rate_guard']
    status='PASS_DECLARED_FIXED_CONTROL_COUPLING_GRID' if all(c['time_status']==c['basis_status']=='PASS' for c in checks) else 'COUPLING_NUMERICAL_RANGE_LIMITATION'
    result=dict(status=status,stage=label,processes=records,rates=rates,selected=selected,numerical_checks=checks,
        maximum_endpoint_error=endpoint_error,scope=config['scope'],
        factor_two_points=sum(r['factor_two_observed'] and r['admitted'] for r in selected),
        qualification='Exact conditional finite-model rates; observed reference variation, no fabricated Monte Carlo intervals or geometry-to-spacing inference.')
    save(run/f'{label}_review.json',result); return result


def table(path,rows):
    if not rows: return
    fields=list(dict.fromkeys(k for r in rows for k in r))
    with path.open('x',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields); writer.writeheader()
        writer.writerows({k:json.dumps(v,sort_keys=True) if isinstance(v,(dict,list)) else v for k,v in r.items()} for r in rows)


def export(run):
    record=ROOT/'docs/experiments'/run.name
    if (record/'EXPORT_MANIFEST.json').exists(): return
    assert not record.exists()
    registration=load(run/'registration.json'); review=load(run/'review.json'); plan=registration['plan']
    size,count=inventory(run); active=sum(load(p)['wall_seconds'] for p in (run/'sessions').glob('*/completed.json'))
    save(run/'closure.json',dict(status=review['status'],defined_jobs=count,active_seconds=active,active_limit_seconds=14400,
        raw_output_MiB=size/1024**2,resource_status='PASS' if count<=12 and active<=14400 and size<=256*1024**2 else 'FAIL',
        reused_endpoint_configurations=6,new_monte_carlo_shots=0,scope=plan['config']['scope']))
    raw={str(p.relative_to(run)):sha(p) for p in sorted(run.rglob('*')) if p.is_file() and p.name!='live_controller.log'}
    save(run/'raw_inventory.json',raw); record.mkdir(exist_ok=False)
    for name in [*raw,'raw_inventory.json']:
        if Path(name).suffix=='.npz': continue
        target=record/name; target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes((run/name).read_bytes())
    table(record/'logical_risk_grid.csv',review.get('selected',[])); table(record/'numerical_checks.csv',review.get('numerical_checks',[]))
    lines=[f'# {run.name} — fixed-control coupling coefficients','',f"**Status:** `{review['status']}`.",
        f"Execution: {count} new jobs, {active:.3f} active seconds of 14400; six endpoint configurations reused.",'',
        'Only four cross-pair charge coefficients vary. Diagonal energies, intended interactions, EJ, modes, shared nominal input embedding, controls, baseline noise and decoder stay fixed. The coefficient parameter is not a convex channel-mixture parameter or a geometry/spacing map.','',
        f"Admitted factor-two registered points: {review.get('factor_two_points','not evaluated')}.",
        'Rates are exact for the declared finite hybrid model; numerical checks are observed reference variations, not certified hardware uncertainty. No new Monte Carlo cohort or confidence interval is fabricated.','',
        '- [Registration](registration.json), [review](review.json), [closure](closure.json), [grid](logical_risk_grid.csv), [numerics](numerical_checks.csv).',
        '- [Protocol](../../PART_8_FIXED_CONTROL_COUPLING.md). Read-only verifier: `scripts/verify_e8_coupling.py`.']
    if review.get('error'): lines+=['',f"Limitation: `{review['error']}`. Partial outputs and failures are preserved."]
    (record/'note.md').write_text('\n'.join(lines)+'\n')
    save(record/'EXPORT_MANIFEST.json',dict(files={str(p.relative_to(record)):sha(p) for p in sorted(record.rglob('*')) if p.is_file()},
        scope='Compact counterfactual coupling-grid evidence; raw full-H states remain ignored and hash-inventoried.'))
    print(dict(record=str(record),status=review['status']),flush=True)
