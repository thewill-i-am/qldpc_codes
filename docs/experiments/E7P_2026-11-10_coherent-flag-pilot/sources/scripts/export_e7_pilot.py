"""Fixed-cohort decoded-risk analysis and compact E7 provenance delivery."""

from pathlib import Path
import csv
import json
import numpy as np
from pulse_calibration_worker import ROOT,load,save,sha,canonical
from pulse_pool_optimized import inventory
import sys
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.e7_support import intervals


def table(path,rows):
    if not rows: return
    fields=list(dict.fromkeys(k for r in rows for k in r))
    with path.open('x',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields); writer.writeheader()
        writer.writerows({k:json.dumps(v,sort_keys=True) if isinstance(v,(dict,list)) else v for k,v in row.items()} for row in rows)


def result(run,registration,job):
    path=run/'jobs'/canonical(dict(job=job,source=registration['source_signature']))/'result.json'
    row=load(path); assert sha(path)==load(path.parent/'result_digest.json')['sha256']
    return row


def analyze(run,registration):
    config=registration['plan']['config']; groups={}; counts=[]
    for stage in registration['sampling_stages']:
        for job in stage['jobs']:
            row=result(run,registration,job)
            for repeat in row['best']['rows']:
                assert repeat['discarded_shots']==0
                key=(job['basis'],'baseline' if job.get('baseline') else job['bridge'],None if job.get('baseline') else job['leaked_one'],repeat['arm'])
                groups.setdefault(key,[]).append(dict(stage=stage['target'],**repeat))
                counts.append(dict(basis=job['basis'],bridge=key[1],leaked_one=key[2],**dict(stage=stage['target'],**repeat)))
    assert len(groups)==52
    summary=[]
    for key,repeats in groups.items():
        shots=sum(r['shots'] for r in repeats); failures=sum(r['failures'] for r in repeats)
        assert shots==config['main_stages'][-1] and len(repeats)==4
        exact=repeats[0]['exact_finite_model_rate']; assert all(abs(r['exact_finite_model_rate']-exact)<1e-12 for r in repeats)
        ci=intervals(failures,shots); simultaneous=intervals(failures,shots,alpha=.05/52)['clopper_pearson']
        summary.append(dict(basis=key[0],bridge=key[1],leaked_one=key[2],arm=key[3],shots=shots,failures=failures,
            estimate=failures/shots,Wilson95=ci['wilson'],simultaneous95=simultaneous,exact_finite_model_rate=exact,
            exact_inside_simultaneous_band=simultaneous[0]<=exact<=simultaneous[1],
            leaked_shots=sum(r['leaked_shots'] for r in repeats),failures_with_leakage=sum(r['failures_with_leakage'] for r in repeats),
            failures_without_leakage=sum(r['failures_without_leakage'] for r in repeats),
            repeats=[dict(repeat=i,shots=sum(r['shots'] for r in repeats if r['repeat']==i),failures=sum(r['failures'] for r in repeats if r['repeat']==i)) for i in (0,1)],
            seeds=[r['seed'] for r in repeats],discarded_shots=0))
    comparisons=[]
    def find(basis,bridge,p,arm): return next(r for r in summary if (r['basis'],r['bridge'],r['leaked_one'],r['arm'])==(basis,bridge,p,arm))
    for basis in config['memory_bases']:
        baseline=find(basis,'baseline',None,'ideal_window')
        for bridge in config['bridges']:
            for p in config['leaked_one_probabilities']:
                arms={a:find(basis,bridge,p,a) for a in config['physical_arms']}
                for label,terms in (('full_minus_independent',(('full',1),('independent_full',-1))),
                    ('no_parasitic_minus_independent',(('no_parasitic',1),('independent_no_parasitic',-1))),
                    ('full_minus_no_parasitic',(('full',1),('no_parasitic',-1))),
                    ('additional_correlation',(('full',1),('independent_full',-1),('no_parasitic',-1),('independent_no_parasitic',1)))):
                    low=sum(sign*arms[a]['simultaneous95'][0 if sign>0 else 1] for a,sign in terms)
                    high=sum(sign*arms[a]['simultaneous95'][1 if sign>0 else 0] for a,sign in terms)
                    comparisons.append(dict(basis=basis,bridge=bridge,leaked_one=p,comparison=label,
                        estimate=sum(sign*arms[a]['estimate'] for a,sign in terms),simultaneous95=[low,high],
                        exact_finite_model_difference=sum(sign*arms[a]['exact_finite_model_rate'] for a,sign in terms),
                        sampling_resolution='UNRESOLVED' if low<=0<=high else 'POSITIVE' if low>0 else 'NEGATIVE'))
                for arm,value in arms.items():
                    low=value['simultaneous95'][0]/baseline['simultaneous95'][1]
                    high=value['simultaneous95'][1]/baseline['simultaneous95'][0] if baseline['simultaneous95'][0] else None
                    comparisons.append(dict(basis=basis,bridge=bridge,leaked_one=p,comparison=arm+'_over_ideal_baseline',
                        estimate=value['estimate']/baseline['estimate'] if baseline['estimate'] else None,simultaneous95=[low,high],
                        exact_finite_model_ratio=value['exact_finite_model_rate']/baseline['exact_finite_model_rate'],
                        qualification='None upper bound denotes infinity; shared-baseline dependence covered by simultaneous component bands.'))
    sensitivity=[]
    for basis in config['memory_bases']:
        for arm in config['physical_arms']:
            rows=[r for r in summary if r['basis']==basis and r['arm']==arm]
            values=[r['exact_finite_model_rate'] for r in rows]
            sensitivity.append(dict(basis=basis,arm=arm,exact_minimum=min(values),exact_maximum=max(values),exact_range=max(values)-min(values)))
    integration=[]
    for job in registration['integration_jobs']:
        row=result(run,registration,job); path=run/'jobs'/canonical(dict(job=job,source=registration['source_signature']))/row['best']['review']
        integration.append(dict(result_path=str(path.relative_to(run)),**load(path)))
    table(run/'sampling_counts.csv',counts); table(run/'logical_rates.csv',summary); table(run/'comparisons.csv',comparisons); table(run/'hypothesis_sensitivity.csv',sensitivity)
    return dict(status='PASS_SCOPED_E7_INTEGRATION_AND_FIXED_SAMPLING',source_commit=registration['source_commit'],
        final_arm_count=len(summary),final_shots_per_arm=50000,total_main_shots=sum(r['shots'] for r in summary),
        discarded_shots=0,summary=summary,comparisons=comparisons,sensitivity=sensitivity,integration=integration,
        empirical_band_misses=sum(not r['exact_inside_simultaneous_band'] for r in summary),
        G7='PASS for the registered single-window coherent/flag-aware record interface and fixed baseline decoder',
        hardware_G6='OPEN; E6W coordinate and external leakage-response assumptions retained',
        G8='Exploratory conditional model rates only; no coupling/spacing grid or unconditional hardware logical-risk claim',
        scope=config['scope'],stopping_reason='All pilot gates passed and the fixed 50000-shot cohort completed; no effect-based optional stopping or hypothesis selection.')


def export(run):
    record=ROOT/'docs/experiments'/run.name
    if (record/'EXPORT_MANIFEST.json').exists(): return
    assert not record.exists()
    registration=load(run/'registration.json'); review=load(run/'review.json'); plan=registration['plan']
    for name,digest in {**plan['sources'],**plan['inputs']}.items(): assert sha(ROOT/name)==digest,name
    size,count=inventory(run); active=sum(load(p)['wall_seconds'] for p in (run/'sessions').glob('*/completed.json'))
    save(run/'closure.json',dict(status=review['status'],defined_jobs=count,active_seconds=active,active_limit_seconds=plan['limits']['campaign_wall_seconds'],
        raw_output_MiB=size/1024**2,resource_status='PASS' if active<=plan['limits']['campaign_wall_seconds'] and count<=plan['limits']['maximum_jobs'] and size<=plan['limits']['disk_MiB']*1024**2 else 'FAIL',
        scope=plan['config']['scope'],new_physical_propagation=False))
    raw={str(p.relative_to(run)):sha(p) for p in sorted(run.rglob('*')) if p.is_file() and p.name!='live_controller.log'}
    save(run/'raw_inventory.json',raw); record.mkdir(exist_ok=False)
    for name in [*raw,'raw_inventory.json']:
        if Path(name).suffix=='.npz': continue
        target=record/name; target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes((run/name).read_bytes())
    decoders={}
    for job in registration['decoder_jobs']:
        path=run/'jobs'/canonical(dict(job=job,source=registration['source_signature']))/'result.json'
        if not path.exists(): continue
        row=load(path)
        with np.load(path.parent/row['best']['archive']) as data:
            target=record/f"frozen_decoder_{job['basis']}.npz"
            np.savez_compressed(target,table=data['table'],baseline_rho=data['baseline_rho'],baseline_failure_effect=data['baseline_failure_effect'])
        decoders[job['basis']]=dict(file=target.name,sha256=sha(target),entries=65536,exact_baseline_rate=row['best']['exact_baseline_rate'])
    save(record/'decoder_tables.json',decoders)
    lines=[f'# {run.name} — coherent/flag-aware E7 pilot','',f"**Status:** `{review['status']}`.",
        f"**Part 6 checkpoint:** `{registration['source_commit']}`.",f"**Execution:** {count} jobs, {active:.3f} active seconds of {plan['limits']['campaign_wall_seconds']}.",'',
        'The registered coherent window is inserted once at the validated first CX batch. All raw measurements, actual resets, SI1000 noise and the frozen flag-unaware BP+OSD decision are retained. No coherent process is Pauli-twirled and no leakage shots are discarded.','',
        'An exact small-core Clifford sampler generates complete records. Independent XOR-noise Fourier transforms over all 2^18 detector/logical outcomes certify finite-model decoded rates against the frozen exhaustive decoder table. Those exact rates are not hardware predictions or sampling confidence intervals.','']
    if review.get('summary'):
        lines.extend([f"Final cohort: {review['final_arm_count']} arms x {review['final_shots_per_arm']} shots = {review['total_main_shots']} shots; all pilot shots excluded.",
            'The two independent repeat streams and both fixed main stages are retained. Per-arm Wilson intervals and conservative simultaneous exact-binomial component bands are reported; no effect-based optional stopping or averaging of leakage hypotheses occurs.','',
            '## Native and ideal-window baselines',''])
        for row in review['summary']:
            if row['bridge']=='baseline': lines.append(f"- {row['basis']} / {row['arm']}: {row['failures']}/{row['shots']}, estimate {row['estimate']:.8g}, exact finite-model rate {row['exact_finite_model_rate']:.8g}.")
        lines+=['','## Exact finite-model leakage-hypothesis ranges','']
        for row in review['sensitivity']: lines.append(f"- {row['basis']} / {row['arm']}: {row['exact_minimum']:.9g} to {row['exact_maximum']:.9g}.")
        lines+=['','[Logical-rate counts and intervals](logical_rates.csv), [comparisons](comparisons.csv), [sampling provenance](sampling_counts.csv), [hypothesis sensitivity](hypothesis_sensitivity.csv).']
    if review.get('error'): lines+=['',f"Integration/resource limitation: `{review['error']}`. Completed and failed attempts are retained; no unconfirmed final cohort is inferred."]
    lines+=['','## Scope and stopping decision','',
        'Conditional single-window integration only. The canonical logical-coordinate codec and external leaked-input gate/readout hypotheses remain those of E6W; this is not full-device dynamics, generic repeated-window injection, a coupling/spacing crossover or unconditional hardware logical risk. Decoder mismatch is deliberately fixed by using the original baseline decoder for every arm.','',
        '- [Registration](registration.json), [review](review.json), [closure](closure.json), [raw inventory](raw_inventory.json).',
        '- [Frozen decoder lookup tables](decoder_tables.json), [protocol](../../PART_7_COHERENT_FLAG_PILOT.md).',
        '- Read-only audit: `scripts/verify_e7_pilot.py`. Large raw samples/compiled kernels remain ignored and hash-inventoried.']
    (record/'note.md').write_text('\n'.join(lines)+'\n')
    save(record/'EXPORT_MANIFEST.json',dict(files={str(p.relative_to(record)):sha(p) for p in sorted(record.rglob('*')) if p.is_file()},
        scope='Compact E7 provenance/counts/decision tables; raw complete measurements, flags and exact distributions remain ignored with hashes.'))
    print(dict(record=str(record),files=len(load(record/'EXPORT_MANIFEST.json')['files']),status=review['status']),flush=True)


if __name__=='__main__': export(ROOT/'results/e7'/load(ROOT/'configs/e7_circuit_pilot.json')['run_id'])
