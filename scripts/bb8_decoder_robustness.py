"""Read-only E8V decoder robustness audit: recontract archived BB8 processes."""

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import sys

THREAD_VARS = ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
               'NUMEXPR_NUM_THREADS', 'BLIS_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS')
if __name__ == '__main__':
    for variable in THREAD_VARS:
        os.environ[variable] = '1'

import numpy as np
import scipy
import stim

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from qldpc_study.decoder_comparison import holm_adjust, paired_statistics
from qldpc_study.decoder_domain import reachable_syndromes
from qldpc_study.e7_sampler import convert_masks, fwht, load_kernels
from qldpc_study.window_interface import FLAGS, apply_channels, pair_channels, split_density

RUN_ID = 'E8V_2026-11-10_reachable-decoder-comparison'
RECORD = ROOT / 'docs/experiments' / RUN_ID
OUTPUT = ROOT / 'docs/experiments/BB8_2026-11-24_pre-em-campaign/decoder'
QUALIFICATION = ROOT / 'reference/bb8-baseline/qualification'
BASES = ('x', 'z')
BRIDGES = ('dark', 'randomize')
LEAKED_ONE_VALUES = (0., .5, 1.)
DECODERS = ('BP_OSD', 'BP_LSD')
ARMS = ('correlated', 'matched_independent')
SCALES = (0., .25, .5, .75, 1.)
ENDPOINTS = {
    (0., 'correlated'): 'no_parasitic',
    (0., 'matched_independent'): 'independent_no_parasitic',
    (1., 'correlated'): 'full',
    (1., 'matched_independent'): 'independent_full',
}
WORDS = 1 << 16
LOGICALS = 4
JOINT_SIZE = WORDS * LOGICALS
IDS = np.arange(WORDS)
JOINT_IDS = np.arange(JOINT_SIZE, dtype=np.uint32)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify_files(folder, entries):
    for name, digest in entries.items():
        path = folder / name
        require(path.is_file(), f'Missing registered input: {path}')
        require(sha256(path) == digest, f'Hash mismatch: {path}')


def context_key(row):
    return row['basis'], row['bridge'], row['leaked_one']


def index_rows(rows, key):
    result = {key(row): row for row in rows}
    require(len(result) == len(rows), 'Duplicate registered evidence key')
    return result


def validate_tables(data, support):
    """Return total tables only after checking the separate native sentinel array."""
    osd, lsd, native, reachable = (data[k] for k in ('osd', 'lsd', 'native_lsd', 'reachable'))
    require(all(a.shape == (WORDS,) for a in (osd, lsd, native, reachable)), 'Table shape')
    require(reachable.dtype == np.bool_ and np.array_equal(reachable, support), 'Native support mismatch')
    require(all(a.dtype == np.uint8 for a in (osd, lsd, native)), 'Table prediction dtype')
    require(np.all(native[~reachable] == 255), 'Undefined native LSD must have sentinel 255')
    require(np.all(osd < LOGICALS) and np.all(lsd < LOGICALS), 'Invalid total predictions')
    require(np.array_equal(lsd[reachable], native[reachable]), 'Native/extension disagreement on support')
    require(np.array_equal(lsd[~reachable], osd[~reachable]), 'Unregistered off-support completion')
    differing = np.flatnonzero(osd != lsd)
    require(np.array_equal(differing, data['different_syndromes']), 'Disagreement index mismatch')
    return np.stack([osd, lsd]), len(differing)


def joint_matrix(vector, support, tol):
    require(vector.shape == (JOINT_SIZE,), 'Expected little-endian detector/logical joint')
    joint = vector.reshape(LOGICALS, WORDS)
    outside = float(np.abs(joint[:, ~support]).sum())
    require(outside <= tol and joint.min() >= -tol and abs(joint.sum() - 1) <= tol,
            'Joint mass, nonnegativity or detector support check failed')
    return joint, outside


def decoded_joint_rates(joint, decisions):
    # Sum actual failure cells directly (neither conditioning nor dropping unreachable words).
    return (joint * (np.arange(LOGICALS)[None, :, None] != decisions[:, None, :])).sum(axis=(1, 2))


def noise_distribution(bernoulli_words, probabilities, uniform_words):
    """Push forward the saved equivalent binary noise and uniform XOR generators."""
    p = np.asarray(probabilities, dtype=float)
    require(np.all((0 <= p) & (p <= 1)), 'Invalid binary probability')
    nontrivial = bernoulli_words != 0
    words, p = bernoulli_words[nontrivial], p[nontrivial]
    p_folded = np.minimum(p, 1 - p)
    biased = p_folded < .5
    # Its Fourier characteristic is a product of (1 - 2p) for odd characters.
    logs = np.bincount(words[biased], weights=np.log1p(-2 * p_folded[biased]), minlength=JOINT_SIZE)
    chi = np.exp((logs.sum() - fwht(logs)) / 2)

    def odd(word):
        folded = JOINT_IDS & np.uint32(word)
        for shift in (16, 8, 4):
            folded ^= folded >> shift
        return ((np.uint32(0x6996) >> (folded & 15)) & 1).astype(bool)

    for word in set(uniform_words) | set(words[~biased]):
        if word:
            chi[odd(word)] = 0.
    offset = np.bitwise_xor.reduce(words[p > .5], initial=0)
    if offset:
        chi[odd(offset)] *= -1
    return fwht(chi) / JOINT_SIZE


def sector_response(kernel, decisions, support, tol):
    """Compute conditional success by pushing forward the noise law, not the failure POVM.

    A true outcome is q XOR noise. Hence for each noise detector word s, a
    success requires noise logical bits D(s XOR q_det) XOR q_logical.
    """
    masks = kernel['converter_masks']
    require(len(masks) == 18, 'Expected all sixteen detectors and both observables')
    q_words, uniform_words, bernoulli_words, group_words = [
        convert_masks(raw, masks).astype(np.intp) for raw in (
            kernel['quantum_masks'], kernel['uniform'], [m for m, _ in kernel['independent']],
            np.concatenate([g for g, _ in kernel['groups']]) if kernel['groups'] else [])]
    for words in (uniform_words, bernoulli_words, group_words):
        require(np.all(support[words & (WORDS - 1)]), 'Kernel noise generator outside native support')
    require(np.all(support[q_words & (WORDS - 1)]), 'Quantum outcome outside native support')
    noise_vector = noise_distribution(bernoulli_words, [p for _, p in kernel['independent']], uniform_words)
    noise, outside = joint_matrix(noise_vector, support, tol)
    responses = np.array([
        1 - noise[decisions[:, IDS ^ (q & (WORDS - 1))] ^ (q >> 16), IDS].sum(axis=1)
        for q in q_words
    ])
    return kernel['projectors'], responses, outside


def recontract(sectors, blocks, tol):
    value = np.zeros(len(DECODERS))
    mass = 0.
    for (projectors, responses, _), block in zip(sectors, blocks, strict=True):
        weights = np.einsum('aij,ji->a', projectors, block).real
        trace = np.trace(block).real
        require(weights.min() >= -tol and abs(weights.sum() - trace) <= tol, 'Invalid Born weights')
        value += weights @ responses
        mass += trace
    require(abs(mass - 1) <= tol, 'Sector densities not normalized')
    return value / mass


def process_blocks(path):
    """Replay only the saved channel application and E8 operational pair match."""
    with np.load(path, allow_pickle=False) as data:
        choi = [data['J_' + ''.join(map(str, flags))] for flags in FLAGS]
        result = {}
        for basis in BASES:
            rho = data[basis + '_rho']
            shaped = rho.reshape(4, 4, 4, 4)
            sigma = (np.trace(shaped, axis1=1, axis2=3), np.trace(shaped, axis1=0, axis2=2))
            pair, _ = pair_channels(choi, *sigma)
            matched = np.kron(*(np.einsum('oipj,ij->op', j, r) for j, r in zip(pair, sigma)))
            result[basis] = dict(zip(ARMS, (apply_channels(choi, rho), split_density(matched))))
    return result


def rate_key(row):
    return (*context_key(row), row['scale'], row['role'], row['arm'])


def max_error(a, b):
    return float(np.max(np.abs(np.asarray(a) - np.asarray(b))))


def exact_replay(plan, review, tables, supports):
    guard = plan['config']['guards']['exact_rate']
    tol = plan['config']['guards']['numerical']
    source_grid = index_rows(review['exact_grid'], rate_key)
    primary_grid = index_rows(plan['primary_rates'], lambda r: rate_key(dict(r, arm='both')))
    by_context = index_rows(review['contexts'], lambda row: context_key(row['job']))
    pairs = {(p['scale'], p['role']): p for p in plan['processes']}
    require(tuple(plan['scales']) == SCALES and len(plan['processes']) == len(pairs), 'Unexpected E8V process grid')
    require(set(pairs) == {(s, r) for s in SCALES for r in ('reference', 'time', 'basis')}, 'Unexpected E8V roles')
    all_blocks = {}
    for key, process in pairs.items():
        require(plan['inputs'][process['archive']] == process['sha256'], 'Process seal disagreement')
        all_blocks[key] = process_blocks(ROOT / process['archive'])

    replay, baselines = {}, {}
    audit = dict(recomputed_role_arm_points=0, joint_endpoint_rate_checks=0, ideal_joint_rate_checks=0,
                 maximum_grid_error=0., maximum_primary_error=0., maximum_endpoint_error=0.,
                 maximum_baseline_error=0., maximum_joint_off_support_l1=0., maximum_noise_off_support_l1=0.,
                 kernel_sector_support_checks=0)
    baseline_joints = {}
    for source in plan['decoder_sources']:
        basis = source['basis']
        with np.load(ROOT / source['archive'], allow_pickle=False) as data:
            require(np.array_equal(data['table'], tables[basis][0]), 'Primary table changed from E7R')
            joint, outside = joint_matrix(data['baseline_joint'], supports[basis], guard)
        baseline_joints[basis] = decoded_joint_rates(joint, tables[basis])
        audit['ideal_joint_rate_checks'] += len(DECODERS)
        audit['maximum_joint_off_support_l1'] = max(audit['maximum_joint_off_support_l1'], outside)

    for context in plan['contexts']:
        key = context_key(context)
        basis = key[0]
        print(f'Recontracting {basis.upper()} / {key[1]} / leaked-one={key[2]:g}', file=sys.stderr, flush=True)
        decisions, support = tables[basis], supports[basis]
        with np.load(ROOT / context['archive'], allow_pickle=False) as data:
            kernels = load_kernels(data)
            ideal = [data[f'rho_ideal_window_s{i}'] for i in range(len(FLAGS))]
        sectors = [sector_response(k, decisions, support, guard) for k in kernels]
        audit['kernel_sector_support_checks'] += len(sectors)
        audit['maximum_noise_off_support_l1'] = max(audit['maximum_noise_off_support_l1'], *(s[2] for s in sectors))
        baseline = recontract(sectors, ideal, tol)
        ref_baseline = [by_context[key]['exact_baselines'][d] for d in DECODERS]
        error = max(max_error(baseline, ref_baseline), max_error(baseline, baseline_joints[basis]))
        require(error <= guard, f'Ideal baseline replay mismatch: {key}')
        audit['maximum_baseline_error'] = max(audit['maximum_baseline_error'], error)
        baselines[basis] = baseline_joints[basis]

        for (scale, role), blocks in all_blocks.items():
            for arm in ARMS:
                rkey = (*key, scale, role, arm)
                rates = recontract(sectors, blocks[basis][arm], tol)
                expected = [source_grid[rkey][d] for d in DECODERS]
                error = max_error(rates, expected)
                primary_error = abs(float(rates[0]) - primary_grid[(*key, scale, role, 'both')][arm])
                require(max(error, primary_error) <= guard, f'Grid replay mismatch: {rkey}')
                audit['maximum_grid_error'] = max(audit['maximum_grid_error'], error)
                audit['maximum_primary_error'] = max(audit['maximum_primary_error'], primary_error)
                audit['recomputed_role_arm_points'] += 1
                replay[rkey] = rates

        with np.load(ROOT / context['joint_archive'], allow_pickle=False) as data:
            for (scale, arm), source_arm in ENDPOINTS.items():
                joint, outside = joint_matrix(data['joint_' + source_arm], support, guard)
                rates = decoded_joint_rates(joint, decisions)
                rkey = (*key, scale, 'reference', arm)
                error = max(max_error(rates, replay[rkey]), max_error(rates, [source_grid[rkey][d] for d in DECODERS]))
                require(error <= guard, f'Nominal endpoint joint mismatch: {rkey}')
                audit['maximum_endpoint_error'] = max(audit['maximum_endpoint_error'], error)
                audit['maximum_joint_off_support_l1'] = max(audit['maximum_joint_off_support_l1'], outside)
                audit['joint_endpoint_rate_checks'] += len(DECODERS)
    require(replay.keys() == source_grid.keys() and len(replay) == 360, 'Grid coverage mismatch')
    return replay, baselines, audit


def paired_replay(plan, review, tables, supports, circuits):
    """Recompute the original paired cohort using a support check before lookup."""
    converters = {b: c.compile_m2d_converter() for b, c in circuits.items()}
    weights = 1 << np.arange(16, dtype=np.uint32)
    aggregates = {}
    for view in plan['sampling_views']:
        basis = view['basis']
        result = ROOT / view['result']
        row = load(result)
        archive = result.parent / row['best']['archive']
        require(plan['inputs'][str(archive.relative_to(ROOT))] == row['best']['sha256'], 'Raw record seal disagreement')
        with np.load(archive, allow_pickle=False) as data:
            for repeat in row['best']['rows']:
                arm = repeat['arm']
                prefix = f"{arm}_r{repeat['repeat']}"
                raw = data[prefix + '_records']
                flags = data[prefix + '_flags'] != 0
                bits = np.unpackbits(raw.astype('<u4').view(np.uint8).reshape(-1, 4), axis=1, bitorder='little').astype(bool)
                out = converters[basis].convert(measurements=bits, append_observables=True)
                words = (out[:, :16] * weights).sum(axis=1, dtype=np.uint32)
                require(np.all(supports[basis][words]), f'Real record outside native support: {result}')
                actual = out[:, 16] + 2 * out[:, 17]
                predictions = tables[basis][:, words]
                osd_wrong, lsd_wrong = predictions != actual
                require(len(raw) == repeat['shots'] and osd_wrong.sum() == repeat['failures'], 'Original OSD record counts changed')
                bridge, leaked_one = ('baseline', None) if view['baseline'] else context_key(view)[1:]
                key = basis, bridge, leaked_one, arm
                acc = aggregates.setdefault(key, dict(counts=np.zeros(4, dtype=np.int64), seeds=[],
                    prediction_disagreements=0, leaked_shots=0, lsd_failures_with_leakage=0, osd_failures_with_leakage=0))
                acc['counts'] += np.bincount(2 * osd_wrong + lsd_wrong, minlength=4)
                acc['seeds'].append(repeat['seed'])
                acc['prediction_disagreements'] += int(np.count_nonzero(predictions[0] != predictions[1]))
                acc['leaked_shots'] += int(flags.sum())
                acc['lsd_failures_with_leakage'] += int((flags & lsd_wrong).sum())
                acc['osd_failures_with_leakage'] += int((flags & osd_wrong).sum())

    paired = []
    for expected in review['summary']:
        key = (*context_key(expected), expected['arm'])
        acc = aggregates.pop(key)
        acc['counts'] = acc['counts'].tolist()
        require(all(v == expected[k] for k, v in acc.items()), f'Paired counts/provenance mismatch: {key}')
        statistics = paired_statistics(acc['counts'])
        for name, value in statistics.items():
            correct = value == expected[name] if isinstance(value, str) else max_error(value, expected[name]) <= 1e-13
            require(correct, f'Paired statistic mismatch: {key} {name}')
        paired.append(dict(zip(('basis', 'bridge', 'leaked_one', 'arm'), key)) | acc | statistics)
    for row, expected, p in zip(paired, review['summary'], holm_adjust(paired), strict=True):
        require(abs(p - expected['McNemar_Holm_p']) <= 1e-13, 'Holm p-value mismatch')
        row.update(McNemar_Holm_p=p, McNemar_Holm_reject=p < .05)
    require(not aggregates and len(paired) == 52 and sum(r['shots'] for r in paired) == 2600000, 'Raw cohort coverage mismatch')
    return paired


def contrast_status(delta, margin, admission):
    if abs(delta) < admission['resolved_contrast_floor']:
        return 'BELOW_DECLARED_FLOOR'
    if margin > admission['contrast_fraction'] * abs(delta):
        return 'REFERENCE_MARGIN_LIMITATION'
    return 'WORKING_NUMERICALLY_RESOLVED'


def process_metrics(full, matched, zero_full, zero_matched, ideal):
    require(min(zero_full, zero_matched, ideal) > 0, 'A risk ratio denominator is nonpositive')
    return dict(correlated_rate=full, matched_independent_rate=matched, full_minus_matched=full - matched,
        correlated_zero_rate=zero_full, matched_independent_zero_rate=zero_matched, ideal_baseline_rate=ideal,
        correlated_minus_zero=full - zero_full, matched_independent_minus_zero=matched - zero_matched,
        correlated_ratio_to_own_zero=full / zero_full, matched_independent_ratio_to_own_zero=matched / zero_matched,
        correlated_minus_ideal=full - ideal, matched_independent_minus_ideal=matched - ideal,
        correlated_ratio_to_ideal=full / ideal, matched_independent_ratio_to_ideal=matched / ideal,
        correlated_factor_two=bool(full / zero_full >= 2), matched_independent_factor_two=bool(matched / zero_matched >= 2))


def grid_metrics(plan, review, replay, baselines, admission):
    archived_checks = index_rows(review['numerical_checks'], lambda r: (*context_key(r), r['scale'], r['arm'], r['decoder']))
    checks, rows, differences, endpoints = [], [], [], []
    for context in plan['contexts']:
        key = context_key(context)
        labels = dict(zip(('basis', 'bridge', 'leaked_one'), key))

        def rate(scale, arm, decoder, role='reference'):
            return float(replay[(*key, scale, role, arm)][decoder])

        margins = {}
        for scale in SCALES:
            for arm in ARMS:
                for i, decoder in enumerate(DECODERS):
                    time = abs(rate(scale, arm, i) - rate(scale, arm, i, 'time'))
                    basis = abs(rate(scale, arm, i, 'basis') - rate(scale, arm, i, 'time'))
                    old = archived_checks.pop((*key, scale, arm, decoder))
                    require(max_error([time, basis], [old['time_variation'], old['basis_variation']]) <= plan['config']['guards']['exact_rate'],
                            f'Archived numerical check mismatch: {key}, {scale}, {arm}, {decoder}')
                    require(old['status'] == 'PASS' and max(time, basis) <= plan['config']['guards']['reference_variation'],
                            f'Unadmitted reference point: {key}, {scale}, {arm}, {decoder}')
                    margins[scale, arm, i] = time + basis
                    checks.append(dict(**labels, scale=scale, arm=arm, decoder=decoder, time_variation=time,
                                       basis_variation=basis, status='PASS'))

        for scale in SCALES:
            local = []
            for i, decoder in enumerate(DECODERS):
                metrics = process_metrics(*(rate(scale, a, i) for a in ARMS), *(rate(0., a, i) for a in ARMS), baselines[key[0]][i].item())
                for arm in ARMS:
                    margin = margins[scale, arm, i] + margins[0., arm, i]
                    metrics[arm + '_scale_zero_margin'] = margin
                    metrics[arm + '_scale_zero_status'] = contrast_status(metrics[arm + '_minus_zero'], margin, admission)
                margin = sum(margins[scale, arm, i] for arm in ARMS)
                metrics['full_minus_matched_margin'] = margin
                metrics['full_minus_matched_status'] = contrast_status(metrics['full_minus_matched'], margin, admission)
                row = dict(**labels, decoder=decoder, scale=scale, role='reference', **metrics)
                rows.append(row)
                local.append(metrics)
                if scale == 1.:
                    zero_gap = metrics['correlated_zero_rate'] - metrics['matched_independent_zero_rate']
                    endpoints.append(dict(**labels, decoder=decoder, full=metrics['correlated_rate'],
                        independent_full=metrics['matched_independent_rate'], full_minus_matched=metrics['full_minus_matched'],
                        no_parasitic=metrics['correlated_zero_rate'], independent_no_parasitic=metrics['matched_independent_zero_rate'],
                        no_parasitic_minus_matched=zero_gap, change_in_signed_contrast=metrics['full_minus_matched'] - zero_gap,
                        full_minus_no_parasitic=metrics['correlated_minus_zero'],
                        independent_full_minus_independent_no_parasitic=metrics['matched_independent_minus_zero'],
                        full_ratio_to_no_parasitic=metrics['correlated_ratio_to_own_zero'],
                        independent_full_ratio_to_own_zero=metrics['matched_independent_ratio_to_own_zero'],
                        ideal_baseline_rate=metrics['ideal_baseline_rate']))
            differences.append(dict(**labels, scale=scale, role='reference', **{
                k + '_lsd_minus_osd': local[1][k] - local[0][k] for k in (
                    'correlated_rate', 'matched_independent_rate', 'full_minus_matched',
                    'correlated_minus_zero', 'matched_independent_minus_zero',
                    'correlated_ratio_to_own_zero', 'matched_independent_ratio_to_own_zero')}))
    require(not archived_checks, 'Numerical check coverage mismatch')
    return rows, differences, endpoints, checks


def bounds(values):
    return [min(values), max(values)]


def summarize(rows, differences, paired, baselines):
    per_decoder = {}
    for decoder in DECODERS:
        group = [r for r in rows if r['decoder'] == decoder]
        per_decoder[decoder] = dict(
            own_zero_ratio_range=bounds([r[a + '_ratio_to_own_zero'] for r in group for a in ARMS]),
            tested_ratio_count=len(group) * len(ARMS),
            factor_two_point_count=sum(r[a + '_factor_two'] for r in group for a in ARMS),
            working_numerically_resolved_scale_zero_count=sum(
                r[a + '_scale_zero_status'] == 'WORKING_NUMERICALLY_RESOLVED' for r in group for a in ARMS),
            by_basis={b: dict(
                nominal_full_minus_matched_range=bounds([r['full_minus_matched'] for r in group if r['basis'] == b and r['scale'] == 1.]),
                no_parasitic_minus_matched_range=bounds([r['full_minus_matched'] for r in group if r['basis'] == b and r['scale'] == 0.]),
                nominal_correlated_ratio_range=bounds([r['correlated_ratio_to_own_zero'] for r in group if r['basis'] == b and r['scale'] == 1.]),
                nominal_matched_ratio_range=bounds([r['matched_independent_ratio_to_own_zero'] for r in group if r['basis'] == b and r['scale'] == 1.]),
            ) for b in BASES})
    exact_baselines = [dict(basis=b, arm='ideal_SI1000', BP_OSD=float(r[0]), BP_LSD=float(r[1]),
                            lsd_minus_osd=float(r[1] - r[0])) for b, r in baselines.items()]
    comparisons = list(zip(rows[::2], rows[1::2], strict=True))
    return dict(by_decoder=per_decoder, exact_baselines=exact_baselines,
        exact_lsd_minus_osd_rate_range=bounds([r[a + '_rate_lsd_minus_osd'] for r in differences for a in ARMS]),
        exact_lsd_minus_osd_signed_contrast_range=bounds([r['full_minus_matched_lsd_minus_osd'] for r in differences]),
        full_minus_matched_sign_disagreements=sum(int(np.sign(a['full_minus_matched']) != np.sign(b['full_minus_matched']))
            for a, b in comparisons),
        factor_two_classification_disagreements=sum(a[k + '_factor_two'] != b[k + '_factor_two']
            for a, b in comparisons for k in ARMS),
        paired_arms=len(paired), paired_replayed_records=sum(r['shots'] for r in paired), discarded_records=0,
        paired_unresolved_arms=sum(r['interval_resolution'] == 'UNRESOLVED' for r in paired),
        paired_holm_rejections=sum(r['McNemar_Holm_reject'] for r in paired), new_shots=0,
        new_hamiltonian_propagations=0, native_decoder_calls=0)


def write_csv(path, rows):
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows({k: json.dumps(v) if isinstance(v, list) else v for k, v in row.items()} for row in rows)


def plot_curves(path, basis, rows, differences, baselines):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.ticker import FormatStrFormatter

    colors = {0.: '#2166ac', .5: '#555555', 1.: '#a6611a'}
    styles = {'BP_OSD': '-', 'BP_LSD': '--'}
    markers = dict(correlated='o', matched_independent='x')
    with plt.rc_context({'svg.hashsalt': 'bb8-decoder-robustness'}):
        fig, axes = plt.subplots(4, 2, sharex=True, figsize=(10.4, 10), layout='constrained')
        for col, bridge in enumerate(BRIDGES):
            axes[0, col].set_title(f'{bridge.title()} leakage bridge')
            for p, color in colors.items():
                for decoder, style in styles.items():
                    values = [r for r in rows if (r['basis'], r['bridge'], r['leaked_one'], r['decoder']) == (basis, bridge, p, decoder)]
                    for arm, marker in markers.items():
                        axes[0, col].plot(SCALES, [100 * r[arm + '_rate'] for r in values], color=color, ls=style, marker=marker, ms=3)
                        axes[2, col].plot(SCALES, [r[arm + '_ratio_to_own_zero'] for r in values], color=color, ls=style, marker=marker, ms=3)
                    axes[1, col].plot(SCALES, [1e4 * r['full_minus_matched'] for r in values], color=color, ls=style, marker='.', ms=4)
                delta = [r for r in differences if (r['basis'], r['bridge'], r['leaked_one']) == (basis, bridge, p)]
                for arm, marker in markers.items():
                    axes[3, col].plot(SCALES, [1e6 * r[arm + '_rate_lsd_minus_osd'] for r in delta], color=color, marker=marker, ms=3)
            for i, decoder in enumerate(DECODERS):
                axes[0, col].axhline(100 * baselines[basis][i], color='black', ls=styles[decoder], lw=.8)
            for j, line in enumerate((None, 0, 1, 0)):
                ax = axes[j, col]
                if line is not None:
                    ax.axhline(line, color='0.65', lw=.7, zorder=0)
                ax.grid(alpha=.2)
                ax.set_xticks(SCALES)
            axes[3, col].set_xlabel('Cross-pair coefficient scale a')
        for ax, label in zip(axes[:, 0], ('Logical failure (%)', 'Correlated − matched (×10⁻⁴)',
                'Risk / own physical zero', 'LSD − OSD (×10⁻⁶)')):
            ax.set_ylabel(label)
        for ax in axes[2]:
            ax.yaxis.set_major_formatter(FormatStrFormatter('%.3f'))
        for left, right in axes:
            low = min(left.get_ylim()[0], right.get_ylim()[0])
            high = max(left.get_ylim()[1], right.get_ylim()[1])
            for ax in (left, right):
                ax.set_ylim(low, high)
        handles = [Line2D([], [], color=c, label=f'P(leaked readout = 1) = {p:g}') for p, c in colors.items()]
        handles += [Line2D([], [], color='black', ls=s, label=d.replace('_', '+')) for d, s in styles.items()]
        handles += [Line2D([], [], color='black', ls='none', marker=m, label=a.replace('_', ' ')) for a, m in markers.items()]
        handles += [Line2D([], [], color='black', lw=.8, label='ideal SI1000 (horizontal)')]
        fig.suptitle(f'BB8 {basis.upper()} memory — frozen decoder robustness\nE8V reference grid; lines guide the eye between registered points')
        fig.legend(handles=handles, loc='outside lower center', ncol=4, fontsize=8)
        fig.savefig(path, metadata={'Date': None})
        plt.close(fig)
    return matplotlib.__version__


def run(output):
    domain = load(RECORD / 'DOMAIN_RECOVERY_MANIFEST.json')
    manifest = RECORD / 'EXPORT_MANIFEST.json'
    require(sha256(manifest) == domain['parent_manifest_sha256'], 'E8V export seal mismatch')
    sealed = load(manifest)['files']
    verify_files(RECORD, sealed | domain['files'])
    registration, review = (load(RECORD / f'{name}.json') for name in ('registration', 'review'))
    plan = registration['plan']
    plan_bytes = json.dumps(plan, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    require(hashlib.sha256(plan_bytes).hexdigest() == registration['source_signature'], 'E8V registered plan signature mismatch')
    require(review['status'] == 'PASS_REGISTERED_DECODER_COMPARISON', 'E8V reference grid not admitted')
    verify_files(ROOT, plan['sources'] | plan['inputs'])
    contexts = {context_key(r) for r in plan['contexts']}
    require(len(plan['contexts']) == len(contexts) and contexts == {
        (b, bridge, p) for b in BASES for bridge in BRIDGES for p in LEAKED_ONE_VALUES}, 'Context coverage mismatch')
    # Contrast criteria are copied into the sealed E8A registration used by E8V.
    e8a_reg = next(ROOT / p for p in plan['inputs'] if '/E8A_' in p and p.endswith('/registration.json'))
    admission = load(e8a_reg)['plan']['config']['admission']
    circuit_names = dict(x='primary_circuit.stim', z='z_basis_circuit.stim')
    circuits = {b: stim.Circuit.from_file(str(QUALIFICATION / name)) for b, name in circuit_names.items()}
    table_index = load(RECORD / 'decoder_tables.json')
    supports, tables, domains = {}, {}, {}
    for basis in BASES:
        supports[basis], cert = reachable_syndromes(circuits[basis])
        require(cert['rank'] == 15 and cert['reachable_count'] == 32768, f'Unexpected detector rank: {basis}')
        file = table_index[basis]['file']
        require(sealed[file] == table_index[basis]['sha256'], 'Decision table seal disagreement')
        with np.load(RECORD / file, allow_pickle=False) as data:
            tables[basis], different = validate_tables(data, supports[basis])
        require(different == table_index[basis]['different_syndromes'], 'Decision disagreement count changed')
        domains[basis] = dict(**cert, decision_table_sha256=sealed[file], reachable_decision_disagreements=different,
                              undefined_native_sentinel=255)

    with (RECORD / 'exact_decoder_grid.csv').open(encoding='utf-8', newline='') as stream:
        csv_rows = [{**r, **{k: float(r[k]) for k in ('leaked_one', 'scale', *DECODERS, 'lsd_minus_osd')}} for r in csv.DictReader(stream)]
    indexed = index_rows(csv_rows, rate_key)
    require(len(indexed) == len(review['exact_grid']) and all(indexed[rate_key(r)] == r for r in review['exact_grid']),
            'E8V exact CSV/review mismatch')
    replay, baselines, audit = exact_replay(plan, review, tables, supports)
    print('Replaying original paired measurements', file=sys.stderr, flush=True)
    paired = paired_replay(plan, review, tables, supports, circuits)
    rows, differences, endpoints, checks = grid_metrics(plan, review, replay, baselines, admission)
    summary = summarize(rows, differences, paired, baselines)

    written = []
    for basis in BASES:
        filename = f'decoder_curves_{basis}.svg'
        matplotlib_version = plot_curves(output / filename, basis, rows, differences, baselines)
        written.append(filename)
    for filename, data in [('decoder_grid.csv', rows), ('decoder_differences.csv', differences),
            ('nominal_endpoints.csv', endpoints), ('baselines.csv', summary['exact_baselines']),
            ('numerical_checks.csv', checks), ('paired_counts.csv', paired)]:
        write_csv(output / filename, data)
        written.append(filename)
    result = dict(status='PASS_E8V_RECONTRACTION_AND_REPLAY', registered_scales=list(SCALES), role='reference',
        source=dict(repository='qldpc-correlated-noise', run_id=RUN_ID, registered_source_commit=registration['source_commit'],
            registered_plan_sha256=registration['source_signature'], export_manifest_sha256=sha256(manifest),
            domain_manifest_sha256=sha256(RECORD / 'DOMAIN_RECOVERY_MANIFEST.json'),
            registered_inputs_verified=len(plan['inputs']), registered_source_files_verified=len(plan['sources']),
            e8a_registration=str(e8a_reg.relative_to(ROOT)),
            archived_grid_sha256=sealed['exact_decoder_grid.csv'], archived_paired_counts_sha256=sealed['paired_counts.csv'],
            analyzer_sha256=sha256(Path(__file__).resolve())),
        versions=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                      stim=stim.__version__, matplotlib=matplotlib_version),
        generated_files_sha256={name: sha256(output / name) for name in written},
        native_domain=domains, replay_audit=audit, exact_rate_replay_guard=plan['config']['guards']['exact_rate'],
        reference_variation_guard=plan['config']['guards']['reference_variation'],
        max_reference_variation=max(max(c['time_variation'], c['basis_variation']) for c in checks),
        resolution=dict(absolute_rate_floor=admission['resolved_contrast_floor'], margin_fraction=admission['contrast_fraction']),
        factor_two_definition='Pointwise p_L(a)/p_L(0) >= 2 for the same decoder, basis, bridge, leaked-one and process arm.',
        scope='Fixed-control BB8 conditional finite model and original paired cohort; no interpolation or spacing or hardware inference.',
        **summary)
    (output / 'decoder_robustness.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out-dir', type=Path, default=OUTPUT, help='Existing directory for regenerated reports')
    args = parser.parse_args()
    if not args.out_dir.is_dir():
        parser.error(f'Output directory does not exist: {args.out_dir}')
    target = args.out_dir.resolve()
    if target.is_relative_to(ROOT) and not target.is_relative_to(OUTPUT):
        parser.error('Choose an output directory inside this workstream or outside the repository')
    result = run(args.out_dir)
    print(json.dumps({k: result[k] for k in ('status', 'replay_audit', 'exact_lsd_minus_osd_rate_range',
        'factor_two_classification_disagreements', 'paired_replayed_records', 'paired_holm_rejections')}, indent=2))


if __name__ == '__main__':
    main()
