"""Compact E7 closure audit export, preserving the original scientific cohort."""

from pathlib import Path
import csv
import json
from pulse_calibration_worker import ROOT,load,save,sha,canonical
from pulse_pool_optimized import inventory


def table(path,rows):
    if not rows: return
    fields=list(dict.fromkeys(k for r in rows for k in r))
    with path.open('x',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields); writer.writeheader()
        writer.writerows({k:json.dumps(v,sort_keys=True) if isinstance(v,(dict,list)) else v for k,v in r.items()} for r in rows)


def analyze(run,registration,rows):
    cases=[]
    for row in rows:
        identity=canonical(dict(job=row['job'],source=registration['source_signature']))
        path=run/'jobs'/identity/row['best']['review']; assert sha(path)==row['best']['review_sha256']
        cases.append(dict(result_path=f'jobs/{identity}/result.json',**load(path)))
    sectors=[s for c in cases for s in c['sector']['sectors']]
    mixtures=[m for c in cases for m in c['sector']['equal_weight_mixtures']]
    affine=[s for c in cases for s in c['mixture']['cases']]
    samples=[s for c in cases for s in c['mixture']['sampling']]
    assert len(cases)==12 and len(sectors)==192 and len(affine)==336 and len(samples)==48
    return dict(status='PASS_E7_SECTOR_AND_CHANNEL_MIXTURE_CLOSURE',cases=cases,
        sector_state_cases=sum(len(s['state_checks']) for s in sectors),sector_operator_cases=len(sectors),mixture_cases=len(affine),
        maximum_operator_error=max(s['maximum_operator_error'] for s in sectors),
        maximum_character_error=max(t['maximum_character_error'] for s in sectors for t in s['state_checks']),
        maximum_equal_sector_event_error=max(m['maximum_event_error'] for m in mixtures),maximum_conditional_data_error=max(m['maximum_cq_error'] for m in mixtures),
        maximum_affine_rate_error=max(m['rate_error'] for m in affine),maximum_full_distribution_error=max(m['full_distribution_maximum_error'] for m in affine),
        maximum_mixture_record_error=max(m['record_characteristic_error'] for m in affine),
        diagnostic_sampling_shots=sum(s['shots'] for s in samples),diagnostic_methods=2,legacy_diagnostic_rejections=sum(
            m['legacy_status']=='ASSERTION_REJECTED' or (m['legacy_maximum_error'] is not None and m['legacy_maximum_error']>1e-10) for m in mixtures),
        original_cohort_changed=False,physical_coupling_sweep=False,scope=registration['scope'],
        stopping_reason='Entire fixed software-audit family passed; close E7 at its tested single-window scope.')


def export(run):
    record=ROOT/'docs/experiments'/run.name
    if (record/'EXPORT_MANIFEST.json').exists(): return
    assert not record.exists()
    registration=load(run/'registration.json'); review=load(run/'review.json'); plan=registration['plan']
    for name,digest in {**plan['sources'],**plan['inputs']}.items(): assert sha(ROOT/name)==digest,name
    size,count=inventory(run); active=sum(load(p)['wall_seconds'] for p in (run/'sessions').glob('*/completed.json'))
    save(run/'closure.json',dict(status=review['status'],defined_jobs=count,active_seconds=active,active_limit_seconds=3600,
        raw_output_MiB=size/1024**2,resource_status='PASS' if active<=3600 and count<=12 and size<=256*1024**2 else 'FAIL',
        original_E7R_cohort_unchanged=True,new_physical_propagation=False))
    raw={str(p.relative_to(run)):sha(p) for p in sorted(run.rglob('*')) if p.is_file() and p.name!='live_controller.log'}
    save(run/'raw_inventory.json',raw); record.mkdir(exist_ok=False)
    for name in [*raw,'raw_inventory.json']:
        if Path(name).suffix=='.npz': continue
        target=record/name; target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes((run/name).read_bytes())
    if review['status']=='PASS_E7_SECTOR_AND_CHANNEL_MIXTURE_CLOSURE':
        table(record/'sector_checks.csv',[dict(context=c['job'],**s) for c in review['cases'] for s in c['sector']['sectors']])
        table(record/'mixture_checks.csv',[dict(context=c['job'],**m) for c in review['cases'] for m in c['mixture']['cases']])
        table(record/'diagnostic_sampling.csv',[dict(context=c['job'],**m) for c in review['cases'] for m in c['mixture']['sampling']])
    lines=[f'# {run.name} — E7 software closure','',f"**Status:** `{review['status']}`.",
        f"Execution: {count} jobs, {active:.3f} active seconds of 3600.",'',
        'The parent E7R 50000-shot cohorts, intervals, sources and stopping decision remain unchanged. This is a separate representation-only audit, not a physical coupling sweep.','']
    for key in ('sector_state_cases','sector_operator_cases','mixture_cases','maximum_operator_error','maximum_character_error',
        'maximum_conditional_data_error','maximum_affine_rate_error','maximum_full_distribution_error','diagnostic_sampling_shots'):
        if key in review: lines.append(f"- {key}: {review[key]}")
    if review.get('error'): lines+=['',f"Limitation: `{review['error']}`."]
    lines+=['','Complete flag sectors are tested without rare-event dilution. Fresh-wire renaming preserves physical labels, actual resets, raw records and conditional data. The convex parameter s mixes entire channels; it is not geometry, coupling strength or an amplitude interpolation.','',
        'The original single-insertion codec/leakage-response qualifications remain. Passing does not calibrate hardware or validate arbitrary later-window reuse.','',
        '- [Registration](registration.json), [review](review.json), [resource closure](closure.json).',
        '- [Protocol](../../E7_CLOSURE_AUDIT.md). Read-only audit: `scripts/verify_e7_closure.py`.']
    (record/'note.md').write_text('\n'.join(lines)+'\n')
    save(record/'EXPORT_MANIFEST.json',dict(files={str(p.relative_to(record)):sha(p) for p in sorted(record.rglob('*')) if p.is_file()},
        scope='Compact all-sector and convex-mixture audit; large query/state/joint/sample arrays remain ignored and hash-inventoried.'))
    print(dict(record=str(record),files=len(load(record/'EXPORT_MANIFEST.json')['files']),status=review['status']),flush=True)


if __name__=='__main__': export(ROOT/'results/e7'/load(ROOT/'configs/e7_closure_audit.json')['run_id'])
