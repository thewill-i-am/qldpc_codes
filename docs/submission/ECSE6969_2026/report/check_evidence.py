"""Read-only check of the submission's displayed numbers against the compact archives."""

import csv
import json
import re
from collections import defaultdict
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
EXP = ROOT / 'docs/experiments'
FINAL = ROOT / 'docs/final/BB8_FINAL_2026-11-10'
FOURTH = EXP / 'E9S_2026-11-30_d160'
TEX = (HERE / 'Final_Report.tex').read_text(encoding='utf-8')


def csvrows(path):
    with path.open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))


def load(path):
    return json.loads(path.read_text())


def table(label):
    body = TEX.split(r'\label{tab:' + label + '}', 1)[1].split(r'\end{tabular}', 1)[0]
    return [r.replace('$', '').split(' & ') for r in re.findall(r'^([\d.]+ & .+?)\\\\', body, re.M)]


def plot(name):
    block = re.search(r'\\pgfplotstableread\{([^{}]+)\}\\' + name + r'\b', TEX)[1]
    return [line.split() for line in block.strip().splitlines()[1:]]


def check_q1():
    rows = csvrows(FINAL / 'coupling_grid.csv')
    rates = {(float(r['scale']), r['basis'], r['bridge'], float(r['leaked_one']), r['arm']):
             float(r['exact_finite_model_rate']) for r in rows}
    assert len(rates) == 120
    own_zero = [v / rates[0, *k[1:]] for k, v in rates.items()]
    assert (round(min(own_zero), 6), round(max(own_zero), 6)) == (0.990992, 1.021549)
    points = plot('couplingdata')
    assert [float(r[0]) for r in points] == [0, .25, .5, .75, 1]
    for a, *series in points:
        expected = [rates[float(a), b, 'dark', .5, arm] for b in 'xz'
                    for arm in ('correlated', 'matched_independent')]
        assert series == [f'{100*v:.6f}' for v in expected]
    print('Q1: 20 plotted points; 120 own-zero ratios; range', min(own_zero), max(own_zero))


def check_q2():
    rows = csvrows(ROOT / 'Final_Report_Q2_four_gap_rates.csv')
    ref = [r for r in rows if r['role'] == 'reference']
    assert len(rows) == 288 and len(ref) == 96
    maximum = max(float(r['p_full']) / float(r['p_off']) for r in ref)
    assert round(maximum, 5) == 1.01943
    ranks = defaultdict(dict)
    for r in rows:
        if r['decoder'] == 'BP_OSD':
            key = tuple(r[k] for k in ('role', 'memory_basis', 'leaked_gate_rule', 'prob_one_if_leaked'))
            ranks[key][int(r['gap_um'])] = float(r['p_full'])
    assert len(ranks) == 36
    for group in ranks.values():
        assert set(group) == {80, 100, 120, 160} and min(group, key=group.get) == 160
    for basis in 'xz':
        for gap, *bars in plot('spacing' + basis.upper()):
            six = [r for r in ref if (r['decoder'], r['memory_basis'], r['gap_um']) == ('BP_OSD', basis, gap)]
            middle, = [r for r in six if r['leaked_gate_rule'] == 'dark' and float(r['prob_one_if_leaked']) == .5]
            expected = []
            for arm in ('p_full', 'p_matched_to_full', 'p_off'):
                values = [float(r[arm]) for r in six]
                expected.extend([float(middle[arm]), min(values), max(values)])
            assert bars == [f'{100*v:.6f}' for v in expected]
    print('Q2: 24 markers and six-rule ranges; 12/12 lowest at 160 µm at each resolution;',
          '96 reference ratios; maximum', maximum)


def check_tables():
    for gap, *values in table('gate'):
        if gap == '100':
            matrix = load(ROOT / 'data/em/bb8_glass_h2_p3_final.json')
            folder = EXP / 'ML_2026-11-09_coherent-memory-loop'
            paths = load(folder / 'selected_reference.json')['finest_results']
            full, off = [load(folder / paths[a])['best']['cycles'][0]['metrics'] for a in ('full', 'no_parasitic')]
        else:
            matrix = load(EXP / f'E9S_2026-11-27_spacing-em/d{gap}/dan_{gap}.json')
            folder = FOURTH if gap == '160' else EXP / 'E9S_2026-11-29_q2-intake/lecture-data'
            gates = load(folder / f'd{gap}-three-role-exact-diagnostic.json')['gates']
            full, off = [gates[f'{a}/reference']['metrics'] for a in ('full', 'no_parasitic')]
        assert matrix['terminal_order'] == ['X0', 'D4', 'X1', 'D5']
        c = -1e18 * matrix['C_F'][1][3]
        g = 4*(1.602176634e-19)**2 / 6.62607015e-34 * matrix['C_inverse_per_F'][1][3] / 1e6
        pct = [full[k] for k in ('average_target_overlap', 'average_final_leakage', 'worst_final_leakage')]
        assert values == [f'{c:.2f}', f'{g:.6f}', *(f'{100*x:.3f}' for x in [*pct, off['worst_final_leakage']])]

    leak = csvrows(EXP / 'E9L_2026-11-30_leakage-reset/summary.csv') + csvrows(FOURTH / 'leakage_reset.csv')
    for gap, basis, *cells in table('reset'):
        row, = [r for r in leak if (r['gap_um'], r['basis']) == (gap, basis)]
        columns = zip(('p_L', 'p_F_given_L', 'p_L_given_F', 'p_F', 'p_F_reset'), (6, 3, 5, 6, 6))
        expected = [f'{100*float(row[k]):.{d}f}' for k, d in columns]
        assert cells == expected + [f"{float(row['delta_pp']):+.6f}"]

    bb72 = csvrows(EXP / 'BB8_2026-11-24_bravyi_benchmark_reproduction/statistics/production/summary.csv')
    for cells, row in zip(table('bb72'), bb72, strict=True):
        ratio, lo, hi = (row[k] for k in ('local_to_graph_center_ratio', 'conditional_ratio_lo', 'conditional_ratio_hi'))
        if row['p'] == '0.003':
            assert all(v in TEX for v in (ratio, lo, hi, f'{.8-float(lo):.6f}'))
        if row['p'] == '0.005':
            assert f'{float(hi)-1.25:.6f}' in TEX
        assert cells[:6] == [row['p'], f"{row['failures']}/{int(row['shots']):,}",
                             f"{float(row['p_L']):.9f}", f"{float(row['graph_p_L']):.9f}",
                             f'{float(ratio):.6f}', f'[{float(lo):.6f},{float(hi):.6f}]']
    print('Tables: four Maxwell matrices and gate metrics, four reset cases, three BB72 graph comparisons verified.')


if __name__ == '__main__':
    check_q1()
    check_q2()
    check_tables()
