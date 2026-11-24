#!/usr/bin/env python3
"""Read-only replay of sealed BB8 evidence. No new shots or dynamics."""

import argparse
from collections import Counter
import hashlib
import importlib
import itertools
import json
import os
from pathlib import Path
import resource
import sys
import types

THREADS = ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
           'NUMEXPR_NUM_THREADS', 'BLIS_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS')
for var in THREADS:
    os.environ[var] = '1'

import numpy as np
from scipy.linalg import polar
from scipy.stats import beta, binomtest, norm
import stim


ROOT = Path(__file__).resolve().parents[1]
RUNS = {
    'VC': ('pulse_calibration', 'VC_2026-11-08_frozen-controls'),
    'ML': ('pulse_calibration', 'ML_2026-11-09_coherent-memory-loop'),
    'E6W2': ('e6', 'E6W2_2026-11-10_stable-window'),
    'E7P': ('e7', 'E7P_2026-11-10_coherent-flag-pilot'),
    'E7R': ('e7', 'E7R_2026-11-10_record-aligned-pilot'),
    'E7C': ('e7', 'E7C_2026-11-10_closure-audit'),
    'E8A': ('e8', 'E8A_2026-11-10_fixed-control-coupling'),
    'E8D': ('e8', 'E8D_2026-11-10_frozen-decoder-comparison'),
    'E8V': ('e8', 'E8V_2026-11-10_reachable-decoder-comparison'),
}
FLAGS = list(itertools.product(range(2), repeat=4))
ARMS = ('full', 'independent_full', 'no_parasitic', 'independent_no_parasitic')
PAULIS = (np.eye(2), np.array([[0, 1], [1, 0]]),
          np.array([[0, -1j], [1j, 0]]), np.diag([1, -1]))
CELLS = np.arange(1 << 18)
SYNDROME, LOGICAL = CELLS & 65535, CELLS >> 16


def demand(condition, detail):
    if not condition:
        raise ValueError(detail)


def close(actual, expected, tolerance=1e-12):
    demand(np.allclose(actual, expected, atol=tolerance, rtol=0),
           f'Expected {expected!r}, got {actual!r} (absolute tolerance {tolerance})')


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


class Evidence:
    def __init__(self, root):
        self.root = root
        self.used = {}
        self.inventories = {run: read_json(self.record(run) / 'raw_inventory.json') for run in RUNS}
        self.manifests = {run: read_json(self.record(run) / 'EXPORT_MANIFEST.json')['files'] for run in RUNS}

    def record(self, run):
        return self.root / 'docs' / 'experiments' / RUNS[run][1]

    def raw(self, run):
        return self.root / 'results' / Path(*RUNS[run])

    def seal(self, path, expected):
        name = path.relative_to(self.root).as_posix()
        if name not in self.used:
            with path.open('rb') as stream:
                self.used[name] = hashlib.file_digest(stream, 'sha256').hexdigest()
        if expected is not None:
            demand(expected == self.used[name], f'Archive hash mismatch: {name}')
        return path

    def compact(self, run, name):
        return self.seal(self.record(run) / name, self.manifests[run].get(name))

    def doc(self, run, name='review.json'):
        return read_json(self.compact(run, name))

    def referenced(self, name, digest=None):
        path = self.root / name
        if digest is None:
            for run in RUNS:
                if path.is_relative_to(self.raw(run)):
                    digest = self.inventories[run].get(path.relative_to(self.raw(run)).as_posix())
                    break
        demand(digest is not None, f'No recorded digest for {name}')
        return self.seal(path, digest)

    def availability(self):
        result = {}
        for run, inventory in self.inventories.items():
            files = [name for name in inventory if name.endswith('.npz')]
            present = [name for name in files if (self.raw(run) / name).is_file()]
            result[run] = dict(inventory_total_npz=len(files), present_npz=len(present),
                               present_bytes=sum((self.raw(run) / name).stat().st_size for name in present),
                               present_by_basename=dict(Counter(Path(p).name for p in present)),
                               missing_npz=sorted(set(files) - set(present)))
        return result


def pack(bits):
    return bits.astype(np.uint32) @ (np.uint32(1) << np.arange(bits.shape[-1], dtype=np.uint32))


def span(words):
    support = {0}
    for word in map(int, words):
        if word not in support:
            support |= {word ^ other for other in support}
    return support


def dem_errors(dem):
    for instruction in dem.flattened():
        if instruction.type == 'error':
            mask = 0
            for target in instruction.targets_copy():
                if target.is_relative_detector_id():
                    mask ^= 1 << target.val
                elif target.is_logical_observable_id():
                    mask ^= 1 << (16 + target.val)
            yield mask, instruction.args_copy()[0]


def baseline_and_domain(e):
    info, tables = {}, {}
    qualification = e.root / 'reference/bb8-baseline/qualification'
    manifest = read_json(qualification / 'manifest.json')
    for basis, stem, dem_stem in [('x', 'primary', 'primary'), ('z', 'z_basis', 'z_basis')]:
        circuit_file, dem_file = f'{stem}_circuit.stim', f'{dem_stem}_dem.stim'
        for name in [circuit_file, dem_file, 'decoders.json', 'noise.json']:
            e.seal(qualification / name, manifest['artifacts'][name])
        circuit = stim.Circuit.from_file(str(qualification / circuit_file))
        converter = circuit.compile_m2d_converter()
        zero = pack(converter.convert(measurements=np.zeros((1, 32), bool), append_observables=True))[0]
        columns = pack(converter.convert(measurements=np.eye(32, dtype=bool), append_observables=True)) ^ zero
        # All actual records are in this affine converter image; here its detector offset is zero.
        demand(zero == 0, (basis, 'nonzero converter offset'))
        support = span(columns & 65535)
        dem = stim.DetectorErrorModel.from_file(str(qualification / dem_file))
        demand(dem == circuit.detector_error_model(decompose_errors=False), (basis, 'changed DEM'))
        errors = list(dem_errors(dem))
        demand(support == span(mask & 65535 for mask, prob in errors if prob > 0), 'DEM span mismatch')
        reach = np.zeros(65536, bool)
        reach[sorted(support)] = True
        demand(len(support) == 32768 and 1 not in support, 'unexpected syndrome support')
        parity_checks = sorted(set(range(1, 65536)) - {0})
        for column in columns & 65535:
            parity_checks = [w for w in parity_checks if (w & int(column)).bit_count() % 2 == 0]
        with np.load(e.compact('E8V', f'decisions_{basis}.npz')) as data:
            osd, lsd, native = (data[name] for name in ('osd', 'lsd', 'native_lsd'))
            demand(np.array_equal(reach, data['reachable']), 'table reachability')
            demand(np.all(native[~reach] == 255) and np.array_equal(lsd[~reach], osd[~reach]), 'undefined/fill')
            demand(np.array_equal(native[reach], lsd[reach]) and max(lsd.max(), osd.max()) < 4, 'decision encoding')
            demand(np.array_equal(data['different_syndromes'], np.flatnonzero((lsd != osd) & reach)), 'indices')
        with np.load(e.compact('E7R', f'frozen_decoder_{basis}.npz')) as parent:
            demand(np.array_equal(parent['table'], osd), 'E8V changed frozen OSD')
        expected = None
        for name, digest in e.inventories['E7P'].items():
            if not name.endswith('/decoder.npz'):
                continue
            path = e.raw('E7P')/name
            job_path = path.with_name('result.json')
            if path.is_file() and job_path.is_file():
                rel = job_path.relative_to(e.root).as_posix()
                if read_json(e.referenced(rel))['job']['basis'] == basis:
                    with np.load(e.seal(path,digest)) as data:
                        expected = data['baseline_joint']
                    break
        # Independent direct convolution, not the campaign characteristic/POVM code.
        result = np.zeros(1 << 18)
        result[0] = 1
        for mask, p in errors:
            if mask and p:
                result = (1-p)*result + p*result[CELLS ^ mask]
        close(result.sum(), 1.)
        if expected is not None:
            close(result, expected, 1e-10)
        demand(not result[~reach[SYNDROME]].any(), 'positive off-support baseline mass')
        rates = [float(result[LOGICAL != t[SYNDROME]].sum()) for t in (osd, lsd)]
        close(rates[0], e.doc('E7R','decoder_tables.json')[basis]['exact_baseline_rate'], 1e-10)
        info[basis] = dict(rank=len(support).bit_length()-1, reachable=len(support),
                           parity_check_masks_hex=[hex(w) for w in parity_checks], detections=circuit.num_detectors,
                           measurements=circuit.num_measurements, table_disagreements=int(np.count_nonzero(osd != lsd)),
                           baseline_joint_max_error=None if expected is None else float(abs(result-expected).max()),
                           baseline_rates=rates)
        tables[basis] = (converter, reach, osd, lsd, columns, result)
    return info, tables


def wilson(k, n):
    z = norm.ppf(.975)
    p = k/n
    radius = z*np.sqrt(p*(1-p)/n + z*z/(4*n*n))
    return (np.array([p+z*z/(2*n)-radius, p+z*z/(2*n)+radius]))/(1+z*z/n)


def cp(k, n, alpha):
    return np.array([beta.ppf(alpha/2, k, n-k+1) if k else 0.,
                     beta.ppf(1-alpha/2, k+1, n-k) if k < n else 1.])


def holm(p):
    order = np.argsort(p)
    answer = np.empty(len(order))
    answer[order] = np.minimum(1, np.maximum.accumulate(np.asarray(p)[order] * np.arange(len(order), 0, -1)))
    return answer


def row_key(row):
    return (row['basis'], row['bridge'], row['leaked_one'], row['arm'])


def replay_records(e, tables, registration, primary, secondary):
    totals, seen_seeds = {}, set()
    stages = Counter()
    for view in registration['plan']['sampling_views']:
        path = e.referenced(view['result'])
        packet = read_json(path)
        archive = e.seal(path.parent / packet['best']['archive'], packet['best']['sha256'])
        converter, reach, osd, lsd, _, _ = tables[view['basis']]
        target = packet['job']['target']
        with np.load(archive) as data:
            for row in packet['best']['rows']:
                name = f"{row['arm']}_r{row['repeat']}"
                words = data[name+'_records']
                flag = data[name+'_flags']
                demand(words.dtype == np.uint32 and flag.shape == words.shape and np.all(flag < 16), 'raw record format')
                bits = np.unpackbits(words.astype('<u4').view(np.uint8).reshape(-1, 4), axis=1, bitorder='little').astype(bool)
                converted = pack(converter.convert(measurements=bits, append_observables=True))
                d, l = converted & 65535, converted >> 16
                demand(np.all(reach[d]) and row['discarded_shots'] == 0, 'invalid or filtered shot')
                a, b, leaked = osd[d] != l, lsd[d] != l, flag != 0
                key = (view['basis'], 'baseline' if view['baseline'] else view['bridge'],
                       None if view['baseline'] else view['leaked_one'], row['arm'])
                counts = np.bincount(2*a.astype(np.uint8)+b, minlength=4)
                scalar = list(map(int, ((osd[d] != lsd[d]).sum(), leaked.sum(), (a & leaked).sum(), (b & leaked).sum())))
                demand((len(words), a.sum(), (a & ~leaked).sum(), *scalar[1:3]) ==
                       tuple(row[field] for field in ('shots', 'failures', 'failures_without_leakage', 'leaked_shots', 'failures_with_leakage')), 'stage counts')
                demand(len(words) == {5000: 2500, 50000: 22500}[target], 'stage size')
                demand(row['seed'] not in seen_seeds, 'reused seed')
                seen_seeds.add(row['seed'])
                stages[target] += len(words)
                entry = totals.setdefault(key, dict(counts=np.zeros(4, int), extra=np.zeros(4, int), parts=[], seeds=[]))
                entry['counts'] += counts
                entry['extra'] += scalar
                entry['parts'].append((target, row['repeat']))
                entry['seeds'].append(row['seed'])
    demand(len(totals) == 52 and sum(stages.values()) == 2600000, 'wrong main cohort')
    p_rows = {row_key(r): r for r in primary['summary']}
    arm_bands, discordant_p, paired_rows = {}, [], []
    for row in secondary['summary']:
        key = row_key(row)
        raw, p = totals[key], p_rows[key]
        demand(sorted(raw['parts']) == [(5000, 0), (5000, 1), (50000, 0), (50000, 1)], 'missing/duplicate part')
        demand(sorted(raw['seeds']) == sorted(p['seeds']) == sorted(row['seeds']), 'changed cohort seeds')
        _, n01, n10, n11 = raw['counts']
        n, k = int(raw['counts'].sum()), int(n10+n11)
        demand(n == p['shots'] == row['shots'] and k == p['failures'] == row['osd_failures'], 'archived totals')
        demand(np.array_equal(row['counts'], raw['counts']), 'paired counts')
        demand(tuple(raw['extra']) == tuple(row[k] for k in ('prediction_disagreements', 'leaked_shots',
                                                            'osd_failures_with_leakage', 'lsd_failures_with_leakage')), 'paired flags')
        close(wilson(k, n), p['Wilson95'])
        close(wilson(k, n), row['osd_Wilson95'])
        close(wilson(n01+n11, n), row['lsd_Wilson95'])
        arm_bands[key] = cp(k, n, .05/52)
        close(arm_bands[key], p['simultaneous95'])
        lo1, hi1 = cp(n01, n, .05/104)
        lo2, hi2 = cp(n10, n, .05/104)
        band = [lo1-hi2, hi1-lo2]
        close(band, row['simultaneous95_paired_difference'])
        close((n01-n10)/n, row['paired_difference'])
        pval = binomtest(n01, n01+n10).pvalue if n01+n10 else 1.
        close(pval, row['McNemar_exact_p'])
        discordant_p.append(pval)
        paired_rows.append(dict(key=list(key), counts=raw['counts'].tolist(), simultaneous95=band))
    adjusted = holm(discordant_p)
    close(adjusted, [r['McNemar_Holm_p'] for r in secondary['summary']])
    terms = {'full_minus_independent': (1,-1,0,0), 'no_parasitic_minus_independent': (0,0,1,-1),
             'full_minus_no_parasitic': (1,0,-1,0), 'additional_correlation': (1,-1,-1,1)}
    differences, ratios = [], []
    for row in primary['comparisons']:
        prefix = tuple(row[k] for k in ('basis','bridge','leaked_one'))
        name = row['comparison']
        if name in terms:
            band = sum((w * (arm_bands[(*prefix, arm)] if w > 0 else arm_bands[(*prefix, arm)][::-1])
                        for arm, w in zip(ARMS, terms[name]) if w), start=np.zeros(2))
            differences.append(band[0] <= 0 <= band[1])
            close(sum(w*p_rows[(*prefix, arm)]['exact_finite_model_rate'] for arm, w in zip(ARMS, terms[name])),
                  row['exact_finite_model_difference'])
        else:
            arm = name.removesuffix('_over_ideal_baseline')
            lo, hi = arm_bands[(*prefix, arm)]
            base = (prefix[0], 'baseline', None, 'ideal_window')
            blo, bhi = arm_bands[base]
            band = [lo/bhi, hi/blo]
            ratios.append(band[0] <= 1 <= band[1])
            close(p_rows[(*prefix, arm)]['exact_finite_model_rate'] / p_rows[base]['exact_finite_model_rate'],
                  row['exact_finite_model_ratio'])
        close(band, row['simultaneous95'])
    return dict(records=sum(stages.values()), arms=len(totals), stage_incremental_records=dict(stages), distinct_seeds=len(seen_seeds),
                leaked_records=sum(int(r['extra'][1]) for r in totals.values()), discarded=0,
                primary_exact_outside_simultaneous=sum(not p['exact_inside_simultaneous_band'] for p in p_rows.values()),
                model_difference_bands_including_zero=int(sum(differences)), model_difference_bands=len(differences),
                shared_baseline_ratio_bands_including_one=int(sum(ratios)), shared_baseline_ratio_bands=len(ratios),
                paired_bands_including_zero=int(sum(r['simultaneous95'][0] <= 0 <= r['simultaneous95'][1] for r in paired_rows)),
                holm_rejections=int(np.count_nonzero(adjusted < .05)), minimum_holm_p=float(adjusted.min()), paired=paired_rows)


def tensor(parts):
    value = np.array([[1.]])
    for part in parts:
        value = np.kron(value, part)
    return value


def sector_ids(flags):
    return [np.ravel_multi_index(digits, (3,)*len(flags)) for digits in
            itertools.product(*[(2,) if f else (0, 1) for f in flags])]


def partial_pairs(matrix, d):
    shape = matrix.reshape(d, d, d, d)
    return np.trace(shape, axis1=1, axis2=3), np.trace(shape, axis1=0, axis2=2)


def archive_processes(e, review):
    result, maxima, minimum = {}, Counter(), 0.
    for process in review['processes']:
        key = (process['scale'], process['role'])
        with np.load(e.referenced(process['archive'], process['sha256'])) as data:
            blocks = [data['J_'+''.join(map(str, f))] for f in FLAGS]
            tp = sum(np.trace(j, axis1=0, axis2=2) for j in blocks)
            maxima['instrument_tp'] = max(maxima['instrument_tp'], np.linalg.norm(tp-np.eye(16), 2))
            minimum = min(minimum, *(np.linalg.eigvalsh(j.reshape(j.shape[0]*16, -1)).min() for j in blocks))
            for basis in ('x', 'z'):
                rho = data[basis+'_rho']
                sigma = partial_pairs(rho, 4)
                maxima['prefix_product'] = max(maxima['prefix_product'], np.linalg.norm(rho-np.kron(*sigma), 2))
                maxima['prefix_trace'] = max(maxima['prefix_trace'], abs(np.trace(rho)-1))
                out = np.zeros((81, 81), complex)
                # Embed all flag sectors first; then fix the spectator input and trace its output.
                # This uses an explicit full flagged channel, not the campaign blockwise pair contractor.
                full = np.zeros((81, 16, 81, 16), complex)
                for f, j in zip(FLAGS, blocks):
                    ids = sector_ids(f)
                    full[np.ix_(ids, range(16), ids, range(16))] = j
                    out[np.ix_(ids, ids)] = np.einsum('aibj,ij->ab', j, rho)
                t = full.reshape(9,9,4,4,9,9,4,4)
                pair = (np.einsum('uvikxvjl,kl->uixj', t, sigma[1]),
                        np.einsum('uvikuyjl,ij->vkyl', t, sigma[0]))
                for i, j in enumerate(pair):
                    if f'{basis}_pair{i}' in data:
                        close(j, data[f'{basis}_pair{i}'], 1e-10)
                    maxima['pair_tp'] = max(maxima['pair_tp'], np.linalg.norm(np.trace(j,axis1=0,axis2=2)-np.eye(4), 2))
                    minimum = min(minimum, np.linalg.eigvalsh(j.reshape(36,36)).min())
                p = [np.einsum('aibj,ij->ab', j, s) for j, s in zip(pair, sigma)]
                for actual, expected in zip(p, partial_pairs(out, 9)):
                    maxima['pair_output'] = max(maxima['pair_output'], np.linalg.norm(actual-expected, 2))
                independent = np.kron(*p)
                for mat in (out, independent):
                    maxima['sector_total_mass'] = max(maxima['sector_total_mass'], abs(np.trace(mat)-1))
                    minimum = min(minimum, np.linalg.eigvalsh(mat).min())
                result[(*key,basis)] = tuple([mat[np.ix_(sector_ids(f),sector_ids(f))] for f in FLAGS] for mat in (out,independent))
    demand(max(maxima.values()) < 1e-9 and minimum > -1e-9, 'channel normalization / matching')
    return result, dict(process_archives=len(review['processes']), pair_output_checks=len(result)*2,
                        maximum_defects=dict(maxima), minimum_choi_or_output_eigenvalue=float(minimum))


def walsh(values):
    out = np.array(values, dtype=float, copy=True)
    for width in (1 << i for i in range(len(out).bit_length()-1)):
        z = out.reshape(-1, 2, width)
        a = z[:, 0].copy()
        b = z[:, 1].copy()
        z[:, 0] = a+b
        z[:, 1] = a-b
    return out


def project_masks(masks, columns):
    bits = (np.asarray(masks, dtype=np.uint64)[:,None] >> np.arange(32, dtype=np.uint64)) & 1
    return np.bitwise_xor.reduce(bits.astype(np.uint32)*columns, axis=1)


PARITY8 = np.array([i.bit_count() % 2 for i in range(256)])


def parity(x):
    x = x ^ (x >> 16)
    x = x ^ (x >> 8)
    return PARITY8[x & 255]


def compressed(mask):
    """Delete D15 (even detector parity is certified separately)."""
    return (mask & 32767) | ((mask >> 16) << 15)


def noise_character(binary, probs, uniform, cells):
    """Walsh character of independent Bernoulli XOR errors plus fair bits."""
    fair = list(uniform)
    offset = 0
    logs = np.zeros(len(cells))
    for mask, p in zip(binary, probs):
        if mask:
            demand(0 <= p <= 1, 'invalid binary probability')
            if p > .5:
                offset ^= int(mask)
                p = 1-p
            if p == .5:
                fair.append(mask)
            elif p:
                logs[mask] += np.log1p(-2*p)
    result = np.exp((logs.sum()-walsh(logs))/2)
    for mask in set(map(int, fair)) - {0}:
        result[parity(cells & mask) != 0] = 0
    return result * (1-2*parity(cells & offset))


def events_from_joint(p):
    one = [(CELLS & (1 << i)) != 0 for i in range(18)]
    rows = {f'D{i}': p[one[i]].sum() for i in range(16)}
    rows.update({f'D{j}_D{i}': p[one[i] & one[j]].sum() for i in range(16) for j in range(i)})
    rows.update(L0=p[one[16]].sum(), L1=p[one[17]].sum(), L0_or_L1=p[one[16] | one[17]].sum())
    return rows


def replay_exact(e, tables, plan, corrected, primary, secondary, states):
    cells = np.arange(1 << 17)
    # D15 is determined by even parity of the lower fifteen detector bits.
    expanded = (cells & 32767) | (parity(cells & 32767) << 15) | ((cells >> 15) << 16)
    physical = {row_key(r): r['exact_finite_model_rate'] for r in primary['summary']}
    maxima, minimum, count = Counter(), 0., Counter()
    e8_checks = []
    for source, window in zip(plan['contexts'], corrected['windows'], strict=True):
        job = window['job']
        basis, bridge, one = (job[k] for k in ('basis','bridge','leaked_one'))
        demand(all(source[k] == job[k] for k in ('basis','bridge','leaked_one')), 'E7 window ordering')
        _, reach, osd, lsd, columns, _ = tables[basis]
        demand(np.all(reach[expanded & 65535]), 'invalid compressed domain')
        failure = np.array([(expanded >> 16) != t[expanded & 65535] for t in (osd, lsd)], float)
        failure_chars = [walsh(v) for v in failure]
        effects = [[], []]
        joint_spectra = {arm: np.zeros(len(cells)) for arm in ARMS}
        with np.load(e.referenced(source['archive'])) as data:
            for s in range(16):
                prefix = f's{s}_'
                for i, mask in enumerate(data[prefix+'converter_masks']):
                    expect = sum(1 << j for j, col in enumerate(columns) if int(col) & (1 << i))
                    demand(int(mask) == expect, 'sector converter mismatch')
                raw = {k: project_masks(data[prefix+k], columns) for k in
                       ('quantum_masks', 'noise_masks', 'uniform', 'binary_masks')}
                for words in raw.values():
                    demand(np.all(reach[words & 65535]), 'kernel outside converter span')
                masks = {k: compressed(v) for k,v in raw.items()}
                chi = noise_character(masks['binary_masks'], data[prefix+'binary_probs'], masks['uniform'], cells)
                # Check binary refactorization against raw categorical groups at deterministic characters.
                queries = np.r_[0, 1 << np.arange(17), [0x11237, 0x1F0FE, 0x19CAD]]
                categorical = np.ones(len(queries))
                weights = data[prefix+'noise_probs']
                for a,b in itertools.pairwise(data[prefix+'offsets']):
                    group = weights[a:b]
                    demand(group.min() >= 0 and abs(group.sum()-1) < 1e-12, 'unnormalized categorical noise')
                    categorical *= group @ (1-2*parity(masks['noise_masks'][a:b,None] & queries))
                for m in masks['uniform']:
                    categorical[parity(queries & m) != 0] = 0
                maxima['binary_vs_categorical_character'] = max(maxima['binary_vs_categorical_character'], abs(chi[queries]-categorical).max())
                projectors = data[prefix+'projectors']
                dim = projectors.shape[-1]
                close(projectors.sum(axis=0), np.eye(dim), 1e-10)
                demand(np.linalg.eigvalsh(projectors).min() > -1e-9, 'negative quantum projector')
                for m in range(2):
                    resp = walsh(chi*failure_chars[m])/len(cells)
                    effect = np.einsum('a,aij->ij', resp[masks['quantum_masks']], projectors)
                    eigen = np.linalg.eigvalsh(effect)
                    demand(eigen.min() > -1e-9 and eigen.max() < 1+1e-9, 'invalid failure effect')
                    effects[m].append(effect)
                    if m == 0:
                        maxima['archived_osd_effect'] = max(maxima['archived_osd_effect'], abs(effect-data[f'effect_s{s}']).max())
                for arm in ARMS:
                    block = data[f'rho_{arm}_s{s}']
                    scale = 0. if 'no_parasitic' in arm else 1.
                    close(block, states[(scale,'reference',basis)][int(arm.startswith('independent_'))][s], 1e-10)
                    birth = np.zeros(len(cells))
                    born = np.einsum('ij,aji->a', block, projectors).real
                    demand(born.min() > -1e-10, 'negative physical outcome')
                    np.add.at(birth, masks['quantum_masks'], born)
                    joint_spectra[arm] += walsh(birth)*chi
                count['sector_effects'] += 2
        for row in secondary['exact_grid']:
            if tuple(row[k] for k in ('basis','bridge','leaked_one')) != (basis,bridge,one):
                continue
            blocks = states[(row['scale'],row['role'],basis)][int(row['arm'] == 'matched_independent')]
            mass = sum(np.trace(r).real for r in blocks)
            close(mass, 1., 1e-9)
            for label, effect in zip(('BP_OSD','BP_LSD'), effects):
                rate = sum(np.trace(r@f).real for r,f in zip(blocks,effect))/mass
                maxima['grid_rate'] = max(maxima['grid_rate'], abs(rate-row[label]))
                count['grid_rate_readbacks'] += 1
            e8_checks.append(float(row['lsd_minus_osd']))
        with np.load(e.referenced(source['joint_archive'])) as saved:
            for arm in ARMS:
                p = np.zeros(len(CELLS))
                p[expanded] = walsh(joint_spectra[arm])/len(cells)
                ref = saved['joint_'+arm]
                maxima['joint_mass_defect_pre_normalization'] = max(maxima['joint_mass_defect_pre_normalization'], abs(p.sum()-1))
                maxima['joint_distribution_raw_vs_model'] = max(maxima['joint_distribution_raw_vs_model'], abs(p/p.sum()-ref).max())
                maxima['archived_abs_off_support_mass'] = max(maxima['archived_abs_off_support_mass'], abs(ref[~reach[SYNDROME]]).sum())
                minimum = min(minimum, p.min(), ref.min())
                close(ref.sum(), 1., 1e-10)
                close(ref[LOGICAL != osd[SYNDROME]].sum(), physical[(basis,bridge,one,arm)], 1e-10)
                for fill in range(4):
                    alt = np.where(reach, lsd, fill)
                    demand(np.array_equal(alt[expanded & 65535], lsd[expanded & 65535]), 'fill affected reachable response')
                    close(p[LOGICAL != alt[SYNDROME]].sum(), p[LOGICAL != lsd[SYNDROME]].sum(), 1e-15)
                case = next(row for row in window['cases'] if row['role']=='reference' and row['arm']==arm.removeprefix('independent_'))
                label = 'independent' if arm.startswith('independent_') else 'reference'
                expected = {r['event']: r['probability'] for r in case['events'][label]}
                events = events_from_joint(ref)
                maxima['corrected_detector_and_raw_logical_event'] = max(maxima['corrected_detector_and_raw_logical_event'],
                    max(abs(expected[name]-value) for name,value in events.items()))
                count['corrected_D_L_events'] += len(events)
                count['physical_joint_distributions'] += 1
    demand(max(maxima.values()) < 1e-9 and minimum > -1e-10, 'exact replay tolerance')
    return dict(**count, maximum_errors=dict(maxima), minimum_joint_cell=float(minimum),
                off_support_constant_fill_trials=4*count['physical_joint_distributions'],
                physical_grid_lsd_minus_osd_range=[min(e8_checks), max(e8_checks)])


def snapshot_context(e):
    # Isolated historic compiler (the only imported campaign modules); never use the working src tree.
    names = ('window_context.py', 'window_interface.py', 'clifford_context.py', 'channel_screen.py')
    paths = [e.compact('E7R', f'sources/src/qldpc_study/{name}') for name in names]
    package = '_bb8_audit_historical_e7r'
    module = types.ModuleType(package)
    module.__path__ = [str(paths[0].parent)]
    sys.modules[package] = module
    return importlib.import_module(package+'.window_context').SectorContext, importlib.import_module(package+'.clifford_context').Noise


def query_indices(columns, output_bits):
    return [tuple(j for j, word in enumerate(columns) if int(word) & (1 << i)) for i in output_bits]


def semantic_and_injection(e, corrected, tables, states):
    context_type, noise_type = snapshot_context(e)
    old = e.doc('E6W2')
    worst_old, max_cq, cq_min, max_trace, cq_count = {}, 0., 0., 0., 0
    remapped_case, first_cq_error, reconstructed_cq_error = {}, 0., 0.
    prefix_defect, direct_error = 0., 0.
    circuit_dir = e.root / 'reference/bb8-baseline/qualification'
    for window in corrected['windows']:
        job = window['job']
        basis, bridge, one = (job[k] for k in ('basis','bridge','leaked_one'))
        _, _, _, _, columns, _ = tables[basis]
        context_id = (basis,bridge,one)
        old_window = next(w for w in old['windows'] if tuple(w['job'][k] for k in ('basis','bridge','leaked_one')) == context_id)
        prior_doc = e.referenced(old_window['review_path']) if old_window['review_path'].startswith('results/') else e.compact('E6W2', old_window['review_path'])
        prior = read_json(prior_doc)
        with np.load(e.referenced(window['archive'], window['archive_sha256'])) as cq:
            for i, case in enumerate(window['cases']):
                expected_case = next(c for c in prior['cases'] if c['role']==case['role'] and c['arm']==case['arm'])
                if case['role']=='reference':
                    for a,b in zip(expected_case['events']['reference'],case['events']['reference'],strict=True):
                        demand(a['event']==b['event'], 'changed event ordering')
                        gap = abs(a['probability']-b['probability'])
                        key = (basis, bridge, one, case['arm'])
                        if key not in worst_old or gap>worst_old[key]['absolute_change']:
                            worst_old[key] = dict(key=list(key), event=a['event'], original=a['probability'], corrected=b['probability'], absolute_change=gap)
                relevant = [cq[f'case{i}_{kind}'] for kind in ('reference','local_flags','population','independent')]
                for mat in relevant:
                    cq_min = min(cq_min, np.linalg.eigvalsh(mat).min())
                    max_trace = max(max_trace, abs(np.trace(mat,axis1=1,axis2=2).sum()-1))
                    cq_count += 1
                distance = abs(np.linalg.eigvalsh(relevant[0]-relevant[1])).sum()/2
                close(distance, case['local_flag_cq_distance'], 1e-13)
                max_cq = max(max_cq,distance)
                if case['role']=='reference' and case['arm']=='full':
                    for label_mat, which in [(relevant[0], 'reference'),(relevant[3], 'independent')]:
                        mass = np.trace(label_mat,axis1=1,axis2=2).real
                        m = {r['event']:r['probability'] for r in case['events'][which]}
                        first_cq_error = max(first_cq_error, abs(mass[2]+mass[3]-m['M0']), abs(mass[1]+mass[3]-m['M1']), abs(mass[3]-m['M0_M1']))
        circuit = stim.Circuit.from_file(str(circuit_dir/('primary_circuit.stim' if basis=='x' else 'z_basis_circuit.stim')))
        flat = list(circuit.flattened())
        first_cx = next(i for i,op in enumerate(flat) if op.name=='CX')
        first_measure = next(i for i,op in enumerate(flat) if op.name in ('M','MX','MY'))
        demand(sum(op.name=='CX' for op in flat[first_cx:first_measure])==4, 'wrong CX/measurement ordering')
        ctx = [context_type(circuit, f, bridge, one) for f in FLAGS]
        for s, sector in enumerate(ctx):
            log = sector.boundary_log
            first = [r for r in log if r.get('record_index') in (0,1)]
            next_reset = [r for r in log if r.get('records_before')==8 and r['qubit'] in (8,9)]
            demand(len(first)==len(next_reset)==2, 'physical measurement/reset identity changed')
            for a,b in zip(first,next_reset):
                demand(a['qubit']==b['qubit'] and a['instruction']<b['instruction'] and
                       bool(a['was_leaked'])==bool(b['was_leaked'])==bool(FLAGS[s][(a['qubit']-8)*2]), 'ancilla reset too early')
        # First-layer replacements only. The DEPOLARIZE2 directly after the cut is still there once.
        ideal = ctx[0]
        residual = next(op for op in ideal.suffix[0] if op.name=='CX')
        targets = [t.value for t in residual.targets_copy()]
        pairs = list(zip(targets[::2], targets[1::2]))
        targets = [t.value for t in flat[first_cx].targets_copy()]
        demand(pairs == [p for p in zip(targets[::2], targets[1::2]) if p not in ((8,4),(9,5))], 'incorrect gate replacement')
        actual_noise = []
        for op in ideal.operations:
            if isinstance(op,noise_type):
                actual_noise.append((op.name, list(op.targets), list(op.probabilities)))
        original_noise = []
        next_m = 0
        for op in flat:
            args = op.gate_args_copy()
            if op.name in ('M','MX','MY'):
                for _ in op.targets_copy():
                    if args and args[0]:
                        original_noise.append(('X_ERROR',[ideal.records[next_m]],args))
                    next_m += 1
            elif op.name.endswith('_ERROR') or op.name.startswith(('DEPOLARIZE','PAULI_CHANNEL')):
                original_noise.append((op.name,[t.value for t in op.targets_copy()],args))
        demand(actual_noise == original_noise and len(ideal.records)==32, 'SI1000 dropped, added, or reordered in live sector')
        # Core prefix has no cross-boundary gates; reproduce the actual local input from its Bloch factors.
        prefix_rho = []
        for q in (8,4,9,5):
            # This historical schedule has only local gates/noise before the first CX.
            rho = np.diag([1.,0.]).astype(complex)
            for op in flat[:first_cx]:
                if q not in [t.value for t in op.targets_copy()]:
                    continue
                name, args = op.name, op.gate_args_copy()
                if name == 'H':
                    h = np.array([[1,1],[1,-1]])/np.sqrt(2)
                    rho = h@rho@h
                elif name in ('R','RX'):
                    rho = np.diag([1.,0.]) if name=='R' else np.ones((2,2))/2
                elif name=='DEPOLARIZE1':
                    rho = (1-args[0])*rho + (args[0]/3)*sum(p@rho@p for p in PAULIS[1:])
                elif name in ('X_ERROR','Z_ERROR'):
                    p = PAULIS['IXYZ'.index(name[0])]
                    rho = (1-args[0])*rho + args[0]*(p@rho@p)
                else:
                    demand(name=='QUBIT_COORDS', f'unhandled prefix {name}')
            prefix_rho.append(rho)
        # A compact nominal process stores the same prefix as the raw continuation.
        process_item = next(p for p in e.doc('E8A')['processes'] if p['scale']==1. and p['role']=='reference')
        with np.load(e.referenced(process_item['archive'],process_item['sha256'])) as p:
            prefix_defect = max(prefix_defect, abs(tensor(prefix_rho)-p[basis+'_rho']).max())
        moments = [np.array([np.trace(rho@tensor(parts)).real for parts in itertools.product(PAULIS, repeat=4-sum(f))])
                   for f,rho in zip(FLAGS,states[(1.,'reference',basis)][0])]
        q = lambda s: tuple(ctx[s].records[i] for i in range(32))
        # Each detector parity is pulled back through the same old Heisenberg compiler.
        # The audit maps Stim converter positions to each sector explicitly, bypassing the adapter under test.
        for name, inds in zip([f'D{i}' for i in range(16)]+['L0','L1','M0','M1'],
                              query_indices(columns, range(18))+[(0,),(1,)]):
            correct, obsolete = 0., 0.
            for s, sector in enumerate(ctx):
                index, weight = sector.response(tuple(q(s)[i] for i in inds))
                correct += weight*moments[s][index]
                index, weight = sector.response(tuple(q(0)[i] for i in inds))
                obsolete += weight*moments[s][index]
            values = [(.5*(sum(x[0] for x in moments)-val)) for val in (correct,obsolete)]
            case, prev = [next(c for c in w['cases'] if c['role']=='reference' and c['arm']=='full') for w in (window,prior)]
            expected = [next(r['probability'] for r in c['events']['reference'] if r['event']==name) for c in (case,prev)]
            direct_error = max(direct_error, max(abs(np.asarray(values)-expected)))
            if context_id==('x','dark',0.) and name=='D2':
                remapped_case = dict(event=name, measurement_indices=list(inds), original=float(values[1]), corrected=float(values[0]),
                                     no_leak_wires=list(q(0)[:4]), both_ancillas_leak_wires=list(q(10)[:4]))
        # Independently reconstruct the first-readout conditional data density for the nominal full arm.
        rebuilt = np.zeros((4,9,9),complex)
        for s, sector in enumerate(ctx):
            flags = FLAGS[s][1::2]
            ids = sector_ids(flags)
            q_live = [q for q,f in zip((4,5),flags) if not f]
            for paulis in itertools.product(range(4),repeat=len(q_live)):
                data_query = tuple((q,p) for q,p in zip(q_live,paulis) if p)
                post = np.zeros(4)
                for mask in range(4):
                    i,weight = sector.response(tuple(sector.records[j] for j,b in enumerate((2,1)) if mask & b), data_query, True)
                    post[mask] = weight*moments[s][i]
                for i,m in enumerate(walsh(post)/(4*len(ids))):
                    rebuilt[i][np.ix_(ids,ids)] += m*tensor(PAULIS[p] for p in paulis)
        chosen = next(i for i,c in enumerate(window['cases']) if c['role']=='reference' and c['arm']=='full')
        with np.load(e.referenced(window['archive'], window['archive_sha256'])) as cq:
            reconstructed_cq_error = max(reconstructed_cq_error, abs(cq[f'case{chosen}_reference']-rebuilt).max())
    demand(max(max_cq, first_cq_error, reconstructed_cq_error, max_trace,prefix_defect,direct_error) < 1e-9 and cq_min > -1e-9, 'semantic/CQ replay')
    original_failure = worst_old[('x','dark',0.,'full')]
    close(original_failure['absolute_change'],.0014224223983343443,1e-9)
    return dict(cq_matrices=cq_count, minimum_cq_eigenvalue=float(cq_min), maximum_cq_trace_defect=float(max_trace),
                maximum_trace_distance_reference_to_local_flags=float(max_cq), maximum_first_measurement_cq_error=float(first_cq_error),
                nominal_full_cq_reconstructions=12, maximum_nominal_full_cq_reconstruction_error=float(reconstructed_cq_error),
                independently_replayed_old_and_corrected_singles=12*20, maximum_old_or_corrected_singles_error=float(direct_error),
                maximum_superseded_change=max(worst_old.values(),key=lambda v:v['absolute_change']), mapping_example=remapped_case,
                E7P_witness_from_old_vs_corrected=original_failure,
                maximum_prefix_matrix_difference=float(prefix_defect), live_sector_si1000_noise_slots=len(original_noise),
                first_cx_removed=[[8,4],[9,5]], layers_before_measurement=4)


def vc_probabilities(n):
    states = [np.array([1,0]), np.array([0,1])]+[np.array([1,t])/np.sqrt(2) for t in (1,-1,1j,-1j)]
    inputs = list(itertools.product(range(6),repeat=4))
    psi = np.hstack([tensor(states[i][:,None] for i in label) for label in inputs])
    weights = np.array([abs(np.trace(tensor(parts)@n)/16)**2 for parts in itertools.product(PAULIS,repeat=4)])
    q = np.eye(16)-n.conj().T@n
    leakage = np.einsum('ij,ij->j',psi.conj(),q@psi).real
    avg = np.trace(q).real/16
    h4 = tensor([np.array([[1,1],[1,-1]])/np.sqrt(2)]*4)
    values, twirl = [], []
    for h, flips in ((np.eye(16),(1,2)),(h4,(3,2))):
        mask = pack(np.array([[p in flips for p in label[::-1]] for label in itertools.product(range(4),repeat=4)]))
        w = np.bincount(mask,weights,minlength=16)
        amplitudes = abs(h@psi)**2
        values.append(np.vstack([abs(h@n@psi)**2, leakage]).T)
        twirl.append(np.vstack([sum(p*amplitudes[np.arange(16)^i] for i,p in enumerate(w)), np.full(len(inputs),avg)]).T)
    return np.stack(values,axis=1), np.stack(twirl,axis=1), inputs, weights, q


def pauli_audit(e):
    vc = {}
    for prefix, report in [('e6','e6_screen_review.json'),('candidate_e6','candidate_e6_review.json')]:
        review = e.doc('VC',report)
        channels = e.doc('VC',prefix+'_channels.json')
        outcomes = {}
        for arm,d in channels.items():
            n = np.array(d['error_map']['real'])+1j*np.array(d['error_map']['imag'])
            outcomes[arm] = vc_probabilities(n)
        resolved = abs(outcomes['full'][0]-outcomes['no_parasitic'][0])
        cars = {}
        for arm,(reference, approximation, labels, weights, loss) in outcomes.items():
            discrepancy = abs(reference-approximation)
            index,basis,outcome = np.unravel_index(discrepancy.argmax(), discrepancy.shape)
            report_arm = review['arms'][arm]
            archive_sha = channels[arm].get('archive_sha256',channels[arm].get('physical_isometry_archive_sha256'))
            candidates = [k for k,v in e.inventories['VC'].items() if v==archive_sha and k.endswith('evolution.npz')]
            raw_loss_gap = None
            for name in candidates:
                if (e.raw('VC')/name).is_file():
                    with np.load(e.seal(e.raw('VC')/name,archive_sha)) as archive:
                        w, v = archive['final_isometry'], archive['idle_embedding']
                        b = v.conj().T@w
                        raw_loss_gap = float(np.linalg.norm(w.conj().T@w-b.conj().T@b-loss,2))
                        close(raw_loss_gap,report_arm['flagged_instrument_checks']['physical_leakage_effect_difference'],1e-12)
                    break
            stats = dict(maximum_absolute=float(discrepancy.max()), maximum_tv=float(.5*discrepancy.sum(axis=-1).max()),
                         max_loss_minus_average=float(np.linalg.eigvalsh(loss).max()-np.trace(loss).real/16),
                         resolved_events=int((resolved>.0004).sum()), relative_failures=int(((resolved>.0004)&(discrepancy>.2*resolved)).sum()),
                         reference_probability=float(reference[index,basis,outcome]), twirl_probability=float(approximation[index,basis,outcome]),
                         witness=dict(input='|'.join(('0','1','+','-','+i','-i')[i] for i in labels[index]), basis='ZX'[basis],
                                      outcome='erasure' if outcome==16 else f'{outcome:04b}'),
                         maximum_mass_defect=float(max(abs(reference.sum(axis=-1)-1).max(),abs(approximation.sum(axis=-1)-1).max())),
                         physical_isometry_loss_gap=raw_loss_gap)
            for a,b in [('maximum_absolute','maximum_outcome_difference'),('maximum_tv','maximum_total_variation'),
                        ('max_loss_minus_average','state_dependent_leakage_witness_lower_bound'),('resolved_events','resolved_contrast_events'),
                        ('relative_failures','events_failing_twenty_percent_resolved_contrast')]:
                close(stats[a],report_arm[b])
            close(weights,[w['weight'] for w in report_arm['pauli_weights']])
            demand(stats['maximum_absolute']>.001 and report_arm['single_pass_absolute_status']=='FAIL','Pauli failure lost')
            cars[arm] = stats
        vc[prefix] = dict(status=review['status'],arms=cars)
    ml = e.doc('ML','bb8_context_review.json')
    def key(r):
        return tuple(r[k] for k in ('memory_basis','syndrome_rounds','gate_folds','arm'))
    m = {key(r):r for r in ml['contexts']}
    by_model = {}
    for model, name, metrics in [('Pauli','Pauli','maximum_event_difference'),
                                 ('polar_loss','remove_coherence_keep_state_dependent_loss','polar_model_maximum_event_difference')]:
        entries = []
        for k,r in m.items():
            other = m[(*k[:3],'no_parasitic' if k[3]=='full' else 'full')]
            exact, candidate, x2, c2 = [np.array([x['probability'] for x in v]) for v in (r['exact'],r[name],other['exact'],other[name])]
            for series in (exact,candidate):
                close(series[:2].sum(),1.)
            discrepancy = abs(exact-candidate)
            relative = abs(exact-x2)>.0004
            check = abs((exact-x2)-(candidate-c2))
            kmax = discrepancy.argmax()
            close(discrepancy[kmax],r[metrics])
            close(check.max(),r[model+'_maximum_contrast_error'])
            close((relative & (discrepancy>.2*abs(exact-x2))).sum(),r[model+'_relative_contrast_failures'])
            close((relative & (check>.2*abs(exact-x2))).sum(),r[model+'_contrast_prediction_failures'])
            entries.append(dict(context=list(k), event=r['exact'][kmax]['event'], maximum_absolute=float(discrepancy[kmax]),
                                reference=float(exact[kmax]), approximation=float(candidate[kmax]),
                                resolved=int(relative.sum()), relative_outcome_failures=r[model+'_relative_contrast_failures'],
                                relative_contrast_prediction_failures=r[model+'_contrast_prediction_failures']))
        by_model[model] = dict(worst=max(entries,key=lambda r:r['maximum_absolute']), absolute_failed_contexts=sum(r['maximum_absolute']>.001 for r in entries),
                               contexts=entries)
    return dict(absolute_tolerance=.001, reference_numerical_budget=.0002, contrast_floor_strict_greater_than=.0004,
                relative_fraction=.2, VC=vc, ML=dict(status=ml['status'],polar_loss_status=ml['polar_loss_context_status'],models=by_model))


def replay_ml_raw(e):
    snapshot_context(e)
    clifford = importlib.import_module('_bb8_audit_historical_e7r.clifford_context')
    selection = e.doc('ML', 'selected_reference.json')
    rows = e.doc('ML','bb8_context_review.json')['contexts']
    maps, return_witness = {}, {}
    u = np.zeros((16,16))
    for i in range(16):
        u[i ^ ((i&8)>>1) ^ ((i&2)>>1), i] = 1
    for arm,name in selection['finest_results'].items():
        path = e.raw('ML')/name
        row = read_json(e.referenced(path.relative_to(e.root).as_posix()))['best']
        gram = []
        for fold, item in enumerate(row['archives'],1):
            with np.load(e.seal(path.parent/item['file'],item['sha256'])) as raw:
                m = raw['computational_map']
                archive_map = row['cycles'][fold-1]['map']
                close(m, np.array(archive_map['real'])+1j*np.array(archive_map['imag']))
                maps[arm,fold] = (np.linalg.matrix_power(u,fold)).T@m
                gram.append(m.conj().T@m)
        return_witness[arm] = [float(np.linalg.eigvalsh(b-a).max()) for a,b in itertools.pairwise(gram)]
    worst = 0.
    total = 0
    for r in rows:
        context = clifford.CliffordContext(stim.Circuit(r['source_circuit']))
        n = maps[r['arm'],r['gate_folds']]
        unitary, positive = polar(n)
        labels = np.array(context.labels)
        paulis = np.array([tensor(PAULIS[i] for i in label) for label in labels])
        chars = (-1)**np.sum((labels[:,None]!=labels[None,:]) & (labels[:,None]!=0) & (labels[None,:]!=0),axis=2)
        weights = [abs(np.einsum('aij,ji->a',paulis,mat)/16)**2 for mat in (n,unitary)]
        transfer = [chars@w for w in weights]

        def expectation(wires, mode):
            local, response = context.response(wires)
            coeff = np.einsum('aij,ji->a',paulis,local).real/16
            ind = int(np.argmax(abs(coeff)))
            if mode==1:
                return float(transfer[0][ind]*response[ind]*coeff[ind])
            m = n if mode==0 else positive
            a = m.conj().T@local@m
            out = np.einsum('aij,ji->a',paulis,a).real/16
            return float((out@response)*(transfer[1][ind] if mode==2 else 1.))

        for mode, name in enumerate(('exact','Pauli','remove_coherence_keep_state_dependent_loss')):
            table = context.events_with_response(lambda w: expectation(w,mode), len(context.detectors))
            for a,b in zip(table,r[name],strict=True):
                demand(a['event']==b['event'], 'ML event order')
                worst = max(worst, abs(a['probability']-b['probability']))
                total += 1
    demand(worst<1e-12,'ML raw replay')
    return dict(raw_computational_maps=len(maps), replayed_event_entries=total,
                maximum_event_error=float(worst), return_witness_maximum_eigenvalues=return_witness)


def sweep_common_input(e, sweep):
    registration = e.doc('E8A','registration.json')
    plan = registration['plan']
    hashes = Counter()
    max_isometry = 0.
    physical_checks = 0
    workers = []
    files = [name for name in e.inventories['E8A'] if name.endswith('/cycle_1.npz')]
    for item in files:
        ref = e.referenced(str((e.raw('E8A')/item).relative_to(e.root)))
        folder = ref.parents[2]
        row = read_json(e.referenced(str((folder/'result.json').relative_to(e.root))))
        source = e.referenced(plan['source_embeddings'][str(row['job']['numerics']['levels'])])
        nominal = read_json(e.referenced(str((source.parents[2]/'result.json').relative_to(e.root))))
        for key in ('microwave','flux','frames','output_calibration_angles_rad','physical_duration_ns'):
            demand(row['best'][key]==nominal['best'][key], f'changed control: {key}')
        with np.load(ref) as new, np.load(source) as original:
            demand(np.array_equal(new['embedding'],original['embedding']), 'embedding changed')
            defect = np.linalg.norm(new['states'].conj().T@new['states']-np.eye(16),2)
            close(defect, row['best']['isometry_defect'],1e-12)
            max_isometry = max(max_isometry,defect)
            hashes[str(row['job']['numerics']['levels'])] += 1
        physical_checks += 1
        workers.append(row['worker_wall_seconds'])
    demands = registration['coefficient_reports']
    c = np.asarray(demands[-1]['couplings_GHz'])
    inv_diag = np.asarray(demands[-1]['inverse_F_inverse']).diagonal()
    for case in demands:
        m = np.asarray(case['inverse_F_inverse'])
        demand(np.array_equal(m.diagonal(),inv_diag) and np.linalg.eigvalsh(m).min()>0., 'coefficient diagonal or PSD')
        for i,j in itertools.combinations(range(4),2):
            expect = c[i,j] * (case['scale'] if i//2 != j//2 else 1.)
            close(case['couplings_GHz'][i][j], expect,1e-14)
    return dict(raw_interior_physics_files=physical_checks, embeddings_matched_by_basis_levels=dict(hashes),
                historical_worker_hours_sum=sum(workers)/3600, historical_worker_seconds_range=[min(workers),max(workers)],
                physical_isometry_maximum_defect=float(max_isometry), fixed_coefficient_settings=len(demands),
                grid_physical_zero_ratio_range=[min(r['ratio_to_physical_zero'] for r in sweep['selected']),
                                                max(r['ratio_to_physical_zero'] for r in sweep['selected'])],
                registered_factor_two_points=sweep['factor_two_points'],
                declared_numerical_variation_guard=.0002,
                max_time_variation=max(r['time_difference'] for r in sweep['numerical_checks']),
                max_retained_level_variation=max(r['basis_difference'] for r in sweep['numerical_checks']))


def replay_closure(e, tables, review):
    plan = e.doc('E7C','registration.json')['plan']
    counts, errors = Counter(), Counter()
    for case in review['cases']:
        job = case['job']
        source = plan['contexts'][job['context_index']]
        converter, reach, osd, _, _, p0 = tables[job['basis']]
        bad = LOGICAL != osd[SYNDROME]
        rate0 = p0[bad].sum()
        path = e.raw('E7C')/case['result_path']
        row = read_json(e.referenced(path.relative_to(e.root).as_posix()))
        with np.load(e.referenced(source['joint_archive'])) as parent, np.load(e.seal(path.parent/row['best']['archive'],row['best']['sha256'])) as data:
            for sample in case['mixture']['sampling']:
                key = f"sample_{sample['arm']}_{sample['s']}_{sample['method']}"
                raw = data[key+'_records']
                flags = data[key+'_flags']
                bits = np.unpackbits(raw.astype('<u4').view(np.uint8).reshape(-1,4), axis=1,bitorder='little').astype(bool)
                cells = pack(converter.convert(measurements=bits,append_observables=True))
                demand(np.all(reach[cells&65535]), 'closure record outside support')
                demand((len(raw), int((flags!=0).sum()), int(bad[cells].sum()), sample['discarded_shots']) ==
                       (sample['shots'], sample['leaked_shots'], sample['failures'], 0), 'closure diagnostic counts')
                counts['diagnostic_records'] += len(raw)
            for k in case['mixture']['cases']:
                r = (1-k['s'])*rate0+k['s']*parent['joint_'+k['arm']][bad].sum()
                errors['affine_rate_error'] = max(errors['affine_rate_error'],abs(r-k['decoded_rate']))
                counts['affine_readbacks'] += 1
            for key in (k for k in data.files if k.startswith('midpoint_joint_')):
                midpoint = .5*(p0+parent[key.removeprefix('midpoint_')])
                errors['midpoint_joint_error'] = max(errors['midpoint_joint_error'],abs(midpoint-data[key]).max())
                counts['saved_midpoints'] += 1
    demand(max(errors.values()) < 1e-10 and counts==dict(diagnostic_records=196608,affine_readbacks=336,saved_midpoints=8), 'closure cohort or convex mixture')
    return dict(**counts, maximum_errors=dict(errors))


def audit(root=ROOT):
    e = Evidence(root)
    primary, secondary, sweep = [e.doc(run) for run in ('E7R','E8V','E8A')]
    corrected = e.doc('E7R','corrected_window_review.json')
    registration = e.doc('E8V','registration.json')
    closure = e.doc('E7C')
    results = dict(schema=1, execution='archived read-only audit', new_shots=0, new_physical_propagations=0,
                   statuses={run:e.doc(run)['status'] for run in ('E6W2','E7P','E7R','E7C','E8A','E8D','E8V')},
                   raw_availability=e.availability(),
                   closure_reported={k:v for k,v in closure.items() if k not in ('cases','scope','stopping_reason')},
                   preserved_failures=dict(E7P=e.doc('E7P')['error'],
                                           E8D=e.doc('E8D','domain_failure_registration.json')['isolated_diagnostic']),
                   maximum_recorded_E7R_probability_correction=max(r['maximum_probability_roundoff_correction'] for r in primary['integration']))
    selected = [r['lsd_minus_osd'] for r in secondary['exact_grid']
                if r['role']==('reference' if r['scale'] in (0.,1.) else 'finer')]
    results['selected_grid_lsd_minus_osd_range'] = [min(selected),max(selected)]
    results['nominal_E7R'] = [{'basis':basis,'arm':arm,
                              'finite_rate_range':[min(values),max(values)]}
                             for basis in ('x','z') for arm in ARMS
                             if (values := [r['exact_finite_model_rate'] for r in primary['summary']
                                            if r['basis']==basis and r['arm']==arm])]
    times = {}
    for run in RUNS:
        if run in ('E7R','E8V'):
            stem = 'RECOVERY_CLOSURE.json' if run=='E7R' else 'DOMAIN_RECOVERY_CLOSURE.json'
            seconds = e.doc(run,stem)['cumulative_active_seconds']
        else:
            c = e.doc(run,'closure.json')
            seconds = c.get('active_seconds',c.get('total_active_seconds',c.get('total_wall_seconds')))
        times[run] = None if seconds is None else dict(seconds=seconds,hours=seconds/3600)
    results['historical_active_time'] = times
    results['baseline_and_domain'], tables = baseline_and_domain(e)
    results['pauli'] = pauli_audit(e)
    missing = {}

    def run(name, fn):
        try:
            results[name] = fn()
        except FileNotFoundError as exc:
            missing[name] = str(Path(exc.filename).relative_to(root)) if exc.filename else str(exc)

    run('records', lambda: replay_records(e,tables,registration,primary,secondary))
    run('closure_readback', lambda: replay_closure(e,tables,closure))
    run('ml_raw', lambda: replay_ml_raw(e))
    run('sweep_common_input', lambda: sweep_common_input(e,sweep))
    states = None
    try:
        states, results['matched_processes'] = archive_processes(e,sweep)
    except FileNotFoundError as exc:
        missing['matched_processes'] = str(Path(exc.filename).relative_to(root))
    if states is not None:
        run('exact', lambda: replay_exact(e,tables,registration['plan'],corrected,primary,secondary,states))
        run('semantic_and_injection', lambda: semantic_and_injection(e,corrected,tables,states))
    else:
        missing['exact'] = missing['semantic_and_injection'] = 'Requires matched_processes replay'
    results['status'] = 'PARTIAL_MISSING_RAW' if missing or any(v['missing_npz'] for v in results['raw_availability'].values()) else 'REPRODUCED_WITH_SCOPE_LIMITS'
    results['blocked_replays'] = missing
    results['sources_sha256'] = e.used
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--output',type=Path,help='Write JSON to a caller-selected destination (default stdout)')
    args = parser.parse_args()
    old_soft, old_hard = resource.getrlimit(resource.RLIMIT_AS)
    limit = 4*1024**3
    resource.setrlimit(resource.RLIMIT_AS,(min(limit,old_soft) if old_soft != resource.RLIM_INFINITY else limit,old_hard))
    result = audit(args.root.resolve())
    text = json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n'
    if args.output:
        args.output.write_text(text,encoding='utf-8')
    else:
        sys.stdout.write(text)


if __name__ == '__main__':
    main()
