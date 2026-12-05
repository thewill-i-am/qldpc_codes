"""Read-only contracts for the frozen full-arm comparison. No propagation."""
from dataclasses import asdict, dataclass
from itertools import product
from math import ceil
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
EXP = HERE.parent
ROOT = EXP.parents[1]
sys.path[:0] = [str(ROOT/'src'), str(EXP), str(EXP/'validation')]

import numpy as np
from final_grid import OUT, PINS, ROLES
from spec import ML, FULL_PIN, MATRIX_PINS, Q2_WAVE_PIN, SELECTION_PIN, archived_wave, check_wave
from qldpc_study.dynamics import map_difference, map_metrics
from qldpc_study.geometry_risk_pipeline import checked, gate_screen, load, require, sha, signature, within
from qldpc_study.pulse_calibration import CalibrationContext, IQPulse

BITS = np.array(list(product(range(2), repeat=4)))
TARGET = np.eye(16)[:, [8*a+4*(a^b)+2*c+(c^d) for a,b,c,d in BITS]]
CONFIG = ROOT/'configs/e6_memory_loop.json'
CONFIG_PIN = 'b7d905471934076a965fdccc6113bfc11557581e9f21bb05f30237ee5f542a11'
CFG = load(checked(CONFIG, CONFIG_PIN))
NUM = CFG['numerics']
KEYS = ('average_final_leakage', 'worst_final_leakage', 'average_target_overlap')
FILES = {'plan.json', 'candidate.json', 'controls.json', 'endpoint.npz'}
# Same GRIDS and byte pins as docs/presentations/BB8_RESEARCH_LECTURE/q2_update.py.
GRIDS = {
    80: ('E9S_2026-11-29_q2-intake/lecture-data', 'bf032ed183d691830af2e9eab9f1e1077a0d9f8d51678dd583592eeed8088c98'),
    120: ('E9S_2026-11-29_q2-intake/lecture-data', '05983e01b61bb706edf48626b8fc25e639af99c0e480bc31da8feb0259a9ebc9'),
    160: ('E9S_2026-11-30_d160', '055c21c41018761ed1c770843d6942ced9d751bee242df162ff5863b7eb8792b'),
}


def rel(path):
    return str(path.relative_to(ROOT))


def close(actual, expected, what, atol=1e-12):
    a, b = map(np.asarray, (actual, expected))
    require(a.shape == b.shape and np.allclose(a, b, atol=atol, rtol=0), f'{what} mismatch')


@dataclass(frozen=True)
class Gate:
    mean_leakage_fraction: float
    worst_leakage_fraction: float
    target_overlap_fraction: float
    mean_pass: bool
    worst_pass: bool
    overlap_pass: bool

    @property
    def passed(self):
        return self.mean_pass and self.worst_pass and self.overlap_pass

    @classmethod
    def read(cls, m):
        mean, worst, overlap = (m[k] for k in KEYS)
        require(0 <= mean <= worst+1e-12 and worst <= 1 and 0 <= overlap <= 1, 'Invalid gate probabilities')
        t = CFG['targets']
        return cls(mean, worst, overlap, mean <= t['average_leakage_max'], worst <= t['worst_leakage_max'],
                   overlap >= t['average_overlap_min'])


def originals():
    """Separate like-resolution baselines. ML's 'reference_results' is the coarse time role."""
    rows = {}
    for gap, (directory, pin) in GRIDS.items():
        p = ROOT/'docs/experiments'/directory/f'd{gap}-three-role-exact-diagnostic.json'
        doc = load(checked(p, pin))
        require(doc['spacing_um'] == gap, f'Wrong spacing at {p}')
        if 'matrix_sha256' in doc:
            require(doc['matrix_sha256']==MATRIX_PINS[gap], f'Wrong grid matrix at {p}')
        for role in ROLES:
            key = 'full/'+role
            g = doc['gates'][key]
            require(g == gate_screen(g['metrics']), f'Inconsistent original gate {gap}/{role}')
            rows[gap, role] = (Gate.read(g['metrics']), dict(path=rel(p), sha256=pin, field='gates.'+key,
                                  endpoint_checkpoint_sha256=doc['endpoint_checkpoints'][key]))

    sel = load(checked(ML/'selected_reference.json', SELECTION_PIN))
    registry = load(checked(ML/'10_continuous_basis.json', 'b304d35aac3d6b802b944d5f4bf4fc210ab57e51fd4bd2737e8ebfd6f28ae380'))
    basis, = [r['result_path'] for r in registry['results'] if r['job']['arm']=='full' and r['job']['numerics']['levels']==11]
    for role, (name, pin) in {
        'reference': (sel['finest_results']['full'], FULL_PIN),
        'time': (sel['reference_results']['full'], 'bf7f40e6e0cc808e9825937f7a48dab269ef582187f8cc836add6f1fa0adfb97'),
        'basis': (basis, '6990f3fedf10cffc03ff153d2f2916f28a3a10aa04d448500820d71ce2e8e40c'),
    }.items():
        p = within(ML, name)
        doc = load(checked(p, pin))
        job, best = doc['job'], doc['best']
        levels, dt = ROLES[role]
        require(doc['status']=='PASS' and job['arm']=='full' and job['numerics']==dict(levels=levels, cutoff=22, dt=dt),
                'Wrong ML baseline job')
        wave = {k: best[k] for k in ('physical_duration_ns','flux','microwave','frames','events','output_calibration_angles_rad')}
        wave.update(start_ns=wave['events'][0]['start_ns'], end_ns=wave['events'][-1]['end_ns'])
        require(signature(wave)==Q2_WAVE_PIN, 'ML baseline waveform differs')
        c, = [c for c in best['cycles'] if c['cycle']==1]
        M = np.array(c['map']['real']) + 1j*np.array(c['map']['imag'])
        m = map_metrics(M, TARGET)
        for k in KEYS:
            close(m[k], c['metrics'][k], f'Original 100/{role} {k}')
        rows[100, role] = (Gate.read(c['metrics']), dict(path=rel(p), sha256=pin, field='best.cycles[cycle=1].metrics'))
    return rows


def candidate_path(gap):
    return EXP/'modulation/pilots'/(PINS[gap][0]+'.json')


def check_contract(directory, gap, role, ref_wave, compact=False):
    result = load(directory/'result.json')
    fs = result['files']
    require(fs.keys() == FILES, 'Incomplete result file inventory')
    for name, digest in fs.items():
        if not compact or name != 'endpoint.npz':
            checked(directory/name, digest)
    levels, dt = ROLES[role]
    require((result['gap_um'],result['role'],result['levels'],result['dt_ns']) == (gap,role,levels,dt), 'Result/grid mismatch')
    require(result['status']=='COMPLETE_SINGLE_ROLE_GATE_REPLAY', 'No completion receipt')
    frame, steps = check_inputs(directory,gap,role,ref_wave)
    require(result['steps']==steps,'Replay step count mismatch')
    return result, frame


def check_inputs(directory, gap, role, ref_wave):
    plan, ctrl, candidate = (load(directory/f'{n}.json') for n in ('plan','controls','candidate'))
    levels, dt = ROLES[role]
    require((plan['gap_um'],plan['role'],plan['levels'],plan['dt_ns']) == (gap,role,levels,dt), 'Plan/grid mismatch')
    require(plan['arm']=='full' and plan['charge_cutoff']==22
            and plan['solver']=='ContinuousPropagator/FusedChargeSplit' and plan['eigenvector_prefixes']==[], 'Wrong replay')
    for key, g in (('matrix',gap),('nominal',100)):
        record = plan[key]
        require(record['sha256']==MATRIX_PINS[g], 'Wrong matrix')
        checked(within(ROOT,record['path']), MATRIX_PINS[g])
    required = {'src/qldpc_study/dynamics.py', 'src/qldpc_study/geometry_risk_physics.py',
                'src/qldpc_study/fused_charge_propagation.py', 'src/qldpc_study/memory_dynamics.py'}
    required.update(rel(EXP/'validation'/n) for n in ('spec.py','runtime.py','replay.py','plateau.py','endpoint.py'))
    require(required <= plan['software'].keys(), 'Missing replay software identity')
    for name, digest in plan['software'].items():
        checked(within(ROOT, name), digest)
    path, pin = candidate_path(gap), PINS[gap][1]
    require(plan['candidate_source']==dict(path=rel(path),sha256=pin) and candidate==load(checked(path,pin))
            and candidate['gap_um']==gap and signature(candidate)==plan['candidate_sha256'], 'Not the frozen candidate')
    w = candidate['waveform']
    flux = check_wave(w, ref_wave)
    require(all(len(f.offsets)==65 for f in flux), 'Expected 65 bounded correction anchors per hold')
    frame = ctrl['frame']
    require(signature(w)==plan['waveform_sha256']==frame['waveform_sha256'] and
            frame['duration_ns']==w['physical_duration_ns']==w['end_ns']-w['start_ns'], 'Waveform/frame mismatch')
    frames = [*w['frames'], (w['end_ns'],w['output_calibration_angles_rad'])]
    close(frame['offsets_rad'], np.sum([a for _,a in frames], axis=0), 'Predeclared offsets')
    iq = [IQPulse(**p) for p in w['microwave']]
    ctx = CalibrationContext(w['start_ns'],w['end_ns'],flux,iq,frames)
    bounds = ctx.boundaries()
    steps = sum(ceil((b-a)/dt) for a,b in zip(bounds,bounds[1:]))
    require(ctrl['pulse_boundaries_ns']==bounds and ctrl['expected_steps']==steps, 'Split timing mismatch')
    for pulse, compiled in zip(iq, ctrl['compiled_iq'], strict=True):
        p = asdict(pulse)
        p['scale'] *= ctrl['gap_n01'][pulse.node]/ctrl['nominal_n01'][pulse.node]
        require(p==compiled, 'Compiled IQ differs from the pinned voltage waveform')
    return frame, steps


ARRAYS = ('target','bits','raw_map','computational_map','frame_duration_ns','nominal_f01_GHz','frame_offsets_rad',
          'waveform_sha256','singular_values','worst_input','leakage_gram')


def extract(full, levels):
    """Bind small sufficient statistics directly to the hash-checked physical endpoint."""
    a = {k: full[k] for k in ARRAYS}
    V, W = full['embedding'], full['states']
    require(V.shape==W.shape==(levels**4,16) and np.isfinite(V).all() and np.isfinite(W).all(), 'Invalid physical columns')
    B = V.conj().T @ W
    outside = W-V@B
    close(B, a['raw_map'], 'Physical projection')
    close(outside.conj().T@outside, a['leakage_gram'], 'Physical complement Gram')
    close(outside@a['worst_input'], full['leaked_witness'], 'Physical witness')
    a.update(embedding_gram=V.conj().T@V, states_gram=W.conj().T@W)
    return a


def readback(a, r, frame):
    require(np.array_equal(a['target'],TARGET) and np.array_equal(a['bits'],BITS), 'Wrong target or basis order')
    for k, fk in (('frame_duration_ns','duration_ns'),('nominal_f01_GHz','nominal_f01_GHz'),
                  ('frame_offsets_rad','offsets_rad'),('waveform_sha256','waveform_sha256')):
        require(np.array_equal(a[k],frame[fk]), f'Endpoint frame mismatch: {k}')
    M = a['computational_map']
    require(M.shape==(16,16) and np.isfinite(M).all(), 'Invalid projected endpoint')
    energies = sum(BITS[:,i]*v for i,v in enumerate(a['nominal_f01_GHz']))
    phase = np.exp(2j*np.pi*energies*a['frame_duration_ns'] - 1j*(BITS@a['frame_offsets_rad']))
    close(M, phase[:,None]*a['raw_map'], 'Framed map', 1e-10)
    s = np.linalg.svd(M,compute_uv=False)
    close(s, a['singular_values'], 'Endpoint singular values')
    close(s, r['singular_values'], 'Receipt singular values')
    mean, worst = float(1-np.mean(s*s)), float(1-min(s*s))
    for k,v in (('mean_leakage_from_singulars',mean),('worst_leakage_from_singulars',worst)):
        close(v,r[k],k)
    metric = map_metrics(M,TARGET)
    for k,v in metric.items():
        if isinstance(v,str):
            require(r['gate']['metrics'][k]==v,'Leakage policy mismatch')
        else:
            close(v,r['gate']['metrics'][k],k)
    checks = gate_screen(metric)
    require(all(r['gate'][k]==checks[k] for k in ('checks','passed')), 'Scalar decision disagrees with map')
    close([mean,worst], [metric[k] for k in KEYS[:2]], 'Leakage reconstruction')
    iso = []
    for name in ('embedding','states'):
        defect = float(np.linalg.norm(a[name+'_gram']-np.eye(16),2))
        close(defect,r[name+'_isometry_defect'],name+' isometry')
        require(defect < NUM['isometry_guard'], 'Full-space column isometry guard failed')
        iso.append(defect)
    gram, v = a['leakage_gram'], a['worst_input']
    error = float(np.linalg.norm(gram-(np.eye(16)-M.conj().T@M),2))
    close(error,r['leakage_gram_error'],'Complement Gram error')
    require(error < NUM['isometry_guard'], 'Invalid complement Gram')
    close(np.linalg.norm(v),1.,'Witness norm')
    close(np.diag(gram),r['outside_population_by_basis_input'],'Basis leakage')
    close(np.trace(gram)/16,r['mean_outside_population'],'Outside population')
    close(v.conj()@gram@v,r['witness_outside_population'],'Witness population')
    close([np.trace(gram)/16, v.conj()@gram@v], [mean,worst], 'Complement leakage', NUM['isometry_guard'])
    return Gate.read(r['gate']['metrics']), max(iso), mean, worst


def refinement(gap, right, time, other):
    A,g,i = time
    B,h,j = other
    diff = map_difference(A,B)
    op = diff['global_phase_aligned_operator_norm']
    mean = abs(g.mean_leakage_fraction-h.mean_leakage_fraction)
    worst = abs(g.worst_leakage_fraction-h.worst_leakage_fraction)
    checks = dict(map_pass=op<=NUM['map_tolerance'],mean_shift_pass=mean<=NUM['leakage_tolerance'],
                  worst_shift_pass=worst<=NUM['leakage_tolerance'],isometry_pass=max(i,j)<NUM['isometry_guard'])
    return dict(gap_um=gap,left='time',right=right, **diff,mean_shift_fraction=mean,worst_shift_fraction=worst,
                overlap_shift_fraction=abs(g.target_overlap_fraction-h.target_overlap_fraction),
                max_isometry_norm=max(i,j), **checks, numerical_pass=all(checks.values()))
