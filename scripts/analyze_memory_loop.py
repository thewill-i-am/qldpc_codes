"""Saved-map temporal-memory tests and selected-control reduction diagnostics."""

import sys
import time
import numpy as np
from pulse_calibration_worker import ROOT,load,save,sha
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.reduction_diagnostics import input_ensemble,decompose_reduction
from qldpc_study.channel_screen import product,flagged_choi
from qldpc_study.dynamics import logical_cnot,map_difference


def M(values):
    return np.array(values['real'])+1j*np.array(values['imag'])


def probabilities(matrix):
    psi,_=input_ensemble(4)
    W=matrix@psi
    H=product([np.array([[1,1],[1,-1]])/np.sqrt(2)]*4)
    loss=1-np.sum(abs(W)**2,axis=0)
    return np.concatenate([np.vstack([abs(T@W)**2,loss]).T for T in (np.eye(16),H)],axis=0)


def main():
    started=time.monotonic()
    config=load(ROOT/'configs/e6_memory_loop.json')
    run=ROOT/'results/pulse_calibration'/config['run_id']
    selected=load(run/'selected_reference.json')
    models=load(run/'memory_model_review.json')
    names=['scripts/analyze_memory_loop.py','src/qldpc_study/reduction_diagnostics.py']
    save(run/'temporal_analysis_registration.json',dict(sources={name:sha(ROOT/name) for name in names},
        selection_sha256=sha(run/'selected_reference.json'),policy='Compare operational M1^k, never error-map N1^k, with continuous physical evolution; report clock/frame and leakage-memory confounding explicitly'))
    U=logical_cnot(4,2,3)@logical_cnot(4,0,1)
    result={}
    for arm,path in selected.get('finest_results',selected['reference_results']).items():
        row=load(run/path)
        first=M(row['best']['cycles'][0]['map'])
        entries=[]
        previous=None
        previous_Q=None
        previous_model=None
        for cycle in row['best']['cycles']:
            k=cycle['cycle']
            actual=M(cycle['map'])
            target=np.linalg.matrix_power(U,k)
            stationary=np.linalg.matrix_power(first,k)
            difference=map_difference(actual,stationary)
            exact_probs=probabilities(target.conj().T@actual)
            approximate=probabilities(target.conj().T@stationary)
            item=dict(cycle=k,metrics=cycle['metrics'],stationary_map_difference=difference,
                stationary_maximum_outcome_difference=float(abs(exact_probs-approximate).max()),
                stationary_status='PASS' if abs(exact_probs-approximate).max()<=.001 else 'FAIL')
            if previous is not None:
                item['net_average_population_return']=previous['metrics']['average_final_leakage']-cycle['metrics']['average_final_leakage']
            Q=np.eye(16)-actual.conj().T@actual
            if previous_Q is not None:
                values,vectors=np.linalg.eigh(previous_Q-Q)
                item['maximum_input_population_return']=float(values[-1])
                item['resolved_return_witness']=bool(values[-1]>.0004)
                item['return_witness_real']=vectors[:,-1].real.tolist()
                item['return_witness_imag']=vectors[:,-1].imag.tolist()
                item['return_interpretation']='Positive resolved return contradicts any absorbing trace-nonincreasing computational-only step model: such survival probabilities cannot increase for the same initial input'
            _,choi=flagged_choi(target.conj().T@actual)
            item['reference_instrument_checks']=choi
            if arm in models.get('selected',{}):
                prediction=load(run/models['selected'][arm])['best']['cycles'][k-1]
                predicted_probs=probabilities(target.conj().T@M(prediction['map']))
                item['memory_model_maximum_outcome_difference']=float(abs(exact_probs-predicted_probs).max())
                item['memory_model_status']='PASS' if abs(exact_probs-predicted_probs).max()<=.001 else 'FAIL'
                current_model=M(prediction['map'])
                if previous_model is not None:
                    witness=np.array(item['return_witness_real'])+1j*np.array(item['return_witness_imag'])
                    returned=float(np.linalg.norm(current_model@witness)**2-np.linalg.norm(previous_model@witness)**2)
                    item['memory_model_return_on_reference_witness']=returned
                    item['memory_model_return_difference']=abs(returned-item['maximum_input_population_return'])
                previous_model=current_model
            entries.append(item)
            previous=cycle
            previous_Q=Q
        result[arm]=dict(cycles=entries,selected_one_pass_decomposition=decompose_reduction(U.conj().T@first))
    save(run/'temporal_memory_review.json',dict(arms=result,wall_seconds=time.monotonic()-started,
        qualification='A stationary-map failure can include absolute-clock/frame dependence and discarded leakage feedback; do not uniquely attribute it to leakage without a time-congruent projection control. Positive net return is a physical computational-population recovery, not a state renormalization.'))
    print({arm:[(c['cycle'],c['stationary_maximum_outcome_difference'],c.get('memory_model_maximum_outcome_difference')) for c in data['cycles']] for arm,data in result.items()})


if __name__=='__main__':
    main()
