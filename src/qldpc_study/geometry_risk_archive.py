"""Read-only nominal BB8 source resolution and exact replay."""

import numpy as np

from .geometry_risk_exact import circuit, decoder_tables, exact_context, joint_rate, probe_native_decoders, rate_row
from .geometry_risk_physics import (EJ_GHZ, PAIRS, embedding, explicit_waveform, frame_from_waveform,
                                    gate_numerical_checks, make_model, model_analytical, process, process_states)
from .geometry_risk_pipeline import (ARMS, CONTEXTS, DECODERS, EXACT, GUARD, NOMINAL, ROLES, checked, gate_screen,
                                     load, point_decision, require, sha, signature, validate_matrix, within)
from .window_interface import FLAGS

ML = 'ML_2026-11-09_coherent-memory-loop'
E8V = 'E8V_2026-11-10_reachable-decoder-comparison'
E6W = 'E6W2_2026-11-10_stable-window'


class History:
    def __init__(self, root):
        self.root = root
        self.inputs = {}
        self.ml = root / 'docs/experiments' / ML
        self.ev = root / 'docs/experiments' / E8V
        self.raw_ml = root / 'results/pulse_calibration' / ML
        self.raw_e6 = root / 'results/e6' / E6W
        self.e6 = root / 'docs/experiments' / E6W
        self.ml_files = self.document(self.ml / 'EXPORT_MANIFEST.json')['files']
        self.ev_files = self.document(self.ev / 'EXPORT_MANIFEST.json')['files']
        self.e6_files = self.document(self.e6 / 'EXPORT_MANIFEST.json')['files']
        self.reg = self.document(self.ml / 'registration.json', self.ml_files['registration.json'])
        self.selection = self.document(self.ml / 'selected_reference.json', self.ml_files['selected_reference.json'])
        require(self.selection['status'] == 'PASS' and self.selection['selection'] == 'PARENT_RETAINED', 'Wrong ML selection')
        self.plan = self.reg['plan']
        require(self.reg['source_signature'] == signature(self.plan), 'ML registration signature mismatch')
        phys = self.plan['physical_plan']
        require(phys['em_artifact'] == NOMINAL and phys['EJ_GHz'] == list(EJ_GHZ)
                and phys['node_order'] == ['X0', 'D4', 'X1', 'D5'] and phys['intended_pairs'] == [list(x) for x in PAIRS],
                'Incorrect physical invariants in ML selection')
        self.nominal = self.document(root / NOMINAL, self.reg['input_hashes'][NOMINAL])
        for stem in ('source_result', 'acceptance_record', 'physics_contract', 'static_circuit_contract'):
            self.file(within(root, self.nominal[stem]), self.nominal[stem + '_sha256'])
        raw, accepted = (load(root / self.nominal[s]) for s in ('source_result', 'acceptance_record'))
        require(self.nominal['status'] == 'OWNER_ACCEPTED_FINAL' and accepted['decision'] == 'ACCEPTED_FINAL_NOMINAL_EM_SOLUTION'
                and accepted['raw_result_sha256'] == self.nominal['source_result_sha256'] and raw['matrix']['C_F'] == self.nominal['C_F'],
                'Accepted nominal source chain disagrees')
        self.C = validate_matrix(self.nominal, historical_nominal=True)['C']
        self.e8_plan = self.document(self.ev / 'registration.json', self.ev_files['registration.json'])['plan']
        self.e8_review = self.document(self.ev / 'review.json', self.ev_files['review.json'])
        self.e8_inventory = self.document(self.ev / 'raw_inventory.json', self.ev_files['raw_inventory.json'])
        self.settings = self.document(root / 'configs/e5_stationary_acceleration.json',
                                      self.plan['kernel_hashes']['configs/e5_stationary_acceleration.json'])
        ml_config = 'configs/e6_memory_loop.json'
        self.gate_numerics = self.document(root / ml_config, self.reg['input_hashes'][ml_config])['numerics']

    def file(self, path, digest=None):
        path = within(self.root, path)
        actual = sha(path) if digest is None else (checked(path, digest) and digest)
        name = path.relative_to(self.root).as_posix()
        require(self.inputs.setdefault(name, actual) == actual, f'Inconsistent recorded hash: {path}')
        return path

    def document(self, path, digest=None):
        return load(self.file(path, digest))

    def waveform(self):
        # These are the legacy worker's pure waveform compilers. The run script
        # resolves them from this repository's scripts directory.
        from second_cz_worker import make_second_context

        anchors = {}
        for arm in ARMS:
            rel = self.selection['finest_results'][arm]
            anchors[arm] = self.document(self.ml / rel, self.ml_files[rel])
        for row in anchors.values():
            require(row['status'] == 'PASS' and row['source_signature'] == signature(self.plan), 'Incorrect ML waveform source')
        compiled = []
        for row in anchors.values():
            job = row['job']
            variant = dict(self.plan['base_variant'])
            for k, v in job.get('variant', {}).items():
                variant[k] = variant.get(k, 0) + v
            base, events = make_second_context(None, self.plan, variant)
            angles = np.asarray(self.plan['common_output_angles_rad']) + np.asarray(job.get('extra_output_angles', self.plan['base_extra_angles']))
            compiled.append(explicit_waveform(base, events, angles.tolist(), row['best']))
        require(compiled[0] == compiled[1], 'Physical arms do not share the same nominal waveforms')
        return compiled[0], anchors

    def decoder_sources(self):
        paths = {}
        for basis, name in [('x', 'primary_circuit.stim'), ('z', 'z_basis_circuit.stim')]:
            key = f'reference/bb8-baseline/qualification/{name}'
            self.file(self.root / key, self.e8_plan['inputs'][key])
            paths[basis] = self.file(self.ev / f'decisions_{basis}.npz', self.ev_files[f'decisions_{basis}.npz'])
        for name in ('decoders.json', 'schedule.json', 'noise.json'):
            key = f'reference/bb8-baseline/qualification/{name}'
            self.file(self.root / key, self.e8_plan['inputs'].get(key))
        return paths

    def nominal_geometry(self):
        import yaml
        from .spacing_study import geometry_candidate

        p = 'docs/experiments/E9S_2026-11-10_spacing-preflight/preflight.json'
        s0 = self.document(self.root / p, 'fe155fde6cada375de9c92c7dcc6faaa98b348baf249af8d4502af10ba958bb2')
        sha_map = s0['source_sha256']
        name = 'configs/e9_spacing_study.json'
        config = self.document(self.root / name, sha_map[name]); paths = config['sources']
        source = self.document(self.root / paths['nominal_geometry'], sha_map[paths['nominal_geometry']])
        static = yaml.safe_load(self.file(self.root / paths['base_contract'], sha_map[paths['base_contract']]).read_text())
        out = geometry_candidate(source, static, config, 100)
        expected = next(c for c in s0['candidates'] if c['spacing_um'] == 100)
        for key in ('signal_areas_mm2', 'row_edge_gaps_um', 'intended_gaps_um', 'intended_tip_overlaps_um', 'chip_bounds_mm'):
            a, b = out[key], expected[key]
            if isinstance(a, dict):
                a, b = [a[k] for k in sorted(a)], [b[k] for k in sorted(a)]
            require(np.allclose(a, b, rtol=0, atol=1e-10), f'Nominal analytical geometry mismatch: {key}')
        return {k: out[k] for k in ('row_edge_gaps_um', 'intended_gaps_um', 'intended_tip_overlaps_um', 'chip_bounds_mm', 'interrow_ground_strip_um')}

    def context_sources(self, joint=False):
        paths = {}
        for row in self.e8_plan['contexts']:
            context = (row['basis'], row['bridge'], row['leaked_one'])
            require(context not in paths, 'Duplicate archived context')
            saved = next(r for r in self.e8_review['contexts'] if tuple(r['job'][k] for k in ('basis', 'bridge', 'leaked_one')) == context)
            rel = saved['result_path']
            result = self.document(self.ev / rel, self.ev_files[rel])
            best = result['best']
            require(best['off_support_operator_guard'] == 'PASS', 'Frozen E8V effects lack off-support noninterference certificate')
            name = (self.ev / rel).parent.relative_to(self.ev) / best['archive']
            require(self.e8_inventory[name.as_posix()] == best['sha256'], 'E8V effect digest disagrees with inventory')
            path = self.root / 'results/e8' / E8V / name
            paths[context] = [self.file(within(self.root, row['archive']), self.e8_plan['inputs'][row['archive']]), self.file(path, best['sha256'])]
            if joint:
                paths[context].append(self.file(within(self.root, row['joint_archive']), self.e8_plan['inputs'][row['joint_archive']]))
        require(set(paths) == set(CONTEXTS), 'Incomplete archived contexts')
        return paths

    def nominal_sources(self):
        review = self.document(self.e6 / 'review.json', self.e6_files['review.json'])
        inventory = self.document(self.ml / 'raw_inventory.json', self.ml_files['raw_inventory.json'])
        sources = {}
        for item in review['processes']:
            job = item['job']; arm, role = job['arm'], job['role']
            raw = within(self.root, job['source_result']); rel = raw.relative_to(self.raw_ml).as_posix()
            row = self.document(raw, inventory[rel]); numerics = row['job']['numerics']
            require(row['job']['arm'] == arm and (numerics['levels'], numerics['dt']) == ROLES[role] and numerics['cutoff'] == 22,
                    'Nominal numeric checkpoint identity mismatch')
            cycle = row['best']['archives'][0]; path = within(raw.parent, cycle['file'])
            require(cycle['sha256'] == inventory[path.relative_to(self.raw_ml).as_posix()], 'Nominal cycle inventory mismatch')
            endpoint = self.file(path, cycle['sha256'])
            p = next(p for p in self.e8_plan['processes'] if p['scale'] == int(arm == 'full') and p['role'] == role)
            saved_process = self.file(within(self.root, p['archive']), p['sha256'])
            require((arm, role) not in sources, 'Duplicate nominal endpoint')
            sources[arm, role] = endpoint, saved_process, row
        require(set(sources) == {(a, r) for a in ARMS for r in ROLES}, 'Incomplete nominal physical sources')
        return sources


def restore_endpoints(paths, frozen, nominal_matrix, *, archive_rows=None):
    frames = {L: frame_from_waveform(frozen, make_model(nominal_matrix, L)) for L in {x[0] for x in ROLES.values()}}
    results = {}
    for key, path in paths.items():
        with np.load(path, allow_pickle=False) as data:
            levels = ROLES[key[1]][0]
            frame = frames[levels]
            if archive_rows is not None:
                row = archive_rows[key]['best']
                fields = ('microwave', 'flux', 'frames', 'events', 'physical_duration_ns', 'output_calibration_angles_rad')
                require(all(row[k] == frozen[k] for k in fields), f'{key}: archived ML waveform differs')
                require(np.array_equal(row['cycles'][0]['frame_offsets_rad'], frame.offsets_rad),
                        f'{key}: archived accumulated virtual-Z differs')
            results[key] = process(data, levels, frame, require_worker_metadata=archive_rows is None)
    return results


def evaluate(history, endpoints, decoder_sources, context_sources, *, nominal=False, accepted_nominal=False):
    rates = {key: [] for key in ROLES}
    comparisons = dict(rate_error=0., joint_error=0., choi_error=0., embedding_error=0., map_error=0.)
    reports = {f'{a}/{r}': proc[2] for (a, r), proc in endpoints.items()}
    members = {b: circuit(history.root, b) for b in ('x', 'z')}
    tables = {b: decoder_tables(members[b], decoder_sources[b])[:2] for b in members}
    contract = load(history.root / 'reference/bb8-baseline/qualification/decoders.json')
    probe_counts = {b: probe_native_decoders(members[b], contract, *tables[b]) for b in members}
    for context in CONTEXTS:
        basis, bridge, p = context
        table, reachable = tables[basis]
        sigma, ideal, effects = exact_context(members[basis], bridge, p, table, reachable, *context_sources[context][:2])
        reference = next(row for row in history.e8_review['contexts'] if tuple(row['job'][k] for k in ('basis', 'bridge', 'leaked_one')) == context)
        expected = {(s['scale'], s['role'], s['arm']): s for s in reference['grid_rates']}
        archived_joints = {}
        if nominal:
            with np.load(context_sources[context][2], allow_pickle=False) as data:
                archived_joints = {arm: data['joint_' + arm] for arm in ('full', 'independent_full', 'no_parasitic', 'independent_no_parasitic')}
        for role, (levels, dt) in ROLES.items():
            states = {'ideal': ideal}
            for arm in ARMS:
                port, blocks, _, _ = endpoints[arm, role]
                bundle, report = process_states(port, blocks, levels, sigma)
                reports[f'{arm}/{role}'][basis] = report
                states.update({arm: bundle[0], f'independent_{arm}': bundle[1]})
            for d in DECODERS:
                row = rate_row(context, d, states, effects)
                row['ratios_to_100_um'] = {}
                for arm in ARMS:
                    scale = float(arm == 'full')
                    for label, key in ((arm, 'correlated'), ('independent_' + arm, 'matched_independent')):
                        anchor = expected[scale, role, key][d]
                        row['ratios_to_100_um'][label] = row[label] / anchor if anchor else None
                        if nominal:
                            comparisons['rate_error'] = max(comparisons['rate_error'], abs(row[label] - anchor))
                comparisons['rate_error'] = max(comparisons['rate_error'], abs(row['ideal'] - reference['exact_baselines'][d]))
                if nominal and role == 'reference':
                    for arm, joint in archived_joints.items():
                        err = abs(row[arm] - joint_rate(joint, table[d], reachable))
                        comparisons['joint_error'] = max(comparisons['joint_error'], err)
                rates[role].append(row)
    require(max(comparisons.values()) < EXACT, 'Nominal exact rate or joint replay failed')
    gates = {k: gate_screen(r['metrics']) for k, r in reports.items()}
    gate_precision = gate_numerical_checks(endpoints, history.gate_numerics)
    # The historical rank-one completion is defined at the archived nominal
    # anchor only. CPTP and matched marginals do not establish off-anchor
    # transport of the flagged/leaked-sector physical hypothesis.
    anchor = nominal or accepted_nominal
    gauge = dict(status='ARCHIVED_NOMINAL_CONVENTION' if anchor else 'NOT_ESTABLISHED',
                 reason='Off-anchor complement/flag transport requires a registered gauge sensitivity test or continuous completion')
    decision = point_decision(*(rates[k] for k in ROLES),
        gate_pass=gate_precision['passed'] and all(r['passed'] for r in gates.values()), interface_pass=anchor)
    return dict(rates=rates, gates=gates, interface_checks=reports, decision=decision, archive_comparison=comparisons if nominal else None,
                 gate_numerical_checks=gate_precision, flag_codec_transport=gauge,
                 estimator='EXACT_FINITE_MODEL', reachable_native_probes_per_decoder=probe_counts, new_sampling_shots=0)


def nominal_replay(history, frozen, sources, decoder_sources, context_sources):
    endpoints = restore_endpoints({key: item[0] for key, item in sources.items()}, frozen, history.C,
                                  archive_rows={key: item[2] for key, item in sources.items()})
    analytical = {}
    systems = {}
    for levels, _ in set(ROLES.values()):
        if levels in systems:
            continue
        full = make_model(history.C, levels); control = make_model(history.C, levels, 'no_parasitic')
        V, mode_report = embedding(full, full)
        systems[levels] = full, V
        analytical[str(levels)] = dict(**mode_report, **model_analytical(history.C, full, control),
                nominal_n01=[float(m.charge[0, 1]) for m in full.modes])
    errors = dict(choi_error=0., embedding_error=0., map_error=0., gate_metric_error=0.)
    timed = {}
    for key, (path, saved_process, result) in sources.items():
        levels = ROLES[key[1]][0]; system, V = systems[levels]
        port, blocks, report, _ = endpoints[key]
        cycle = result['best']['cycles'][0]
        with np.load(path, allow_pickle=False) as data:
            # The archive fixes column phases. Compare dressed eigenvectors after
            # deterministic bare gauge and the fixed nominal frame independently.
            errors['embedding_error'] = max(errors['embedding_error'], float(np.linalg.norm(V - data['embedding'], 2)))
            errors['map_error'] = max(errors['map_error'], report['endpoint_readback']['fixed_frame_map_error'])
        with np.load(saved_process, allow_pickle=False) as data:
            port_error = float(np.linalg.norm(port - data['port_states'])) if 'port_states' in data else 0.
            errors['choi_error'] = max(errors['choi_error'], port_error,
                max(float(np.max(abs(J - data['J_' + ''.join(map(str, f))]))) for J, f in zip(blocks, FLAGS)))
        for metric in ('average_target_overlap', 'average_final_leakage', 'worst_final_leakage'):
            errors['gate_metric_error'] = max(errors['gate_metric_error'], abs(report['metrics'][metric] - cycle['metrics'][metric]))
        timed['/'.join(key)] = dict(archived_cycles=result['job']['cycles'], wall_seconds=result['worker_wall_seconds'],
                                   peak_RSS_KiB=result.get('worker_peak_RSS_KiB'), cycle_1_bytes=path.stat().st_size)
    require(max(errors.values()) < EXACT, f'Nominal physical endpoint replay error: {errors}')
    out = evaluate(history, endpoints, decoder_sources, context_sources, nominal=True)
    out['archive_comparison'].update(errors)
    return dict(**out, spacing_um=100, mode='NOMINAL_STATE_REUSE_AND_EXACT_REPLAY', analytical=analytical,
                benchmarks=timed, waveform=frozen, new_EM_jobs=0, new_dynamics_jobs=0)
