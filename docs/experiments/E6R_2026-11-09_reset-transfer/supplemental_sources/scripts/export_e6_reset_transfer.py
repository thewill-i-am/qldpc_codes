"""Export the completed E6R pilot and cost-limited stopping decision."""

from pathlib import Path
import csv
import xml.etree.ElementTree as ET
from pulse_calibration_worker import ROOT,load,save,sha
from pulse_pool_optimized import inventory


def main():
    config=load(ROOT/'configs/e6_reset_transfer.json')
    run=ROOT/'results/e6'/config['run_id']
    registration=load(run/'registration.json')
    review=load(run/'review.json')
    assert review['status']=='PILOT_COST_LIMITATION'
    for name,digest in {**registration['plan']['sources'],**registration['plan']['inputs']}.items():
        assert sha(ROOT/name)==sha(run/'sources'/name)==digest,name
    size,jobs=inventory(run)
    sessions=[load(p) for p in (run/'sessions').glob('*/completed.json')]
    audit=load(run/'cost_audit_execution.json')['wall_seconds']
    elapsed=sum(s['wall_seconds'] for s in sessions)+audit
    suites=ET.parse(run/'software_tests.xml').getroot()
    software={k:sum(int(s.get(k,0)) for s in suites.iter('testsuite')) for k in ('tests','failures','errors','skipped')}
    assert software['tests']==107 and software['failures']==software['errors']==0
    assert jobs==1 and elapsed<=config['limits']['campaign_wall_seconds'] and size<=config['limits']['disk_MiB']*1024**2
    save(run/'closure.json',dict(status=review['status'],jobs=jobs,active_seconds=elapsed,
        active_limit_seconds=config['limits']['campaign_wall_seconds'],raw_output_MiB=size/1024**2,
        failed_controller_sessions=sum(s['status']=='FAIL' for s in sessions),completed_propagation_jobs=1,
        full_two_block_comparison_executed=False,source_hashes_unchanged=True,
        qualification='Active execution includes the failed controller session and supplemental cost audit; software tests/export/read-only verification are reported separately. Forecast is not measured full-family runtime.'))
    raw={str(p.relative_to(run)):sha(p) for p in sorted(run.rglob('*')) if p.is_file()}
    save(run/'raw_inventory.json',raw)
    record=ROOT/'docs/experiments'/config['run_id']
    record.mkdir(exist_ok=False)
    # The only large new arrays are the pilot/basis; include them for readback.
    for name in [*raw,'raw_inventory.json']:
        target=record/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((run/name).read_bytes())
    rows=load(run/'input_domain_review.json')['checks']
    with (record/'input_domain_checks.csv').open('x',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for name in ('scripts/review_e6_transfer_pilot.py','scripts/export_e6_reset_transfer.py','scripts/verify_e6_reset_transfer.py',
        'tests/test_reset_transfer_records.py','scripts/analyze_e6_reset_transfer.py'):
        target=record/'supplemental_sources'/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes())
    save(record/'delivery_verification.json',dict(status='PASS',scope='Source seals, resource closure, completed pilot and explicit non-admission; no two-block scientific validation',
        software_tests=software,unexecuted_source='supplemental_sources/scripts/analyze_e6_reset_transfer.py'))
    save(record/'EXPORT_MANIFEST.json',dict(files={str(p.relative_to(record)):sha(p) for p in sorted(record.rglob('*')) if p.is_file()},
        scope='Completed pilot, input-domain diagnostics, controller failure and corrected cost closure. Later authored note is outside this manifest.'))
    print(dict(record=str(record),files=len(load(record/'EXPORT_MANIFEST.json')['files']),status=review['status']))


if __name__=='__main__':
    main()
