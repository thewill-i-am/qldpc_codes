"""Exact saved-state boundary-hypothesis comparisons, no Hamiltonian evolution."""

import csv
import itertools
import os
from pathlib import Path
import resource
import sys
import time

from pulse_calibration_worker import ROOT,load,save,sha


def run_boundary(payload):
    sys.path.insert(0,str(ROOT/'src'))
    import numpy as np
    from qldpc_study.boundary_channels import (readout_effects,effect_probabilities,reduced_product_effects,
        reset_data_density_for_states,trace_distances,partial_reset_columns,low_rank_trace_distance,reset_closure,lift_levels,lift_data_density)
    from qldpc_study.reduction_diagnostics import input_ensemble
    from qldpc_study.dynamics import logical_cnot
    plan=payload['plan']
    job=payload['job']
    for name,digest in plan['source_hashes'].items():
        assert sha(ROOT/name)==digest,name
    directory=Path(payload['directory'])
    attempts=directory/'attempts'
    attempts.mkdir(exist_ok=True)
    attempt=attempts/f'{len(list(attempts.iterdir()))+1:04d}'
    attempt.mkdir()
    started=time.monotonic()
    save(attempt/'started.json',dict(job=job,pid=os.getpid()))
    try:
        reference_path=ROOT/job['reference_result']
        candidate_path=ROOT/job['candidate_result']
        assert sha(reference_path)==job['reference_sha256'] and sha(candidate_path)==job['candidate_sha256']
        reference=load(reference_path)
        candidate=load(candidate_path)
        index=job['folds']-1
        archived=reference['best']['archives'][index]
        file=reference_path.parent/archived['file']
        assert sha(file)==archived['sha256']
        with np.load(file) as data:
            W=data['states']
            V=data['embedding']
            M=data['computational_map']
        numerical_references={}
        for name in ('time','basis'):
            path=ROOT/job[name+'_result']
            assert sha(path)==job[name+'_sha256']
            recorded=load(path)
            item=recorded['best']['archives'][index]
            assert sha(path.parent/item['file'])==item['sha256']
            with np.load(path.parent/item['file']) as data:
                numerical_references[name]=dict(W=data['states'],V=data['embedding'],M=data['computational_map'],levels=recorded['job']['numerics']['levels'])
        model_file=candidate_path.parent/candidate['best']['model_file']
        assert sha(model_file)==candidate['best']['model_sha256']
        with np.load(model_file) as data:
            basis=data['basis']
            predicted=basis@data['cycle_coefficients'][index]
            model_map=data['cycle_maps'][index]
        psi,labels=input_ensemble(4)
        relevant=np.array([label.split('|')[0]=='+' and label.split('|')[2]=='+' for label in labels])
        U=np.linalg.matrix_power(logical_cnot(4,2,3)@logical_cnot(4,0,1),job['folds'])
        bits=np.array(list(itertools.product(range(2),repeat=4)))
        readouts=[]
        rows=[]
        effects_to_store={}
        for family in plan['config']['readout']['families']:
            for measurement_basis in ('Z','X'):
                for assignment,p in plan['config']['readout']['leaked_bit_assignments'].items():
                    exact=readout_effects(W,V,M,9,measurement_basis,p,family)
                    approximate=readout_effects(predicted,V,model_map,9,measurement_basis,p,family)
                    normalization=max(np.linalg.norm(exact.sum(axis=0)-np.eye(16),2),np.linalg.norm(approximate.sum(axis=0)-np.eye(16),2))
                    assert normalization<=plan['config']['acceptance']['numerical_guard']
                    a,b=effect_probabilities(exact,psi),effect_probabilities(approximate,psi)
                    error=abs(a-b)
                    state,outcome=np.unravel_index(np.argmax(error),error.shape)
                    N=U.conj().T@M
                    coarse=numerical_references['time']
                    higher=numerical_references['basis']
                    coarse_effect=readout_effects(coarse['W'],coarse['V'],coarse['M'],9,measurement_basis,p,family)
                    higher_effect=readout_effects(higher['W'],higher['V'],higher['M'],11,measurement_basis,p,family)
                    time_difference=max(float(np.linalg.norm(x-y,2)) for x,y in zip(exact,coarse_effect))
                    basis_difference=max(float(np.linalg.norm(x-y,2)) for x,y in zip(coarse_effect,higher_effect))
                    relative_effects=readout_effects(W,V,N,9,measurement_basis,p,family)
                    independent,control=reduced_product_effects(relative_effects)
                    _,recomputed=reduced_product_effects(independent)
                    convention_error=max(np.max(abs(np.array(control['local_effects_real'])-np.array(recomputed['local_effects_real']))),
                        np.max(abs(np.array(control['local_effects_imag'])-np.array(recomputed['local_effects_imag']))))
                    assert convention_error<=plan['config']['acceptance']['numerical_guard']
                    r,s=effect_probabilities(relative_effects,psi),effect_probabilities(independent,psi)
                    marginal_error=abs(r@bits-s@bits)
                    context_controls=[]
                    for context,preparations in plan['prefix_preparations'].items():
                        states=[np.array(a['real'])+1j*np.array(a['imag']) for a in preparations]
                        context_effects,context_diagnosis=reduced_product_effects(relative_effects,states)
                        rho=states[0]
                        for state_matrix in states[1:]:
                            rho=np.kron(rho,state_matrix)
                        actual_context=np.einsum('oij,ji->o',relative_effects,rho).real
                        product_context=np.einsum('oij,ji->o',context_effects,rho).real
                        defect=float(np.max(abs(actual_context@bits-product_context@bits)))
                        context_controls.append(dict(context=context,operational_marginal_defect=defect,
                            probability_normalization_defect=float(abs(product_context.sum()-1)),
                            joint_distribution_total_variation=float(.5*abs(actual_context-product_context).sum()),
                            status='PASS' if defect<=1e-9 else 'FAIL'))
                    readouts.append(dict(family=family,basis=measurement_basis,leak_assignment=assignment,
                        maximum_probability_error=float(error.max()),maximum_relevant_error=float(error[relevant].max()),
                        maximum_total_variation=float(.5*error.sum(axis=1).max()),witness_input=labels[state],witness_outcome=int(outcome),
                        normalization_defect=float(normalization),absolute_status='PASS' if error.max()<=.001 else 'FAIL',
                        reference_time_effect_difference=time_difference,reference_basis_effect_difference=basis_difference,
                        reference_status='PASS' if max(time_difference,basis_difference)<=.0002 else 'FAIL',
                        product_Choi_convention='PASS',product_Choi_marginal_defect=float(convention_error),product_operational_marginal_error=float(marginal_error.max()),
                        product_operational_status='PASS' if marginal_error.max()<=.001 else 'FAIL',**control))
                    readouts[-1]['fixed_context_product_controls']=context_controls
                    key=f'{family}_{measurement_basis}_{assignment}'
                    effects_to_store['reference__'+key]=exact
                    effects_to_store['model__'+key]=approximate
                    effects_to_store['errorframe_reference__'+key]=relative_effects
                    effects_to_store['errorframe_product__'+key]=independent
                    for label,maximum in zip(labels,error.max(axis=1)):
                        rows.append(dict(hypothesis=key,input=label,maximum_probability_error=float(maximum)))
                    save(attempt/f'readout_{len(readouts):02d}.json',readouts[-1])
        np.savez_compressed(attempt/'readout_effects.npz',**effects_to_store)
        resets=[]
        reset_details=[]
        ref_images=partial_reset_columns(W,9)
        model_images=partial_reset_columns(predicted,9)
        coarse_W=numerical_references['time']['W']
        higher_W=numerical_references['basis']['W']
        coarse_images=partial_reset_columns(coarse_W,9)
        padded_images=partial_reset_columns(lift_levels(coarse_W,9,11),11)
        higher_images=partial_reset_columns(higher_W,11)
        self_error=0.0
        for family in plan['config']['reset']['families']:
            escape,closure=reset_closure(W,basis,9,family)
            distances=[]
            time_distances=[]
            basis_distances=[]
            for low in range(0,len(labels),32):
                inputs=psi[:,low:low+32]
                if family=='all_levels_to_ground':
                    left=reset_data_density_for_states(W,9,inputs)
                    right=reset_data_density_for_states(predicted,9,inputs)
                    values=trace_distances(left,right)
                    coarse_rho=reset_data_density_for_states(coarse_W,9,inputs)
                    higher_rho=reset_data_density_for_states(higher_W,11,inputs)
                    time_values=trace_distances(left,coarse_rho)
                    basis_values=trace_distances(lift_data_density(coarse_rho,9,11),higher_rho)
                else:
                    left=np.einsum('gdi,is->sgd',ref_images,inputs,optimize=True)
                    right=np.einsum('gdi,is->sgd',model_images,inputs,optimize=True)
                    values=np.array([low_rank_trace_distance(a.T,b.T) for a,b in zip(left,right)])
                    coarse=np.einsum('gdi,is->sgd',coarse_images,inputs,optimize=True)
                    padded=np.einsum('gdi,is->sgd',padded_images,inputs,optimize=True)
                    higher=np.einsum('gdi,is->sgd',higher_images,inputs,optimize=True)
                    time_values=np.array([low_rank_trace_distance(a.T,b.T) for a,b in zip(left,coarse)])
                    basis_values=np.array([low_rank_trace_distance(a.T,b.T) for a,b in zip(padded,higher)])
                    if low==0:
                        self_error=max(low_rank_trace_distance(a.T,a.T) for a in left[:2])
                        assert self_error<1e-9
                distances.extend(map(float,values))
                time_distances.extend(map(float,time_values))
                basis_distances.extend(map(float,basis_values))
            distances=np.array(distances)
            resets.append(dict(family=family,maximum_trace_distance=float(distances.max()),maximum_relevant_trace_distance=float(distances[relevant].max()),
                witness_input=labels[int(np.argmax(distances))],status='PASS' if distances.max()<=.001 else 'FAIL',
                reference_time_trace_distance=max(time_distances),reference_basis_trace_distance=max(basis_distances),
                reference_status='PASS' if max(time_distances+basis_distances)<=.0002 else 'FAIL',
                reset_closure_status='PASS' if closure['worst_escape_probability']<=4e-8 else 'FAIL',**closure))
            for label,value in zip(labels,distances):
                reset_details.append(dict(family=family,input=label,trace_distance=float(value)))
            save(attempt/f'reset_{len(resets):02d}.json',resets[-1])
        for name,data in (('readout_inputs.csv',rows),('reset_inputs.csv',reset_details)):
            with (attempt/name).open('x',newline='') as stream:
                writer=csv.DictWriter(stream,fieldnames=list(data[0]))
                writer.writeheader()
                writer.writerows(data)
        best=dict(readouts=readouts,resets=resets,metrics=dict(maximum_readout_error=max(row['maximum_probability_error'] for row in readouts)),
            isometry_defect=float(np.linalg.norm(W.conj().T@W-np.eye(16),2)),effects_file=str((attempt/'readout_effects.npz').relative_to(directory)),
            effects_sha256=sha(attempt/'readout_effects.npz'),self_trace_distance_error=self_error,
            scope='Explicit theoretical readout/reset hypotheses, not hardware calibration or general G6 approval')
        result=dict(status='PASS',job=job,best=best,source_signature=payload['source_signature'],pid=os.getpid(),history=[],cache_hits=0,
            worker_wall_seconds=time.monotonic()-started,worker_peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    except Exception as exc:
        import traceback
        (attempt/'traceback.txt').write_text(traceback.format_exc())
        result=dict(status='FAIL',job=job,error=f'{type(exc).__name__}: {exc}',source_signature=payload['source_signature'],pid=os.getpid(),history=[],worker_wall_seconds=time.monotonic()-started)
    save(attempt/'result.json',result)
    if result['status']=='PASS':
        save(directory/'result.json',result)
        save(directory/'result_digest.json',dict(sha256=sha(directory/'result.json')))
    return result
