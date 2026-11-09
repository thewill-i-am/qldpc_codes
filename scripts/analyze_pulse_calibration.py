"""Saved-map local-frame and basis diagnosis; no pulse propagation or EM solve."""

import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import sys
import time

import numpy as np
from scipy.optimize import minimize

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.dynamics import logical_cnot,map_metrics,map_difference
from qldpc_study.pulse_calibration import spectator_diagnostics
from pulse_calibration_worker import load,save,sha,model
from pulse_pool_optimized import inventory


def M(row):
    return np.array(row['map']['real'])+1j*np.array(row['map']['imag'])


def main():
    started=time.monotonic()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id',required=True)
    args=parser.parse_args()
    run=ROOT/'results/pulse_calibration'/args.run_id
    registration=load(run/'registration.json')
    plan=registration['plan']
    full=load(run/'full_review.json')
    target=logical_cnot(4,2,3)@logical_cnot(4,0,1)
    bits=np.array(list(__import__('itertools').product(range(2),repeat=4)))
    history=[]
    reference=M(full['final']['full'])
    def objective(angles):
        corrected=np.exp(-1j*(bits@angles))[:,None]*reference
        metrics=map_metrics(corrected,target)
        history.append(dict(angles_rad=list(map(float,angles)),average_target_overlap=metrics['average_target_overlap']))
        return 1-metrics['average_target_overlap']
    objective(np.zeros(4))
    fit=minimize(objective,np.zeros(4),method='Powell',bounds=[[-np.pi,np.pi]]*4,
        options=dict(maxfev=120,xtol=1e-7,ftol=1e-11))
    selected=max(history,key=lambda row:row['average_target_overlap'])['angles_rad']
    phase=np.exp(-1j*(bits@np.array(selected)))[:,None]
    corrected={}
    for arm,row in full['final'].items():
        matrix=phase*M(row)
        corrected[arm]=dict(before=row['metrics'],after_common_postsequence_phase_compensation=map_metrics(matrix,target),
            spectators=spectator_diagnostics(matrix,target,plan['intended_pairs']))
    before=map_difference(M(full['final']['no_parasitic']),M(full['final']['full']))
    after=map_difference(phase*M(full['final']['no_parasitic']),phase*M(full['final']['full']))
    assert abs(before['global_phase_aligned_operator_norm']-after['global_phase_aligned_operator_norm'])<1e-12
    for arm in corrected:
        for name in ('average_final_leakage','worst_final_leakage'):
            assert abs(corrected[arm]['before'][name]-corrected[arm]['after_common_postsequence_phase_compensation'][name])<1e-12
    save(run/'common_phase_review.json',dict(at=datetime.now(timezone.utc).isoformat(),
        scope='One common final local reference-phase compensation, fitted ONLY to the full-arm saved map and applied identically to both arms. No new propagation. Not an independent held-out validation.',
        source_full_review_sha256=sha(run/'full_review.json'),angles_rad=selected,
        optimizer_success=bool(fit.success),optimizer_message=str(fit.message),trials=history,
        arms=corrected,unchanged_full_vs_control_operator_norm=after['global_phase_aligned_operator_norm'],
        phase_policy='Final output frame change only; same reference embedding, physical states and leakage. Numerical time-difference operator norms invariant under this shared left unitary.'))
    # Basis diagnosis uses saved W and new STATIC eigenvectors only. It does not
    # repropagate the no-parasitic arm in a different basis or replace its metric.
    control=model(plan,9,22,arm='no_parasitic')
    V_control=control.computational_embedding()['embedding']
    sources=[]
    for name in ('FULL_00_sequential_memory_confirmation.json','FULL_01_shared_control_arms_and_time_confirmation.json'):
        sources+=load(run/'iterations'/name)['results']
    basis={}
    for entry in sources:
        if entry['job']['numerics']['dt']!=.0125:
            continue
        row=entry['best']
        directory=(run/entry['result_path']).parent
        archive=directory/row['evolution_file']
        assert sha(archive)==row['evolution_sha256']
        with np.load(archive) as arrays:
            V=arrays['idle_embedding']
            W=arrays['final_isometry']
            initial=V_control.conj().T@V
            alternative=V_control.conj().T@W
            population=(abs(W)**2).sum(axis=1).reshape((9,)*4)/16
            nodes=[]
            for i in range(4):
                marginal=population.sum(axis=tuple(j for j in range(4) if j!=i))
                nodes.append(dict(node=plan['node_order'][i],isolated_idle_level_probabilities=marginal.tolist(),
                    probability_level_ge2=float(marginal[2:].sum()),
                    qualification='Population in fixed isolated idle eigenlevels, NOT the primary dressed-computational leakage definition'))
            basis[row['parameters']['arm']]=dict(
                initial_full_embedding_outside_control_comp_average=float(1-np.linalg.norm(initial,'fro')**2/16),
                initial_full_embedding_outside_control_comp_worst=float(1-np.linalg.eigvalsh(initial.conj().T@initial).min()),
                final_population_outside_control_comp_average=float(1-np.linalg.norm(alternative,'fro')**2/16),
                primary_full_embedding_final_leakage=row['metrics']['average_final_leakage'],node_populations=nodes)
    save(run/'basis_diagnosis.json',dict(at=datetime.now(timezone.utc).isoformat(),arms=basis,
        scope='Alternative STATIC subspace/population diagnosis of saved evolution only; primary comparison still uses the same full-arm idle dressed embedding in both arms. No natural-control-basis repropagation or new PASS is claimed.',
        interpretation='Removing interaction coefficients while preserving the full-arm dressed embedding can itself introduce preparation/readout mismatch relative to the control Hamiltonian eigenbasis. This must not be conflated with an independently matched-marginal noise channel or a proof of a physical fidelity floor.'))
    size,jobs=inventory(run)
    events=[load(path) for path in sorted((run/'phase_events').glob('*/completed.json'))]
    single=load(run/'single_selection_refined.json')
    cz=load(run/'cz_selection.json')
    reached=all(row['after_common_postsequence_phase_compensation']['average_target_overlap']>=.99 and
        row['after_common_postsequence_phase_compensation']['average_final_leakage']<=.001 and
        row['after_common_postsequence_phase_compensation']['worst_final_leakage']<=.001 for row in corrected.values())
    reason='REGISTERED_WORKER_JOB_CEILING' if jobs>=plan['limits']['maximum_jobs'] else 'REGISTERED_CALIBRATION_SET_COMPLETED_WITH_REMAINING_LIMITATIONS'
    closure=dict(status='SUBSTANTIAL_IMPROVEMENT_WITH_REMAINING_FAILURES',termination_reason=reason,
        defined_worker_jobs=jobs,worker_job_ceiling=plan['limits']['maximum_jobs'],
        active_phase_seconds=sum(row['wall_seconds'] for row in events),wall_ceiling_seconds=plan['limits']['campaign_wall_seconds'],
        saved_map_analysis_seconds=time.monotonic()-started,
        raw_output_MiB=size/1024**2,output_ceiling_MiB=plan['limits']['disk_MiB'],
        single_qubit_aspirations=single['all_aspirations'],single_qubit_numerical_checks=single['all_numerical_checks_pass'],
        CZ_aspirations=cz['all_aspirations'],CZ_numerical_checks=cz['all_numerical_checks_pass'],
        full_sequence_aspirations_after_common_phase_fit=reached,
        full_time_step_status={arm:row['status'] for arm,row in full['time_step_checks'].items()},
        full_isometry_guard=full['isometry_guard'],full_retained_level_confirmation=full['full_retained_level_confirmation'],
        no_new_EM=True,accepted_physics_unchanged=True,old_G5_and_old_results='UNCHANGED',
        hardware_validation='NOT ESTABLISHED',matched_marginal_channel='NOT IMPLEMENTED',QEC='NOT RUN',
        stopping_note='No additional jobs or implicit resource extension. Wall-time/memory budget was not exhausted and the data do NOT prove that further control improvement is impossible.')
    save(run/'closure.json',closure)
    print(json.dumps(dict(closure=closure,common_phase_angles=selected,final_metrics={arm:row['after_common_postsequence_phase_compensation'] for arm,row in corrected.items()},basis=basis),indent=2))


if __name__=='__main__':
    main()
