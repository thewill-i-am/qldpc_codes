"""November 29 Q2 snapshot, drawn as editable slide shapes from pinned records."""

import csv
import hashlib
import json

from visual import BLUE, GRAY, GREEN, LIGHT, LINE, NAVY, ORANGE, PURPLE, RED, ROOT, WHITE, Scene, Slide


EVIDENCE_DATE = 'November 29, 2026'
EVIDENCE_ISO = '2026-11-29'
GAPS = (80, 100, 120)
DIR = 'docs/experiments/E9S_2026-11-29_q2-intake/lecture-data'
PRODUCER_CHECK = f'{DIR}/README.md'
REPORT_RATES = 'Final_Report_Q2_rates.csv'
RETURN = 'docs/experiments/E9S_2026-11-27_spacing-em'
INTAKE = 'docs/experiments/E9S_2026-11-29_q2-intake/README.md'
STUDY = 'docs/PART_9_PHYSICAL_SPACING_STUDY.md'
MATRIX = {80: f'{RETURN}/d80/dan_80.json', 100: 'data/em/bb8_glass_h2_p3_final.json',
          120: f'{RETURN}/d120/dan_120.json'}
RATE = f'{DIR}/single-role-exact-risk-80-100-120.json'
READOUT = f'{DIR}/single-role-readout-sensitivity-80-100-120.json'
GRIDS = {d: f'{DIR}/d{d}-three-role-exact-diagnostic.json' for d in (80, 120)}
E8V = 'docs/experiments/E8V_2026-11-10_reachable-decoder-comparison/exact_decoder_grid.csv'
ROLES = ('time', 'reference', 'basis')
GRID_SOURCES = [*GRIDS.values(), E8V]
PINS = {
    MATRIX[80]: '8c7cdc59066bb0074a5563faea9d9c0932d7b06882c59bf9e811fd2a44f49a40',
    MATRIX[100]: '40a152806b611634137862c09c4e21d9e0204ccfd174432eb530edb8ed5c7235',
    MATRIX[120]: '7998e241dc32446345df6516b4d4707222665f55cf515c8e25bd76acbd5e2a5b',
    RATE: '241cb16b559d5ebc1f974929a2d8a06352777e661b61e3e5b1f0d676a515dbb3',
    READOUT: '76f02f9f33d4b4b15b59b12e4ffb4fccfd6bfbc85c7d97f4becafe42097d4dfd',
    GRIDS[80]: 'bf032ed183d691830af2e9eab9f1e1077a0d9f8d51678dd583592eeed8088c98',
    GRIDS[120]: '05983e01b61bb706edf48626b8fc25e639af99c0e480bc31da8feb0259a9ebc9',
    E8V: '76be235008a284dea95dfb172e0f127262e79cf280ad9c4dafb759ba4ae19a19',
}
WASH = '#f0f3f6'
ARMS = {'full': ('Full', BLUE, 'o'), 'independent_full': ('Own-matched independent', ORANGE, 's'),
        'no_parasitic': ('Cross-pair terms off', PURPLE, 'd')}


def verified_bytes(path):
    raw = (ROOT / path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINS[path]:
        raise ValueError(f'Q2 evidence digest changed: {path}')
    return raw


def load(path):
    return json.loads(verified_bytes(path))


def rate_grid(initial):
    """Join the two split-only diagnostics to independently archived, like-role 100 µm rates."""
    grid = {r: {d: {} for d in GAPS} for r in ROLES}
    for d, path in GRIDS.items():
        record = load(path)
        if (record['spacing_um'] != d or record['decision']['admitted'] or
                record['evidence'] != 'DIAGNOSTIC_ONLY' or not record['gate_numerical_checks']['passed'] or
                any(g['passed'] for g in record['gates'].values())):
            raise ValueError(f'Review the gate and admission conclusions for {d} µm')
        for role in ROLES:
            for row in record['rates'][role]:
                if row['decoder'] == 'BP_OSD':
                    key = row['basis'], row['bridge'], row['leaked_one']
                    grid[role][d][key] = {arm: row[arm] for arm in ARMS}
    nominal_arms = {(1., 'correlated'): 'full', (1., 'matched_independent'): 'independent_full',
                    (0., 'correlated'): 'no_parasitic'}
    for row in csv.DictReader(verified_bytes(E8V).decode('utf-8').splitlines()):
        arm = nominal_arms.get((float(row['scale']), row['arm']))
        if arm:
            key = row['basis'], row['bridge'], float(row['leaked_one'])
            grid[row['role']][100].setdefault(key, {})[arm] = float(row['BP_OSD'])
    contexts = {(b, br, p) for b in ('x','z') for br in ('dark','randomize') for p in (0., .5, 1.)}
    for role, points in grid.items():
        for d, rows in points.items():
            if rows.keys() != contexts or any(set(v) != set(ARMS) for v in rows.values()):
                raise ValueError(f'Incomplete {role} context or arm comparison at {d} µm')
        if not all(points[120][k]['full'] < min(points[d][k]['full'] for d in (80,100)) for k in contexts):
            raise ValueError('Review the conclusion about the 120 µm ordering')
    for d in GAPS:
        for row in initial['rates'][str(d)]:
            if row['decoder'] == 'BP_OSD':
                same = grid['time'][d][row['basis'], row['bridge'], row['leaked_one']]
                if max(abs(row[a]-same[a]) for a in ARMS) > 1e-12:
                    raise ValueError(f'Initial-role readback failed at {d} µm')
    return grid


def text(s, x, y, value, size=22, color=NAVY, bold=False):
    s.text(x, y, value, size, color, bold, 'center')


def axes(s, panel, limits, ticks, xlabel='Row-edge separation (µm)'):
    left, right, top, bottom = panel
    ymin, ymax = limits

    def x(v):
        return left+(v-72)/96*(right-left)

    def y(v):
        return bottom-(v-ymin)/(ymax-ymin)*(bottom-top)

    s.rect(x(151), top, right-x(151), bottom-top, fill=WASH)
    for value, label in ticks:
        s.line(left, y(value), right, y(value), LINE, 1)
        s.text(left-10, y(value)-11, label, 16, GRAY, align='right')
    s.line(left, bottom, right, bottom, GRAY, 1.5)
    for d in (*GAPS, 160):
        text(s, x(d), bottom+7, str(d), 17, GRAY if d == 160 else NAVY, d != 160)
    text(s, x(160), bottom+29, 'Pending', 14, GRAY)
    text(s, (left+right)/2, bottom+57, xlabel, 17, GRAY)
    return x, y


def mark(s, x, y, color, symbol, r=6):
    if symbol == 'o':
        s.circle(x, y, r, color)
    elif symbol == 's':
        s.rect(x-r, y-r, 2*r, 2*r, fill=color)
    else:
        s.poly([(x,y-r),(x+r,y),(x,y+r),(x-r,y)], fill=color, stroke=None)


def legend(s, arms, y=54):
    positions = (257, 483, 828) if len(arms) == 3 else (345, 542)
    for x, arm in zip(positions, arms, strict=True):
        label, color, shape = ARMS[arm]
        mark(s, x, y+12, color, shape)
        s.text(x+15, y, label, 18, color, True)


def capacitance():
    data = {d: load(path) for d,path in MATRIX.items()}
    if any(r['terminal_order'] != ['X0','D4','X1','D5'] for r in data.values()):
        raise ValueError('Q2 requires canonical matrix order')
    mutual = {d: -r['C_F'][1][3]*1e18 for d,r in data.items()}
    coeff = {d: 4*(1.602176634e-19)**2/6.62607015e-34*r['C_inverse_per_F'][1][3]/1e6 for d,r in data.items()}
    s = Scene()
    text(s, 600, 14, 'Same chip footprint, materials and primary h2/p3 extraction settings', 22, GRAY)
    for panel, label, values, limits, tick_list, digits in (
        ((100,551,108,376), 'D4–D5 mutual capacitance (aF)', mutual, (170,345), (180,220,260,300,340), 2),
        ((683,1134,108,376), 'D4–D5 charge coefficient in H/h (MHz)', coeff, (.07,.156), (.08,.10,.12,.14), 4),
    ):
        text(s, (panel[0]+panel[1])/2, 67, label, 22, NAVY, True)
        x,y = axes(s, panel, limits, [(v, f'{v:g}') for v in tick_list])
        for d,value in values.items():
            mark(s, x(d), y(value), BLUE, 'o', 7)
            s.text(x(d)+13, y(value)-12, f'{value:.{digits}f}', 19, BLUE, True)
    return Slide('Q2 | D4–D5 coupling falls at the available gaps', s,
        'Reconstructed — discrete primary EM results and their full-matrix inverse coefficients.',
        'Read these as three points at actual physical row-edge separations. Both new Palace primary solves completed, and the compact geometry and extraction records were audited. The nominal 100 micrometer point remains the accepted input. The left panel shows the mutual branch capacitance, minus the signed D4–D5 Maxwell entry. The right recomputes the associated charge interaction from the complete inverse and expresses its coefficient in megahertz in H over h. Both decrease across these three extractions. The different links need not scale by the same fraction: Q2 changes the complete matrix, while Q1 manually scales only four cross-pair coefficients at fixed geometry. The empty 160 micrometer region is not a zero or extrapolation. Mesh and domain variants are still needed before turning this extraction difference into an uncertainty margin for logical risk.',
        'Is the capacitance directly a ZZ frequency?',
        'No. The full inverse supplies charge-operator coefficients; the multilevel Hamiltonian and control evolution determine the gate response.',
        [*MATRIX.values(), f'{RETURN}/README.md', INTAKE, STUDY])


def gates():
    ml = 'docs/experiments/ML_2026-11-09_coherent-memory-loop'
    selection = f'{ml}/selected_reference.json'
    nominal = json.loads((ROOT/selection).read_text())['finest_results']
    metric = {}
    for arm in ('full','no_parasitic'):
        job = json.loads((ROOT/ml/nominal[arm]).read_text())
        if job['job']['numerics'] != {'levels': 9, 'cutoff': 22, 'dt': .00625}:
            raise ValueError('Nominal gate metrics must match the Q2 reference role')
        metric[100,arm] = job['best']['cycles'][0]['metrics']
    for d, path in GRIDS.items():
        g = load(path)['gates']
        for arm in ('full','no_parasitic'):
            metric[d,arm] = g[f'{arm}/reference']['metrics']
    s = Scene()
    text(s, 600, 12, 'Same 100 µm pulses at every gap · L9, Δt = 0.00625 ns', 22, GRAY)
    legend(s, ('full','no_parasitic'), 51)
    s.line(819, 64, 848, 64, RED, 2, dash=True)
    s.text(859, 52, 'Gate target', 18, RED, True)
    for i,(label, field, limits, tick_list, target) in enumerate((
        ('Target overlap (%)','average_target_overlap',(98.53,99.39),(98.6,98.8,99.,99.2),99.),
        ('Mean leakage (%)','average_final_leakage',(.03,.48),(.1,.2,.3,.4),.1),
        ('Worst leakage (%)','worst_final_leakage',(0.,2.17),(.1,.5,1.,1.5,2.),.1),
    )):
        left = 74+388*i
        panel = left,left+290,139,360
        text(s, left+145, 103, label, 21, NAVY, True)
        x,y = axes(s, panel, limits, [(v,f'{v:g}') for v in tick_list])
        s.line(panel[0], y(target), panel[1], y(target), RED, 1.6, dash=True)
        for d in GAPS:
            for arm,offset in (('full',-3.2),('no_parasitic',3.2)):
                _, color, symbol = ARMS[arm]
                value = 100*metric[d,arm][field]
                mark(s, x(d+offset), y(value), color, symbol)
    worst = [100*metric[120,a]['worst_final_leakage'] for a in ('full','no_parasitic')]
    text(s, 600, 458, f'120 µm worst leakage: {worst[0]:.3f}% full · {worst[1]:.3f}% with cross terms off · limit 0.10%', 21, RED, True)
    return Slide('Q2 | The fixed pulses still exceed the leakage limits', s,
        'Reconstructed — verified fixed-waveform screen and matched archived 100 µm numerical role.',
        'Each panel compares the full four-transmon process with the same geometry after switching off the four cross-pair interactions. The dotted lines mark the engineering goals. At the plotted setting, the full process at 120 micrometers has 99.22 percent target overlap, but mean and worst leakage are 0.232 and 0.934 percent. Both exceed 0.10 percent. Turning off the cross-pair terms reduces leakage at both new spacings but does not bring either arm within the limits. These gate verdicts survived the finer time step and the larger basis for both arms at both new spacings. The observed numerical stability is useful because it makes the failed leakage checks informative. A separate bounded search for retuned pulses at each new gap also returned no qualified candidate. We therefore compare decoded risk with the same original pulses at every geometry.',
        'Does the 99.22% full-arm overlap at 120 µm qualify the gate?',
        'No. The observed mean and worst leakage were about 0.232% and 0.934%, both above 0.10%.',
        [INTAKE, STUDY, *GRIDS.values(), selection, *(f'{ml}/{path}' for path in nominal.values())])


def risk(grid):
    s = Scene()
    text(s, 600, 12, 'Same BB8 circuit, SI1000 and BP+OSD · fixed pulses · L9, Δt = 0.00625 ns', 22, GRAY)
    legend(s, tuple(ARMS), 51)
    ticks = [(t,f'{t:.2f}') for t in (7.95,8.,8.1,8.2,8.3,8.35)]
    for i,basis in enumerate(('x','z')):
        l = 100+580*i
        panel = l,l+458,136,364
        text(s, l+229, 100, f'{basis.upper()} memory · failure per shot (%)', 22, NAVY, True)
        x,y = axes(s, panel, (7.89,8.37), ticks)
        for d in GAPS:
            indexed = grid['reference'][d]
            rows = [r for k,r in indexed.items() if k[0] == basis]
            example = indexed[basis, 'dark', .5]
            for (arm,(_,color,symbol)), offset in zip(ARMS.items(),(-3.6,0,3.6),strict=True):
                lo, hi = min(r[arm] for r in rows), max(r[arm] for r in rows)
                p = x(d+offset)
                s.line(p,y(100*lo),p,y(100*hi),color,2)
                for val in (lo,hi):
                    s.line(p-4,y(100*val),p+4,y(100*val),color,1.5)
                mark(s,p,y(100*example[arm]),color,symbol)
    text(s, 600, 460, 'Bars show six leakage-response hypotheses. Markers show dark / fair leaked bit.', 19, GRAY)
    return Slide('Q2 | 120 µm has the lowest full-arm diagnostic risk', s,
        'Reconstructed — exact conditional BB8 probabilities; bars are hypothesis ranges, not confidence intervals.',
        'Read the full-arm blue circles at the verified finer time step. Each point is the exact finite-model failure probability for one three-round shot under dark continuation with a fair leaked bit; bars span six response hypotheses. For each hypothesis separately, 120 micrometers gives lower full-arm failure than either 80 or 100, in X and Z. The X ordering between 80 and 100 depends on the response. The orange squares remove between-pair dependence at fixed prepared marginals, whereas the purple diamonds remove physical cross-couplings. The markers are offset horizontally for readability. All three distances use nine levels and the same step; the nominal archive can use stationary acceleration while the new geometries used split propagation throughout. The next slide tests whether the ordering survives changes in time step and basis. The earlier readout stress test concerns a different uncertainty and was evaluated at the original step.',
        'Do these data already tell us the optimum spacing?',
        'They rank the three tested fixed-pulse cases under the declared models, not optimized devices. The 160 µm extraction and qualification evidence are still missing.',
        [*GRID_SOURCES, READOUT, INTAKE, STUDY])


def sensitivity(grid):
    s = Scene()
    shifts = {(d,r):max(100*abs(v['full']-grid['time'][d][k]['full']) for k,v in grid[r][d].items())
              for r in ('reference','basis') for d in GAPS}
    gap = min(100*(min(grid[r][d][k]['full'] for d in (80,100))-v['full'])
              for r in ROLES for k,v in grid[r][120].items())
    s.text(45, 11, 'Keep the physics fixed. Change only the numerical resolution.', 25, NAVY, True)
    s.text(48, 75, 'Largest change in full-arm failure', 24, BLUE, True)
    s.text(48, 114, 'Over X/Z and the six leakage responses, in percentage points', 17, GRAY)
    for x,t in ((98,'Gap'),(302,'Half the time step'),(540,'9 → 11 levels')):
        text(s,x,184,t,20,NAVY,True)
    for i,d in enumerate(GAPS):
        y = 229+i*59
        s.line(47,y-8,654,y-8,LINE,1)
        text(s,98,y,f'{d} µm',22,NAVY,True)
        text(s,302,y,f"{shifts[d,'reference']:.7f}",22,BLUE)
        text(s,540,y,f"{shifts[d,'basis']:.7f}",22,PURPLE)
    s.line(683,75,683,390,LINE,2)
    s.text(718, 87, '120 µm ranks lowest in', 23, NAVY, True)
    s.text(718, 136, '12 of 12', 52, GREEN, True)
    s.text(718, 216, 'matched contexts at each of the', 21)
    s.text(718, 250, 'three numerical resolutions.', 21)
    s.text(718, 309, f'Smallest lead: {gap:.3f} percentage points', 20, GREEN, True)
    text(s,600,443,'Refinement preserved the ranking; readout and EM uncertainty still matter.',22,NAVY,True)
    return Slide('Q2 | The 120 µm advantage survives both refinements', s,
        'Reconstructed — fixed-pulse BP+OSD; observed changes from the initial setting are not uncertainty bounds.',
        'Start with the original simulation at nine levels per transmon and a 0.0125 nanosecond time step. The middle column halves the step at the same nine levels. The right column retains eleven levels while keeping the original step. In each cell we report the largest absolute change in full-arm block failure across twelve contexts, expressed in percentage points. We did not combine eleven levels and the half step in one run. Now compare geometries within the same context and resolution: 120 micrometers has the lowest diagnostic failure in all twelve comparisons at each of the three settings. Even its smallest lead over the nearer competitor is about 0.060 percentage points. That is much larger than the observed numerical shifts, but it is not a hardware confidence bound. All planes use the archived readout convention and the same nominal pulses.',
        'Does this verify that a 120 µm device will outperform a 100 µm device?',
        'No. It establishes the ranking for the tested model and numerical refinements; engineering gates, EM margins and hardware readout remain separate.',
        [*GRID_SOURCES, RATE, 'scripts/finish_bb8_q2_split_grid.py', STUDY])


def next_steps():
    s = Scene()
    text(s, 600, 16, 'Complete: fixed-pulse risk and both numerical checks at 80 / 100 / 120 µm', 24, NAVY, True)
    s.line(70,75,1130,75,LINE,2)
    steps = (
        ('160 µm primary matrix', 'Nov 30: no published handoff on Dan’s branch (395d887).', BLUE),
        ('EM uncertainty', 'Run mesh/order and boundary comparisons; carry changes into risk.', PURPLE),
        ('Gate qualification', 'Test a retuned pulse against the overlap and leakage goals.', ORANGE),
        ('Readout validation', 'Check how the leakage model maps to physical measurements.', GRAY),
        ('Spacing decision', 'Use qualified rates and margins for the same-gap doubling test.', GREEN),
    )
    for i,(title, detail, color) in enumerate(steps,1):
        y = 104 + 66*(i-1)
        s.circle(94, y+16, 18, color)
        text(s, 94, y+5, str(i), 17, WHITE, True)
        s.text(125, y-4, title, 20, color, True)
        s.text(501, y-3, detail, 19, NAVY)
        if i<len(steps):
            s.line(125,y+38,1132,y+38,LINE,1)
    s.rect(55,441,1090,45,fill=LIGHT)
    text(s, 600, 450, '0 admitted spacings · no validated safe gap or spatial crossover', 22, NAVY, True)
    return Slide('What remains to close Q2?', s,
        'Mixed — verified Q2 status and the prospective conditions for spacing admission.',
        'The fixed-control numerical queue is finished for the available matrices. Both physical arms at 80 and 120 micrometers have the same three resolution choices as the nominal archive. This supports the observed risk ordering; it does not fix the excess leakage. The first missing input is the 160 micrometer Maxwell matrix. After receipt it needs the same audit, two-arm propagation and exact comparison. Electromagnetic mesh, field-order and exterior-boundary variations must still be propagated into rate margins. A separately tuned pulse needs to meet the goals and pass independent replay before a recalibrated rate can be reported. The leakage response and readout also need physical validation. Only then can the full versus no-parasitic risk ratio at a given spacing support a qualified engineering decision. No continuous safe spacing has been established.',
        'What can we defend today, and what is still open?',
        '120 µm ranks best in the available fixed-pulse diagnostics. A qualified spacing recommendation still needs the missing geometry, numerical, gate and interface evidence.',
        [*GRID_SOURCES, READOUT, INTAKE, STUDY, PRODUCER_CHECK])


def conclusion():
    with (ROOT / REPORT_RATES).open(newline='', encoding='utf-8') as f:
        rows = [r for r in csv.DictReader(f) if r['role'] == 'reference']
    if len(rows) != 72 or {int(r['gap_um']) for r in rows} != set(GAPS):
        raise ValueError('Unexpected same-gap comparison grid')
    ratio = max(float(r['p_full']) / float(r['p_off']) for r in rows)
    s = Scene()
    for x,heading,color,stat,meaning,detail in (
        (42,'Q1  /  Fixed layout',BLUE,'+0.050 pp X   ·   −0.113 pp Z','Full minus matched, at nominal coupling.', 'The sampled intervals include zero.'),
        (612,'Q2  /  Fixed pulses',GREEN,f'{ratio:.5f}×  vs  2×','Largest full / cross-terms-off failure ratio','at the same gap, across 72 comparisons.'),
    ):
        s.rect(x,27,545,184,fill=LIGHT)
        s.text(x+18,42,heading,24,color,True)
        s.text(x+18,91,stat,32,NAVY,True)
        s.text(x+18,145,meaning,19,NAVY)
        s.text(x+18,174,detail,19,NAVY)
    text(s,600,247,'120 µm is the next layout to validate; its worst leakage is still 0.934%.',24,NAVY,True)
    s.line(42,310,1157,310,LINE,2)
    for x,name,work in ((60,'Dan Fiumara','Electrostatic simulations and capacitance\nextraction for the 80 and 120 µm layouts.'),
                        (625,'William Aguilar Calvo','Driven gate model, BB8 circuit integration\nand comparisons of decoded failure.')):
        s.text(x,335,name,23,BLUE,True)
        s.text(x,375,work,20,NAVY)
    return Slide('What the two comparisons establish',s,
        'Mixed — finite-model results and author contributions from the final report; pp = percentage points.',
        'The unit of failure here is a complete three-round shot: either of the two logical bits can be wrong. At the nominal geometry and coupling, with the dark continuation and a fair leaked readout bit, making the two gate pairs independent lowers failure in X memory but raises it in Z memory. Those are exact differences inside the model; the Monte Carlo intervals include zero. The spacing question has a different denominator. For the same physical gap, pulses, decoder and response, divide the full risk by the risk with cross-pair terms removed. The largest reference-step ratio over both decoders is well below two. The companion CSV contains all 72 comparisons. Of the three available layouts, 120 micrometers is the first candidate for further validation, subject to the leakage qualification.',
        'How can a reader check the numerical answer to Q2?',
        'Filter the companion CSV to reference rows, divide p_full by p_off on each row, and take the maximum.',
        ['Final_Report_Template.tex', REPORT_RATES, *GRID_SOURCES, PRODUCER_CHECK])


def slides():
    data = load(RATE)
    load(READOUT)
    if data['disposition'] != 'DIAGNOSTIC_ONLY' or data['role'] != 'time':
        raise ValueError('Retain a matched single-role comparison for this snapshot')
    grid = rate_grid(data)
    return [capacitance(), gates(), risk(grid), sensitivity(grid), next_steps(), conclusion()]
