"""Display only verified summary rows; never source plots from training scores."""
from pathlib import Path
import os

from evidence import HERE, ROOT


def status(b):
    return 'PASS' if b else 'FAIL'


def worktree_link(label,path):
    return f'[{label}]({os.path.relpath(ROOT/path,HERE/"frozen-grid-v1")})'


def markdown(s):
    rows = s['roles']
    refs = [r for r in rows if r['role']=='reference']
    comp = s['refinements']
    failed = [f"{r['gap_um']} µm (time vs {r['right']})" for r in comp if not r['numerical_pass']]
    text = ['# Leakage after gap-specific retuning', '',
        f"**{s['reference_scalar_pass_count']}/4 reference gates meet all three scalar targets. "
        f"{s['numerical_pass_count']}/8 numerical refinement checks pass.**",
        ('Failed refinements: '+', '.join(failed)+'. The corresponding gate values are observed grid values; '
         'they are not numerically qualified at the registered tolerance.' if failed else
         'Both numerical comparisons pass at every tested spacing.'), '',
        '[One-page comparison (PDF)](comparison.pdf) · [Role data (CSV)](roles.csv) · '
        '[Refinement data (CSV)](refinements.csv) · [Typed summary (JSON)](summary.json) · [SHA-256 manifest](manifest.json)', '',
        '## What changed at the reference resolution?', '',
        'Full arm, one block, nine levels per mode, maximum step 0.00625 ns. Each cell shows **original → retuned**. '
        'All three columns are percentages; the limits are 0.10% mean leakage, 0.10% worst leakage and 99% minimum overlap.', '',
        '| Gap (µm) | Mean leakage (%) | Coherent worst leakage (%) | Target overlap (%) | Scalar gate |',
        '|---:|---:|---:|---:|:---|']
    for row in refs:
        a,b = row['original'],row['retuned']
        cells = [f'{100*a[k]:.5f} → {100*b[k]:.5f}' for k in ('mean_leakage_fraction','worst_leakage_fraction','target_overlap_fraction')]
        text.append(f"| {row['gap_um']} | "+' | '.join(cells)+f" | {status(a['scalar_pass'])} → {status(b['scalar_pass'])} |")
    text += ['', 'A positive reduction means less leakage. Percentage points (pp) are absolute; the parenthesized '
             'percentages use the original leakage as denominator.', '',
             '| Gap (µm) | Mean reduction, pp (relative) | Worst reduction, pp (relative) | Overlap gain, pp |',
             '|---:|---:|---:|---:|']
    for r in refs:
        text.append(f"| {r['gap_um']} | {100*r['mean_reduction_fraction']:+.5f} ({r['mean_relative_reduction_percent']:+.2f}%) "
                    f"| {100*r['worst_reduction_fraction']:+.5f} ({r['worst_relative_reduction_percent']:+.2f}%) "
                    f"| {100*r['overlap_gain_fraction']:+.5f} |")
    text += ['', '## Does the retuned endpoint converge?', '',
             'Change only one resolution parameter at a time. **Time:** L9/0.0125 vs L9/0.00625 ns. '
             '**Basis:** L9/0.0125 vs L11/0.0125 ns. Only one global phase may be aligned. '
             'Map operator norm ≤ 2×10⁻⁴; absolute mean and worst leakage shifts each ≤ 2×10⁻⁴ **in probability fraction** '
             '(0.020 pp); full-column isometry defect < 10⁻⁹. Overlap shift is diagnostic, not an additional refinement cutoff.', '',
             '| Gap (µm) | Time vs | Map norm | Mean shift (fraction) | Worst shift (fraction) | Overlap shift (fraction) | Isometry norm | Numerical check |',
             '|---:|---|---:|---:|---:|---:|---:|---|']
    for c in comp:
        failures = [label for k,label in [('map_pass','map'),('mean_shift_pass','mean'),('worst_shift_pass','worst'),('isometry_pass','isometry')] if not c[k]]
        text.append(f"| {c['gap_um']} | {c['right']} | {c['global_phase_aligned_operator_norm']:.6g} | {c['mean_shift_fraction']:.6g} "
                    f"| {c['worst_shift_fraction']:.6g} | {c['overlap_shift_fraction']:.6g} | {c['max_isometry_norm']:.4g} "
                    f"| {status(c['numerical_pass'])}"+(': '+', '.join(failures) if failures else '')+' |')
    m = s['maxima']
    text += ['', f"Largest shifts across the eight comparisons: map norm {m['global_phase_aligned_operator_norm']:.6g}; "
             f"mean loss {m['mean_shift_fraction']:.6g}, worst loss {m['worst_shift_fraction']:.6g} and overlap {m['overlap_shift_fraction']:.6g} "
             f"(absolute probability fractions). Maximum isometry defect across all 12 roles: {m['max_isometry_norm']:.6g}.", '',
             '## Method and scope', '',
             f"The original study drove every spacing with one waveform. This experiment froze one waveform per spacing before validation. "
             f"Each simulation covers the same {s['duration_ns']:.12f} ns block: two physical CZs, eight microwave rotations, "
             'settling intervals, and the intervening 150 ns idle. Each CZ hold has 65 anchors with raised-cosine interpolation; '
             'the correction is bounded by ±0.015 Φ₀. IQ controls and virtual frames are part of the pinned candidate. '
             'There is no phase fit on readback.', '',
             'The full four-mode Hamiltonian includes all six couplings, with charge states −22…22 (N22). '
             'All 16 idle-dressed inputs propagate to the same dressed computational readout. In the fixed nominal rotating frame, '
             'the projected map M is compared to the two-CNOT target X0→D4 and X1→D5. For its singular values s, '
             'mean loss is 1 − mean(s²), and worst loss is 1 − min(s²): the maximum over arbitrary **coherent superpositions**, '
             'not the largest loss among basis inputs. Target overlap is the Haar mean including lost population. '
             'There is no projection renormalization, erasure, or selective reset.', '',
             'These are deterministic closed-system gate-block simulations. The checks do not model device bandwidth, '
             'control-line transfer functions, or decoherence, and give no QEC or logical-error inference.', '',
             'A separate [frozen-control delivery stress test](../../sensitivity/README.md) used a reduced full-chronology '
             'model. At all four gaps, common ±0.1% microwave gain passed, while shifting the base amplitudes of '
             'both CZ pulses by ±0.0001 Φ₀ failed the overlap and both leakage targets. Worst leakage across those '
             'flux perturbations ranged from 0.6755% to 1.3161%. These are specified perturbations, not measured '
             'device errors; nominal gate success is sensitive to flux delivery.', '',
             '## Evidence and reproduction', '',
             'The 80, 120 and 160 µm originals are the archived Q2 `gates.full/<role>` records. The nominal 100 µm original '
             'is the selected ML full-arm **first cycle**: `finest_results.full` for the reference, `reference_results.full` '
             'for time, and the registered L11 full job for basis. Every row of `roles.csv` compares like resolutions. '
             'Role-specific source paths, field selectors and hashes are in `summary.json`.', '',
             '| Gap (µm) | Frozen waveform | Original reference | Retuned scalar gates: reference / time / basis | Compact readbacks |',
             '|---:|---|---|---|---|']
    for r in refs:
        g = r['gap_um']
        sub = [x for x in rows if x['gap_um']==g]
        text.append(f"| {g} | "+worktree_link(Path(r['candidate_path']).stem,r['candidate_path'])+' | '+
                    worktree_link('baseline',r['original_source']['path'])+' | '+' / '.join(status(x['retuned']['scalar_pass']) for x in sub)+' | '+
                    ' · '.join(f"[{x['role']}]({x['readback_dir']}/)" for x in sub)+' |')
    text += ['', ' · '.join(worktree_link(label,path) for label,path in (
            ('Freeze decision','experiments/leakage_retune/FREEZE.md'),('Training method','experiments/leakage_retune/modulation/README.md'),
            ('Frozen grid','experiments/leakage_retune/final_grid.py'),('Replay','experiments/leakage_retune/validation/replay.py'),
            ('Endpoint audit','experiments/leakage_retune/validation/endpoint.py'),('Original tolerances','configs/e6_memory_loop.json'))), '',
            'See [run instructions](../README.md). The compact package retains the original plan, result, controls and candidate bytes, '
            'the endpoint file hash, and the 16-dimensional maps, target, frame, witness and Gram matrices. '
            'Use `summarize.py --verify` to recheck the tables without the large physical columns.', '']
    return '\n'.join(text)


def chart(path,s):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.ticker import MaxNLocator, ScalarFormatter

    ref = [r for r in s['roles'] if r['role']=='reference']
    gaps = [r['gap_um'] for r in ref]
    fig, axes = plt.subplots(1,3,figsize=(11.2,5.0))
    fig.subplots_adjust(left=.065,right=.98,bottom=.28,top=.72,wspace=.34)
    fig.text(.04,.905,'Gate leakage before and after retuning',fontsize=22,weight='bold',color='#172f46')
    fig.text(.04,.836,'One full four-mode gate block  /  reference grid L9, maximum step 0.00625 ns',fontsize=11)
    panels = [('mean_leakage_fraction','Mean leakage (%)',.10),('worst_leakage_fraction','Coherent worst leakage (%)',.10),
              ('target_overlap_fraction','Target overlap (%)',99.)]
    colors = ('#a75016','#006d77','#5b536a')
    for ax,(k,title,limit) in zip(axes,panels):
        a,b = ([100*r[side][k] for r in ref] for side in ('original','retuned'))
        ax.vlines(gaps,a,b,color='#b1bec3',linewidth=2,zorder=2)
        ax.axhline(limit,color=colors[2],linestyle='--',linewidth=1.4)
        ax.scatter(gaps,a,color=colors[0],marker='s',s=49,zorder=3)
        ax.scatter(gaps,b,color=colors[1],marker='o',s=44,zorder=4)
        ax.set(title=title,xlabel='Spacing (µm)',xticks=gaps,xlim=(72,168))
        if k!='target_overlap_fraction':
            ax.set_ylim(bottom=0,top=1.10*max(a+b+[limit]))
        else:
            ax.set_ylim(bottom=max(0,min(a+b+[limit])-.14),top=100)
        ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
        ax.yaxis.set_major_formatter(ScalarFormatter(useOffset=False))
        ax.grid(axis='y',alpha=.2)
        ax.spines[['top','right']].set_visible(False)
    legend = [Line2D([],[],marker=m,color=c,lw=0,label=l) for m,c,l in zip(('s','o'),colors,('Original fixed waveform','Frozen retune'))]
    legend.append(Line2D([],[],color=colors[2],ls='--',label='Limit: leakage ≤ 0.10%, overlap ≥ 99%'))
    fig.legend(handles=legend,loc='center',bbox_to_anchor=(.5,.144),ncols=3,frameon=False)
    failed = sorted({r['gap_um'] for r in s['refinements'] if not r['numerical_pass']})
    note = ('Failed at '+', '.join(map(str,failed))+' µm.' if failed else 'All tested spacings pass.')
    fig.text(.045,.046,f"Scalar gates: {s['reference_scalar_pass_count']}/4 pass at reference.    Numerical refinements: {s['numerical_pass_count']}/8 pass.  {note}",
             fontsize=10,weight='bold',color='#172f46')
    fig.savefig(path,format='pdf',metadata={'Title':'BB8 gate leakage before and after retuning','CreationDate':None,'ModDate':None})
    plt.close(fig)
