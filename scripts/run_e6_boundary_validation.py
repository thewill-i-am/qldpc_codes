"""Register and run the fixed E6 readout/reset hypothesis family."""

import argparse
from datetime import datetime,timezone
import itertools
import json
from pathlib import Path
import subprocess
import sys
import time
import numpy as np
import stim

from pulse_calibration_worker import ROOT,canonical,load,save,sha,map_json
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.clifford_context import CliffordContext,pullback
from qldpc_study.boundary_channels import effect_probabilities
from qldpc_study.reduction_diagnostics import input_ensemble
from validate_memory_contexts import bb8_circuit

CONFIG=ROOT/'configs/e6_boundary_validation.json'


def preparation(context):
    local=[]
    bloch=[]
    X=np.array([[0,1],[1,0]],complex)
    Y=np.array([[0,-1j],[1j,0]],complex)
    Z=np.diag([1,-1]).astype(complex)
    def expectation(label):
        P=stim.PauliString(context.next_wire)
        for q,a in zip(context.support,label):
            P[q]=a
        pulled,weight=pullback(P,context.prefix)
        return 0. if any(pulled[q] in (1,2) for q in range(context.next_wire)) else weight*pulled.sign.real
    for i in range(4):
        values=[]
        for axis in (1,2,3):
            label=[0]*4
            label[i]=axis
            values.append(float(expectation(label)))
        rho=(np.eye(2)+values[0]*X+values[1]*Y+values[2]*Z)/2
        assert np.linalg.eigvalsh(rho).min()>=-1e-12
        local.append(map_json(rho))
        bloch.append([1.]+values)
    error=max(abs(expectation(label)-np.prod([bloch[i][axis] for i,axis in enumerate(label)])) for label in itertools.product(range(4),repeat=4))
    assert error<1e-12,'The fixed-context spectator preparation is not a product state'
    return local,error


def register():
    config=load(CONFIG)
    run=ROOT/'results/e6'/config['run_id']
    if (run/'registration.json').exists():
        return run,load(run/'registration.json')
    assert subprocess.check_output(['git','branch','--show-current'],cwd=ROOT,text=True).strip()=='research/part-6-channel-validation'
    sources=['src/qldpc_study/boundary_channels.py','scripts/e6_boundary_worker.py','tests/test_boundary_channels.py',
        'src/qldpc_study/clifford_context.py','src/qldpc_study/reduction_diagnostics.py','src/qldpc_study/hamiltonian.py',
        'scripts/pulse_calibration_worker.py','scripts/pulse_calibration_pool.py','scripts/pulse_pool_optimized.py','scripts/validate_memory_contexts.py',str(CONFIG.relative_to(ROOT))]
    reference=ROOT/'results/pulse_calibration'/config['reference_run']
    surrogate=ROOT/'results/pulse_calibration'/config['surrogate_run']
    selected=load(reference/'selected_reference.json')
    assert selected['status']=='PASS'
    assert load(surrogate/'observable_diagnostic_review.json')['registered_BB8_endpoint_agreement']=='PASS_SCOPED_EVENTS'
    inputs={}
    for directory,files in ((reference,['registration.json','selected_reference.json','repetition_review.json','closure.json']),
        (surrogate,['registration.json','review.json','diagnostic_memory_model_review.json','diagnostic_bb8_context_review.json'])):
        for name in files:
            path=directory/name
            inputs[str(path.relative_to(ROOT))]=sha(path)
    basis_entries=load(reference/'10_continuous_basis.json')['results']
    candidates=load(surrogate/'diagnostic_memory_model_review.json')['selected']
    jobs=[]
    for arm in config['arms']:
        ref_path=reference/selected['finest_results'][arm]
        candidate_path=surrogate/candidates[arm]
        time_path=reference/selected['reference_results'][arm]
        basis_path=reference/next(e['result_path'] for e in basis_entries if e['job']['arm']==arm and e['job']['numerics']['levels']==11)
        for path in (ref_path,candidate_path,time_path,basis_path):
            assert sha(path)==load(path.parent/'result_digest.json')['sha256']
            inputs[str(path.relative_to(ROOT))]=sha(path)
        for folds in config['folds']:
            job=dict(kind='readout_reset',arm=arm,folds=folds)
            for name,path in (('reference',ref_path),('candidate',candidate_path),('time',time_path),('basis',basis_path)):
                job[name+'_result']=str(path.relative_to(ROOT))
                job[name+'_sha256']=sha(path)
            jobs.append(job)
    preparations={}
    audits={}
    for basis in ('x','z'):
        for rounds in (1,3):
            circuit=bb8_circuit(basis,rounds)
            label=f'{basis}_{rounds}_rounds'
            preparations[label],audits[label]=preparation(CliffordContext(circuit))
    source_hashes={name:sha(ROOT/name) for name in sources}
    plan=dict(config=config,limits=config['limits'],parallel=config['parallel'],source_hashes=source_hashes,prefix_preparations=preparations)
    registration=dict(at=datetime.now(timezone.utc).isoformat(),branch='research/part-6-channel-validation',
        base_commit=config['parent_commit'],plan=plan,input_hashes=inputs,jobs=jobs,source_signature=canonical(plan),prefix_product_audits=audits,
        surrogate_scope='Inherited candidates failed full-state tests; this experiment tests new boundary hypotheses, not automatic transfer of endpoint validity')
    run.mkdir(parents=True,exist_ok=False)
    save(run/'registration.json',registration)
    for name in [*sources,*inputs,'scripts/run_e6_boundary_validation.py']:
        if Path(name).suffix=='.npz':
            continue
        target=run/'sources'/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes())
    return run,registration


def run_experiment(run,registration):
    if (run/'review.json').exists():
        return load(run/'review.json')
    for name,digest in {**registration['plan']['source_hashes'],**registration['input_hashes']}.items():
        assert sha(ROOT/name)==digest,name
    import pulse_pool_optimized
    from e6_boundary_worker import run_boundary
    pulse_pool_optimized.dispatch=run_boundary
    started=time.monotonic()
    sessions=run/'sessions'
    sessions.mkdir(exist_ok=True)
    previous=sum(load(p)['wall_seconds'] for p in sessions.glob('*/completed.json'))
    session=sessions/f'{len(list(sessions.iterdir()))+1:04d}'
    session.mkdir()
    save(session/'started.json',dict(at=datetime.now(timezone.utc).isoformat()))
    (session/'controller.py').write_bytes(Path(__file__).read_bytes())
    pool=pulse_pool_optimized.IncrementalPool(run,registration['plan'],registration['source_signature'],workers=2,threads=1,
        expected_job_GiB=1.5,deadline=started+registration['plan']['limits']['campaign_wall_seconds']-previous)
    status='PASS'
    error=None
    try:
        results,performance=pool.batch(registration['jobs'],'readout_reset_hypotheses')
        psi,_=input_ensemble(4)
        contrast_checks=[]
        for folds in (1,3):
            pair=[row for row in results if row['job']['folds']==folds]
            loaded={}
            for row in pair:
                identity=canonical(dict(job=row['job'],source=registration['source_signature']))
                with np.load(run/'jobs'/identity/row['best']['effects_file']) as archive:
                    loaded[row['job']['arm']]={key:effect_probabilities(archive[key],psi) for key in archive.files if key.startswith(('reference__','model__'))}
            for key in loaded['full']:
                if not key.startswith('reference__'):
                    continue
                model='model__'+key[len('reference__'):]
                signal=loaded['full'][key]-loaded['no_parasitic'][key]
                predicted=loaded['full'][model]-loaded['no_parasitic'][model]
                resolved=abs(signal)>.0004
                difference=abs(predicted-signal)
                contrast_checks.append(dict(folds=folds,hypothesis=key[len('reference__'):],resolved_events=int(resolved.sum()),
                    maximum_contrast_error=float(difference.max()),relative_contrast_failures=int((resolved & (difference>.2*abs(signal))).sum())))
        entries=[]
        for row in results:
            identity=canonical(dict(job=row['job'],source=registration['source_signature']))
            entries.append(dict(job=row['job'],result_path=f'jobs/{identity}/result.json',readouts=row['best']['readouts'],resets=row['best']['resets']))
        review=dict(status='FIXED_BOUNDARY_FAMILY_COMPLETED',cases=entries,contrast_checks=contrast_checks,performance=performance,
            scope='Hypothesis-dependent local readout/reset tests; no hardware boundary selected by agreement, no general G6 or process-level matched-marginal admission')
        save(run/'review.json',review)
        return review
    except Exception as exc:
        import traceback
        status='FAIL'
        error=f'{type(exc).__name__}: {exc}'
        (session/'traceback.txt').write_text(traceback.format_exc())
        raise
    finally:
        pool.close()
        save(session/'completed.json',dict(status=status,error=error,wall_seconds=time.monotonic()-started))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['register','run'])
    args=parser.parse_args()
    run,registration=register()
    if args.action=='register':
        print(str(run))
    else:
        result=run_experiment(run,registration)
        print(result['status'])


if __name__=='__main__':
    main()
