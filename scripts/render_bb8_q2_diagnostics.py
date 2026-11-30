#!/usr/bin/env python3
"""Draw finite-grid Q2 diagnostics from verified EM and BB8 rate artifacts."""

import argparse
import csv
from hashlib import file_digest
import json
from pathlib import Path
import tempfile
import time

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.ticker import FormatStrFormatter
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'results/bb8_q2_fixed_395d887'
DISTANCES = (80, 100, 120)
PINNED = {
    OUT / 'single-role-exact-risk-80-100-120.json': '241cb16b559d5ebc1f974929a2d8a06352777e661b61e3e5b1f0d676a515dbb3',
    ROOT / 'data/em/bb8_glass_h2_p3_final.json': '40a152806b611634137862c09c4e21d9e0204ccfd174432eb530edb8ed5c7235',
    ROOT / 'docs/experiments/E9S_2026-11-27_spacing-em/d80/dan_80.json': '8c7cdc59066bb0074a5563faea9d9c0932d7b06882c59bf9e811fd2a44f49a40',
    ROOT / 'docs/experiments/E9S_2026-11-27_spacing-em/d120/dan_120.json': '7998e241dc32446345df6516b4d4707222665f55cf515c8e25bd76acbd5e2a5b',
    ROOT / 'docs/experiments/E8V_2026-11-10_reachable-decoder-comparison/exact_decoder_grid.csv': '76be235008a284dea95dfb172e0f127262e79cf280ad9c4dafb759ba4ae19a19',
}
BASE, ANCHOR, D80, D120, E8V = PINNED
INK, BLUE, ORANGE, PURPLE, GRAY, RED = '#172e43', '#226c9b', '#9f4a13', '#664594', '#576675', '#a1323d'
ARMS = {
    'full': ('Full', BLUE, 'o', -4),
    'independent_full': ('Own-matched independent', ORANGE, 's', 0),
    'no_parasitic': ('Cross-pair terms off', PURPLE, 'D', 4),
}
STYLES = {'font.family': 'DejaVu Sans', 'font.size': 11, 'axes.labelcolor': INK, 'text.color': INK,
          'axes.spines.top': False, 'axes.spines.right': False, 'axes.edgecolor': '#c6d5de',
          'xtick.color': INK, 'ytick.color': INK, 'svg.fonttype': 'none', 'svg.hashsalt': 'bb8-q2-diagnostic-v1',
          'figure.facecolor': 'white', 'pdf.fonttype': 42}


def sha(path):
    with path.open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def load(path, pin=None):
    if pin and sha(path) != pin:
        raise ValueError(f'Source digest differs: {path}')
    return json.loads(path.read_text(encoding='utf-8'))


def plot_id(gap):
    return OUT / f'd{gap}-three-role-exact-diagnostic.json'


def grid(gap):
    path = plot_id(gap)
    result = load(path)
    if (result['kind'] != 'q2-local-fixed-control-split-only-grid-v1' or result['spacing_um'] != gap
            or result['evidence'] != 'DIAGNOSTIC_ONLY' or result['decision']['admitted'] is not False
            or set(result['rates']) != {'time', 'reference', 'basis'}):
        raise ValueError(f'Unexpected three-role rate input: {path}')
    pins = result['endpoint_checkpoints']
    if set(pins) != {f'{a}/{r}' for a in ('full', 'no_parasitic') for r in ('time', 'reference', 'basis')}:
        raise ValueError('Missing endpoint checkpoint pin')
    for name, digest in pins.items():
        arm, role = name.split('/')
        endpoint = OUT / f'd{gap}-{arm}-{role}-split-screen' / 'checkpoint.json'
        if sha(endpoint) != digest:
            raise ValueError(f'Changed checkpoint for {gap} µm: {name}')
    return result


def canvas(title, subtitle, n, foot):
    fig, axes = plt.subplots(1, n, figsize=(12.8, 5.3))
    fig.subplots_adjust(left=.095, bottom=.22, right=.965, top=.74, wspace=.32)
    fig.text(.065, .925, title, fontsize=20, weight='bold')
    fig.text(.065, .865, subtitle, fontsize=11, color=GRAY)
    fig.text(.065, .06, foot, fontsize=9.5, color=GRAY)
    return fig, np.atleast_1d(axes)


def axis(ax, ylabel, *, integer=True):
    ax.set(xlim=(71, 169), xticks=(80, 100, 120, 160), xticklabels=('80', '100', '120', '160\nPending'),
           xlabel='Physical row separation (µm)', ylabel=ylabel)
    ax.tick_params(length=0)
    ax.axvspan(150, 169, color='#eef2f4', zorder=0)
    ax.grid(axis='y', color='#dce4ea', zorder=0)
    ax.set_axisbelow(True)
    if not integer:
        ax.yaxis.set_major_formatter(FormatStrFormatter('%.2f'))


def em_plots(matrices):
    fig, axes = canvas('Q2 | Physical separation changes capacitive coupling',
        'Primary h2/p3 extractions · same chip footprint and material stack', 2,
        'Points are EM extractions at the indicated geometries. Full mesh/domain sensitivity is pending.')
    descriptions = [('D4–D5 mutual capacitance (aF)', lambda C: -C[1, 3]*1e18, 2),
                    ('D4–D5 charge coefficient in H/h (MHz)',
                     lambda C: 4*1.602176634e-19**2/6.62607015e-34*np.linalg.inv(C)[1, 3]/1e6, 4)]
    for ax, (label, fun, digits) in zip(axes, descriptions, strict=True):
        axis(ax, label)
        y = [fun(matrices[d]) for d in DISTANCES]
        ax.scatter(DISTANCES, y, s=58, c=BLUE, marker='o', zorder=3)
        for x, value in zip(DISTANCES, y, strict=True):
            ax.annotate(f'{value:.{digits}f}', (x, value), xytext=(0, 11), textcoords='offset points', ha='center')
        width = max(y)-min(y)
        ax.set_ylim(min(y)-.18*width, max(y)+.34*width)
    return fig


def gate_plots(gates):
    fig, axes = canvas('Q2 | Gate performance with the same 100 µm pulses',
        'One four-transmon gate block per arm · L9, Δt = 0.0125 ns · fixed waveform', 3,
        'Targets: ≥99% overlap and ≤0.10% for each leakage metric. Only the 120 µm overlap passes.')
    fields = [('Target overlap (%)', 'average_target_overlap', 99), ('Mean leakage (%)', 'average_final_leakage', .1),
              ('Worst leakage (%)', 'worst_final_leakage', .1)]
    for ax, (label, field, target) in zip(axes, fields, strict=True):
        axis(ax, label, integer=False)
        ys = []
        for a in ('full', 'no_parasitic'):
            name, color, marker, _ = ARMS[a]
            sign = -3 if a == 'full' else 3
            values = [100*gates[str(d)][a]['metrics'][field] for d in DISTANCES]
            ax.scatter([d+sign for d in DISTANCES], values, s=48, color=color, marker=marker, label=name, zorder=3)
            ys.extend(values)
        ax.axhline(target, ls='--', color=RED, lw=1.15, label='Gate target')
        lo, hi = min(target, *ys), max(target, *ys)
        ax.set_ylim(max(0., lo-.14*(hi-lo)), hi+.23*(hi-lo))
    axes[1].legend(loc='upper center', bbox_to_anchor=(.5, 1.22), ncol=3, frameon=False, fontsize=10)
    return fig


def row_index(rows, basis):
    chosen = [r for r in rows if r['basis'] == basis and r['decoder'] == 'BP_OSD']
    idx = {(r['bridge'], r['leaked_one']): r for r in chosen}
    if len(chosen) != 6 or set(idx) != {(mode, x) for mode in ('dark','randomize') for x in (0., .5, 1.)}:
        raise ValueError('Incomplete BP+OSD hypothesis grid')
    if any(not (0 <= r[a] <= 1) for r in chosen for a in ARMS):
        raise ValueError('Invalid logical probability')
    return idx


def anchor_rows(role):
    with E8V.open(newline='', encoding='utf-8') as f:
        src = list(csv.DictReader(f))
    outputs = []
    for basis in ('x', 'z'):
        for bridge in ('dark','randomize'):
            for p in (0., .5, 1.):
                s = {(float(r['scale']), r['arm']): float(r['BP_OSD']) for r in src
                     if (r['basis'], r['bridge'], float(r['leaked_one']), r['role']) == (basis, bridge, p, role)}
                outputs.append(dict(basis=basis, bridge=bridge, leaked_one=p, decoder='BP_OSD',
                                    full=s[1., 'correlated'], independent_full=s[1., 'matched_independent'],
                                    no_parasitic=s[0., 'correlated']))
    return outputs


def risk_plots(rates, role):
    numeric = 'L9, Δt = 0.00625 ns' if role == 'reference' else 'L9, Δt = 0.0125 ns'
    fig, axes = canvas('Q2 | Decoded BB8 logical failure versus spacing',
        f'Fixed 100 µm pulses · BP+OSD · {numeric} · exact conditional probabilities', 2,
        'Markers: dark continuation with a fair leaked bit. Bars: range over six leakage responses. Diagnostic only.')
    ys = []
    for ax, basis in zip(axes, ('x','z'), strict=True):
        axis(ax, f'{basis.upper()} memory: failure per shot (%)', integer=False)
        for d in DISTANCES:
            ix = row_index(rates[str(d)], basis)
            for a,(label,color,marker,offset) in ARMS.items():
                values = [100*r[a] for r in ix.values()]
                example = 100*ix['dark', .5][a]
                ys.extend(values)
                ax.errorbar(d+offset, example, yerr=[[example-min(values)],[max(values)-example]], fmt=marker,
                            color=color, capsize=3.5, lw=1.4, ms=6,
                            label=label if d == DISTANCES[0] else None, zorder=3)
    for ax in axes:
        ax.set_ylim(min(ys)-.032, max(ys)+.032)
    axes[0].legend(loc='upper left', bbox_to_anchor=(0, 1.19), ncol=3, frameon=False, fontsize=10)
    return fig


def precision_plot(results):
    fig, axes = canvas('Q2 | Observed sensitivity to numerical resolution',
        'Absolute BP+OSD full-arm movement at the same distance and leakage response', 2,
        'Range over the six matched contexts. Separate numerical diagnostics, not an EM error or confidence interval.')
    for ax, b in zip(axes, ('x','z'), strict=True):
        axis(ax, f'{b.upper()} memory: absolute change (percentage points)')
        for d in DISTANCES:
            if d == 100:
                roles = {r: anchor_rows(r) for r in ('reference','time','basis')}
            elif d in results:
                roles = results[d]['rates']
            else:
                continue
            old = row_index(roles['time'], b)
            for role, label, color, offset in (('reference', 'Half time step', BLUE, -2.5), ('basis', '11 levels', ORANGE, 2.5)):
                new = row_index(roles[role], b)
                shifts = [100*abs(new[k]['full']-old[k]['full']) for k in old]
                y = 100*abs(new['dark', .5]['full']-old['dark', .5]['full'])
                ax.errorbar(d+offset, y, yerr=[[y-min(shifts)],[max(shifts)-y]], fmt='o', color=color,
                            capsize=3.5, lw=1.4, label=label if d == 100 else None)
        ax.set_ylim(bottom=0)
        ax.legend(frameon=False, ncol=2, loc='upper left', bbox_to_anchor=(0,1.15), fontsize=9)
    return fig


def render(available):
    for path, pin in PINNED.items():
        if sha(path) != pin:
            raise ValueError(f'Source digest differs: {path}')
    base = load(BASE)
    if base['disposition'] != 'DIAGNOSTIC_ONLY' or base['role'] != 'time':
        raise ValueError('Unexpected single-role rate input')
    results = {d: grid(d) for d in available}
    title = 'q2-figures-single-role' if not available else (
        'q2-figures-three-role' if set(available) == {80, 120} else f'q2-figures-refined-{available[0]}')
    output = OUT / title
    if output.is_dir():
        manifest = load(output/'manifest.json')
        if any(sha(output/n) != h for n,h in manifest['outputs'].items()):
            raise ValueError(f'Existing figure bundle changed: {output}')
        return output
    matrices = {d: np.array(load(path)['C_F']) for d,path in zip(DISTANCES,(D80,ANCHOR,D120),strict=True)}
    all_roles = set(available) == {80, 120}
    rates = dict(base['rates']) if not all_roles else {'100':anchor_rows('reference'),
                                                       **{str(d):r['rates']['reference'] for d,r in results.items()}}
    with plt.rc_context(STYLES), tempfile.TemporaryDirectory(prefix='q2-plots-', dir=OUT) as scratch:
        work = Path(scratch) / 'bundle'
        work.mkdir()
        pages = {'capacitance-and-coupling': em_plots(matrices), 'gate-overlap-and-leakage':gate_plots(base['gates']),
                 'decoded-logical-failure':risk_plots(rates, 'reference' if all_roles else 'time')}
        if available:
            pages['numerical-sensitivity'] = precision_plot(results)
        with PdfPages(work/'Q2_Diagnostic_Figures.pdf') as pdf:
            for name, fig in pages.items():
                fig.savefig(work/f'{name}.svg', metadata={'Date':None})
                fig.savefig(work/f'{name}.png', dpi=125)
                pdf.savefig(fig)
                plt.close(fig)
        manifest = dict(disposition='DIAGNOSTIC_ONLY', plotted_gaps_um=list(DISTANCES), pending_extraction_um=[160],
                        refined_gaps=list(available), common_risk_role='reference' if all_roles else 'time',
                        sources={p.relative_to(ROOT).as_posix():sha(p) for p in (*PINNED, *(plot_id(d) for d in available))},
                        outputs={p.name:sha(p) for p in sorted(work.iterdir())})
        (work/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8')
        work.rename(output)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--watch', action='store_true', help='Export another snapshot whenever a verified three-role diagnostic appears')
    args = parser.parse_args()
    end = time.monotonic()+59_400
    previous = None
    while True:
        current = tuple(d for d in (80, 120) if plot_id(d).is_file())
        if current != previous:
            print(render(current).relative_to(ROOT), flush=True)
            previous = current
        if not args.watch or len(current) == 2 or time.monotonic() >= end:
            break
        try:
            proc = Path('/proc/202219/cmdline').read_bytes().split(b'\0')
            if b'--queue' not in proc or not any(p.endswith(b'/finish_bb8_q2_split_grid.py') for p in proc):
                break
        except (FileNotFoundError, ProcessLookupError):
            break
        time.sleep(60)


if __name__ == '__main__':
    main()
