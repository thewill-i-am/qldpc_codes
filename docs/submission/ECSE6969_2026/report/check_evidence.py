"""Check current tables/prose, preserved plotting data and vector-figure hashes."""

import csv
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
EXP = ROOT / 'docs/experiments'
FINAL = ROOT / 'docs/final/BB8_FINAL_2026-11-10'
FOURTH = EXP / 'E9S_2026-11-30_d160'
RETUNE = ROOT / 'experiments/leakage_retune'
TEX = (HERE / 'Final_Report.tex').read_text(encoding='utf-8')
PLOT_TEX = (HERE / 'before_fig6_final/Final_Report.tex').read_text(encoding='utf-8')


def csvrows(path):
    with path.open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))


def load(path):
    return json.loads(path.read_text())


def table(label):
    body = TEX.split(r'\label{tab:' + label + '}', 1)[1].split(r'\end{tabular}', 1)[0]
    return [r.replace('$', '').split(' & ') for r in re.findall(r'^([\d.]+ & .+?)\\\\', body, re.M)]


def plot(name):
    block = re.search(r'\\pgfplotstableread\{([^{}]+)\}\\' + name + r'\b', PLOT_TEX)[1]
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
    gates = load(RETUNE/'report/frozen-grid-v1/summary.json')['roles']
    for gap, *values in table('gate'):
        r, = [r for r in gates if r['role']=='reference' and r['gap_um']==int(gap)]
        assert values == [f'{100*r[policy][metric]:.5f}' for metric in ('worst_leakage_fraction','mean_leakage_fraction','target_overlap_fraction') for policy in ('original','retuned')]
    q1=csvrows(RETUNE/'logical/q1-v1/rates.csv'); q2=csvrows(RETUNE/'logical/four-gap-v1/rates.csv')
    for basis in 'xz':
        for gap,*bars in plot('retuneSpacing'+basis.upper()):
            six=[r for r in q2 if (r['gap_um'],r['basis'],r['role'],r['decoder'])==(gap,basis,'reference','BP_OSD')]; assert len(six)==6
            mid,=[r for r in six if r['bridge']=='dark' and float(r['leaked_one'])==.5]
            v=[100*x for k in ('p_retuned','p_retuned_matched','p_retuned_off') for x in (float(mid[k]),min(float(r[k]) for r in six),max(float(r[k]) for r in six))]
            assert bars == [f'{x:.6f}' for x in v]
    for gap,c,g in plot('emgaps'):
        m=load(ROOT/'data/em/bb8_glass_h2_p3_final.json' if gap=='100' else EXP/f'E9S_2026-11-27_spacing-em/d{gap}/dan_{gap}.json')
        assert c==f"{-1e18*m['C_F'][1][3]:.2f}" and g==f"{4*(1.602176634e-19)**2/6.62607015e-34*m['C_inverse_per_F'][1][3]/1e6:.6f}"
    for a,*v in plot('retunecoupling'):
        assert v==[f'{100*float(r[k]):.6f}' for b in 'xz' for r in q1 if (float(r['scale']),r['basis'],r['decoder'],r['bridge'],float(r['leaked_one']))==(float(a),b,'BP_OSD','dark',.5) for k in ('p_full','p_matched')]
    for gap,*v in plot('policydata'):
        assert v==[f'{100*float(r[k]):.6f}' for b in 'xz' for r in q2 if (r['gap_um'],r['basis'],r['role'],r['decoder'],r['bridge'],float(r['leaked_one']))==(gap,b,'reference','BP_OSD','dark',.5) for k in ('p_fixed','p_retuned')]

    leak = csvrows(EXP / 'E9L_2026-11-30_leakage-reset/summary.csv') + csvrows(FOURTH / 'leakage_reset.csv')
    for basis in 'XZ':
        row, = [r for r in leak if (r['gap_um'], r['basis']) == ('120', basis)]
        assert f"{100*float(row['p_L_given_F']):.2f}" in TEX
        assert f"{float(row['delta_pp']):.6f}" in TEX

    bb72 = csvrows(EXP / 'BB8_2026-11-24_bravyi_benchmark_reproduction/statistics/production/summary.csv')
    for cells, row in zip(table('bb72'), bb72, strict=True):
        expected = [row['p'], f"{row['failures']}/{int(row['shots']):,}",
                         f"{float(row['p_L']):.6f}",
                         f"[{float(row['p_L_ci95_lo']):.6f},{float(row['p_L_ci95_hi']):.6f}]",
                         f"{float(row['graph_p_L']):.6f}",
                          f"[{float(row['conditional_ratio_lo']):.4f},{float(row['conditional_ratio_hi']):.4f}]"]
        assert cells == [re.sub(r'(?<!\d)0(?=\.)', '', cell) for cell in expected]
    evidence = load(HERE / 'revision_evidence.json')
    for near, mutual, charge in table('emsensitivity'):
        row = evidence['em']['cases'][f'h{near}_p3']
        assert (mutual, charge) == (f"{row['mutual_aF']:.5f}", f"{row['charge_coefficient_MHz']:.8f}")
    for comparison in evidence['em']['comparisons']:
        for key in ('mutual_aF_change_percent', 'charge_coefficient_MHz_change_percent'):
            assert f"{comparison[key]:+.4f}" in TEX
    nominal = [r for r in q1 if (float(r['scale']),r['decoder'],r['bridge'],float(r['leaked_one'])) == (1,'BP_OSD','dark',.5)]
    assert len(nominal) == 2
    for r in nominal:
        assert f"{abs(100*(float(r['p_full'])-float(r['p_matched']))):.5f} percentage points" in TEX
    print('Verified retuned curves, original/retuned four-gap rates and gate metrics, original reset cases and BB72.')
    print('Verified nominal EM sensitivity table, percentage changes and abstract contrasts.')


def check_figures():
    provenance = load(HERE / 'figures/provenance.json')
    assert len(provenance['figures']) == 6
    for item in provenance['figures']:
        assert hashlib.sha256((HERE / item['file']).read_bytes()).hexdigest() == item['sha256']
    print('Verified six vector extracts against their intake hashes; plot-number checks use the preserved plotting source.')


if __name__ == '__main__':
    check_q1()
    check_q2()
    check_tables()
    check_figures()
