"""Compact scientific/partial closure of the authorized eight-hour campaign."""

import csv
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import numpy as np
from pulse_calibration_worker import ROOT,load,save,sha
from pulse_pool_optimized import inventory
sys.path.insert(0,str(ROOT/'src'))


def table(path,rows):
    if not rows:
        return
    import json
    fields=list(dict.fromkeys(k for row in rows for k in row))
    with path.open('x',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields)
        writer.writeheader()
        writer.writerows({k:json.dumps(v,sort_keys=True) if isinstance(v,(dict,list)) else v for k,v in row.items()} for row in rows)


def export(run):
    registration=load(run/'registration.json')
    plan=registration['plan']
    record=ROOT/'docs/experiments'/run.name
    if (record/'EXPORT_MANIFEST.json').exists():
        return
    assert not record.exists(),'Incomplete export requires a separately recorded recovery'
    for name,digest in {**plan['sources'],**plan['inputs']}.items():
        assert sha(ROOT/name)==sha(run/'sources'/name)==digest,name
    review=load(run/'review.json')
    size,count=inventory(run)
    sessions=[load(p) for p in (run/'sessions').glob('*/completed.json')]
    active=sum(s['wall_seconds'] for s in sessions)
    rows=[]
    for path in sorted((run/'jobs').glob('*/definition.json')):
        result=path.parent/'result.json'
        if result.exists():
            row=load(result)
            assert sha(result)==load(path.parent/'result_digest.json')['sha256']
            assert sha(path.parent/row['best']['archive'])==row['best']['sha256']
            rows.append(dict(job=row['job'],result_path=str(result.relative_to(run)),seconds=row['worker_wall_seconds'],
                highwater_RSS_MiB=row['worker_peak_RSS_KiB']/1024,isometry_defect=row['best']['isometry_defect']))
        else:
            rows.append(dict(job=load(path)['job'],status='INCOMPLETE_OR_FAILED'))
    closure=dict(status=review['status'],defined_jobs=count,successful_jobs=sum('result_path' in r for r in rows),
        active_seconds=active,active_limit_seconds=plan['limits']['campaign_wall_seconds'],raw_output_MiB=size/1024**2,
        raw_limit_MiB=plan['limits']['disk_MiB'],reused_pilot_seconds=registration['reused_pilot_seconds'],
        reused_pilot_charged_to='E6R, not newly propagated',G6='OPEN; declared ideal two-motif interface only',
        qualifier='Session time includes scientific analysis; tests/export/independent readback are separate. Scientific failures and incomplete attempts are retained.')
    # An overrun is recorded rather than concealed behind a delivery assertion.
    closure['resource_status']='PASS' if active<=plan['limits']['campaign_wall_seconds'] and size<=plan['limits']['disk_MiB']*1024**2 and count<=plan['limits']['maximum_jobs'] else 'FAIL'
    save(run/'closure.json',closure)
    raw={str(p.relative_to(run)):sha(p) for p in sorted(run.rglob('*')) if p.is_file() and p.name!='live_controller.log'}
    save(run/'raw_inventory.json',raw)
    record.mkdir(exist_ok=False)
    for name in [*raw,'raw_inventory.json']:
        if Path(name).suffix=='.npz' and name!='reachable_data_basis.npz':
            continue
        target=record/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((run/name).read_bytes())
    if (run/'live_controller.log').exists():
        (record/'controller_log_snapshot.txt').write_bytes((run/'live_controller.log').read_bytes())
    table(record/'worker_jobs.csv',rows)
    table(record/'model_checks.csv',review.get('trials',[]))
    table(record/'reference_checks.csv',review.get('comparisons',[]))
    library={}
    if review['status']=='PASS_DECLARED_TWO_BLOCK_TRANSFER':
        from run_e6_reset_transfer import first_states
        from qldpc_study.reset_instruments import data_kraus
        from qldpc_study.reset_transfer import composed_effects,lift_data_columns
        with np.load(run/'reachable_data_basis.npz') as data:
            Q=data['basis'][:,:plan['reference_rank']]
        selected=review['selected']
        for case in review['cases']:
            job=case['job']
            if job['role']!=review['reference_role']:
                continue
            result=load(run/case['result_path'])
            with np.load((run/case['result_path']).parent/result['best']['archive']) as data:
                W=data['states']
            n=job['levels']
            basis=Q if n==9 else lift_data_columns(Q,9,n)
            instrument=composed_effects(data_kraus(first_states(job),n,'X'),basis,W,n,selected['rank'],selected['cutoff'])
            file=record/f"instrument_{job['arm']}.npz"
            np.savez_compressed(file,**{k:instrument[k] for k in ('A','K2','w1','w2','first_lost','second_lost','joint','indices')})
            library[job['arm']]=dict(file=file.name,sha256=sha(file),input_rank=selected['rank'],output_data_levels=selected['cutoff'],
                input_domain='Initial dressed four-qubit domain X0,D4,X1,D5, dimension16',
                output_domain='Coherent D4,D5 data; first/second two-bit records; first-loss flag with absent second record and outcome-resolved second loss',
                boundary=plan['config']['boundary'],scope=review['scope'],arbitrary_round_composition_validated=False)
    save(record/'instrument_library.json',library)
    software={}
    if (record/'software_tests.xml').exists():
        suites=ET.parse(record/'software_tests.xml').getroot()
        software={k:sum(int(s.get(k,0)) for s in suites.iter('testsuite')) for k in ('tests','failures','errors','skipped')}
        assert software['failures']==software['errors']==0
    save(record/'delivery_verification.json',dict(status='PASS',source_input_seals_verified=True,
        worker_results_verified=closure['successful_jobs'],software_tests=software,live_log_excluded_from_raw_seals=True,
        scope='Artifact consistency; scientific and resource statuses remain those in review/closure.'))
    lines=[f'# {run.name} — reset/preparation transfer', '',f"**Scientific status:** `{review['status']}`.",
        f"**Execution:** {closure['successful_jobs']}/{count} successful/defined jobs; {active:.3f} active seconds of 28800.",
        '', 'The old E6R basis, domain selection and pilot are reused with exact-byte provenance. New full-H propagation starts from the declared reset/plus-prepared domain, with absolute carrier time and software offsets retained.',
        '', 'The physical boundary remains an ideal isolated-level X readout, unbiased leaked assignment, all-level ground reset and ideal lab-frame H01 preparation. This is a two-motif benchmark, not a full BB8 syndrome-round simulation or hardware reset calibration.',
        '', '## Decisions', '']
    if review.get('selected'):
        s=review['selected']
        lines.extend([f"Candidate rank {s['rank']}, output levels {s['cutoff']}; paired finite-reference compression bound {s['finite_reference_contrast_bound']:.9g}, observed-reference working bound {s['working_contrast_bound']:.9g} versus 8e-5.",
            'A candidate is portable only when the scientific status is PASS; a selected candidate alone does not override failed numerical checks.'])
    for c in review.get('comparisons',[]):
        lines.append(f"- {c['arm']} / {c['kind']}: {c['status']}; maximum quantum-record distance {c['maximum_quantum_record_distance']:.9g}.")
    if review.get('error'):
        lines.append(f"Execution limitation: `{review['error']}`. Partial results and attempted jobs are preserved.")
    lines.extend(['', 'Uniform compression bounds concern the finite reference. Time/basis margins are observed on the declared probes, not rigorous hardware or continuum uncertainty bounds. No generic round reuse, decoded QEC result or automatic full G6 admission is inferred.',
        '', '## Evidence', '', '- [Review](review.json), [closure](closure.json), [jobs](worker_jobs.csv), [instrument library](instrument_library.json).',
        '- [Registration](registration.json), [manifest](EXPORT_MANIFEST.json), [delivery checks](delivery_verification.json).',
        '- Protocol: [authorized eight-hour successor](../../PART_6_RESET_TRANSFER_8H.md).',
        '', f"Software tests: {software.get('tests','not recorded')}; failures {software.get('failures','not recorded')}; errors {software.get('errors','not recorded')}.",
        'Read-only verification: `scripts/verify_e6_reset_transfer_8h.py`.'])
    (record/'note.md').write_text('\n'.join(lines)+'\n')
    save(record/'EXPORT_MANIFEST.json',dict(files={str(p.relative_to(record)):sha(p) for p in sorted(record.rglob('*')) if p.is_file()},
        scope='Compact campaign evidence, generated report and admitted two-block operators if any; raw state arrays remain ignored and hash-inventoried.'))
    print(dict(record=str(record),status=review['status'],files=len(load(record/'EXPORT_MANIFEST.json')['files'])),flush=True)


if __name__=='__main__':
    export(ROOT/'results/e6'/load(ROOT/'configs/e6_reset_transfer_8h.json')['run_id'])
