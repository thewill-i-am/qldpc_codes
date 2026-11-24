#!/usr/bin/env python3
"""Bounded archive-only BB8 leakage transport checks; JSON to stdout."""

import argparse
from collections import defaultdict
import hashlib
import itertools as it
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time

THREADS = ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
           'NUMEXPR_NUM_THREADS', 'BLIS_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS')
for name in THREADS:
    os.environ[name] = '1'

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DOCS = 'docs/experiments/'
OLD = DOCS + 'BB8_2026-11-24_pre-em-campaign/'
NEW = DOCS + 'BB8_2026-11-24_leakage-transport/'
ML = 'ML_2026-11-09_coherent-memory-loop'
E6 = 'E6W2_2026-11-10_stable-window'
E8A = 'E8A_2026-11-10_fixed-control-coupling'
E8V = 'E8V_2026-11-10_reachable-decoder-comparison'
FLAGS = tuple(it.product(range(2), repeat=4))
ARMS = ('full', 'independent_full', 'no_parasitic', 'independent_no_parasitic')
EVENTS = tuple([f'D{i}' for i in range(16)] + ['L0', 'L1', 'BP_OSD', 'BP_LSD'])
CELLS = np.arange(1 << 18)


def demand(condition, detail):
    if not condition:
        raise ValueError(detail)


def err(a, b=0):
    return float(np.max(np.abs(a-b)))


class Archive:
    def __init__(self):
        self.hashes = {}

    def open_path(self, name, expected=None):
        path = (ROOT / name).resolve()
        demand(path.is_relative_to(ROOT), f'Archive escapes root: {name}')
        key = path.relative_to(ROOT).as_posix()
        if key not in self.hashes:
            with path.open('rb') as handle:
                self.hashes[key] = hashlib.file_digest(handle, 'sha256').hexdigest()
        if expected is not None:
            demand(expected == self.hashes[key], f'Archive digest differs: {name}')
        return path

    def json(self, name, expected=None):
        return json.loads(self.open_path(name, expected).read_bytes())

    def index(self, run):
        return self.json(f'{DOCS}{run}/EXPORT_MANIFEST.json')['files']

    def document(self, run, name, index):
        return self.json(f'{DOCS}{run}/{name}', index[name])


def old_anchor(a, reg, edges, guard):
    # Execute only the sealed, small codec snapshot, never a physics worker.
    legacy_rel = 'sources/src/qldpc_study/window_codec_stable.py'
    legacy_file = a.open_path(f'{DOCS}{E8A}/{legacy_rel}', a.index(E8A)[legacy_rel])
    module = {}
    exec(compile(legacy_file.read_bytes(), str(legacy_file), 'exec'), module)
    e6 = a.index(E6)
    ml = a.index(ML)
    inventory = a.document(ML, 'raw_inventory.json', ml)
    nominal = {}
    checks = defaultdict(float)
    for entry in a.document(E6, 'review.json', e6)['processes']:
        job = entry['job']
        if job['role'] != 'reference':
            continue
        arm, level, source = (job[k] for k in ('arm', 'levels', 'source_result'))
        raw_root = f'results/pulse_calibration/{ML}/'
        loc = Path(source).relative_to(raw_root)
        row = a.json(source, ml[loc.as_posix()])
        demand(row['job']['arm'] == arm and row['job']['numerics']['levels'] == level,
               'Archived endpoint label/levels mismatch')
        cycle = row['best']['archives'][0]
        loc = (loc.parent / cycle['file']).as_posix()
        demand(inventory[loc] == cycle['sha256'], 'Cycle inventory mismatch')
        with np.load(a.open_path(raw_root + loc, inventory[loc]), allow_pickle=False) as data:
            w, v, m, raw = (data[k] for k in ('states', 'embedding', 'computational_map', 'raw_map'))
        demand(w.shape == v.shape == (level**4, 16) and m.shape == raw.shape == (16, 16), 'Endpoint shape')
        checks['raw_map'] = max(checks['raw_map'], err(v.conj().T @ w, raw))
        x, legacy = module['port_states'](w, v, m, level)
        checks['codec_state'] = max(checks['codec_state'], *legacy.values())
        g = edges[level]
        checks['computational_block'] = max(checks['computational_block'], err(x[g[0][0]].reshape(16, 16), m))
        surv = w.conj().T @ v @ (v.conj().T @ w)
        checks['survival_effect'] = max(checks['survival_effect'], err(surv, m.conj().T @ m))
        saved = next(p for p in reg['processes'] if p['role'] == 'reference' and p['scale'] == int(arm == 'full'))
        with np.load(a.open_path(saved['archive'], saved['sha256']), allow_pickle=False) as data:
            nom = {basis: data[f'{basis}_rho'] for basis in ('x', 'z')}
        demand(arm not in nominal, 'Duplicate nominal arm')
        nominal[arm] = (x, level, nom, (w, v, m, raw))
    demand(set(nominal) == {'full', 'no_parasitic'}, 'Missing endpoint arms')
    demand(max(v for k, v in checks.items() if k != 'codec_state') <= guard['exact_replay_absolute']
           and checks['codec_state'] <= guard['state_isometry_and_mass'], 'Anchor map/isometry screen')
    return nominal, dict(checks)


def groups(level):
    """Rows ordered by discarded level first and live bit second; output 3^4 addressing."""
    out = []
    for f in FLAGS:
        live, env = ([j for j, b in enumerate(f) if b == k] for k in (0, 1))
        bits = np.asarray(list(it.product(range(2), repeat=len(live))), dtype=int)
        levels = np.asarray(list(it.product(range(2, level), repeat=len(env))), dtype=int)
        digits = np.empty((len(levels), len(bits), 4), dtype=int)
        digits[..., live] = bits[None, :, :]
        digits[..., env] = levels[:, None, :]
        ids = np.ravel_multi_index(tuple(np.moveaxis(digits, -1, 0)), (level,)*4)
        flagbits = digits[0].copy()
        flagbits[:, env] = 2
        out.append((ids, np.ravel_multi_index(tuple(flagbits.T), (3,)*4)))
    return out


def sector_blocks(x, rho, group):
    return [np.einsum('eai,ij,ebj->ab', x[ids], rho, x[ids].conj(), optimize=True) for ids, _ in group]


def matched(blocks, group):
    """Actual-input output of the operational pair product, via direct partial traces."""
    rho = np.zeros((81, 81), complex)
    for (_, ids), block in zip(group, blocks, strict=True):
        rho[np.ix_(ids, ids)] = block
    mass = np.trace(rho).real
    rr = rho.reshape(9, 9, 9, 9)
    left = np.trace(rr, axis1=1, axis2=3)
    right = np.trace(rr, axis1=0, axis2=2)
    product = np.kron(left, right)
    # After normalization by total mass this is the product of normalized pair marginals.
    reduced = product.reshape(9, 9, 9, 9)
    marginal_error = max(err(np.trace(reduced, axis1=1, axis2=3), mass * left),
                         err(np.trace(reduced, axis1=0, axis2=2), mass * right))
    return [product[np.ix_(ids, ids)] for _, ids in group], marginal_error


def signed_bits(masks, queries):
    return np.array([[1 - 2*((int(mask) & q).bit_count() % 2) for q in queries]
                     for mask in masks], dtype=float)


def observable_effects(kernel, failure):
    """Rebuild 18 semantic bit effects by sparse XOR characters, no full law rebuild."""
    result = []
    for s in range(16):
        prefix = f's{s}_'
        queries = list(map(int, kernel[prefix+'converter_masks']))
        projectors = kernel[prefix+'projectors']
        noise_probs = kernel[prefix+'noise_probs']
        noise_signs = signed_bits(kernel[prefix+'noise_masks'], queries).reshape(-1, 18)
        demand(len(queries) == 18 and err(projectors.sum(axis=0), np.eye(projectors.shape[1])) < 1e-10,
               'Bad corrected event-kernel dimensions or normalization')
        chi = np.ones(18)
        for i, j in it.pairwise(kernel[prefix+'offsets']):
            p = noise_probs[i:j]
            demand(p.min() >= 0 and abs(p.sum()-1) < 1e-12, 'Archive noise group is not normalized')
            chi *= p @ noise_signs[i:j]
        chi *= np.all(signed_bits(kernel[prefix+'uniform'], queries).reshape(-1, 18) > 0, axis=0)
        born = signed_bits(kernel[prefix+'quantum_masks'], queries)
        singles = np.einsum('ae,aij->eij', (1 - born*chi)/2, projectors)
        decoder = [failure[f'{name}_s{s}'] for name in EVENTS[-2:]]
        demand(err(decoder[0], kernel[f'effect_s{s}']) < 1e-10, 'OSD effect disagrees with corrected kernel')
        result.append(np.concatenate([singles, decoder], axis=0))
    return result


def observable(blocks, effects, *, normalize=True):
    mass = sum(np.trace(rho).real for rho in blocks)
    demand(abs(mass-1) < 1e-9, f'Unexpected sector mass: {mass}')
    return sum(np.einsum('ij,eji->e', rho, effect).real for rho, effect in zip(blocks, effects, strict=True))/(mass if normalize else 1.)


def controlled_phase(ids):
    a, b, c, d = np.unravel_index(ids, (3,)*4)
    return (1-2*((a == 2) & (b == 1))) * (1-2*((c == 2) & (d == 1)))


def phase_blocks(blocks, phases):
    return [z[:, None] * rho * z.conj()[None, :] for rho, z in zip(blocks, phases, strict=True)]


def replay(a, e8, review, plan, nominal, edges, guard):
    inv = a.document(E8V, 'raw_inventory.json', e8)
    refs = {tuple(r['job'][k] for k in ('basis', 'bridge', 'leaked_one')): r['result_path'] for r in review['contexts']}
    tables = {}
    for basis in ('x', 'z'):
        name = f'decisions_{basis}.npz'
        with np.load(a.open_path(DOCS+E8V+'/'+name, e8[name]), allow_pickle=False) as data:
            tables[basis] = (data['reachable'], data['osd'], data['lsd'])
    cache, maxerr, records = {}, defaultdict(float), []
    for basis, (arm, (x, level, prep, _)) in it.product(('x', 'z'), nominal.items()):
        g, rho = edges[level], prep[basis]
        blocks = sector_blocks(x, rho, g)
        env_phased_x = np.empty_like(x)
        for i, (ids, _) in enumerate(g):
            z = np.exp(1j*(.51*i + .73*np.arange(len(ids))))
            env_phased_x[ids] = z[:, None, None] * x[ids]
        ignored = sector_blocks(env_phased_x, rho, g)
        maxerr['discarded_environment_and_scalar_sector_phase'] = max(
            maxerr['discarded_environment_and_scalar_sector_phase'], *(err(s, t) for s, t in zip(blocks, ignored)))
        phases = [controlled_phase(ids) for _, ids in g]
        varied = phase_blocks(blocks, phases)
        independent, match_error = matched(blocks, g)
        varied_independent, varied_match_error = matched(varied, g)
        maxerr['physical_pair_marginal'] = max(maxerr['physical_pair_marginal'], match_error, varied_match_error)
        maxerr['flag_mass'] = max(maxerr['flag_mass'], *(abs(np.trace(s-t)) for s, t in zip(blocks, varied)))
        maxerr['pair_local_covariance'] = max(maxerr['pair_local_covariance'],
                                             *(err(s, t) for s,t in zip(varied_independent, phase_blocks(independent, phases))))
        cache[basis, arm] = (blocks, varied), (independent, varied_independent), phases
    for source in plan['contexts']:
        basis, bridge, q = key = tuple(source[k] for k in ('basis', 'bridge', 'leaked_one'))
        name = refs[key]
        label = a.document(E8V, name, e8)['best']
        loc = (Path(name).parent / label['archive']).as_posix()
        demand(inv[loc] == label['sha256'], 'Frozen decoder effect inventory mismatch')
        with np.load(a.open_path(f'results/e8/{E8V}/{loc}', inv[loc]), allow_pickle=False) as failure, \
             np.load(a.open_path(source['archive'], plan['inputs'][source['archive']]), allow_pickle=False) as kernel:
            effects = observable_effects(kernel, failure)
        out = {}
        with np.load(a.open_path(source['joint_archive'], plan['inputs'][source['joint_archive']]), allow_pickle=False) as archive:
            for arm in ARMS:
                is_matched = arm.startswith('independent_')
                raw, independent, phases = cache[basis, arm.removeprefix('independent_')]
                state, varied = independent if is_matched else raw
                p = archive[f'joint_{arm}']
                reachable, osd, lsd = tables[basis]
                demand(p.shape == CELLS.shape and abs(p.sum()-1) <= 1e-10 and err(p[~reachable[CELLS & 65535]]) <= 1e-10,
                       'Incorrect saved joint or support')
                baseline = np.array([p[(CELLS & (1 << i)) != 0].sum() for i in range(18)] +
                                    [p[(CELLS >> 16) != table[CELLS & 65535]].sum() for table in (osd, lsd)])
                observed = observable(state, effects)
                change = observable(varied, effects) - observed
                co_effects = [z[None, :, None]*f*z.conj()[None, None, :] for z, f in zip(phases, effects)]
                maxerr['corotated_state_and_effect'] = max(maxerr['corotated_state_and_effect'],
                                                           err(observable(varied, co_effects), observed))
                maxerr['anchor_detector_and_logical_singles'] = max(maxerr['anchor_detector_and_logical_singles'], err(observed[:18], baseline[:18]))
                maxerr['anchor_decoded_rates'] = max(maxerr['anchor_decoded_rates'], err(observed[18:], baseline[18:]))
                out[arm] = (observed, change)
        records.append((key, out))
    demand(len({key for key, _ in records}) == len(records) == 12, 'Incomplete or duplicate E7 contexts')
    demand(all(v <= guard['exact_replay_absolute' if k.startswith('anchor_') else 'invariant_absolute'] for k, v in maxerr.items()),
           f'Archive replay/invariance checks exceeded guard: {dict(maxerr)}')
    witnesses = {}
    for label, region in [('detector_single', slice(0, 16)), ('raw_logical_single', slice(16, 18)), ('decoded_failure', slice(18, 20))]:
        _, key, arm, event, value, change = max((abs(change), key, arm, name, float(value), float(change))
            for key, out in records for arm, (reference, diff) in out.items()
            for name, value, change in zip(EVENTS[region], reference[region], diff[region]))
        witnesses[label] = dict(context=key, arm=arm, observable=event, reference=value, difference=change)
    demand(abs(witnesses['detector_single']['difference']) > guard['noninvariant_witness_minimum'],
           'No controlled-phase noninvariance witness')
    contrasts = []
    for key, out in records:
        for i, decoder in enumerate(EVENTS[-2:], start=18):
            base = float(out['full'][0][i] - out['independent_full'][0][i])
            variant = base + float(out['full'][1][i] - out['independent_full'][1][i])
            contrasts.append(dict(context=key, decoder=decoder, anchor=base, controlled_phase=variant,
                                  same_point_sign=bool(np.sign(base) == np.sign(variant)),
                                  both_strictly_above_floor=min(abs(base), abs(variant)) > 4e-4))
    return dict(maximum_errors=dict(maxerr), largest_fixed_readout_changes=witnesses,
                checked_arm_contexts=48, checked_decoder_rates=96, checked_event_singles=864,
                full_minus_matched=contrasts)


def algebra():
    # Analytic rank-one real geodesic transport in span(e0,e1,e2).
    e0, e1, e2 = np.eye(3)
    p, q, r = e0, (e0+e1)/np.sqrt(2), (e0+e2)/np.sqrt(2)

    def step(left, right):
        # I+A+A²/(1+cos θ), A=|right><left|-|left><right|.
        a = np.outer(right, left) - np.outer(left, right)
        return np.eye(3)+a+a@a/(1+left@right)

    rotation = step(r, p)@step(q, r)@step(p, q)
    angle = np.arctan2(e2@rotation@e1, e1@rotation@e1)
    area = 2*np.arctan2(np.linalg.det(np.array([p, q, r])), 1+p@q+q@r+r@p)
    demand(err(rotation@p, p) <= 1e-12 and abs(angle-area) <= 1e-12 and abs(angle) > .1,
           'Closed-loop direct-rotation holonomy witness failed')
    demand(err(step(p, r)@step(r, p), np.eye(3)) <= 1e-12, 'Retraced path was not inverted')
    # Keep flag mass 0.2 while rotating the relative phase of two live values.
    state = np.array([np.sqrt(.8), np.sqrt(.1), np.sqrt(.1)])
    ket = np.array([0, 1, 1])/np.sqrt(2)
    readout = np.outer(ket, ket)
    z = np.diag([1, 1, -1])
    changed = z@state
    values = (state@readout@state, changed@readout@changed, changed@(z@readout@z)@changed)
    demand(err(np.array(values), np.array([.2, 0., .2])) <= 1e-12, 'Controlled phase fixture failed')
    return dict(closed_path_rotation_rad=float(angle), solid_angle_rad=float(area),
                closed_path_unitary_vs_identity_operator_norm=float(np.linalg.norm(rotation-np.eye(3), 2)),
                synthetic_flag_mass=.2, synthetic_readout=list(map(float, values)))


def op(matrix):
    return float(np.linalg.norm(matrix, 2))


def candidate(a, e8, review, plan, nominal, edges, registration):
    def reject(fn, contains):
        try:
            fn()
        except ValueError as exc:
            demand(contains in str(exc), f'Wrong admission failure: {exc}')
            return True
        raise ValueError(f'Unexpected admission: {contains}')

    src = (
        'src/qldpc_study/leakage_transport.py', 'src/qldpc_study/leakage_observables.py',
        'src/qldpc_study/leakage_risk_integration.py', 'src/qldpc_study/leakage_uncertainty.py',
        'src/qldpc_study/window_codec_stable.py', 'src/qldpc_study/window_interface.py',
        'src/qldpc_study/geometry_risk_physics.py', 'scripts/run_bb8_transport_risk.py',
    )
    hashes = {name: hashlib.sha256(a.open_path(name).read_bytes()).hexdigest() for name in src}
    sys.path.insert(0, str(ROOT / 'src'))
    from qldpc_study.geometry_risk_physics import FixedFrame, TARGET, process
    from qldpc_study.leakage_risk_integration import endpoint_instruments, score_preparations
    from qldpc_study.leakage_transport import AnchoredTransport, LabeledFrame
    from qldpc_study.leakage_uncertainty import ANCHOR_METRICS, build_ledger
    from qldpc_study.window_interface import apply_channels

    exact = registration['guards']['port_and_operation_absolute']
    tight = registration['guards']['fixture_absolute']
    l3 = groups(3)
    coordinates = np.eye(81, dtype=complex)
    bare = coordinates[:, l3[0][0].ravel()]
    discarded_a, discarded_b = coordinates[:, np.ravel_multi_index(
        np.array([(2, 0, 0, 0), (0, 2, 0, 0)]).T, (3,)*4)].T
    b, c = bare.copy(), bare.copy()
    b[:, 0] = (bare[:, 0] + discarded_a)/np.sqrt(2)
    c[:, 0] = (bare[:, 0] + discarded_b)/np.sqrt(2)
    loop = AnchoredTransport(bare, 3, [b, c, bare])
    straight = AnchoredTransport(bare, 3)
    phase = np.eye(16, dtype=complex)[:, np.roll(np.arange(16), 1)] * np.exp(.71j)
    same_labels = AnchoredTransport(bare, 3, [LabeledFrame(b).relabel(phase),
                                               LabeledFrame(c).relabel(phase.conj().T),
                                               LabeledFrame(bare).relabel(phase)])
    w = bare.copy()
    w[:, 0] = np.sqrt(.8) * bare[:, 0] + np.sqrt(.2) * discarded_a
    m = bare.conj().T @ w
    rotated, _ = loop.port_states(w, m)
    regauged, _ = same_labels.port_states(w, m)
    closed, _ = straight.port_states(w, m)
    test_rho = np.diag([1.] + [0.]*15)
    flags = [np.trace(s).real for s in sector_blocks(rotated, test_rho, l3)]
    theta = algebra()['solid_angle_rad']
    lifted_error = max(abs(flags[4] - .2*np.sin(theta)**2), abs(flags[8] - .2*np.cos(theta)**2),
                       abs(flags[0] - .8), abs(sum(flags) - 1))
    gauge_error = op(rotated - regauged)
    demand(max(lifted_error, gauge_error, op(closed-w)) <= tight, 'Candidate analytic lifted loop/gauge disagreement')

    # A left-unitary swap keeps M†M, so the codec's isometry check cannot
    # authenticate it. The independent fixed output frame must reject it.
    wrong_m = TARGET @ m
    _, false_checks = straight.port_states(w, wrong_m)
    forged = dict(states=w, embedding=bare, computational_map=wrong_m, raw_map=m, target=TARGET)
    fixed = FixedFrame(1., (0.,)*4, (1.,)*4, 'synthetic')
    guard_rejected = reject(lambda: process(forged, 3, fixed), 'Incorrect fixed-frame computational map')

    # The retained l=9 archive coordinate contract is supplied by a sealed
    # Campaign I executable waveform/readback, not fitted from new rates.
    cert = a.json(OLD+'pipeline/nominal_frame_certificate.json')
    checkpoint = cert['checkpoint']
    from qldpc_study.geometry_risk_archive import History
    from qldpc_study.geometry_risk_physics import frame_from_waveform, make_model
    history = History(ROOT)
    frozen = a.json(checkpoint['path'], checkpoint['sha256'])['payload']['waveform']
    frame = frame_from_waveform(frozen, make_model(history.C, 9))
    fields = {name: getattr(frame, name) for name in ('duration_ns', 'offsets_rad', 'nominal_f01_GHz')}
    source = next(p for p in plan['contexts'] if (p['basis'], p['bridge'], p['leaked_one']) == ('x', 'dark', 1.))
    ref = next(r['result_path'] for r in review['contexts'] if
               tuple(r['job'][k] for k in ('basis', 'bridge', 'leaked_one')) == ('x', 'dark', 1.))
    refrec = a.document(E8V, ref, e8)['best']
    loc = (Path(ref).parent / refrec['archive']).as_posix()
    inv = a.document(E8V, 'raw_inventory.json', e8)
    demand(inv[loc] == refrec['sha256'] and refrec['off_support_operator_guard'] == 'PASS', 'Effect archive mismatch')
    with np.load(a.open_path(f'results/e8/{E8V}/{loc}', inv[loc]), allow_pickle=False) as failure, \
         np.load(a.open_path(source['archive'], plan['inputs'][source['archive']]), allow_pickle=False) as kernel:
        individual = observable_effects(kernel, failure)
        ideal = [kernel[f'rho_ideal_window_s{i}'] for i in range(16)]
    effects = {name: [f[i] for f in individual] for i, name in enumerate(EVENTS)}
    g = edges[9]
    phases = np.exp(1j*(2*np.pi*np.asarray(frame.nominal_f01_GHz)*frame.duration_ns - np.asarray(frame.offsets_rad)))
    acts = np.array(list(it.product(range(9), repeat=4))) == 1
    rephasing = np.prod(np.where(acts, phases, 1), axis=1)
    checks, calculated, diagnostics, variations = defaultdict(float), defaultdict(dict), {}, {}
    normalization = defaultdict(float)
    for arm, (archived, level, prep, (w, v, m, raw)) in nominal.items():
        rho = prep['x']
        checks['independently_resolved_nominal_frame'] = max(checks['independently_resolved_nominal_frame'],
                                                             err(m, rephasing[g[0][0].ravel(), None]*raw))
        blocks, diagnostics[arm] = endpoint_instruments(w, v, m, v, level, fields)
        reference = sector_blocks(archived, rho, g)
        references = dict(anchored_completion=reference,
                          independent_local_observables=sector_blocks(w*rephasing[:, None], rho, g),
                          local_phase_identity_probe=sector_blocks(w, rho, g))
        for name, expected in references.items():
            actual = apply_channels(blocks[name], rho)
            checks['sector_states'] = max(checks['sector_states'], *(err(x, y) for x, y in zip(expected, actual)))
            calculated[name][arm] = (expected, actual)
        checks['flag_input_effect_phase_defect'] = max(checks['flag_input_effect_phase_defect'],
                                                       diagnostics[arm]['maximum_local_phase_flag_effect_defect'])
    for name, arms in calculated.items():
        integrated = score_preparations(('x', 'dark', 1.), ideal,
                                        {arm: pair[1] for arm, pair in arms.items()}, effects)
        values = {}
        for arm, (expected, _) in arms.items():
            m_expected, _ = matched(expected, g)
            for label, state in ((arm, expected), ('independent_'+arm, m_expected)):
                # Candidate scoring deliberately keeps raw trace roundoff.
                # The legacy joint law normalizes once across all sectors.
                direct = observable(state, individual, normalize=False)
                actual = np.array([integrated['events'][event][label] for event in EVENTS])
                normalized = observable(state, individual)
                normalization['event_singles'] = max(normalization['event_singles'], err(normalized[:18], direct[:18]))
                normalization['decoded_failure'] = max(normalization['decoded_failure'], err(normalized[18:], direct[18:]))
                checks['integrated_event_and_decoder_probabilities'] = max(checks['integrated_event_and_decoder_probabilities'],
                                                                            err(direct, actual))
                values[label] = actual
        variations[name] = {decoder: float(values['full'][ix] - values['independent_full'][ix])
                            for ix, decoder in enumerate(EVENTS[-2:], start=18)}
    demand(max(checks.values()) <= exact, f'Candidate nominal instrument checks disagree: {dict(checks)}')

    def row(delta):
        return dict(basis='x', bridge='dark', leaked_one=0, decoder='BP_OSD', ideal=.07,
                    full=.08+delta, independent_full=.08, no_parasitic=.08, independent_no_parasitic=.08)

    sign_cases = {}
    for label, alt, missing, expected in [('incomplete', .0008, True, 'POSITIVE'), ('touch', 0., False, 'TOUCHES_ZERO'),
                                           ('straddle', -.0006, False, 'STRADDLES_ZERO')]:
        required = ['candidate', 'missing'] if missing else ['candidate']
        grid = build_ledger({'reference': [row(.0005)]}, spacing_um=100,
                            anchor_errors=dict.fromkeys(ANCHOR_METRICS, 0.), identity_transport=True,
                            required_conventions=required, conventions={'candidate': [row(alt)]},
                            qualified_conventions=['candidate'])
        entry = next(r for r in grid['rows'] if r['reference_rates'] is not None)
        hull = entry['convention']['hulls']['full_minus_matched']
        demand(hull['observed_hull']['sign'] == expected and hull['qualified_family_sign'] is None
               and not grid['spacing_admitted'] and not entry['em']['complete'] and
               entry['historical_e9s_observed']['working_signed_upper'] is None, f'Sign/missing margin fixture failed: {label}')
        sign_cases[label] = hull
    demand(all(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest for name, digest in hashes.items()),
           'Candidate worktree snapshot moved during audit')
    return dict(status='CONDITIONAL PASS', sources=hashes, role='reference', context=['x','dark',1.],
                loop_flag_mass_0200=float(flags[4]), loop_flag_mass_2000=float(flags[8]),
                lifted_loop_error=lifted_error, internal_frame_gauge_error=gauge_error,
                forged_map_passed_codec_maximum_defect=max(false_checks.values()), fixed_frame_rejected_forgery=guard_rejected,
                maximum_errors=dict(checks), legacy_normalized_vs_raw_maximum=dict(normalization),
                full_minus_matched_by_representation=variations, sign_cases=sign_cases)


def published_receipts(a, old):
    """Independent endpoint/decision readback after the two workers published."""
    tail = NEW + 'em_sensitivity/h12_tail_'
    t = a.json(tail+'result.json')
    tr = a.json(tail+'registration.json', t['execution']['registration_sha256'])
    admission = a.json(tail+'admission.json', t['execution']['admission_sha256'])
    e = t['execution']
    work = t['outcome']
    raw = tr['raw_directory'] + '/'
    demand(a.json(raw+'execution.json') == e and a.json(raw+'outcome.json') == work and admission['admitted'] and
           e['status'] == 'COMPLETED' and work['status'] == 'FULL_MOTIF_DIAGNOSTIC_COMPLETE' and
           e['worker']['returncode'] == 0 and e['total_wall_seconds'] <= tr['caps']['total_wall_seconds'] and
           work['actual_thread_count'] == 1 and work['no_parasitic'] == 'NOT RUN', 'Tail receipt mismatch')
    h12 = OLD + 'em_sensitivity/h12_full_h_followup/'
    control = a.json(h12+'registration.json', old[h12+'registration.json'])['controls']
    previous = a.json(h12+'review.json', old[h12+'review.json'])
    demand(previous['first_CNOT_prefix']['endpoint'] == tr['prefix'] and
           tr['end_ns'] == control['end_ns'] and tr['start_ns'] == previous['first_CNOT_prefix']['stop_ns'],
           'Wrong archived prefix or clock')
    prefix, endpoint = tr['prefix'], work['endpoint']
    end = a.open_path(endpoint['path'], endpoint['sha256'])
    last = work['progress'][-1]['state_checkpoint']
    a.open_path(last['path'], last['sha256'])
    demand(last['sha256'] == endpoint['sha256'], 'Final checkpoint and separate endpoint bytes differ')
    with np.load(a.open_path(prefix['path'], prefix['sha256']), allow_pickle=False) as p, \
         np.load(end, allow_pickle=False) as data:
        w, v, saved_off = (data[k] for k in ('states', 'embedding', 'frame_offsets_rad'))
        demand(np.array_equal(v, p['embedding']) and data['endpoint_ns'] == tr['end_ns'] and
               np.array_equal(data['bits'], FLAGS) and set(data.files) == set(endpoint['fields']), 'Wrong endpoint metadata')
        bits = np.array(FLAGS)
        flip = bits.copy()
        flip[:, 1] ^= flip[:, 0]
        flip[:, 3] ^= flip[:, 2]
        target = np.eye(16)[:, flip @ np.array([8, 4, 2, 1])]
        demand(np.array_equal(target, data['target']), 'Wrong end target')
        offsets = sum((np.asarray(x) for _, x in control['frames']), start=np.zeros(4)) + control['output_calibration_angles_rad']
        frequency = np.asarray(previous['physical_input']['h2_isolated_f01_GHz'])
        diag = np.exp(2j*np.pi*sum(bits[:, i]*frequency[i] for i in range(4))*control['physical_duration_ns'] - 1j*(bits @ offsets))
        raw_map = v.conj().T @ w
        m = diag[:, None]*raw_map
        errors = dict(raw=op(raw_map-data['raw_map']), framed=op(m-data['computational_map']), offsets=err(saved_off, offsets),
                      isometry=op(w.conj().T@w-np.eye(16)))
    metrics = dict(average_target_overlap=float((np.linalg.norm(m)**2+abs(np.trace(target.conj().T @ m))**2)/(16*17)),
                   average_final_leakage=float(1-np.linalg.norm(m)**2/16),
                   worst_final_leakage=float(1-np.linalg.svd(m, compute_uv=False)[-1]**2))
    threshold = dict(average_overlap=metrics['average_target_overlap'] >= .99,
                     average_leakage=metrics['average_final_leakage'] <= .001,
                     worst_leakage=metrics['worst_final_leakage'] <= .001)
    demand(max(abs(value-work['metrics'][key]) for key, value in metrics.items()) <= 1e-10 and
           max(errors[k] for k in ('raw', 'framed', 'offsets')) <= 1e-10 and errors['isometry'] < 1e-9 and
           threshold == work['gate_checks'], 'Fixed-tail readback or gate screen disagreement')

    cal = NEW + 'calibration/'
    r = a.json(cal+'result.json')
    calreg = a.json(cal+'registration.json', r['attempt']['registration_sha256'])
    outcome, policy = r['outcome'], calreg['policy']
    demand(r['family'] == calreg['family'] == outcome['family'] and r['execution']['status'] == 'COMPLETED' and
           r['execution']['wall_seconds_including_registration'] <= calreg['caps']['total_actual_wall_seconds'] and
           set(outcome['selected_microwave']) == set(policy['mw_order']) and
           all(x['passed'] for x in outcome['selected_microwave'].values()) and outcome['motif'] is None,
           'Unexpected recalibrated endpoint or stop')
    cz = outcome['cz']['CZ1']
    demand(not cz['passed'] and cz['initial']['worst_leakage'] > policy['cz_timing_requires_worst_leakage_at_most'] and
           cz['initial']['phase_free_basis_return'] < policy['cz_timing_requires_basis_return_at_least'] and
           not cz['timing_trials'] and not cz['validation']['passed'], 'Wrong CZ stop or thresholds')
    mw = outcome['selected_microwave']['D4_Ry90']['primary_metrics']
    fixed = outcome['fixed_baseline']['archive']['metrics']['average_target_overlap']
    common_delta = mw['common']['average_target_overlap']-fixed
    demand(abs(common_delta-outcome['D4_Ry90_common_reference_delta_vs_fixed']['average_target_overlap']) < 1e-10 and
           outcome['propagation_count'] <= policy['max_propagations'], 'Mismatch in recalibrated comparator or count')
    return dict(fixed_tail=dict(status='PASS', endpoint_sha256=endpoint['sha256'], gate_status='PASS' if all(threshold.values()) else 'FAIL',
                               metrics=metrics, errors=errors, wall_s=e['total_wall_seconds'], peak_RSS_KiB=work['peak_RSS_KiB'],
                               exact_offset_equality=bool(np.array_equal(saved_off, offsets)), missing_physical_arm='no_parasitic'),
                recalibration=dict(receipt_status='PASS', cz_gate='FAIL', motif='NOT RUN', counts=outcome['propagation_count'],
                                   wall_s=r['execution']['wall_seconds_including_registration'], peak_RSS_KiB=outcome['peak_RSS_KiB'],
                                   common_frame_overlap_change=common_delta, native_overlap=mw['native']['average_target_overlap'],
                                   validated_cz1_worst_leakage=cz['validation']['worst_leakage']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--candidate', action='store_true', help='Run the targeted candidate follow-up instead of the broad archive phase replay')
    modes.add_argument('--receipts', action='store_true', help='Read published fixed-tail and recalibration receipts instead of replaying nominal data')
    parser.add_argument('--compact', action='store_true', help='Omit path-level hashes of archive inputs; retain candidate source hashes')
    args = parser.parse_args()
    started = time.monotonic()
    a = Archive()
    report = {}
    try:
        campaign = a.json(NEW+'registration.json')
        guard = a.json(NEW+'audit/registration.json')['guards']
        a.open_path('scripts/audit_bb8_transport_campaign.py')
        old = a.json(campaign['authoritative_predecessor'],
                     '4e7061607bd9004041e6fdf99951058bfb95eebc2ca121c00f360c591fceca32')
        demand(old['base_commit'] == campaign['base_commit'], 'Campaign I/II base mismatch')
        for rel, sha in old['files'].items():
            a.open_path(rel, sha)
        demand(old['files']['data/em/bb8_glass_h2_p3_final.json'] == campaign['nominal_C_sha256'],
               'Nominal matrix does not match both registrations')
        report['campaign_I_compact_bytes'] = dict(status='PASS', files=len(old['files']))
        if args.receipts:
            report['published_receipts'] = published_receipts(a, old['files'])
        else:
            report['mathematical_fixtures'] = dict(status='PASS', **algebra())
            e8 = a.index(E8V)
            plan = a.document(E8V, 'registration.json', e8)['plan']
            review = a.document(E8V, 'review.json', e8)
            edges = {9: groups(9)}
            nom, checks = old_anchor(a, plan, edges, guard)
            report['nominal_legacy_anchor'] = dict(status='PASS', maximum_errors=checks)
            if args.candidate:
                registration = a.json(NEW+'audit/followup_registration.json')
                report['candidate_followup'] = candidate(a, e8, review, plan, nom, edges, registration)
            else:
                report['archive_phase_and_readout'] = dict(status='PASS', **replay(a, e8, review, plan, nom, edges, guard))
    except FileNotFoundError as exc:
        report['execution'] = dict(status='BLOCKED', error=str(exc))
    except (ValueError, KeyError, AssertionError) as exc:
        report['execution'] = dict(status='FAIL', error=str(exc))
    else:
        report['execution'] = dict(status='PASS')
    report['hashed_paths'] = len(a.hashes)
    if not args.compact:
        report['input_sha256'] = a.hashes
    report['execution'].update(wall_s=time.monotonic()-started,
                               peak_rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                               python=sys.version.split()[0], numpy=np.__version__, host=platform.node(),
                               threads={k: os.environ[k] for k in THREADS}, new_shots=0,
                               new_palace_jobs=0, new_propagations=0)
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
    return 0 if report['execution']['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
