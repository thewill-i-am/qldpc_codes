"""Compact conditional-window evidence, failures and hypothesis sensitivity."""

from pathlib import Path
import csv
import json
import xml.etree.ElementTree as ET
import numpy as np
from pulse_calibration_worker import ROOT,load,save,sha
from pulse_pool_optimized import inventory


def table(path,rows):
    if not rows: return
    fields=list(dict.fromkeys(k for r in rows for k in r))
    with path.open('x',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields); writer.writeheader()
        writer.writerows({k:json.dumps(v,sort_keys=True) if isinstance(v,(list,dict)) else v for k,v in r.items()} for r in rows)


def export(run):
    record=ROOT/'docs/experiments'/run.name
    if (record/'EXPORT_MANIFEST.json').exists(): return
    assert not record.exists()
    registration=load(run/'registration.json'); review=load(run/'review.json'); plan=registration['plan']
    for name,digest in {**plan['sources'],**plan['inputs']}.items(): assert sha(ROOT/name)==digest,name
    size,count=inventory(run); active=sum(load(p)['wall_seconds'] for p in (run/'sessions').glob('*/completed.json'))
    save(run/'closure.json',dict(status=review['status'],defined_jobs=count,active_seconds=active,limit_seconds=plan['limits']['campaign_wall_seconds'],
        raw_output_MiB=size/1024**2,resource_status='PASS' if active<=plan['limits']['campaign_wall_seconds'] and count<=24 and size<=256*1024**2 else 'FAIL',
        scope=plan['config']['scope'],new_physical_propagation=False))
    raw={str(p.relative_to(run)):sha(p) for p in sorted(run.rglob('*')) if p.is_file() and p.name!='live_controller.log'}
    save(run/'raw_inventory.json',raw)
    record.mkdir(exist_ok=False)
    for name in [*raw,'raw_inventory.json']:
        if Path(name).suffix=='.npz': continue
        target=record/name; target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes((run/name).read_bytes())
    library={}
    if review['status'].startswith('PASS_DECLARED_WINDOW_ALGEBRA'):
        for case in review['processes']:
            if case['job']['role']!='reference': continue
            row=load(run/case['result_path']); file=(run/case['result_path']).parent/row['best']['archive']
            target=record/f"window_process_{case['job']['arm']}.npz"
            with np.load(file) as data:
                np.savez_compressed(target,**{k:data[k] for k in data.files if k.startswith('J_') or '_pair' in k or k.endswith('_rho')})
            library[case['job']['arm']]=dict(file=target.name,sha256=sha(target),input_dimension=16,flagged_output_dimension=81,
                validity='Declared canonical dressed-coordinate codec and block-diagonal flag observable algebra. Not full-state leakage coherence, calibrated leakage classification or arbitrary Hamiltonian reuse.',
                matched_pair_channels='x_pair0/1 and z_pair0/1 are linear CPTP channels with spectator inputs fixed by x_rho/z_rho. Operational matching at the insertion interface only.',
                record_positions='Frozen circuit unchanged; no immediate motif readout/reset inserted.')
    save(record/'window_process_library.json',library)
    numerics=[dict(basis=w['job']['basis'],bridge=w['job']['bridge'],leaked_one=w['job']['leaked_one'],**n) for w in review.get('windows',[]) for n in w['numerics']]
    models=[dict(basis=w['job']['basis'],bridge=w['job']['bridge'],leaked_one=w['job']['leaked_one'],**{k:v for k,v in c.items() if k!='events'}) for w in review.get('windows',[]) for c in w['cases']]
    table(record/'numerical_checks.csv',numerics); table(record/'model_checks.csv',models); table(record/'hypothesis_sensitivity.csv',review.get('sensitivity',[]))
    software={}
    if (record/'software_tests.xml').exists():
        suites=ET.parse(record/'software_tests.xml').getroot()
        software={k:sum(int(s.get(k,0)) for s in suites.iter('testsuite')) for k in ('tests','failures','errors')}
        assert software['failures']==software['errors']==0
    save(record/'delivery_verification.json',dict(status='PASS',software_tests=software,source_input_seals_verified=True,
        scope='Delivery seals only; scientific status and sensitivity remain in review.'))
    lines=[f'# {run.name} — scheduled-window validation','',f"**Status:** `{review['status']}`.",
        f"**Execution:** {count} defined jobs; {active:.3f} active seconds of 3600.",'',
        'Only the first-layer local CX edges are replaced by the saved four-mode physical process. The other three CX layers precede the actual ancilla readout; reset stays at the true next-round boundary. The SI1000 channels and all detector/logical record positions remain fixed. No new Hamiltonian propagation is performed.','',
        '**Scope:** canonical dressed-coordinate completion and explicitly specified ideal external leakage extensions. Local flags are not hardware-calibrated leakage locations. Agreement is on the block-diagonal flag observable algebra, not all physical comp/leak coherences.','',
        f"Local-flag model failures: {review.get('local_flag_failures','not evaluated')}; numerical failures: {review.get('numerical_failures','not evaluated')}; resolved relative failures: {review.get('local_flag_relative_contrast_failures','not evaluated')}.",
        f"Population-only failures retained: {review.get('population_failures','not evaluated')}; stronger full-state lower-bound failures retained: {review.get('full_state_lower_bound_failures','not evaluated')}.",'',
        'The independent control is a product of linear CPTP pair channels constructed with fixed spectator preparations. Complete pair output states match at insertion; equality of final detector singles after later interactions is not asserted.','',
        '## Readout/bridge sensitivity','']
    for s in review.get('sensitivity',[]): lines.append(f"- {s['basis']} / {s['arm']}: {s['maximum_event_spread']:.9g}, event {s['event']}, {s['status']}.")
    lines+=['','Hypothesis sensitivity does not select hardware truth. Full G6/E7 and decoded logical-risk admission remain open outside this declared conditional interface.','',
        '## Evidence','', '- [Review](review.json), [numerical checks](numerical_checks.csv), [model checks](model_checks.csv), [sensitivity](hypothesis_sensitivity.csv).',
        '- [Portable conditional processes](window_process_library.json), [closure](closure.json), [manifest](EXPORT_MANIFEST.json).',
        '- [Protocol](../../PART_6_SCHEDULED_WINDOW.md). Read-only verifier: `scripts/verify_e6_window.py`.',
        f"- Software tests: {software.get('tests','not recorded')}; failures {software.get('failures','not recorded')}; errors {software.get('errors','not recorded')}."]
    if review.get('error'): lines+=['',f"Execution/interface limitation: `{review['error']}`."]
    (record/'note.md').write_text('\n'.join(lines)+'\n')
    save(record/'EXPORT_MANIFEST.json',dict(files={str(p.relative_to(record)):sha(p) for p in sorted(record.rglob('*')) if p.is_file()},
        scope='Conditional window process/response evidence and retained failures; raw physical arrays remain ignored with hashes.'))
    print(dict(record=str(record),files=len(load(record/'EXPORT_MANIFEST.json')['files']),status=review['status']),flush=True)


if __name__=='__main__': export(ROOT/'results/e6'/load(ROOT/'configs/e6_window_validation.json')['run_id'])
