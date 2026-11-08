"""Compact, hash-preserved Part 5 evidence and figures from saved results only."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path,value):
    with path.open('x') as stream:
        json.dump(value,stream,indent=2,allow_nan=False)
        stream.write('\n')


def figure(record,case_rows,summary,controls):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes = plt.subplots(1,3,figsize=(15,4.6),layout='constrained')
    colors = {'full':'#2878b5','no_parasitic':'#e1812c'}
    for arm in ('full','no_parasitic'):
        row = next(row for row in case_rows if row['job']==dict(context='sequence',arm=arm,levels=9,dt=.025,cutoff=22))
        t = [entry['time_ns'] for entry in row['trace']]
        axes[0].plot(t,[100*entry['instantaneous_isolated_basis_leakage_average'] for entry in row['trace']],
            label=arm,color=colors[arm])
        axes[1].plot(t,[entry['flux_Phi0'][0] for entry in row['trace']],color='#2878b5',alpha=.6)
        axes[1].plot(t,[entry['flux_Phi0'][2] for entry in row['trace']],color='#e1812c',alpha=.6)
    axes[0].set(xlabel='Absolute schedule time (ns)',ylabel='Sampled instantaneous-binary departure (%)',
        title='Finite-pulse local schedule\nDynamical spectators; no intermediate reset')
    axes[0].legend()
    axes[1].set(xlabel='Absolute schedule time (ns)',ylabel='Flux (Phi0)',title='Fixed candidate controls\nX0 blue; X1 orange')
    labels,errors = [],[]
    for row in summary.get('high_level_time_step_checks',[]):
        if '_full_' in row['reference']:
            labels.append(row['reference'].split('_')[0])
            errors.append(row['global_phase_aligned_operator_norm'])
    axes[2].bar(labels,errors,color='#2878b5')
    axes[2].axhline(2e-4,ls='--',color='#c83f49',label='Registered map tolerance')
    axes[2].set(yscale='log',ylabel='Global-phase-aligned map difference',
        title='L9: dt 0.05 vs 0.025 ns\nObserved differences, not certified errors')
    axes[2].legend(fontsize=8)
    for ax in axes:
        ax.grid(alpha=.2)
    fig.suptitle('Part 5 initial fixed-duration controls: implementation complete; numerical/gate checks remain blocked',fontsize=12)
    fig.savefig(record/'diagnostics.png',dpi=170)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id',required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*',args.run_id):
        parser.error('Use a simple run identifier')
    run = ROOT/'results/e5'/args.run_id
    inventory = load(run/'raw_inventory.json')
    for relative,digest in inventory.items():
        if sha(run/relative) != digest:
            raise ValueError(f'Raw record changed: {relative}')
    registration = load(run/'registration.json')
    changed_sources = []
    for relative,digest in registration['source_hashes'].items():
        if sha(run/'sources'/relative) != digest:
            raise ValueError(f'Registered source snapshot changed: {relative}')
        if sha(ROOT/relative) != digest:
            changed_sources.append(relative)
    record = ROOT/'docs/experiments'/args.run_id
    record.mkdir(exist_ok=False)
    for source in sorted(run.rglob('*')):
        if not source.is_file() or source.suffix == '.npz':
            continue
        target = record/source.relative_to(run)
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(source.read_bytes())
    summary = load(run/'summary.json')
    rows = [load(path) for path in sorted((run/'cases').glob('*/result.json'))] if (run/'cases').exists() else []
    table = []
    for row in rows:
        table.append(dict(**row['job'],average_target_overlap=row['metrics']['average_target_overlap'],
            average_final_leakage=row['metrics']['average_final_leakage'],worst_final_leakage=row['metrics']['worst_final_leakage'],
            sampled_intermediate_leakage=row['peak_sampled_instantaneous_leakage'],isometry_defect=row['propagated_isometry_defect'],
            integration_steps=row['steps'],numerical_isometry_check=row['numerical_isometry_check'],gate_functionality=row['gate_functionality']))
    if table:
        with (record/'cases.csv').open('x',newline='') as stream:
            writer = csv.DictWriter(stream,fieldnames=list(table[0]))
            writer.writeheader()
            writer.writerows(table)
    if summary['status']=='COMPLETED':
        figure(record,rows,summary,load(run/'controls.json'))
    resources = []
    for path in sorted(run.glob('*.resources.txt')):
        text = path.read_text()
        rss = re.search(r'Maximum resident set size \(kbytes\): (\d+)',text)
        resources.append(dict(stage=path.name,peak_RSS_KiB=int(rss[1]) if rss else None))
    save(record/'resource_summary.json',dict(stages=resources,
        maximum_stage_RSS_MiB=max((row['peak_RSS_KiB'] or 0 for row in resources),default=0)/1024,
        active_seconds=summary['active_seconds'],completed_propagation_cases=len(rows),
        historical_source_differences_from_current=changed_sources,
        source_policy='Original registered snapshots verified; later implementation revisions may differ and do not overwrite the old attempt'))
    (record/'exporter.py').write_bytes(Path(__file__).read_bytes())
    save(record/'EXPORT_MANIFEST.json',dict(source_run=str(run.relative_to(ROOT)),
        files={str(path.relative_to(record)):sha(path) for path in sorted(record.rglob('*')) if path.is_file()},
        note='Compact immutable tables/maps/logs/source snapshots. Full propagated isometries under ignored results, hashed by raw inventory. Later note.md and verification addenda are outside this manifest.'))
    print(json.dumps(dict(record=str(record),status=summary['status'],cases=len(rows),
        numerical_dynamics=summary.get('numerical_dynamics'),gate_functionality=summary.get('gate_functionality')),indent=2))


if __name__=='__main__':
    main()
