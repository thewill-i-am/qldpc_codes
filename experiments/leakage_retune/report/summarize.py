#!/usr/bin/env python3
"""Publish the completed frozen grid or verify its portable numerical readback."""
import argparse
import csv
from dataclasses import asdict
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
for key in ('OPENBLAS','MKL','OMP','BLIS'):
    os.environ[key+'_NUM_THREADS'] = '1'

import evidence as e
from evidence import HERE, OUT, PINS, ROLES, checked, load, np, rel, require, sha
from presentation import chart, markdown

DEST = HERE/'frozen-grid-v1'


def write_json(p, value):
    p.write_text(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+'\n', encoding='utf8')


def preflight():
    require(set(PINS)=={80,100,120,160} and ROLES=={'reference':(9,.00625),'time':(9,.0125),'basis':(11,.0125)},
            'Unrecognized final grid version')
    missing = [f'd{g}-{r}' for g in PINS for r in ROLES
               if any(not (OUT/f'd{g}-{r}'/f).is_file() for f in e.FILES|{'result.json'})]
    require(not missing, 'Frozen grid incomplete; no report published. Missing receipts or inputs: '+', '.join(missing))


def metrics(g):
    return {**asdict(g),'scalar_pass':g.passed}


def package_summary(stage, *, compact):
    """Full mode extracts small arrays; compact mode reads only the package + tracked worktree."""
    baselines, w = e.originals(), e.archived_wave()
    rows, comparisons = [], []
    nominal_freq = {}
    for gap in sorted(PINS):
        series = {}
        for role,(levels,dt) in ROLES.items():
            name = f'd{gap}-{role}'
            dest = stage/'readback'/name
            src = dest if compact else OUT/name
            try:
                r, frame = e.check_contract(src,gap,role,w,compact)
                # All gaps use the nominal isolated frame for a given truncation.
                freq = frame['nominal_f01_GHz']
                e.close(freq,nominal_freq.setdefault(levels,freq),'Nominal frequency convention')
                if not compact:
                    dest.mkdir(parents=True)
                    for f in ('plan.json','result.json','controls.json','candidate.json'):
                        shutil.copyfile(src/f,dest/f)
                        checked(dest/f, r['files'][f] if f!='result.json' else sha(src/f))
                    with np.load(src/'endpoint.npz',allow_pickle=False) as full:
                        a = e.extract(full,levels)
                    np.savez_compressed(dest/'small.npz',**a)
                with np.load(dest/'small.npz',allow_pickle=False) as a:
                    after, iso, mean, worst = e.readback(a,r,frame)
                    series[role] = (a['computational_map'],after,iso)
                before, origin = baselines[gap,role]
                rows.append(dict(gap_um=gap,role=role,levels_per_mode=levels,max_step_ns=dt,
                    original=metrics(before),retuned=metrics(after),
                    mean_reduction_fraction=before.mean_leakage_fraction-after.mean_leakage_fraction,
                    worst_reduction_fraction=before.worst_leakage_fraction-after.worst_leakage_fraction,
                    mean_relative_reduction_percent=100*(1-after.mean_leakage_fraction/before.mean_leakage_fraction),
                    worst_relative_reduction_percent=100*(1-after.worst_leakage_fraction/before.worst_leakage_fraction),
                    overlap_gain_fraction=after.target_overlap_fraction-before.target_overlap_fraction,
                    reconstructed_mean_leakage_fraction=mean,reconstructed_worst_leakage_fraction=worst,
                    max_isometry_norm=iso, original_source=origin, candidate_path=rel(e.candidate_path(gap)),
                    candidate_source_sha256=PINS[gap][1], waveform_canonical_sha256=frame['waveform_sha256'],
                    readback_dir=f'readback/{name}', result_sha256=sha(dest/'result.json'),
                    raw_files_sha256=r['files'], small_npz_sha256=sha(dest/'small.npz')))
            except Exception as exc:
                raise ValueError(f'{name}: {exc}') from exc
        comparisons.extend(e.refinement(gap,right,series['time'],series[right]) for right in ('reference','basis'))
    maxima = {k:max(c[k] for c in comparisons) for k in ('global_phase_aligned_operator_norm','mean_shift_fraction',
                   'worst_shift_fraction','overlap_shift_fraction','max_isometry_norm')}
    return dict(schema='bb8.leakage_retune.frozen_grid.v1',arm='full',modes=4,charge_cutoff_N=22,cycles=1,
        input_dimension=16, target='(a,b,c,d) -> (a,b xor a,c,d xor c), order X0,D4,X1,D5',
        original_waveform_canonical_sha256=e.Q2_WAVE_PIN, ml_selection_path=rel(e.ML/'selected_reference.json'),
        ml_selection_sha256=e.SELECTION_PIN, validation_root=rel(OUT), freeze_parent_commit='1f995bc15b77531ad9250cfa1c5143931d0c81a2',
        source_sha256={rel(p):sha(p) for p in (e.CONFIG,e.EXP/'final_grid.py',e.EXP/'FREEZE.md',HERE/'evidence.py',
                          HERE/'presentation.py',HERE/'summarize.py')},
        start_ns=w['start_ns'],end_ns=w['end_ns'],duration_ns=w['physical_duration_ns'],
        correction_anchors_per_hold=65, correction_abs_limit_Phi0=.015,
        method='One pinned candidate per spacing, full four-mode direct split replay. Same idle-dressed inputs and endpoint readout; no renormalization. Mean = 1 − mean(s²); coherent worst = 1 − min(s²); s are singular values of the fixed-frame end map.',
        scope='Closed-system, one gate block; no calibrated bandwidth, open-system noise, logical-risk or QEC inference.',
        units='Probabilities are fractions unless explicitly percent. Reduction = original − retuned; overlap gain = retuned − original. Relative reduction (%) = 100 × reduction / original. Operator and isometry norms are dimensionless.',
        targets_fraction=e.CFG['targets'], numerical_limits=e.NUM, roles=rows, refinements=comparisons, maxima=maxima,
        reference_scalar_pass_count=sum(x['retuned']['scalar_pass'] for x in rows if x['role']=='reference'),
        all_roles_scalar_pass=all(x['retuned']['scalar_pass'] for x in rows),
        numerical_pass_count=sum(x['numerical_pass'] for x in comparisons),
        all_refinements_pass=all(x['numerical_pass'] for x in comparisons))


def write_csv(path, rows):
    with path.open('w',newline='',encoding='utf8') as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def inventory(folder):
    return {str(p.relative_to(folder)):sha(p) for p in sorted(folder.rglob('*'))
            if p.is_file() and p != folder/'manifest.json'}


def compare_summary(actual, recorded, field='summary'):
    # Different LAPACK/BLAS builds may differ at the last decimal. Hashes,
    # booleans, labels and row counts are always exact, decisions never rounded.
    if isinstance(actual,dict):
        require(actual.keys()==recorded.keys(),f'{field} fields differ')
        for k in actual:
            compare_summary(actual[k],recorded[k],field+'.'+k)
    elif isinstance(actual,list):
        for i,(a,b) in enumerate(zip(actual,recorded,strict=True)):
            compare_summary(a,b,f'{field}[{i}]')
    elif type(actual) is float:
        require(type(recorded) in (int,float) and abs(actual-recorded)<1e-12,f'{field} differs')
    else:
        require(type(actual) is type(recorded) and actual==recorded,f'{field} differs')


def verify():
    require(DEST.is_dir(), f'No completed package at {DEST}')
    require(inventory(DEST)==load(DEST/'manifest.json'), 'Package byte manifest mismatch')
    rebuilt = package_summary(DEST, compact=True)
    compare_summary(rebuilt,load(DEST/'summary.json'))
    print('Verified 12 compact role readbacks, 12 like-role baselines and 8 refinements.')


def publish():
    preflight()
    with TemporaryDirectory(prefix='.summarize-',dir=HERE) as t:
        work = Path(t)
        stage = work/'bundle'
        stage.mkdir()
        s = package_summary(stage, compact=False)
        write_json(stage/'summary.json',s)
        flat = []
        for row in s['roles']:
            x = {k:v for k,v in row.items() if not isinstance(v,dict)}
            for side in ('original','retuned'):
                x.update({side+'_'+k:v for k,v in row[side].items()})
            x.update({'original_'+k:row['original_source'][k] for k in ('path','field','sha256')})
            flat.append(x)
        write_csv(stage/'roles.csv',flat)
        write_csv(stage/'refinements.csv',s['refinements'])
        (stage/'report.md').write_text(markdown(s),encoding='utf8')
        os.environ['MPLCONFIGDIR'] = str(work/'mpl')
        chart(stage/'comparison.pdf',s)
        write_json(stage/'manifest.json',inventory(stage))
        if DEST.exists():
            verify()
            compare_summary(s,load(DEST/'summary.json'))
            print('Existing package agrees with the full-grid readback.')
        else:
            stage.rename(DEST)
            print(f'Published {rel(DEST)}/report.md')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify',action='store_true',help='use only the compact bundle and tracked worktree')
    args = parser.parse_args()
    try:
        verify() if args.verify else publish()
    except (ValueError,FileNotFoundError) as exc:
        parser.exit(1,f'{exc}\n')
