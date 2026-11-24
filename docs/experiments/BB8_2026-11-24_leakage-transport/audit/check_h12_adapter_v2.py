"""Read-only independent recontraction of the published h12 adapter checkpoint."""

import hashlib
import itertools
import json
from pathlib import Path
import resource
import runpy
import time

ROOT = Path(__file__).resolve().parents[4]
A = runpy.run_path(str(ROOT / 'scripts/audit_bb8_transport_campaign.py'))
np = A['np']
Archive, require, op, err = (A[k] for k in ('Archive', 'demand', 'op', 'err'))
DOCS, OLD, NEW, A8, V8, ML, E6 = (A[k] for k in ('DOCS', 'OLD', 'NEW', 'E8A', 'E8V', 'ML', 'E6'))
CHECKPOINT = 'results/bb8_leakage_transport/agent8-h12-tail/checkpoint.json'
CHECKPOINT_SHA = '68d610bc26acba0dc6ccd0c83c7010e54a320b61c24d6682575a7a102d40a269'
DECODERS = ('BP_OSD', 'BP_LSD')
REPS = ('legacy_anchor_codec', 'anchored_completion', 'independent_local_observables', 'local_phase_identity_probe')


def canonical_sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def anchored_columns(w, m, source, target, legacy):
    # Independent thin-action inverse polar.  Let P be the archive, Q the h12.
    # The reverse direct rotation is polar of A=P Q+(I-P)(I-Q).
    # A† A=I-(P-Q)^2; ||P-Q|| is tiny here, so three series terms suffice.
    def p(a):
        return source @ (source.conj().T @ a)

    def q(a):
        return target @ (target.conj().T @ a)

    def diff(a):
        return p(a) - q(a)

    overlap = np.linalg.svd(source.conj().T @ target, compute_uv=False)[-1]
    x = 1 - overlap**2
    require(0 <= x < 1e-5 and x**3/(1-x) < 1e-14, 'Fixed inverse-polar series lacks its remainder guard')
    u = w - q(w)
    d2 = diff(diff(u))
    z = u + .5*d2 + .375*diff(diff(d2))
    qz = q(z)
    back = p(qz) + (z-qz) - p(z-qz)
    require(op(p(back)) < 1e-10, 'Reverse rotation did not land on archive complement')
    # Only the independently verified historical boundary codec is reused.
    return legacy(source @ m + back, source, m, 9)[0], x**3/(1-x)


def gram(rows):
    return rows.conj().T @ rows


def main():
    start = time.monotonic()
    a = Archive()
    cp = a.json(CHECKPOINT, CHECKPOINT_SHA)
    report = cp['payload']
    f = report['findings']
    metadata = report['adapter_provenance']
    sha = canonical_sha(report)
    require(sha == cp['payload_sha256'] == cp['definition']['report_sha256'] and cp['artifacts'] == {}, 'Checkpoint checksum')
    require(report['evidence_kind'] == 'ARCHIVED_H12_FIXED_CONTROL_TAIL_DIAGNOSTIC' and report['control_family'] == 'fixed_control' and
            report['decision'] == dict(status='DIAGNOSTIC_ONLY', admitted=False, safe_spacing_um=None,
                                       distance_factor_two_threshold_um=None) and
            report['new_EM_jobs'] == report['new_dynamics_jobs'] == report['new_sampling_shots'] == 0 and
            f['missing_arms'] == ['no_parasitic'] and set(f['missing_roles']) == {'reference', 'basis'} and
            not f['registered_em_comparison'] and f['coverage']['transported_em_margin'] is None and
            f['representation_checks']['path_step_comparison'] is None and not any(f['worker_gate_checks'].values()), 'Scope mismatch')
    a.open_path('scripts/run_bb8_transport_risk.py', metadata['adapter_script_sha256'])
    a.open_path('src/qldpc_study/leakage_risk_integration.py', metadata['integration_module_sha256'])
    a.open_path(NEW+'registration.json', metadata['campaign_registration_sha256'])
    for p, h in metadata['representation_api_hashes'].items():
        a.open_path(p, h)
    index = a.json(metadata['predecessor']['path'], metadata['predecessor']['sha256'])['files']
    for p, h in index.items():
        a.open_path(p, h)
    d = f['exact_BB8_risk']
    for p, h in d['source_hashes'].items():
        a.open_path(p, h)
    for ref in (*f['registration_and_receipts'], f['prefix_checkpoint'], f['tail_endpoint']):
        a.open_path(ref['path'], ref['sha256'])
    tail = a.json(f['registration_and_receipts'][2]['path'])
    require(tail['outcome']['endpoint'] == f['tail_endpoint'], 'Adapter endpoint differs from tail result receipt')
    for row in tail['checkpoints']:
        ref = row['state_checkpoint']
        a.open_path(ref['path'], ref['sha256'])
    require(tail['checkpoints'][-1]['state_checkpoint']['sha256'] == f['tail_endpoint']['sha256'], 'Final boundary mismatch')

    e6 = a.index(E6)
    job = next(x['job'] for x in a.document(E6, 'review.json', e6)['processes'] if (x['job']['arm'], x['job']['role']) == ('full', 'time'))
    ml = a.index(ML)
    inv = a.document(ML, 'raw_inventory.json', ml)
    root = f'results/pulse_calibration/{ML}/'
    rel_result = Path(job['source_result']).relative_to(root)
    cycle = a.json(job['source_result'], inv[rel_result.as_posix()])['best']['archives'][0]
    rel_cycle = (rel_result.parent / cycle['file']).as_posix()
    require(inv[rel_cycle] == cycle['sha256'] == d['source_hashes'][root+rel_cycle], 'Wrong nominal anchor seal')
    with np.load(a.open_path(root+rel_cycle, cycle['sha256']), allow_pickle=False) as source:
        v0 = source['embedding']
    with np.load(a.open_path(f['tail_endpoint']['path'], f['tail_endpoint']['sha256']), allow_pickle=False) as target:
        w, v, m, off = (target[k] for k in ('states', 'embedding', 'computational_map', 'frame_offsets_rad'))
    saved = f['endpoint_checks']['endpoint_readback']
    ctrl = OLD+'em_sensitivity/h12_full_h_followup/registration.json'
    review = OLD+'em_sensitivity/h12_full_h_followup/review.json'
    clock = a.json(ctrl, index[ctrl])['controls']
    freq = a.json(review, index[review])['physical_input']['h2_isolated_f01_GHz']
    require(clock['physical_duration_ns'] == saved['duration_ns'] and freq == saved['nominal_f01_GHz'] and np.array_equal(off, saved['offsets_rad']), 'Common frame provenance mismatch')
    site_phase = np.exp(1j*(2*np.pi*np.asarray(freq)*clock['physical_duration_ns'] - off))

    stable = 'sources/src/qldpc_study/window_codec_stable.py'
    p = a.open_path(f'{DOCS}{A8}/{stable}', a.index(A8)[stable])
    namespace = {}
    exec(compile(p.read_bytes(), str(p), 'exec'), namespace)
    legacy = namespace['port_states']
    anchored, series_guard = anchored_columns(w, m, v0, v, legacy)
    digits = np.array(list(itertools.product(range(9), repeat=4)))
    ph = np.prod(np.where(digits == 1, site_phase, 1), axis=1)
    ports = dict(zip(REPS, (legacy(w, v, m, 9)[0], anchored, ph[:, None]*w, w)))
    g = A['groups'](9)
    ranges = np.linalg.eigvalsh(gram(w[g[0][0].ravel()]) - gram(v.conj().T @ w))[[0, -1]]
    nominal_bare = np.ones(len(v), bool)
    nominal_bare[g[0][0].ravel()] = False
    ambient = op(v[nominal_bare])
    surv = f['representation_checks']['survival']
    require(err(ranges, surv['bare_minus_dressed_survival_range']) < 1e-10 and err(ambient, surv['ambient_projector_gap']) < 1e-10 and
            err(err(ranges), surv['survival_effect_gap']) < 1e-10 and err(ranges) <= ambient*(1+saved['isometry_defect']), 'Survival bounds mismatch')
    gs = {rep: [gram(data[ids.ravel()]) for ids, _ in g] for rep, data in ports.items()}
    sector_errors = {rep: max(op(x-y) for x, y in zip(effects, gs[REPS[0]], strict=True)) for rep, effects in gs.items()}
    phase_effect_error = max(op(x-y) for x, y in zip(gs[REPS[2]], gs[REPS[3]], strict=True))
    require(all(abs(value-f['representation_checks']['maximum_sector_effect_opnorm_shift_vs_legacy'][rep]) < 1e-10
                for rep, value in sector_errors.items()) and phase_effect_error < 1e-12 and
            f['representation_checks']['maximum_local_phase_flag_effect_defect'] < 1e-12, 'Incorrect sector-effect norms')

    ev = a.index(V8)
    plan = a.document(V8, 'registration.json', ev)['plan']
    inv = a.document(V8, 'raw_inventory.json', ev)
    jobs = {tuple(r['job'][k] for k in ('basis', 'bridge', 'leaked_one')): r['result_path']
            for r in a.document(V8, 'review.json', ev)['contexts']}
    prep_ref = next(x for x in plan['processes'] if x['role'] == 'time' and x['scale'] == 1)
    with np.load(a.open_path(prep_ref['archive'], prep_ref['sha256']), allow_pickle=False) as prep:
        states = {b: {} for b in ('x', 'z')}
        for b in states:
            for rep, x in ports.items():
                blocks = A['sector_blocks'](x, prep[f'{b}_rho'], g)
                states[b][rep] = (blocks, A['matched'](blocks, g)[0])
    flips, framed, both_sides, rate_error, envelope_err = [], [], [], 0., 0.
    by_rep = {rep: [] for rep in REPS}
    for row in d['exact_contexts']:
        key = tuple(row['context'])
        require(set(row['by_role']) == {'time'} and set(row['by_role']['time']) == set(REPS) and
                row['observed_numerical_role_shifts'] == {'time': None, 'basis': None}, 'Unexpected roles/representations')
        reps = row['by_role']['time']
        require(set(row['conditional_representation_contrasts']['time']) == {*DECODERS, 'any_detector', 'any_raw_logical'},
                'Incomplete event keys')
        effect_meta = a.document(V8, jobs[key], ev)['best']
        loc = (Path(jobs[key]).parent / effect_meta['archive']).as_posix()
        effect_path = f'results/e8/{V8}/{loc}'
        require(inv[loc] == effect_meta['sha256'] == d['source_hashes'][effect_path] and
                effect_meta['off_support_operator_guard'] == 'PASS', 'Decoder effect not independently sealed')
        with np.load(a.open_path(effect_path, inv[loc]), allow_pickle=False) as effects:
            for name, diag in row['conditional_representation_contrasts']['time'].items():
                obs = {}
                for rep in REPS:
                    rates = reps[rep]['events'][name]
                    require(set(rates) == {'ideal', 'full', 'independent_full', 'full_minus_matched'}, 'Invalid arm scoring')
                    obs[rep] = rates['full'] - rates['independent_full']
                    require(obs[rep] == rates['full_minus_matched'] and obs[rep] == diag['observed'][rep], 'Stale signed contrast')
                    if name in DECODERS:
                        ops = [effects[f'{name}_s{i}'][None] for i in range(16)]
                        trial = [A['observable'](rho, ops, normalize=False)[0] for rho in states[key[0]][rep]]
                        rate_error = max(rate_error, abs(trial[0]-rates['full']), abs(trial[1]-rates['independent_full']))
                        by_rep[rep].append(dict(context=key, decoder=name, full=rates['full'], delta=obs[rep]))
                lo, hi = min(obs.values()), max(obs.values())
                envelope_err = max(envelope_err, err(np.array([lo, hi]), diag['conditional_family_envelope']))
                require(diag['robust_sign_veto'] == diag['sign_reversal'] == (lo < 0 < hi) and
                        diag['resolved_on_both_sides'] == (lo < -4e-4 and hi > 4e-4), 'Wrong sign or floor classification')
                if name in DECODERS:
                    if lo < 0 < hi:
                        flips.append((*key, name))
                    if lo < -4e-4 and hi > 4e-4:
                        both_sides.append((*key, name))
                    if min(obs[r] for r in REPS[:3]) < 0 < max(obs[r] for r in REPS[:3]):
                        framed.append((*key, name))
    require(len({tuple(x['context']) for x in d['exact_contexts']}) == 12 and
            len(d['exact_contexts']) == 12 and all(len(vals) == 24 for vals in by_rep.values()) and
            rate_error <= 1e-10 and envelope_err == 0, 'Incomplete or inaccurate direct replay')
    print(json.dumps(dict(status='PASS', checkpoint=CHECKPOINT_SHA, payload_sha256=sha, hashes=len(a.hashes),
                          effect_rate_error=rate_error, contrast_envelope_error=envelope_err,
                          survival_range=list(map(float, ranges)), projector_bound=ambient, sector_effect_shifts=sector_errors,
                          local_phase_flag_effect_error=phase_effect_error,
                          flips=flips, flips_excluding_identity_probe=framed, both_sides_strictly_beyond_floor=both_sides,
                          full_rate_range={r: [min(x['full'] for x in vals), max(x['full'] for x in vals)] for r, vals in by_rep.items()},
                          contrasts_by_basis={r: {b: [min(x['delta'] for x in vals if x['context'][0] == b),
                                                       max(x['delta'] for x in vals if x['context'][0] == b)] for b in ('x','z')}
                                              for r, vals in by_rep.items()},
                          inverse_polar_series_remainder_guard=series_guard,
                          wall_s=time.monotonic()-start, peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss), indent=2))


if __name__ == '__main__':
    main()
