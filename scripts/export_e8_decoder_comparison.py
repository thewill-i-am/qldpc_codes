"""Paired decoder results and exact conditional grid, with immutable provenance."""

from pathlib import Path
import csv
import json
import sys
import numpy as np
from pulse_calibration_worker import ROOT,load,save,sha,canonical
from pulse_pool_optimized import inventory
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.decoder_comparison import paired_statistics,holm_adjust


def table(path,rows):
    if not rows: return
    fields=list(dict.fromkeys(k for r in rows for k in r))
    with path.open('x',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields); writer.writeheader()
        writer.writerows({k:json.dumps(v,sort_keys=True) if isinstance(v,(dict,list)) else v for k,v in row.items()} for row in rows)


def analyze(run,registration,decoder_rows,context_rows):
    plan=registration['plan']; paired=[]; exact=[]; contexts=[]; checks=[]
    for row in decoder_rows:
        for p in row['best']['rows']:
            paired.append(dict(basis=row['job']['basis'],bridge='baseline',leaked_one=None,**p))
    for row in context_rows:
        identity=canonical(dict(job=row['job'],source=registration['source_signature']))
        path=run/'jobs'/identity/row['best']['review']; assert sha(path)==row['best']['review_sha256']
        review=load(path); contexts.append(dict(result_path=f'jobs/{identity}/result.json',**review))
        for p in review['paired_rows']:
            paired.append(dict(basis=row['job']['basis'],bridge=row['job']['bridge'],leaked_one=row['job']['leaked_one'],**p))
        exact.extend(dict(basis=row['job']['basis'],bridge=row['job']['bridge'],leaked_one=row['job']['leaked_one'],**p) for p in review['grid_rates'])
        checks.extend(dict(basis=row['job']['basis'],bridge=row['job']['bridge'],leaked_one=row['job']['leaked_one'],**p) for p in review['numerical_checks'])
    assert len(paired)==52
    summary=[]; primary=load(ROOT/plan['source_primary_review'])
    for p in paired:
        stats=paired_statistics(p['counts']); assert stats['shots']==50000
        old=next(r for r in primary['summary'] if all(r[k]==p[k] for k in ('basis','bridge','leaked_one','arm')))
        assert stats['osd_failures']==old['failures']
        decoder=next(d for d in decoder_rows if d['job']['basis']==p['basis'])
        summary.append(dict(**p,**stats,decision_tables_identical=decoder['best']['structurally_identical']))
    adjusted=holm_adjust(summary)
    for row,p in zip(summary,adjusted): row['McNemar_Holm_p']=p; row['McNemar_Holm_reject']=p<.05
    table(run/'paired_counts.csv',summary); table(run/'exact_decoder_grid.csv',exact); table(run/'numerical_checks.csv',checks)
    return dict(status='PASS_REGISTERED_DECODER_COMPARISON' if all(c['status']=='PASS' for c in checks) else 'PAIRED_PASS_SECONDARY_GRID_LIMITED',
        summary=summary,exact_grid=exact,contexts=contexts,numerical_checks=checks,paired_arm_count=52,
        paired_main_records=sum(r['shots'] for r in summary),new_shots=0,new_physical_propagation=False,
        decoder_tables=[dict(basis=d['job']['basis'],different_syndromes=d['best']['table_disagreements'],
            structurally_identical=d['best']['structurally_identical'],type=d['best']['decoder_type'],settings=d['best']['settings']) for d in decoder_rows],
        interval_resolutions={name:sum(r['interval_resolution']==name for r in summary) for name in ('LSD_LOWER','LSD_HIGHER','UNRESOLVED')},
        Holm_rejections=sum(r['McNemar_Holm_reject'] for r in summary),scope=plan['config']['scope'],
        qualification='Same baseline priors and flag-unaware information for both methods. Algorithm comparison under common model mismatch, not a noise-aware or hardware-calibrated optimum.',
        stopping_reason='Fixed paired cohort and registered exact grid complete; null/negative comparisons retained without retuning.')


def export(run):
    record=ROOT/'docs/experiments'/run.name
    if (record/'EXPORT_MANIFEST.json').exists(): return
    assert not record.exists()
    registration=load(run/'registration.json'); review=load(run/'review.json'); plan=registration['plan']
    for name,digest in {**plan['sources'],**plan['inputs']}.items(): assert sha(ROOT/name)==digest,name
    size,count=inventory(run); active=sum(load(p)['wall_seconds'] for p in (run/'sessions').glob('*/completed.json'))
    save(run/'closure.json',dict(status=review['status'],defined_jobs=count,active_seconds=active,active_limit_seconds=3600,
        raw_output_MiB=size/1024**2,resource_status='PASS' if active<=3600 and count<=14 and size<=256*1024**2 else 'FAIL',
        new_physical_propagation=False,new_monte_carlo_shots=0,original_cohort_unchanged=True))
    raw={str(p.relative_to(run)):sha(p) for p in sorted(run.rglob('*')) if p.is_file() and p.name!='live_controller.log'}
    save(run/'raw_inventory.json',raw); record.mkdir(exist_ok=False)
    for name in [*raw,'raw_inventory.json']:
        if Path(name).suffix=='.npz': continue
        target=record/name; target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes((run/name).read_bytes())
    decoder_library={}
    for job in registration['decoder_jobs']:
        path=run/'jobs'/canonical(dict(job=job,source=registration['source_signature']))/'result.json'
        if not path.exists(): continue
        row=load(path); file=path.parent/row['best']['archive']; target=record/f"decisions_{job['basis']}.npz"
        target.write_bytes(file.read_bytes()); decoder_library[job['basis']]=dict(file=target.name,sha256=sha(target),different_syndromes=row['best']['table_disagreements'])
    save(record/'decoder_tables.json',decoder_library)
    lines=[f'# {run.name} — frozen decoder comparison','',f"**Status:** `{review['status']}`.",
        f"Execution: {count} jobs, {active:.3f} active seconds of 3600.",'',
        'Both methods use the same baseline DEM/priors, frozen BP+OSD/BP+LSD configurations and flag-unaware input. Physical channels, records, hypotheses, seeds and original primary intervals remain unchanged. No new shots or Hamiltonian propagation.','']
    for row in review.get('decoder_tables',[]): lines.append(f"- {row['basis']}: {row['different_syndromes']} differing decisions out of 65536; identical={row['structurally_identical']}.")
    if review.get('summary'):
        lines+=[f"Paired arms: {review['paired_arm_count']}; paired records: {review['paired_main_records']}; interval resolutions: {review['interval_resolutions']}; Holm rejections: {review['Holm_rejections']}.",'',
            '[Paired counts and intervals](paired_counts.csv), [exact conditional grid](exact_decoder_grid.csv), [numerical checks](numerical_checks.csv).']
    if review.get('error'): lines+=['',f"Limitation: `{review['error']}`. Partial and failed outcomes retained."]
    lines+=['','Same baseline-model mismatch is present for both methods; no oracle correlated/leakage-aware prior is introduced. These are conditional BB8 results, not universal decoder ordering or hardware/spacing claims.','',
        '- [Registration](registration.json), [review](review.json), [closure](closure.json), [decision tables](decoder_tables.json).',
        '- [Protocol](../../PART_8_DECODER_COMPARISON.md). Read-only audit: `scripts/verify_e8_decoder_comparison.py`.']
    (record/'note.md').write_text('\n'.join(lines)+'\n')
    save(record/'EXPORT_MANIFEST.json',dict(files={str(p.relative_to(record)):sha(p) for p in sorted(record.rglob('*')) if p.is_file()},
        scope='Frozen decision tables, paired counts/exact-grid provenance; original raw measurements stay in the parent campaign with hashes.'))
    print(dict(record=str(record),status=review['status'],files=len(load(record/'EXPORT_MANIFEST.json')['files'])),flush=True)
