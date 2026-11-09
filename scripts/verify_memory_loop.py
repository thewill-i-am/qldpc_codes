"""Read-only compact/raw consistency, temporal witnesses and BB8 response audit."""

import json
import re
import sys
import numpy as np

from pulse_calibration_worker import ROOT,load,sha,canonical
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.dynamics import map_difference,logical_cnot
from qldpc_study.channel_screen import pauli_weights
from qldpc_study.clifford_context import CliffordContext


def M(values):
    return np.array(values['real'])+1j*np.array(values['imag'])


def main():
    config=load(ROOT/'configs/e6_memory_loop.json')
    run=ROOT/'results/pulse_calibration'/config['run_id']
    record=ROOT/'docs/experiments'/config['run_id']
    files=load(record/'EXPORT_MANIFEST.json')['files']
    for name,digest in files.items():
        assert sha(record/name)==digest,name
    raw=load(record/'raw_inventory.json')
    for name,digest in raw.items():
        assert sha(run/name)==digest,name
    registration=load(run/'registration.json')
    for name,digest in {**registration['input_hashes'],**registration['plan']['kernel_hashes']}.items():
        assert sha(ROOT/name)==digest,name
    for definition in (run/'jobs').glob('*/definition.json'):
        directory=definition.parent
        if (directory/'result_digest.json').exists():
            assert sha(directory/'result.json')==load(directory/'result_digest.json')['sha256']
    portable=load(record/'portable_memory_models.json')
    memory=load(record/'memory_model_review.json')
    for arm,entry in portable.items():
        assert sha(record/entry['file'])==entry['sha256']
        row=load(run/memory['selected'][arm])
        source=(run/memory['selected'][arm]).parent/row['best']['model_file']
        with np.load(record/entry['file']) as bundle,np.load(source) as physical:
            for key in bundle.files:
                assert np.array_equal(bundle[key],physical[key]),key
            initial=bundle['input_coefficients']
            assert np.linalg.norm(initial.conj().T@initial-np.eye(16),2)<1e-10
    numerical=load(record/'repetition_review.json')
    def rows(name):
        return [load(run/entry['result_path']) for entry in load(run/name)['results']]
    fine=rows('10_continuous_basis.json')
    finer=rows('11_continuous_time.json')
    count=0
    for expected in numerical['checks']:
        group=[row for row in fine if row['job']['arm']==expected['arm']]
        a=group[0]
        b=group[1] if expected['category']=='basis' else next(row for row in finer if row['job']['arm']==expected['arm'])
        index=expected['cycle']-1
        x,y=a['best']['cycles'][index],b['best']['cycles'][index]
        actual=map_difference(M(x['map']),M(y['map']))
        assert abs(actual['global_phase_aligned_operator_norm']-expected['global_phase_aligned_operator_norm'])<1e-12
        assert abs(abs(x['metrics']['average_final_leakage']-y['metrics']['average_final_leakage'])-expected['average_leakage_difference'])<1e-12
        assert abs(abs(x['metrics']['worst_final_leakage']-y['metrics']['worst_final_leakage'])-expected['worst_leakage_difference'])<1e-12
        count+=1
    temporal=load(record/'temporal_memory_review.json')
    selected=load(record/'selected_reference.json')
    witnesses=0
    for arm,entry in selected['finest_results'].items():
        physical=load(run/entry)
        for row in temporal['arms'][arm]['cycles'][1:]:
            psi=np.array(row['return_witness_real'])+1j*np.array(row['return_witness_imag'])
            assert abs(np.linalg.norm(psi)-1)<1e-12
            k=row['cycle']
            before=M(physical['best']['cycles'][k-2]['map'])
            after=M(physical['best']['cycles'][k-1]['map'])
            measured=float(np.linalg.norm(after@psi)**2-np.linalg.norm(before@psi)**2)
            assert abs(measured-row['maximum_input_population_return'])<1e-12
            witnesses+=1
    contexts=load(record/'bb8_context_review.json')
    import stim
    case=next(row for row in contexts['contexts'] if row['memory_basis']=='x' and row['syndrome_rounds']==3 and row['gate_folds']==3 and row['arm']=='full')
    context=CliffordContext(stim.Circuit(case['source_circuit']))
    physical=load(run/selected['finest_results']['full'])
    U=logical_cnot(4,2,3)@logical_cnot(4,0,1)
    N=np.linalg.matrix_power(U,3).conj().T@M(physical['best']['cycles'][2]['map'])
    exact=context.events(N,len(context.detectors))
    weights=pauli_weights(N)
    reduced=context.events_with_response(lambda wires:context.expectation_pauli(weights,wires),len(context.detectors))
    for actual,expected in zip(exact,case['exact']):
        assert actual['event']==expected['event'] and abs(actual['probability']-expected['probability'])<1e-12
    difference=max(abs(a['probability']-b['probability']) for a,b in zip(exact,reduced))
    assert abs(difference-case['maximum_event_difference'])<1e-12
    links=0
    for path in (record/'note.md',ROOT/'docs/reviews/NAVNIL_ML_SC_2026-11-09/README.md'):
        if path.exists():
            for link in re.findall(r'\]\(([^)]+)\)',path.read_text()):
                assert (path.parent/link).resolve().exists(),(str(path),link)
                links+=1
    closure=load(record/'closure.json')
    assert closure['worker_jobs']<=config['limits']['maximum_jobs']
    assert closure['active_limit_status']=='WITHIN_LIMIT'
    print(json.dumps(dict(status='PASS',scope='Evidence and selected response checks, not unconditional hardware/QEC validation',
        compact_files=len(files),raw_files=len(raw),repeated_comparisons_recomputed=count,
        population_return_witnesses_recomputed=witnesses,exact_BB8_context_recomputed=True,report_links_verified=links,
        portable_operator_bundles_verified=len(portable),
        scientific_statuses=dict(reference=numerical['status'],memory=closure['memory_model'],context=closure['memory_context'])),indent=2))


if __name__=='__main__':
    main()
