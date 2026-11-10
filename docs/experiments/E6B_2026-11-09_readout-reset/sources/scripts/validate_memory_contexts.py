"""Exact instrumented BB8 observable comparison; no Monte Carlo/decoder run."""

import importlib.util
import argparse
import sys
import time
from pathlib import Path

import numpy as np
import stim
from scipy.linalg import polar

from pulse_calibration_worker import ROOT,load,save,sha
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.clifford_context import CliffordContext
from qldpc_study.channel_screen import pauli_weights
from qldpc_study.dynamics import logical_cnot


def bb8_circuit(basis,rounds):
    source=ROOT/'reference/bb8-baseline/source/qualify_bb8_toric_schedule.py'
    spec=importlib.util.spec_from_file_location('frozen_bb8_memory_context_source',source)
    module=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    code=module.BBCode({module.x:2,module.y:2},1+module.x,1+module.y)
    circuit=module.get_memory_experiment(code,basis=module.Pauli.X if basis=='x' else module.Pauli.Z,
        num_rounds=rounds,noise_model=module.SI1000NoiseModel(module.NOISE_P),syndrome_measurement_strategy=module.ToricBB8Schedule())
    if rounds==3:
        reference=ROOT/'reference/bb8-baseline/qualification'/('primary_circuit.stim' if basis=='x' else 'z_basis_circuit.stim')
        frozen=stim.Circuit.from_file(str(reference))
        assert str(circuit)==str(frozen),'Generated canonical BB8 baseline differs from frozen circuit'
        return frozen
    return stim.Circuit(str(circuit))


def dem_parity(dem,detectors=(),logicals=()):
    factor=1.0
    for instruction in dem.flattened():
        if instruction.type!='error':
            continue
        parity=0
        for target in instruction.targets_copy():
            if target.is_relative_detector_id() and target.val in detectors:
                parity^=1
            elif target.is_logical_observable_id() and target.val in logicals:
                parity^=1
        if parity:
            factor*=1-2*instruction.args_copy()[0]
    return factor


def validate_identity_context(context,circuit,error_map=None):
    rows=context.events(np.eye(16) if error_map is None else error_map,detector_count=len(context.detectors))
    dem=circuit.detector_error_model(decompose_errors=False)
    differences=[]
    for row in rows:
        event=row['event']
        if event.startswith('D'):
            indices=[int(piece[1:]) for piece in event.replace('_and_return','').split('_')]
            if len(indices)==1:
                expected=(1-dem_parity(dem,detectors=indices))/2
            else:
                a,b=indices
                expected=(1-dem_parity(dem,detectors=[a])-dem_parity(dem,detectors=[b])+dem_parity(dem,detectors=[a,b]))/4
            differences.append(abs(row['probability']-expected))
        elif event.startswith('L'):
            if event=='L0_or_L1_and_return':
                expected=(3-dem_parity(dem,logicals=[0])-dem_parity(dem,logicals=[1])-dem_parity(dem,logicals=[0,1]))/4
            else:
                index=int(event.split('_')[0][1:])
                expected=(1-dem_parity(dem,logicals=[index]))/2
            differences.append(abs(row['probability']-expected))
    maximum=max(differences,default=0)
    assert maximum<1e-10,maximum
    return maximum


def validate_pauli_ordering(context,circuit):
    errors=[]
    for letter,q in (('X',5),('Z',4)):
        changed=stim.Circuit()
        inserted=False
        for instruction in circuit.flattened():
            targets=[t.value for t in instruction.targets_copy()]
            pairs=list(zip(targets[::2],targets[1::2]))
            if not inserted and instruction.name=='CX' and (8,4) in pairs and (9,5) in pairs:
                changed.append(letter+'_ERROR',[q],1)
                inserted=True
            changed.append(instruction)
        label=[0]*4
        label[context.support.index(q)]='IXYZ'.index(letter)
        P=context.paulis[context.labels.index(tuple(label))]
        errors.append(validate_identity_context(context,changed,P))
    return max(errors)


def main():
    started=time.monotonic()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model-review',default='memory_model_review.json')
    parser.add_argument('--tag',default='')
    args=parser.parse_args()
    if Path(args.model_review).name!=args.model_review or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in args.tag):
        parser.error('Use a local model-review filename and a simple output tag')
    config=load(ROOT/'configs/e6_memory_loop.json')
    run=ROOT/'results/pulse_calibration'/config['run_id']
    selected=load(run/'selected_reference.json')
    memory=load(run/args.model_review)
    names=['scripts/validate_memory_contexts.py','src/qldpc_study/clifford_context.py','tests/test_clifford_context.py']
    save(run/(args.tag+'context_registration.json'),dict(sources={name:sha(ROOT/name) for name in names},
        physical_selection_sha256=sha(run/'selected_reference.json'),support=[8,4,9,5],insertion='Before first CX layer in round 1, containing 8->4 and 9->5',
        model_review=args.model_review,model_review_sha256=sha(run/args.model_review),
        contexts='Frozen SI1000 p=.001 BB8 X/Z memory, one/three syndrome rounds; one/three-fold local gate blocks with the same ideal target for odd folds',
        observables='All detector singles/pairs, two raw logical parity events and their union, JOINT with computational return, plus explicit erasure flag',
        qualification='Instrumented local-window response only. Leaked branch has no assigned hardware readout/reset outcome. These are not decoded failure probabilities or a complete G6/QEC injection.',
        implementation_audit='Initial direct Stim object equality rejected round-off differences despite identical canonical serialized circuits; canonical text is now checked and the exact frozen parsed three-round circuits are used. Identity detector/logical responses are independently checked against the Stim DEM.',
        tolerance=.001))
    for name in names:
        target=run/(args.tag+'context_sources')/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes())
    U=logical_cnot(4,2,3)@logical_cnot(4,0,1)
    result=[]
    for basis in ('x','z'):
        for rounds in (1,3):
            circuit=bb8_circuit(basis,rounds)
            context=CliffordContext(circuit)
            count=len(context.detectors)
            identity_error=validate_identity_context(context,circuit)
            ordering_error=validate_pauli_ordering(context,circuit)
            for arm,entry in selected.get('finest_results',selected['reference_results']).items():
                reference=load(run/entry)
                for fold in (1,3):
                    values=reference['best']['cycles'][fold-1]['map']
                    M=np.array(values['real'])+1j*np.array(values['imag'])
                    N=np.linalg.matrix_power(U,fold).conj().T@M
                    exact=context.events(N,count)
                    weights=pauli_weights(N)
                    twirled=context.events_with_response(lambda wires:context.expectation_pauli(weights,wires),count)
                    difference=max(abs(a['probability']-b['probability']) for a,b in zip(exact,twirled))
                    row=dict(memory_basis=basis,syndrome_rounds=rounds,gate_folds=fold,arm=arm,
                        exact=exact,Pauli=twirled,maximum_event_difference=difference,identity_vs_Stim_DEM_error=identity_error,
                        status='PASS' if difference<=.001 else 'FAIL',source_circuit=str(circuit),Pauli_ordering_vs_Stim_DEM_error=ordering_error)
                    Uerror,S=polar(N)
                    pU=pauli_weights(Uerror)
                    polar_rows=context.events_with_response(lambda wires:context.pauli_multiplier(pU,wires)*context.expectation(S,wires),count)
                    row['remove_coherence_keep_state_dependent_loss']=polar_rows
                    row['polar_model_maximum_event_difference']=max(abs(a['probability']-b['probability']) for a,b in zip(exact,polar_rows))
                    first=reference['best']['cycles'][0]['map']
                    first=np.array(first['real'])+1j*np.array(first['imag'])
                    stationary=np.linalg.matrix_power(U,fold).conj().T@np.linalg.matrix_power(first,fold)
                    stationary_rows=context.events(stationary,count)
                    row['absorbing_stationary_map_maximum_event_difference']=max(abs(a['probability']-b['probability']) for a,b in zip(exact,stationary_rows))
                    if arm in memory.get('selected',{}):
                        model=load(run/memory['selected'][arm])
                        predicted=model['best']['cycles'][fold-1]['map']
                        predicted=np.array(predicted['real'])+1j*np.array(predicted['imag'])
                        model_rows=context.events(np.linalg.matrix_power(U,fold).conj().T@predicted,count)
                        row['quantum_memory_model']=model_rows
                        row['memory_model_maximum_event_difference']=max(abs(a['probability']-b['probability']) for a,b in zip(exact,model_rows))
                    result.append(row)
    for row in result:
        other=next(item for item in result if item['memory_basis']==row['memory_basis'] and item['syndrome_rounds']==row['syndrome_rounds'] and item['gate_folds']==row['gate_folds'] and item['arm']!=row['arm'])
        contrasts=np.array([abs(a['probability']-b['probability']) for a,b in zip(row['exact'],other['exact'])])
        resolved=contrasts>.0004
        row['resolved_contrast_events']=int(resolved.sum())
        for name,key in (('Pauli','Pauli'),('memory_model','quantum_memory_model'),('polar_loss','remove_coherence_keep_state_dependent_loss')):
            if key in row:
                errors=np.array([abs(a['probability']-b['probability']) for a,b in zip(row['exact'],row[key])])
                row[name+'_relative_contrast_failures']=int((resolved & (errors>.2*contrasts)).sum())
                if key in other:
                    actual=np.array([a['probability']-b['probability'] for a,b in zip(row['exact'],other['exact'])])
                    predicted=np.array([a['probability']-b['probability'] for a,b in zip(row[key],other[key])])
                    difference=abs(actual-predicted)
                    row[name+'_maximum_contrast_error']=float(difference.max())
                    row[name+'_contrast_prediction_failures']=int((resolved & (difference>.2*contrasts)).sum())
    save(run/(args.tag+'bb8_context_review.json'),dict(contexts=result,
        status='PASS_SCOPED_INSTRUMENTED_EVENTS' if all(r['status']=='PASS' and r['Pauli_relative_contrast_failures']==0 and r['Pauli_contrast_prediction_failures']==0 for r in result) else 'PAULI_CONTEXT_FAILURE',
        memory_model_context_status='PASS_SCOPED_EVENTS' if all(r.get('memory_model_maximum_event_difference',1) <=.001 and r.get('memory_model_relative_contrast_failures',1)==0 and r.get('memory_model_contrast_prediction_failures',1)==0 for r in result) and selected['status']=='PASS' else 'NOT VALIDATED',
        polar_loss_context_status='PASS_SCOPED_EVENTS' if all(r['polar_model_maximum_event_difference']<=.001 and r['polar_loss_relative_contrast_failures']==0 and r['polar_loss_contrast_prediction_failures']==0 for r in result) else 'FAIL',
        G6='NOT AUTOMATICALLY PASSED: success-branch instrumented observables, one nominal motif, explicit leakage readout/reset limitation',QEC='NO MONTE CARLO OR DECODER EXPERIMENT',wall_seconds=time.monotonic()-started))
    print([(row['memory_basis'],row['syndrome_rounds'],row['gate_folds'],row['arm'],row['maximum_event_difference']) for row in result])


if __name__=='__main__':
    main()
