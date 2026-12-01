"""Four-gap Q2 results, drawn as editable slide shapes from archived records."""

import csv
import hashlib
import json

from visual import BLUE, GRAY, GREEN, LIGHT, LINE, NAVY, ORANGE, PURPLE, RED, ROOT, WHITE, Scene, Slide


EVIDENCE_DATE = 'November 30, 2026'
EVIDENCE_ISO = '2026-11-30'
GAPS = (80, 100, 120, 160)
DIR = 'docs/experiments/E9S_2026-11-29_q2-intake/lecture-data'
FOURTH = 'docs/experiments/E9S_2026-11-30_d160'
REPORT_RATES = 'Final_Report_Q2_four_gap_rates.csv'
SECTORS = 'docs/experiments/E9L_2026-11-30_leakage-reset/summary.csv'
SECTORS160 = f'{FOURTH}/leakage_reset.csv'
SUMMARY = f'{FOURTH}/four-gap-summary.json'
RETURN = 'docs/experiments/E9S_2026-11-27_spacing-em'
INTAKE = f'{FOURTH}/README.md'
STUDY = 'docs/PART_9_PHYSICAL_SPACING_STUDY.md'
MATRIX = {80: f'{RETURN}/d80/dan_80.json', 100: 'data/em/bb8_glass_h2_p3_final.json',
           120: f'{RETURN}/d120/dan_120.json', 160: f'{RETURN}/d160/dan_160.json'}
RATE = f'{DIR}/single-role-exact-risk-80-100-120.json'
READOUT = f'{DIR}/single-role-readout-sensitivity-80-100-120.json'
GRIDS = {d: f'{DIR}/d{d}-three-role-exact-diagnostic.json' for d in (80, 120)}
GRIDS[160] = f'{FOURTH}/d160-three-role-exact-diagnostic.json'
E8V = 'docs/experiments/E8V_2026-11-10_reachable-decoder-comparison/exact_decoder_grid.csv'
ROLES = ('time', 'reference', 'basis')
GRID_SOURCES = [*GRIDS.values(), E8V]
PINS = {
    MATRIX[160]: '30034ccea674d535c8e70dd009f300e1377bcf95092f66a6b076d21fe66c1c43',
    GRIDS[160]: '055c21c41018761ed1c770843d6942ced9d751bee242df162ff5863b7eb8792b',
    REPORT_RATES: '8c9ec40433d85b40afd78405fb08952c5ef86c59c8914e893b0f5284b02f7b04',
    SECTORS: 'f5c0e652ca8bb763bf750482153b705dde69391f939ab9c301793a65ad87960b',
    SECTORS160: '499e54814f01211e934f6728be5d025a5f910106e42f3d2b0f4a4162da41913e',
    SUMMARY: 'f04645fef2e3d2acbbfed5e031f0b852c9770e93bc7eb24e43ec3e7decf98594',
    MATRIX[80]: '8c7cdc59066bb0074a5563faea9d9c0932d7b06882c59bf9e811fd2a44f49a40',
    MATRIX[100]: '40a152806b611634137862c09c4e21d9e0204ccfd174432eb530edb8ed5c7235',
    MATRIX[120]: '7998e241dc32446345df6516b4d4707222665f55cf515c8e25bd76acbd5e2a5b',
    RATE: '241cb16b559d5ebc1f974929a2d8a06352777e661b61e3e5b1f0d676a515dbb3',
    READOUT: '76f02f9f33d4b4b15b59b12e4ffb4fccfd6bfbc85c7d97f4becafe42097d4dfd',
    GRIDS[80]: 'bf032ed183d691830af2e9eab9f1e1077a0d9f8d51678dd583592eeed8088c98',
    GRIDS[120]: '05983e01b61bb706edf48626b8fc25e639af99c0e480bc31da8feb0259a9ebc9',
    E8V: '76be235008a284dea95dfb172e0f127262e79cf280ad9c4dafb759ba4ae19a19',
}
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
    """Join three split-only diagnostics to independently archived, like-role 100 µm rates."""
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
        if not all(points[160][k]['full'] < min(points[d][k]['full'] for d in (80,100,120)) for k in contexts):
            raise ValueError('Review the four-gap ordering')
    for d in (80,100,120):  # original single-role archive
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

    for value, label in ticks:
        s.line(left, y(value), right, y(value), LINE, 1)
        s.text(left-10, y(value)-11, label, 16, GRAY, align='right')
    s.line(left, bottom, right, bottom, GRAY, 1.5)
    for d in GAPS:
        text(s, x(d), bottom+7, str(d), 17, NAVY, True)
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
        ((100,551,108,376), 'D4–D5 mutual capacitance (aF)', mutual, (125,340), (140,180,220,260,300), 2),
        ((683,1134,108,376), 'D4–D5 charge coefficient in H/h (MHz)', coeff, (.055,.156), (.06,.08,.10,.12,.14), 6),
    ):
        text(s, (panel[0]+panel[1])/2, 67, label, 22, NAVY, True)
        x,y = axes(s, panel, limits, [(v, f'{v:g}') for v in tick_list])
        for d,value in values.items():
            mark(s, x(d), y(value), BLUE, 'o', 7)
            s.text(x(d)+(-12 if d==160 else 10), y(value)-12, f'{value:.{digits}f}', 18, BLUE, True,
                   align='right' if d==160 else 'left')
    return Slide('Q2 | D4–D5 coupling falls at the available gaps', s,
        'Reconstructed — discrete primary EM results and their full-matrix inverse coefficients.',
        'Each marker is a separate electrostatic simulation at the indicated metal-edge gap. Dan’s fourth primary matrix is archived at producer commit 31894aa with its solver inputs and audit records. The nominal 100 micrometer matrix uses the same stack and terminal order. Read the left panel as branch capacitance, minus the D4–D5 off-diagonal entry of the signed Maxwell matrix. Read the right panel as the coefficient of a charge interaction obtained from the full inverse matrix. Increasing the gap from 80 to 160 micrometers approximately halves both quantities. The other links need not change by the same fraction. These calculations establish a change in electrical coupling; the subsequent gate and circuit simulations establish its conditional logical effect.',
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
    worst = [100*metric[160,a]['worst_final_leakage'] for a in ('full','no_parasitic')]
    text(s, 600, 458, f'160 µm worst leakage: {worst[0]:.3f}% full · {worst[1]:.3f}% with cross terms off · limit 0.10%', 21, RED, True)
    return Slide('Q2 | The fixed pulses still exceed the leakage limits', s,
        'Reconstructed — verified fixed-waveform screen and matched archived 100 µm numerical role.',
        'Compare the two rightmost geometries with the same pulses. At 120 micrometers the full process exceeds the 99 percent target overlap but has 0.934 percent worst-input leakage. At 160 micrometers worst leakage falls to 0.589 percent, yet overlap also falls, to 98.990 percent. Mean leakage at 160 micrometers is 0.163 percent, above its own 0.10 percent limit. Even with the four cross terms removed the worst leakage is about 0.440 percent. The separate bounded pulse search at 160 micrometers did not yield a candidate meeting the training freeze criteria. These two gate objectives explain why a lower conditional decoded failure rate, considered next, does not qualify the wider spacing for fabrication.',
        'Does the 99.22% full-arm overlap at 120 µm qualify the gate?',
        'No. The observed mean and worst leakage were about 0.232% and 0.934%, both above 0.10%.',
        [INTAKE, STUDY, *GRIDS.values(), f'{FOURTH}/separate-training-status.json', selection, *(f'{ml}/{path}' for path in nominal.values())])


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
    text(s, 600, 456, '160 µm, full process (dark / fair):  8.014433% in X   ·   7.948059% in Z', 22, BLUE, True)
    return Slide('Q2 | 160 µm has the lowest full-process failure', s,
        'Reconstructed — exact conditional BB8 probabilities; bars are hypothesis ranges, not confidence intervals.',
        'Read the blue full-process markers across the four gaps. Each is the probability of at least one incorrect logical bit in one complete three-round shot, with dark continuation and a fair leaked readout bit. The bars span the six response rules and the markers are offset for readability. Moving from 120 to 160 micrometers lowers the marked X rate from 8.062495 to 8.014433 percent and the Z rate from 7.992236 to 7.948059 percent. This ordering persists when each response rule is compared separately. The orange squares remove dependence at fixed output marginals; the purple diamonds switch off physical charge couplings at the same spacing. Neither control changes the frozen decoder or nominal pulses.',
        'Do these data already tell us the optimum spacing?',
        'They rank four discrete fixed-pulse layouts under the declared model. A minimum safe spacing also needs gate, readout and EM qualification.',
        [*GRID_SOURCES, READOUT, INTAKE, STUDY])


def sensitivity(grid):
    s = Scene()
    shifts = {(d,r):max(100*abs(v['full']-grid['time'][d][k]['full']) for k,v in grid[r][d].items())
              for r in ('reference','basis') for d in GAPS}
    gap = min(100*(min(grid[r][d][k]['full'] for d in (80,100,120))-v['full'])
              for r in ROLES for k,v in grid[r][160].items())
    s.text(45, 11, 'Keep the physics fixed. Change only the numerical resolution.', 25, NAVY, True)
    s.text(48, 75, 'Largest change in full-arm failure', 24, BLUE, True)
    s.text(48, 114, 'Over X/Z and the six leakage responses, in percentage points', 17, GRAY)
    for x,t in ((98,'Gap'),(302,'Half the time step'),(540,'9 → 11 levels')):
        text(s,x,184,t,20,NAVY,True)
    for i,d in enumerate(GAPS):
        y = 220+i*49
        s.line(47,y-8,654,y-8,LINE,1)
        text(s,98,y,f'{d} µm',22,NAVY,True)
        text(s,302,y,f"{shifts[d,'reference']:.7f}",22,BLUE)
        text(s,540,y,f"{shifts[d,'basis']:.7f}",22,PURPLE)
    s.line(683,75,683,390,LINE,2)
    s.text(718, 87, '160 µm ranks lowest in', 23, NAVY, True)
    s.text(718, 136, '12 of 12', 52, GREEN, True)
    s.text(718, 216, 'matched contexts at each of the', 21)
    s.text(718, 250, 'three numerical resolutions.', 21)
    s.text(708, 309, f'Smallest lead: {gap:.5f} percentage points', 19, GREEN, True)
    text(s,600,443,'Refinement preserved the ranking; readout and EM uncertainty still matter.',22,NAVY,True)
    return Slide('Q2 | The 160 µm advantage survives both refinements', s,
        'Reconstructed — fixed-pulse BP+OSD; observed changes from the initial setting are not uncertainty bounds.',
        'Start from nine levels and a 0.0125 nanosecond step. The middle column halves the step; the right column increases the basis to eleven levels while retaining the original step. Each entry is the largest absolute shift in full-process BP+OSD failure across both bases and all six response rules, in percentage points. At each resolution the 160 micrometer gap gives the lowest failure in all twelve matched contexts. Across those comparisons its smallest lead over the next-lowest layout is 0.04173 percentage points, compared with a largest observed numerical shift below 0.000031 percentage points. This comparison tests the propagation at fixed matrices and readout; it does not estimate uncertainty in a manufactured device.',
        'Does this establish that a 160 µm device will outperform a 120 µm device?',
        'No. It establishes the ranking for the tested model and numerical refinements; engineering gates, EM margins and hardware readout remain separate.',
        [*GRID_SOURCES, SUMMARY, 'scripts/run_bb8_q2_d160.py', STUDY])


def leakage_slides():
    rows = {(int(r['gap_um']),r['basis']):r for path in (SECTORS, SECTORS160)
            for r in csv.DictReader(verified_bytes(path).decode().splitlines())}
    if set(rows) != {(d,b) for d in GAPS for b in ('X','Z')}:
        raise ValueError('Incomplete full-process leakage comparison')
    src = [SECTORS, SECTORS160, 'scripts/analyze_bb8_q2_leakage_reset.py', 'scripts/publish_bb8_q2_d160.py']
    def pct(d,b,field,n=3):
        return f"{100*float(rows[d,b][field]):.{n}f}%"
    s = Scene()
    text(s,600,15,'Full process · reference step · BP+OSD · dark continuation and a fair leaked bit',21,GRAY)
    s.text(45,80,'Share of failures with endpoint leakage',23,BLUE,True)
    for x,h in ((104,'Gap'),(300,'X memory'),(506,'Z memory')): text(s,x,139,h,21,NAVY,True)
    for i,d in enumerate(GAPS):
        y=190+51*i
        s.line(48,y-7,601,y-7,LINE)
        for x,v in ((104,f'{d} µm'),(300,pct(d,'X','p_L_given_F')),(506,pct(d,'Z','p_L_given_F'))):
            text(s,x,y,v,23,BLUE if d==160 else NAVY,d==160)
    s.rect(654,76,490,313,fill=LIGHT)
    s.text(677,99,'Why is the share so small at 160 µm?',21,NAVY,True)
    s.text(680,166,'Shots with endpoint leakage',21,GRAY)
    s.text(680,203,f"X: {pct(160,'X','p_L')}     Z: {pct(160,'Z','p_L')}",24,BLUE,True)
    s.text(680,265,'Failure among those shots',21,GRAY)
    s.text(680,301,f"X: {pct(160,'X','p_F_given_L',2)}     Z: {pct(160,'Z','p_F_given_L',2)}",24,ORANGE,True)
    text(s,600,443,'A leaked shot often fails, but few shots are leaked when the gate block ends.',23,NAVY,True)
    first=Slide('How many failed shots had endpoint leakage?',s,
        'Reconstructed — exact sector weights for the BB8 preparation; the table reports P(leakage | failure).',
        'A leakage flag here means that at least one transmon is outside the computational subspace at the end of the physical two-CNOT block. Failure means the decoder predicts either logical bit incorrectly after three rounds. The left table divides the joint probability of leakage and failure by the total failure rate. The lower right uses a different denominator: it asks how often shots with leakage fail. At 160 micrometers about half of those shots fail, but only about fourteen to fifteen in ten thousand shots have endpoint leakage. That makes the share of failures coincident with leakage less than one percent in each basis. This accounting does not say which individual failures an intervention could prevent.',
        'Is the fraction of failed shots with leakage the fraction that a reset would prevent?',
        'No. It measures coincidence. The next slide evaluates a specific ideal reset using the same sector weights.',src)
    s=Scene()
    text(s,600,17,'Reset only flagged transmons to |0⟩ immediately after the two-CNOT block.',24,NAVY,True)
    s.rect(64,84,1072,55,fill=LIGHT)
    xs=(161,338,536,762,1018)
    for x,h in zip(xs,('Gap','Memory','Reference failure','After reset','Reduction (pp)'),strict=True): text(s,x,100,h,20,NAVY,True)
    for i,(d,b) in enumerate(((120,'X'),(120,'Z'),(160,'X'),(160,'Z'))):
        y=165+53*i; r=rows[d,b]
        if i==2: s.line(76,y-12,1120,y-12,LINE,2)
        for x,v in zip(xs,(f'{d} µm',b,pct(d,b,'p_F',6),pct(d,b,'p_F_reset',6),f"{float(r['delta_pp']):+.6f}"),strict=True):
            text(s,x,y,v,22,GREEN if x==xs[-1] else NAVY,x==xs[-1])
    text(s,600,408,'The live transmons keep their joint state. The decoder still sees only detectors.',21,GRAY)
    text(s,600,449,'Returning to |0⟩ does not restore the lost quantum information.',23,NAVY,True)
    second=Slide('What changes after a selective reset?',s,
        'Reconstructed — ideal intervention in the model; reduction is reference minus reset in percentage points.',
        'The intervention acts at the same boundary as the leakage accounting. For each of the sixteen branches it inserts a computational zero only on the flagged transmons and clears their flags. The other transmons keep their full joint density matrix, and the branch keeps its original probability. The no-leakage branch is unchanged. Each output then passes through the same remaining noisy circuit and the same frozen detector-only decoder. The table shows the net difference over all shots, not just over the leaked ones; the positive signs mean less failure after reset. No reset error or additional time is modeled. This ideal operation returns population to the computational subspace without reconstructing a lost logical amplitude.',
        'Were the flags supplied to BP+OSD to obtain the reduction?',
        'No. Only the simulated intervention reads the flags. Both failure probabilities use the same detector-only decisions.',src)
    return first,second


def next_steps():
    s = Scene()
    text(s, 600, 16, 'Four primary matrices and six physical endpoints per gap are available.', 24, NAVY, True)
    s.line(70,75,1130,75,LINE,2)
    steps = (
        ('160 µm fixed-pulse result', 'Lowest full-process failure; misses overlap and leakage targets.', BLUE),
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
        'All four layouts now have an electrostatic extraction and a complete fixed-control comparison. At the original step the full 160 micrometer process also ranks lowest across all thirty-six matched BP+OSD readout checks. That result does not identify which readout rule a device would actually implement. An engineering decision still needs mesh-size, field-order and exterior-boundary variations at fixed geometry, propagated through the gate and decoder. The bounded retuning search at 160 micrometers did not meet its training freeze criteria. A future candidate needs independent overlap and leakage checks before its decoded risk is compared with the original pulses. The present result ranks four discrete layouts under a declared control policy.',
        'What can we defend today, and what is still open?',
        '160 µm gives the lowest modeled failure. Gate, readout and electromagnetic uncertainty checks are still required for a spacing recommendation.',
        [*GRID_SOURCES, READOUT, SUMMARY, INTAKE, STUDY, f'{FOURTH}/d160-time-readout.json'])


def conclusion():
    rows = [r for r in csv.DictReader(verified_bytes(REPORT_RATES).decode().splitlines()) if r['role']=='reference']
    if len(rows) != 96 or {int(r['gap_um']) for r in rows} != set(GAPS):
        raise ValueError('Unexpected same-gap comparison grid')
    ratio = max(float(r['p_full']) / float(r['p_off']) for r in rows)
    s = Scene()
    for x,heading,color,stat,meaning,detail in (
        (42,'Q1  /  Fixed layout',BLUE,'+0.050 pp X   ·   −0.113 pp Z','Full minus matched, at nominal coupling.', 'The sampled intervals include zero.'),
        (612,'Q2  /  Fixed pulses',GREEN,f'{ratio:.5f}×  vs  2×','Largest full / cross-terms-off failure ratio',f'at the same gap, across {len(rows)} comparisons.'),
    ):
        s.rect(x,27,545,184,fill=LIGHT)
        s.text(x+18,42,heading,24,color,True)
        s.text(x+18,91,stat,32,NAVY,True)
        s.text(x+18,145,meaning,19,NAVY)
        s.text(x+18,174,detail,19,NAVY)
    text(s,600,247,'160 µm gives the lowest modeled failure; worst leakage is 0.589% (limit 0.10%).',23,NAVY,True)
    s.line(42,310,1157,310,LINE,2)
    for x,name,work in ((60,'Dan Fiumara','Electrostatic simulations and capacitance\nextraction for the 80, 120 and 160 µm layouts.'),
                        (625,'William Aguilar Calvo','Driven gate model, BB8 circuit integration\nand comparisons of decoded failure.')):
        s.text(x,335,name,23,BLUE,True)
        s.text(x,375,work,20,NAVY)
    return Slide('What the two comparisons establish',s,
        'Mixed — finite-model results and author contributions from the final report; pp = percentage points.',
        'The primary result is a comparison at one unchanged site. Holding each gate pair’s output fixed while removing dependence between pairs lowers failure in X memory but raises it in Z memory at nominal coupling. The Monte Carlo differences did not resolve either sign. The spacing question instead divides full risk by the risk with cross-pair terms switched off at the same physical gap. The maximum among the ninety-six reference-step comparisons is 1.01943. Across the four tested layouts the widest gap has the lowest diagnostic full-process BP+OSD failure, but it fails the gate criteria under the transferred controls. Neither the finite grid nor the small numerical variations certify a safe spacing for a fabricated device.',
        'How can a reader check the numerical answer to Q2?',
        'Filter the companion CSV to reference rows, divide p_full by p_off on each row, and take the maximum.',
        ['Final_Report_Template.tex', REPORT_RATES, *GRID_SOURCES, INTAKE])


def slides():
    data = load(RATE)
    load(READOUT)
    if data['disposition'] != 'DIAGNOSTIC_ONLY' or data['role'] != 'time':
        raise ValueError('Retain a matched single-role comparison for this snapshot')
    grid = rate_grid(data)
    return [capacitance(), gates(), risk(grid), sensitivity(grid), *leakage_slides(), next_steps(), conclusion()]
