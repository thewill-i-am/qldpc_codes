"""Export Q2 shot-failure probabilities from the saved three-role grids."""
import csv
import argparse
import hashlib
import itertools
import json
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('root', type=Path)
parser.add_argument('dest', type=Path)
parser.add_argument('--four-gaps', action='store_true', help='Include the 31894aa 160 µm follow-up')
args = parser.parse_args(); root, dest = args.root, args.dest
out = root / 'docs/experiments/E9S_2026-11-29_q2-intake/lecture-data'
pins = {
    'exact_decoder_grid.csv': '76be235008a284dea95dfb172e0f127262e79cf280ad9c4dafb759ba4ae19a19',
    'd80-three-role-exact-diagnostic.json': 'bf032ed183d691830af2e9eab9f1e1077a0d9f8d51678dd583592eeed8088c98',
    'd120-three-role-exact-diagnostic.json': '05983e01b61bb706edf48626b8fc25e639af99c0e480bc31da8feb0259a9ebc9',
    'd160-three-role-exact-diagnostic.json': '055c21c41018761ed1c770843d6942ced9d751bee242df162ff5863b7eb8792b',
}

def checked(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != pins[path.name]:
        raise ValueError(f'Source digest changed: {path}')
    return path

nominal = checked(root/'docs/experiments/E8V_2026-11-10_reachable-decoder-comparison/exact_decoder_grid.csv')
with nominal.open() as f:
    nominal_rows = {(r['role'],r['basis'],r['bridge'],float(r['leaked_one']),float(r['scale']),r['arm']):r
                    for r in csv.DictReader(f)}
roles = {'time':(9,.0125),'reference':(9,.00625),'basis':(11,.0125)}
rows = []
gaps = (80,100,120,160) if args.four_gaps else (80,100,120)
for gap in gaps:
    if gap != 100:
        folder = root/'docs/experiments/E9S_2026-11-30_d160' if gap==160 else out
        grid=json.loads(checked(folder/f'd{gap}-three-role-exact-diagnostic.json').read_text())
        assert grid['spacing_um']==gap and grid['evidence']=='DIAGNOSTIC_ONLY'
    for role,(levels,dt) in roles.items():
        if gap!=100:
            by_key = {(r['basis'],r['bridge'],r['leaked_one'],r['decoder']):r for r in grid['rates'][role]}
            assert len(by_key)==24
        for b,bridge,p,decoder in itertools.product(('x','z'),('dark','randomize'),(0.,.5,1.),('BP_OSD','BP_LSD')):
            if gap==100:
                prefix=role,b,bridge,p
                rates=[float(nominal_rows[(*prefix,a,arm)][decoder]) for a,arm in
                       [(1.,'correlated'),(1.,'matched_independent'),(0.,'correlated')]]
            else:
                r=by_key[b,bridge,p,decoder]
                rates=[r[k] for k in ('full','independent_full','no_parasitic')]
            assert all(0<v<1 for v in rates)
            rows.append((gap,role,levels,dt,b,bridge,p,decoder,*rates))
fine=[r for r in rows if r[1]=='reference']
assert len(rows)==72*len(gaps) and len(fine)==24*len(gaps) and round(max(r[-3]/r[-1] for r in fine),5)==1.01943
with dest.open('w',newline='',encoding='utf-8') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(('gap_um','role','levels_per_transmon','time_step_ns','memory_basis','leaked_gate_rule',
                'prob_one_if_leaked','decoder','p_full','p_matched_to_full','p_off'))
    w.writerows(rows)
