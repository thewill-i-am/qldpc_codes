"""Retain total-budget selection; additionally enforce the configured input target."""

from pathlib import Path
import sys
import time
import numpy as np
from pulse_calibration_worker import ROOT,load,save,sha
sys.path.insert(0,str(ROOT/'src'))
from verify_e6_reset_transfer_8h import independent
from run_e6_reset_transfer import first_states
from qldpc_study.reset_instruments import data_kraus
from qldpc_study.reset_transfer import composed_effects,lift_data_columns
from qldpc_study.transfer_analysis_contractions import quantum_output
import analyze_e6_reset_transfer as analysis


def main():
    started=time.monotonic()
    run=ROOT/'results/e6'/load(ROOT/'configs/e6_reset_transfer_recovery.json')['run_id']
    record=ROOT/'docs/experiments'/run.name
    registration=load(record/'registration.json')
    config=registration['plan']['config']
    review=load(record/'review.json')
    assert review['status']=='PASS_DECLARED_TWO_BLOCK_TRANSFER'
    assert not (record/'domain_budget_review.json').exists()
    original=review['selected']
    threshold=config['model_input_bound']
    valid=[t for t in review['trials'] if t['absolute_status']==t['contrast_status']=='PASS' and all(a['input_bound']<=threshold for a in t['arms'].values())]
    assert valid
    chosen=min(valid,key=lambda r:(r['rank'],r['cutoff']))
    save(record/'domain_budget_registration.json',dict(source_sha256=sha(Path(__file__)),
        original_review_sha256=sha(record/'review.json'),campaign_registration_sha256=sha(record/'registration.json'),
        configured_input_bound=threshold,
        policy='Preserve the original predeclared aggregate-budget prefix selection. Additionally require the configured initial model-input target for the delivery-recommended representation; no tolerance relaxation, trajectory or physical-hypothesis change.'))
    (record/'domain_budget_audit_source.py').write_bytes(Path(__file__).read_bytes())
    with np.load(record/'reachable_data_basis.npz') as data:
        Q=data['basis']
    inputs,_=analysis.input_ensemble(4)
    probes=analysis.probes()
    analysis.quantum_output=quantum_output
    library={}
    direct=[]
    probabilities={}
    references={}
    for arm in ('full','no_parasitic'):
        case=next(c for c in review['cases'] if c['job']['arm']==arm and c['job']['role']==review['reference_role'])
        job=case['job']
        result=load(run/case['result_path'])
        file=(run/case['result_path']).parent/result['best']['archive']
        assert sha(file)==result['best']['sha256']
        with np.load(file) as data:
            W=data['states']
        n=job['levels']
        basis=Q[:,:registration['plan']['reference_rank']]
        if n!=9:
            basis=lift_data_columns(basis,9,n)
        K1=data_kraus(first_states(job),n,'X')
        reference=composed_effects(K1,basis,W,n)
        model=composed_effects(K1,basis,W,n,chosen['rank'],chosen['cutoff'])
        check=analysis.compare(reference,model,n,n,inputs,probes)
        assert check['maximum_quantum_record_distance']<=chosen['arms'][arm]['comparison_bound']+2e-9
        direct.append(dict(arm=arm,**check))
        arrays,bound=independent(case,run,Q,chosen['rank'],chosen['cutoff'])
        assert abs(bound-model['checks']['total_bound'])<2e-9
        for key in arrays:
            assert np.max(abs(arrays[key]-model[key]))<2e-9,key
        assert min(np.linalg.eigvalsh(e).min() for e in arrays['first_lost'])>=-1e-9
        assert min(np.linalg.eigvalsh(e).min() for e in arrays['second_lost'].reshape(16,16,16))>=-1e-9
        assert np.linalg.norm(arrays['joint'].sum(axis=(0,1))+arrays['first_lost'].sum(axis=0)-np.eye(16),2)<1e-9
        path=record/f'domain_budget_instrument_{arm}.npz'
        assert not path.exists()
        np.savez_compressed(path,**arrays)
        library[arm]=dict(file=path.name,sha256=sha(path),input_rank=chosen['rank'],output_data_levels=chosen['cutoff'],
            validity='Declared ideal two-motif readout/reset/preparation interface; initial dressed input dimension16. No arbitrary round composition or hardware calibration.',
            record_semantics='Two two-bit X records; first compression loss has no second record; second loss is resolved by both records.')
        probabilities[arm]=analysis.probabilities(model,inputs)
        references[arm]=analysis.probabilities(reference,inputs)
    contrast=references['full']-references['no_parasitic']
    difference=(probabilities['full']-probabilities['no_parasitic'])-contrast
    resolved=abs(contrast)>=config['acceptance']['resolved_contrast_floor']
    failures=int(np.count_nonzero(resolved & (abs(difference)>config['acceptance']['relative_fraction']*abs(contrast))))
    assert failures==0
    elapsed=time.monotonic()-started
    aggregate=load(record/'AGGREGATE_CLOSURE.json')
    cumulative=aggregate['cumulative_active_seconds']+elapsed
    assert cumulative<=aggregate['owner_limit_seconds']
    result=dict(status='PASS_TOTAL_AND_CONFIGURED_INPUT_BUDGET',original_total_budget_selection=original,
        original_initial_input_target_status='PASS' if all(a['input_bound']<=threshold for a in original['arms'].values()) else 'FAIL',
        configured_input_target=threshold,delivery_recommended_selection=chosen,direct_validation=direct,
        maximum_direct_contrast_error=float(abs(difference).max()),relative_contrast_failures=failures,
        independent_source_effect_reconstructions=2,wall_seconds=elapsed,cumulative_owner_active_seconds=cumulative,
        qualification='Both original and stricter decisions are preserved. Uniform compression bounds refer to finite evolution; numerical reference margins remain observed probes. Full G6 remains open.')
    save(record/'domain_budget_review.json',result)
    save(record/'domain_budget_instrument_library.json',library)
    (record/'domain_budget_note.md').write_text('# Input-budget delivery audit\n\n'
        f"The original total-budget search selects rank{original['rank']}/L{original['cutoff']} and passes its aggregate criteria. "
        f"It does not meet the separately configured {threshold:g} initial input-compression target. "
        f"Requiring that target as well selects **rank{chosen['rank']}/L{chosen['cutoff']}**, recommended for delivery. "
        'The original review and library remain unchanged; this is a stricter representation on the same physical trajectories.\n\n'
        f"Paired finite-reference comparison bound: {chosen['finite_reference_contrast_bound']:.9g}; "
        f"working bound including observed numerical margins: {chosen['working_contrast_bound']:.9g}, versus 8e-5. "
        f"Zero resolved relative failures. Cumulative execution including this audit: {cumulative:.3f} s / 28800 s.\n\n"
        'See [review](domain_budget_review.json), [recommended library](domain_budget_instrument_library.json) '
        'and [base two-block report](note.md). No hardware or full-round validation is inferred.\n')
    names=['domain_budget_registration.json','domain_budget_audit_source.py','domain_budget_review.json',
        'domain_budget_instrument_library.json','domain_budget_note.md',*[v['file'] for v in library.values()]]
    save(record/'DOMAIN_BUDGET_MANIFEST.json',dict(files={name:sha(record/name) for name in names},
        parent_export_manifest_sha256=sha(record/'EXPORT_MANIFEST.json'),parent_recovery_manifest_sha256=sha(record/'RECOVERY_MANIFEST.json')))
    print(dict(status=result['status'],selected_rank=chosen['rank'],selected_levels=chosen['cutoff'],
        finite_reference_bound=chosen['finite_reference_contrast_bound'],working_bound=chosen['working_contrast_bound'],
        cumulative_active_seconds=cumulative,wall_seconds=elapsed))


if __name__=='__main__':
    main()
