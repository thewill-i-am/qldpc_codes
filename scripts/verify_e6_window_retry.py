"""E6W2 cumulative accounting, sensitivity and stronger state-witness readback."""

import itertools
import json
import numpy as np
from pulse_calibration_worker import ROOT,load,sha
from verify_e6_window import verify


def main():
    record=ROOT/'docs/experiments'/load(ROOT/'configs/e6_window_retry.json')['run_id']
    result=verify(record)
    follow_manifest=load(record/'FOLLOWUP_MANIFEST.json')
    assert sha(record/'EXPORT_MANIFEST.json')==follow_manifest['parent_manifest_sha256']
    for name,digest in follow_manifest['files'].items(): assert sha(record/name)==digest,name
    registration=load(record/'registration.json'); review=load(record/'review.json'); follow=load(record/'window_followup_review.json')
    assert abs(follow['cumulative_active_seconds']-(registration['prior_active_seconds']+load(record/'closure.json')['active_seconds']+follow['followup_seconds']))<1e-9
    assert follow['cumulative_active_seconds']<=3600 and follow['cumulative_definition_count']==24
    run=ROOT/'results/e6'/record.name
    witnesses=0
    for case in review['processes']:
        path=run/case['result_path']; row=load(path)
        with np.load(path.parent/row['best']['archive']) as data:
            W=data['port_states']; n=case['job']['levels']
            source=ROOT/case['job']['source_result']; item=load(source)['best']['archives'][0]
            with np.load(source.parent/item['file']) as physical:
                locations=[np.ravel_multi_index(bits,(n,)*4) for bits in itertools.product(range(2),repeat=4)]
                assert np.linalg.norm(W[locations]-physical['computational_map'],2)<1e-9
                assert np.linalg.norm(W.conj().T@W-physical['states'].conj().T@physical['states'],2)<1e-9
            labels=np.array(list(np.ndindex((n,)*4)))>=2
            for c in row['best']['contexts']:
                rho=data[c['basis']+'_rho']; values,vectors=np.linalg.eigh(rho)
                L=W@(vectors*np.sqrt(np.maximum(values,0)))
                G=L.conj().T@L
                total=float(np.trace(G@G).real)
                for flags in itertools.product((0,1),repeat=4):
                    selected=L[np.all(labels==np.asarray(flags),axis=1)]
                    H=selected.conj().T@selected
                    total-=float(np.trace(H@H).real)
                lower=.5*np.sqrt(max(0.,total))
                assert abs(lower-c['intersector_trace_distance_lower_bound'])<1e-10
                assert lower>.001 and c['full_state_claim']=='FAIL'
                witnesses+=1
    numerical=0
    for w in review['windows']:
        path=run/w['result_path']; row=load(path)
        with np.load(path.parent/row['best']['archive']) as data:
            for check in w['numerics']:
                roles=('reference','time') if check['kind']=='time' else ('basis','time')
                indices=[next(i for i,c in enumerate(w['cases']) if c['arm']==check['arm'] and c['role']==role) for role in roles]
                a,b=[w['cases'][i] for i in indices]
                event=max(abs(x['probability']-y['probability']) for x,y in zip(a['events']['reference'],b['events']['reference']))
                cq=.5*abs(np.linalg.eigvalsh(data[f'case{indices[0]}_reference']-data[f'case{indices[1]}_reference'])).sum()
                assert abs(event-check['maximum_event_difference'])<1e-13 and abs(cq-check['cq_distance'])<1e-13
                assert max(event,cq)<=.0002 and check['status']=='PASS'
                numerical+=1
    for s in review['sensitivity']:
        cases=[next(c for c in w['cases'] if c['arm']==s['arm'] and c['role']=='reference') for w in review['windows'] if w['job']['basis']==s['basis']]
        events=np.array([[e['probability'] for e in c['events']['reference']] for c in cases])
        assert abs(float((events.max(axis=0)-events.min(axis=0)).max())-s['maximum_event_spread'])<1e-13
    assert review['population_failures']==36 and review['full_state_lower_bound_failures']==12
    result.update(numerical_comparisons_recomputed=numerical,full_state_lower_bounds_recomputed=witnesses,
        cumulative_active_seconds=follow['cumulative_active_seconds'],hypothesis_sensitivity_preserved=True)
    print(json.dumps(result,indent=2))


if __name__=='__main__': main()
