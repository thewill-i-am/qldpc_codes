"""Declared two-record/coherent-data comparisons for the E6R adaptive family."""

from pathlib import Path
import sys
import time
import numpy as np
from pulse_calibration_worker import ROOT,load,save,sha,canonical
from run_e6_reset_transfer import first_states
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.reset_instruments import data_kraus
from qldpc_study.reset_transfer import composed_effects,quantum_output,output_distance,lift_data_columns
from qldpc_study.reduction_diagnostics import input_ensemble
from qldpc_study.channel_screen import product


def probabilities(instrument,inputs):
    joint=np.einsum('is,ceij,js->sce',inputs.conj(),instrument['joint'],inputs,optimize=True).real.reshape(inputs.shape[1],16)
    flags=np.einsum('is,cij,js->sc',inputs.conj(),instrument['first_lost'],inputs,optimize=True).real
    return np.column_stack([joint,flags])


def probes():
    data,_=input_ensemble(2)
    plus=np.ones(2)/np.sqrt(2)
    preparation=np.column_stack([product([plus[:,None],np.eye(2)[:,a:a+1],plus[:,None],np.eye(2)[:,b:b+1]])[:,0] for a in (0,1) for b in (0,1)])
    return np.column_stack([np.eye(16),preparation@data])


def indices(instrument,levels,high):
    return np.array([(i//levels)*high+i%levels for i in instrument['indices']])


def compare(a,b,levels_a,levels_b,inputs,quantum_probes):
    high=max(levels_a,levels_b)
    left,right=probabilities(a,inputs),probabilities(b,inputs)
    distances=[]
    for psi in quantum_probes.T:
        rho=np.outer(psi,psi.conj())
        distances.append(output_distance(quantum_output(a,rho),quantum_output(b,rho),
            indices(a,levels_a,high),indices(b,levels_b,high),high**2))
    return dict(maximum_record_probability_error=float(abs(left-right).max()),maximum_quantum_record_distance=max(distances),
        quantum_probe_distances=distances,record_probability_errors=abs(left-right).max(axis=1).tolist())


def analyze(run,registration,rows,label):
    started=time.monotonic()
    config=registration['plan']['config']
    plan=registration['plan']
    save(run/f'{label}_analysis_registration.json',dict(source_sha256=sha(Path(__file__)),
        configuration_sha256=sha(ROOT/'configs/e6_reset_transfer.json'),
        policy='Predeclared thresholds/ranks/cutoffs only; reference convergence is observed on registered probes, not a rigorous continuum certificate.'))
    (run/f'{label}_analysis_source.py').write_bytes(Path(__file__).read_bytes())
    with np.load(ROOT/plan['basis_file']) as data:
        Q=data['basis'][:,:plan['reference_rank']]
    inputs,labels=input_ensemble(4)
    quantum_probes=probes()
    cases={}
    for row in rows:
        job=row['job']
        identity=canonical(dict(job=job,source=registration['source_signature']))
        path=run/'jobs'/identity
        assert sha(path/'result.json')==load(path/'result_digest.json')['sha256']
        assert sha(path/row['best']['archive'])==row['best']['sha256']
        with np.load(path/row['best']['archive']) as data:
            W=data['states']
        n=job['levels']
        basis=Q if n==9 else lift_data_columns(Q,9,n)
        K1=data_kraus(first_states(job),n,'X')
        instrument=composed_effects(K1,basis,W,n)
        assert instrument['checks']['normalization_defect']<1e-9
        cases[(job['arm'],job['role'])]=dict(row=row,W=W,Q=basis,K1=K1,instrument=instrument,levels=n)
    comparisons=[]
    for arm in ('full','no_parasitic'):
        time_pair=('finer_time','reference') if (arm,'finer_time') in cases else ('reference','time')
        basis_pair=('finer_basis','reference') if (arm,'finer_basis') in cases else ('basis','time')
        for kind,pair in (('time',time_pair),('basis',basis_pair)):
            a,b=[cases[(arm,role)] for role in pair]
            result=compare(a['instrument'],b['instrument'],a['levels'],b['levels'],inputs,quantum_probes)
            maximum=max(result['maximum_record_probability_error'],result['maximum_quantum_record_distance'])
            comparisons.append(dict(arm=arm,kind=kind,roles=list(pair),**result,
                status='PASS' if maximum<=config['numerics']['reference_budget'] else 'FAIL'))
    final_role='finer_time' if ('full','finer_time') in cases else 'reference'
    selected={arm:cases[(arm,final_role)] for arm in ('full','no_parasitic')}
    trials=[]
    allowed=config['acceptance']['relative_fraction']*config['acceptance']['resolved_contrast_floor']
    for rank in config['model_input_ranks']:
        if rank>plan['reference_rank']:
            continue
        for cutoff in config['output_data_levels']:
            arms={}
            for arm,c in selected.items():
                model=composed_effects(c['K1'],c['Q'],c['W'],c['levels'],rank,cutoff)
                numeric=sum(r['maximum_quantum_record_distance'] for r in comparisons if r['arm']==arm)
                check=model['checks']
                # Include omitted reference-input support conservatively as well.
                bound=check['total_bound']+c['instrument']['checks']['input_bound']
                arms[arm]=dict(**check,comparison_bound=bound,observed_reference_margin=numeric,
                    working_absolute_bound=bound+numeric+config['acceptance']['guard'])
            paired=sum(r['comparison_bound'] for r in arms.values())
            working=sum(r['working_absolute_bound'] for r in arms.values())
            absolute=all(r['working_absolute_bound']<=config['acceptance']['absolute_budget'] for r in arms.values())
            trials.append(dict(rank=rank,cutoff=cutoff,arms=arms,finite_reference_contrast_bound=paired,
                working_contrast_bound=working,absolute_status='PASS' if absolute else 'FAIL',
                contrast_status='PASS' if working<=allowed else 'FAIL'))
    numerical=all(r['status']=='PASS' for r in comparisons) and all(c['row']['best']['isometry_defect']<=config['numerics']['isometry_guard'] for c in cases.values())
    admissible=[r for r in trials if r['absolute_status']==r['contrast_status']=='PASS']
    absolute=[r for r in trials if r['absolute_status']=='PASS']
    # Model complexity is declared lexicographically: input rank, then output L.
    chosen=min(admissible,key=lambda r:(r['rank'],r['cutoff'])) if admissible else None
    fallback=min(absolute,key=lambda r:(r['rank'],r['cutoff'])) if absolute else None
    validation=[]
    if chosen or fallback:
        candidate=chosen or fallback
        model_prob={}
        ref_prob={}
        for arm,c in selected.items():
            model=composed_effects(c['K1'],c['Q'],c['W'],c['levels'],candidate['rank'],candidate['cutoff'])
            check=compare(c['instrument'],model,c['levels'],c['levels'],inputs,quantum_probes)
            assert check['maximum_quantum_record_distance']<=candidate['arms'][arm]['comparison_bound']+2e-9
            validation.append(dict(arm=arm,**check))
            model_prob[arm]=probabilities(model,inputs)
            ref_prob[arm]=probabilities(c['instrument'],inputs)
        contrast=ref_prob['full']-ref_prob['no_parasitic']
        prediction=model_prob['full']-model_prob['no_parasitic']
        resolved=abs(contrast)>=config['acceptance']['resolved_contrast_floor']
        relative_failures=int(np.count_nonzero(resolved & (abs(prediction-contrast)>config['acceptance']['relative_fraction']*abs(contrast))))
        maximum_contrast_error=float(abs(prediction-contrast).max())
    else:
        relative_failures=None
        maximum_contrast_error=None
    status='PASS_DECLARED_TWO_BLOCK_TRANSFER' if numerical and chosen and relative_failures==0 else (
        'NUMERICAL_REFERENCE_LIMITATION' if not numerical else 'CONTRAST_PRECISION_LIMITATION' if fallback else 'NO_MODEL_ADMITTED')
    result=dict(status=status,stage=label,selected=chosen,absolute_only_candidate=fallback,reference_rank=plan['reference_rank'],
        reference_role=final_role,time_status='PASS' if all(c['status']=='PASS' for c in comparisons if c['kind']=='time') else 'FAIL',
        basis_status='PASS' if all(c['status']=='PASS' for c in comparisons if c['kind']=='basis') else 'FAIL',
        comparisons=comparisons,trials=trials,direct_validation=validation,relative_contrast_failures=relative_failures,
        maximum_direct_contrast_error=maximum_contrast_error,
        cases=[dict(job=c['row']['job'],result_path=f"jobs/{canonical(dict(job=c['row']['job'],source=registration['source_signature']))}/result.json",
            isometry_defect=c['row']['best']['isometry_defect'],reference_input_compression=c['instrument']['checks']['input_bound']) for c in cases.values()],
        analysis_seconds=time.monotonic()-started,scope=config['scope'],
        qualification='Uniform input/output compression bounds cover initial-domain inputs relative to finite full-H evolution. Omitted input support is analytically bounded, not propagated. Numerical time/basis margins are observed on declared probes. No generic round composition or hardware calibration inferred.')
    save(run/f'{label}_review.json',result)
    return result
