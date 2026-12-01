"""Campaign V additive producer protocol: full-only training, then frozen replay."""

from dataclasses import asdict
from hashlib import sha256
import io
import math
import os
from pathlib import Path
import re
import resource
import socket
import time

import numpy as np
from jsonschema import Draft202012Validator

from .bb8_cz_composition import BITS, offsets_through, project, target
from .bb8_cz_workflow import Sources
from .bb8_general_calibration import (AS_BYTES, CUTOFF, EMBEDDING_POLICY, GATES, MW_NAMES, PAIRS, TERMINALS, THREADS,
                                      MatrixHandoff, encode)
from .bb8_general_calibration_engine import BudgetStop, columns_sha256, key, pack_map, shared_native_difference, unpack_map
from .bb8_production_calibration import (BASE, KINDS, PRODUCER as LEGACY_PRODUCER, REGISTRATION, ProductionLedger,
                                         inventory, make_plan, read_completion, ref, to_source)
from .bb8_production_calibration_engine import (ARMS, FAMILY, ROLES, ProductionSearch, StageStop, binding_frames,
                                                check_columns, compound_metrics, constant_field, readout, wave_context, wave_spec)
from .dynamics import logical_cz, logical_rotation
from .bb8_production_calibration_grid import (GRID, PROFILE, PROBE_HOLDS, PROBE_STEPS, UNITS, MeasuredBudget, estimate, host,
                                              measure, numerics, probe_contract, workload)
from .geometry_risk_pipeline import atomic_new, immutable_json, load, number, require, signature
from .pulse_calibration import CalibrationContext, IQPulse


SCHEMA = 'configs/bb8_production_replay.schema.json'
PRODUCER = (*LEGACY_PRODUCER, 'scripts/run_bb8_production_calibration_v2.py',
            'src/qldpc_study/bb8_production_calibration_replay.py', 'src/qldpc_study/bb8_production_calibration_grid.py', SCHEMA)
GRANT = 'bb8-v-production-calibration-grant-v2'
PLAN = 'bb8-v-production-frozen-replay-plan-v2'
COMPLETION = 'bb8-v-production-producer-completion-v2'
PROTOCOL = 'FULL_ONLY_TRAINING_THEN_SEPARATE_FROZEN_REPLAY'
EXPORT = 'bb8-v-frozen-replay-producer-export-v1'
CERTIFICATE = 'bb8-v-frozen-local-cz-certificate-v1'
SLOT_ARRAYS = {'states', 'embedding', 'bits', 'target', 'start_ns', 'endpoint_ns',
               'raw_map', 'native_map', 'common_map', 'binding_sha256'}
SOURCE_SNAPSHOT = 'producer-sources'
LOCAL_EXPORT = 'bb8-v-retimed-local-qualification-export-v1'
TRAIN, PRIMARY = 'training', 'primary'
STAGES = (TRAIN, *ROLES)
TRAIN_PASS = 'TRAINING_FREEZE_ELIGIBLE'
PRIMARY_PASS = 'PRIMARY_REPLAY_GATES_PASS'
ROLE_PASS = 'ROLE_CHECKS_PASS'


def validate(root, shape, row):
    schema = load(root / SCHEMA)
    Draft202012Validator({'$defs': schema['$defs'], '$ref': f'#/$defs/{shape}'}).validate(row)


def retiming(freeze):
    """Map each standalone certificate onto all pieces and the fall of the actual motif."""
    wave = freeze['waveform']
    motif = wave_context(wave)
    require(freeze['waveform_sha256'] == signature(wave) and freeze['frames'] == binding_frames(wave)
            and len(motif.flux) == len(motif.frames) == 2 and len(motif.microwave) == 8
            and motif.start_ns == wave['origin_ns'] and motif.flux[0].end_ns < motif.flux[1].start_ns
            and all(p.origin_ns == motif.start_ns and motif.start_ns <= p.start_ns < p.knots()[-1] <= motif.end_ns
                    for p in motif.microwave)
            and all(a.knots()[-1] <= b.start_ns for a, b in zip(motif.microwave, motif.microwave[1:])),
            'Inconsistent frozen motif clock/frame')
    rows = {}
    for i, (node, driven) in enumerate(PAIRS):
        name = f'CZ{i+1}'
        entry = freeze['local_cz'][name]
        local_wave = entry['waveform']
        local = wave_context(local_wave)
        require(len(local.flux) == 1 and not local.microwave and len(local.frames) == 1
                and local_wave['origin_ns'] == wave['origin_ns']
                and local_wave['frequencies_GHz'] == wave['frequencies_GHz'], f'{name}: stale local frame or controls')
        source, placed = local.flux[0], motif.flux[i]
        physical, standalone = placed.as_piecewise(), source.as_piecewise()
        relative = source.spec.pulse(node).as_piecewise()

        def translated(clock):
            return dict(relative, times_ns=[clock+t for t in relative['times_ns']])

        local_fall, motif_fall = local.frames[0], motif.frames[i]
        pre, post = motif.microwave[4*i+1:4*i+3]
        require(len(relative['shapes']) == 5 and source.node == placed.node == node
                and standalone == translated(source.start_ns) and physical == translated(placed.start_ns)
                and local.start_ns == source.start_ns and local.end_ns == local_fall[0] == standalone['times_ns'][-1]
                and motif_fall[0] == physical['times_ns'][-1] == post.start_ns and pre.knots()[-1] == placed.start_ns
                and pre.node == post.node == driven and all(local_fall[1][j] == motif_fall[1][j] for j in range(4)),
                f'{name}: standalone pieces or fall Z do not match the retimed motif')
        require(all(p is pre or p is post or p.knots()[-1] <= placed.start_ns or p.start_ns >= motif_fall[0]
                    for p in motif.microwave), f'{name}: an IQ pulse overlaps the certified flux segment')
        enter = offsets_through(motif, placed.start_ns).tolist()
        leave = offsets_through(motif, motif_fall[0]).tolist()
        segment = dict(target='controlled_Z', active=[node, driven], terminal_order=list(TERMINALS),
                       start_ns=placed.start_ns, endpoint_ns=motif_fall[0], knots_ns=placed.knots(), flux=wave['flux_Phi0'][i],
                       relative_flux=relative,
                       fall_event_rad=[motif_fall[0], list(motif_fall[1])],
                       next_iq=dict(waveform=wave['microwave_charge_coefficient_GHz'][4*i+2], effective_offsets_rad=leave),
                       frames={k: dict(origin_ns=f['origin_ns'], frequencies_GHz=f['frequencies_GHz'],
                                       offsets_in_rad=enter, offsets_out_rad=leave) for k, f in freeze['frames'].items()})
        rows[name] = dict(training_local_job=entry['job'], local_waveform_sha256=signature(local_wave),
                          motif_waveform_sha256=signature(wave), relative_pieces=relative,
                          standalone_pieces=standalone, motif_pieces=physical,
                          standalone_fall=dict(at_ns=local_fall[0], offsets_rad=list(local_fall[1])),
                          motif_fall=dict(at_ns=motif_fall[0], offsets_rad=list(motif_fall[1])),
                          next_iq=dict(node=driven, start_ns=post.start_ns,
                                       effective_offsets_rad=leave), segment=segment)
    return rows


def verify_trace(row, wave, numerics, *, accumulated=None):
    ctx = wave_context(wave)
    bounds = ctx.boundaries()
    trace = row['intervals']
    incoming = np.zeros(4) if accumulated is None else np.asarray(accumulated)
    require(len(trace) == len(bounds)-1, 'Incomplete chronological interval coverage')
    for interval, lo, hi in zip(trace, bounds[:-1], bounds[1:], strict=True):
        field = constant_field(ctx, lo, hi)
        steps = math.ceil((hi-lo)/numerics['dt_ns']) if field is None else 0
        iso, err = interval['isometry_defect'], interval['stationary_error_bound']
        require((interval['start_ns'], interval['end_ns']) == (lo, hi) and interval['split_steps'] == steps
                and interval['stationary_flux_Phi0'] == field and number(iso) and 0 <= iso <= GATES['isometry']
                and ((field is None and err is None) or (field is not None and number(err) and 0 <= err <= 1e-6))
                and interval['offsets_in_rad'] == (incoming+offsets_through(ctx, lo)).tolist()
                and interval['offsets_out_rad'] == (incoming+offsets_through(ctx, hi)).tolist(), 'Stale chronological pieces or fall phases')


def verify_metrics(row, wave, ideal, active, kind, numerics):
    verify_trace(row, wave, numerics)
    M = unpack_map(row['map'])
    expected = readout(unpack_map(row['raw_map']), wave, binding_frames(wave)['native'])
    require(M.shape == expected.shape == (16, 16) and np.isfinite(M).all()
            and np.linalg.norm(M-expected, 2) <= 1e-12 and np.linalg.norm(M, 2) <= 1+GATES['isometry'],
            'Invalid or stale chronological map')
    check = compound_metrics(M, ideal, active, kind, max(r['isometry_defect'] for r in row['intervals']))
    require(check['checks'] == row['checks'] and check['passed'] == row['passed']
            and all(abs(check['metrics'][k]-row['metrics'][k]) <= 1e-12 for k in
                    ('average_target_overlap', 'average_final_leakage', 'worst_final_leakage')), 'Stale engineering gate result')


def slot_wave(freeze, gate):
    segment = freeze['local_retiming'][gate]['segment']
    f = segment['frames']['native']
    ctx = wave_context(freeze['waveform'])
    pulse = ctx.flux[segment['active'][0]//2]
    wave = wave_spec(CalibrationContext(segment['start_ns'], segment['endpoint_ns'], [pulse],
                                       frames=[segment['fall_event_rad']]), f['frequencies_GHz'], f['origin_ns'])
    return wave, segment


def slot_map(raw, segment, frame):
    f = segment['frames'][frame]
    return project(raw, f['frequencies_GHz'], segment['endpoint_ns'], f['origin_ns'], f['offsets_out_rad'],
                   start_ns=segment['start_ns'], start_offsets=f['offsets_in_rad'])


def _npz(path, **arrays):
    stream = io.BytesIO()
    np.savez(stream, **arrays)
    atomic_new(path, stream.getvalue())


def terminal_binding(physical, frames, attempt, job, basis):
    return dict(registration_sha256=attempt['grant']['sha256'], role=physical['role'], arm=physical['arm'], run_id=job,
                matrix_payload_sha256=attempt['matrix_payload_sha256'], waveform_sha256=signature(physical['waveform']),
                native_frame_sha256=signature(frames['native']), common_frame_sha256=signature(frames['common']),
                preparation_sha256=basis, embedding_sha256=basis, charge_cutoff=CUTOFF, **physical['numerics'])


class ReplayLedger(ProductionLedger):
    """Keep the endpoint wire format, with a separate exact-grid validator."""

    def endpoint(self, physical, frames, arrays):
        _, job, directory = self.definition(physical)
        b = terminal_binding(physical, frames, self.binding, job, columns_sha256(arrays['embedding']))
        validate(self.root, 'endpoint_binding', b)
        require(physical['numerics'] == numerics(physical['role']), 'Unqualified endpoint grid')
        path = directory/'endpoint.npz'
        _npz(path, **arrays, binding_sha256=np.asarray(signature(b)))
        result = dict(kind=KINDS['endpoint'], binding=b, binding_sha256=signature(b), frames=frames,
                      terminal_order=list(TERMINALS), state_coordinates='ISOLATED_IDLE_MODE_PRODUCT_ORDER',
                      endpoint=ref(self.root, path), endpoint_columns_sha256=columns_sha256(arrays['states']))
        immutable_json(directory/'endpoint.json', result)
        return ref(self.root, directory/'endpoint.json')


def slot_claim(source, gate, role, numerics):
    freeze = source['frozen']
    wave, seg = slot_wave(freeze, gate)
    return dict(operation='retimed_local_cz_columns', arm='full', role=role, target='cz', active=seg['active'],
                charge_cutoff=CUTOFF, numerics=numerics, embedding_policy=EMBEDDING_POLICY, waveform=wave,
                segment=seg, frozen=source['selection']['frozen'], freeze_authority=source['authority'],
                initialization='SHARED_FULL_IDLE_COLUMNS_AT_RETIMED_START', gate=gate)


class FrozenSearch(ProductionSearch):
    def train(self, out):
        # This attempt has no replay endpoint writer. A training NPZ must never
        # later be relabelled as a primary endpoint, even at the same L and dt.
        out['idle_reference'] = self.prepare()
        self.stage = 'training_local_controls'
        mw, cz = {}, []
        for i, name in enumerate(MW_NAMES):
            rows, mw[name] = self.microwave(i)
            out['microwave'][name] = dict(trials=[self.brief(r) for r in rows], winner=mw[name]['job'])
        for i in range(2):
            panels, rows, winner = self.cz(i)
            out['cz'][f'CZ{i+1}'] = dict(panels=panels, explicit=[self.brief(r) for r in rows],
                                         winner=winner['job'] if winner else None)
            cz.append(winner)
        if not all(cz):
            raise StageStop('STOPPED_NO_EXPLICIT_CZ', 'A required pair had no confirmed finalist')
        self.stage = 'training_full_motif'
        trials = []
        for delta in self.protocol.slot_idle_deltas_ns:
            wave = self.compile(mw, cz, delta)
            row = self.explicit(wave, self.primary, 'full', target(), range(4), 'motif', role=TRAIN)
            trials.append((row, wave, delta))
            out['motif_trials'].append(dict(slot_idle_delta_ns=delta, **self.brief(row)))
        full, wave, delta = min(trials, key=lambda item: key(item[0]))
        freeze = dict(protocol=PROTOCOL, waveform=wave, waveform_sha256=signature(wave), frames=binding_frames(wave),
                      selection_job=full['job'], slot_idle_delta_ns=delta,
                      local_primary_pass=all(r['passed'] for r in (*mw.values(), *cz)),
                      local_cz={f'CZ{i+1}': dict(job=r['job'], waveform=r['waveform'], passed=r['passed']) for i, r in enumerate(cz)},
                      local_microwave={n: dict(job=r['job'], waveform=r['waveform'], passed=r['passed']) for n, r in mw.items()})
        freeze['local_retiming'] = retiming(freeze)
        self.ledger.event('frozen', freeze)
        out.update(frozen=freeze, status=TRAIN_PASS if freeze['local_primary_pass'] and full['passed']
                   else 'TRAINING_FREEZE_GATES_FAILED')

    def replay(self, out, source, role):
        freeze = source['frozen']
        require(freeze['local_retiming'] == retiming(freeze), 'Freeze retiming changed before dispatch')
        out.update(frozen=freeze, selection=source['selection'], freeze_authority=source['authority'])
        self.stage = 'frozen_local_and_motif_replay'
        numerics = self.protocol.numerics(role)
        for gate in ('CZ1', 'CZ2'):
            out['cz'][gate] = self.brief(self.local_slot(source, gate, numerics, role))
        for i, gate in enumerate(MW_NAMES):
            wave = freeze['local_microwave'][gate]['waveform']
            p = IQPulse(**wave['microwave_charge_coefficient_GHz'][0])
            ideal = logical_rotation(4, p.node, p.angle, 'x' if i%2 else 'y')
            out['microwave'][gate] = self.brief(self.explicit(wave, numerics, 'full', ideal, (p.node,), 'mw'))
        full_rows = self.paired(freeze['waveform'], numerics, role)
        rows = out['arms'] = {arm: self.brief(row) for arm, row in full_rows.items()}
        baselines = {'full': source['training_full']} if role == PRIMARY else source['primary_jobs']
        deltas = {arm: movement(baseline, full_rows[arm]) for arm, baseline in baselines.items()}
        passed = all(r['passed'] for r in (*rows.values(), *out['cz'].values(), *out['microwave'].values(), *deltas.values()))
        if role == PRIMARY:
            out['selection_reproduction'] = deltas['full']
            out['status'] = PRIMARY_PASS if passed else 'PRIMARY_REPLAY_GATES_FAILED'
        else:
            out['movement'] = deltas
            out['status'] = ROLE_PASS if passed else 'ROLE_CHECKS_FAILED'
        require(freeze['selection_job'] not in {r['job'] for r in rows.values()}, 'Training job reused as replay endpoint')
        out['local_certificates'] = {}
        for gate, local in out['cz'].items():
            directory = self.ledger.path / 'jobs' / local['job']
            certificate = dict(kind=CERTIFICATE, role=role, gate=gate, passed=local['passed'], grant=self.ledger.binding['grant'],
                               freeze_authority=source['authority'], frozen=source['selection']['frozen'],
                               retiming_sha256=signature(freeze['local_retiming'][gate]), local_job=local['job'],
                               local_claim=ref(self.ledger.root, directory / 'claim.json'),
                               local_result=ref(self.ledger.root, directory / 'result.json'), local_endpoint=local['endpoint'])
            validate(self.ledger.root, 'certificate', certificate)
            name = f'certificate-{gate}'
            self.ledger.event(name, certificate)
            out['local_certificates'][gate] = ref(self.ledger.root, self.ledger.path / f'{name}.json')

    def local_slot(self, source, gate, numerics, role):
        physical = slot_claim(source, gate, role, asdict(numerics))

        def run():
            k = self.kernel(numerics, 'full')
            wave, seg = physical['waveform'], physical['segment']
            W, trace = k.march(wave, numerics)
            # The segment has no IQ. Incoming virtual-Z changes the coordinate
            # maps and ledger, not the physically driven flux Hamiltonian.
            zin = np.asarray(seg['frames']['native']['offsets_in_rad'])
            for r in trace:
                for f in ('offsets_in_rad', 'offsets_out_rad'):
                    r[f] = (zin+np.asarray(r[f])).tolist()
            raw = k.V.conj().T @ W
            native, common = (slot_map(raw, seg, frame) for frame in ('native', 'common'))
            ideal = logical_cz(4, seg['active'])
            definition, _, directory = self.ledger.definition(physical)
            npz = directory / 'slot-endpoint.npz'
            _npz(npz, states=W, embedding=k.V, bits=BITS, target=ideal, start_ns=np.asarray(seg['start_ns']),
                 endpoint_ns=np.asarray(seg['endpoint_ns']), raw_map=raw, native_map=native, common_map=common,
                 binding_sha256=np.asarray(signature(definition)))
            check = compound_metrics(native, ideal, seg['active'], 'cz', max(r['isometry_defect'] for r in trace))
            return dict(**check, endpoint=ref(self.ledger.root, npz), arm='full', numerics=asdict(numerics),
                        waveform_sha256=signature(wave), intervals=trace, map=pack_map(native), raw_map=pack_map(raw),
                        embedding=dict(prepared_columns_sha256=columns_sha256(k.V), projected_onto_columns_sha256=columns_sha256(k.V),
                                       endpoint_columns_sha256=columns_sha256(W)))
        return self.ledger.evaluate(physical, run)

    def explicit(self, wave, numerics, arm, ideal, active, kind, *, role=None):
        # Inherited CZ search labels its standalone selections primary; record
        # them as training when called under the training grant, without exporting.
        if self.ledger.binding.get('producer_stage') == TRAIN and kind == 'cz':
            role = TRAIN
        return super().explicit(wave, numerics, arm, ideal, active, kind, role=role)


def movement(baseline, row):
    if row['numerics']['levels'] == baseline['numerics']['levels']:
        require(row['embedding']['prepared_columns_sha256'] == baseline['embedding']['prepared_columns_sha256'],
                'Same-level replay changed full-derived preparation')
    delta = shared_native_difference(unpack_map(baseline['map']), unpack_map(row['map']))
    leak = max(abs(row['metrics'][k]-baseline['metrics'][k]) for k in ('average_final_leakage', 'worst_final_leakage'))
    return dict(delta, leakage_movement=leak, passed=max(leak, delta['global_phase_aligned_operator_norm']) <= GATES['movement'])


def plan(root, inputs, role, parent=None, authority=None, *, enforce_bindings=False, benchmark_only=False,
         host_benchmark=None):
    require(role in STAGES and ((parent is authority is None) if role == TRAIN else parent is not None and authority is not None),
            'Frozen roles require both a pinned parent and a pinned freeze authority')
    sources = Sources(root)
    # Always use the existing geometry-provenance intake. The original unsigned
    # file envelope is byte-pinned; the capacitance payload still uses signed SI C.
    p, handoffs = make_plan(root, inputs, 'bounded', PRIMARY if role == TRAIN else role, parent=parent,
                            enforce_bindings=enforce_bindings)
    p.update(kind=PLAN, protocol=PROTOCOL, role=role, freeze_authority=authority,
             numerical_grid=GRID, numerics=numerics(role), controls=asdict(PROFILE), benchmark_only=benchmark_only,
             host_benchmark=host_benchmark, producer_sources={path: sources.file(path)['sha256'] for path in PRODUCER})
    case = p['cases'][0]
    parent_state = None if role == TRAIN else authorize(root, parent, authority, role, case)
    counts = workload(handoffs[0], role, parent_state['frozen'] if parent_state else None)
    p['benchmark'] = dict(host=host(), probe=probe_contract(), work_units=counts, status='MEASUREMENT_ONLY' if benchmark_only else
                          'BLOCKED_HOST_BENCHMARK_REQUIRED', forecast_active_seconds=None)
    require(not benchmark_only or host_benchmark is None, 'Benchmark attempts cannot consume a previous measurement')
    if host_benchmark is not None:
        times = measurement(root, host_benchmark, p)
        p['benchmark'].update(status='MEASURED_TARGET_HOST_FORECAST', unit_seconds=times,
                              forecast_active_seconds=estimate(counts, times))
    return p, handoffs


def seal(root, bundle, name):
    path = bundle['dir'] / name
    return dict(path=path.relative_to(root).as_posix(), sha256=bundle['completion']['files'][name])


def snapshot_sources(root, attempt, sources):
    require(sources.keys() == set(PRODUCER), 'Incomplete V2 producer source set')
    for name, digest in sources.items():
        body = (root / name).read_bytes()
        require(sha256(body).hexdigest() == digest, 'Producer changed before source capture')
        path = attempt / SOURCE_SNAPSHOT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_new(path, body)


def bundle(root, pin):
    src = Sources(root)
    c, a = src.document(**to_source(pin))
    d = (root / a['path']).parent
    require(c['kind'] == COMPLETION and d.parent == root / BASE and d / 'completion.json' == root / a['path']
            and c['files'] == inventory(d), 'Bad V2 completion inventory')
    g = src.document(**to_source(c['grant']))[0]
    validate(root, 'grant', g)
    launch = src.document(d/'launch.json', c['files']['launch.json'])[0]
    p = launch['plan']
    require(g['attempt'] == d.name and launch['grant'] == c['grant'] and
            g['plan_sha256'] == launch['plan_sha256'] == signature(p) and p['kind'] == PLAN and p['protocol'] == PROTOCOL
            and all(g[k] == p[k] for k in ('role', 'profile', 'parent_completion', 'freeze_authority', 'producer_sources'))
            and g['campaign_registration'] == p['campaign_registration'] == REGISTRATION
            and c['ceiling_active_seconds'] == g['active_seconds'] and len(p['cases']) == 1, 'Grant and launch differ')
    require(p['numerical_grid'] == GRID and p['numerics'] == numerics(g['role']) and p['charge_cutoff'] == CUTOFF
            and all(g[k] == p[k] for k in ('benchmark_only', 'host_benchmark')), 'Unqualified numerical role or measurement binding')
    src.artifact(REGISTRATION)
    require(p['producer_sources'].keys() == set(PRODUCER), 'Incomplete V2 producer source set')
    for path, digest in p['producer_sources'].items():
        require(c['files'].get(f'{SOURCE_SNAPSHOT}/{path}') == digest, 'Missing captured producer source bytes')
    case, = p['cases']
    prefix = case['matrix_payload_sha256']
    require(g['inputs'] == [{k: case[k] for k in ('matrix', 'matrix_sha256', 'matrix_payload_sha256')}]
            and dict(path=case['matrix'], sha256=case['matrix_sha256']) == case['matrix_artifact'], 'Matrix grant differs')
    src.artifact(case['matrix_artifact'])
    b = dict(completion=c, pin=a, dir=d, grant=g, plan=p, case=case, prefix=prefix)
    if c['status'] != 'WORKER_COMPLETED':
        b['outcome'] = None
        return b
    require(c['returncode'] == 0 and 0 < c['active_wall_seconds'] <= g['active_seconds'], 'Invalid worker completion')
    handoff = src.document(**to_source(seal(root, b, f'{prefix}/handoff.json')))[0]
    o = src.document(**to_source(seal(root, b, f'{prefix}/outcome.json')))[0]
    require(signature(handoff) == case['handoff_sha256'] and handoff['em']['matrix_payload_sha256'] == prefix
            and c['outcomes'] == {prefix: o['status']} and o['matrix_payload_sha256'] == prefix and o['role'] == g['role']
            and o['family'] == FAMILY and o['protocol'] == PROTOCOL, 'Outcome or matrix handoff differs')
    b['outcome'] = o
    b['handoff'] = MatrixHandoff(encode(handoff))
    return b


def measurement(root, pin, p):
    b = bundle(root, pin)
    probe, o = b['plan'], b['outcome']
    require(o is not None and o['status'] == 'HOST_BENCHMARK_MEASURED' and probe['benchmark_only'] is True
            and probe['host_benchmark'] is None and b['grant']['active_seconds'] <= 240
            and all(probe[k] == p[k] for k in ('role', 'numerical_grid', 'numerics', 'cases', 'parent_completion',
                                            'freeze_authority', 'producer_sources'))
            and probe['benchmark']['status'] == 'MEASUREMENT_ONLY'
            and probe['benchmark']['probe'] == p['benchmark']['probe'] == probe_contract()
            and probe['benchmark']['work_units'] == p['benchmark']['work_units']
            and probe['benchmark']['host'] == p['benchmark']['host'] == o['measurement_host'],
            'Missing or stale target-host measured receipt')
    worker = Sources(root).document(**to_source(seal(root, b, 'worker-result.json')))[0]
    require(worker['process_threads'] == 1 and worker['resource_limits_bytes'] == [AS_BYTES, AS_BYTES]
            and set(worker['threads']) == set(THREADS) and all(v == '1' for v in worker['threads'].values()),
            'Measurement did not use the production resource caps')
    values = o['unit_seconds']
    estimate(p['benchmark']['work_units'], values)
    require(sum(sum(v)*({'split': PROBE_STEPS, 'scan': len(PROBE_HOLDS)}.get(k,1))
                for a in values.values() for k,v in a.items())
            <= 1.02*b['completion']['active_wall_seconds'], 'Measured sample timings exceed actual worker wall')
    return values


def verify_dispatch_forecast(root, b):
    p, g = b['plan'], b['grant']
    require(not g['benchmark_only'] and p['benchmark']['status'] == 'MEASURED_TARGET_HOST_FORECAST'
            and p['benchmark']['host']['hostname'] == g['host'], 'No measured production dispatch evidence')
    units = measurement(root, g['host_benchmark'], p)
    frozen = None if g['role'] == TRAIN else b['outcome']['frozen']
    require(p['benchmark']['work_units'] == workload(b['handoff'], g['role'], frozen)
            and p['benchmark']['unit_seconds'] == units and p['benchmark']['forecast_active_seconds'] ==
            estimate(p['benchmark']['work_units'], units) < g['active_seconds'], 'Measured forecast changed or exceeded grant')


def training_source(root, b):
    """Rebuild signed selection identity from the training claim, freeze, and raw map."""
    out, grant, case = b['outcome'], b['grant'], b['case']
    require(out is not None and grant['role'] == TRAIN and not grant['benchmark_only'] and grant['parent_completion'] is None
            and grant['freeze_authority'] is None and out['status'] == TRAIN_PASS and not out['arms'],
            'WITHHELD_ENGINEERING: no eligible separate training selection')
    verify_dispatch_forecast(root, b)
    src = Sources(root)
    frozen_ref = seal(root, b, f"{b['prefix']}/frozen.json")
    freeze = src.document(**to_source(frozen_ref))[0]
    require(freeze == out['frozen'] and freeze['protocol'] == PROTOCOL and freeze['local_primary_pass'] is True
            and freeze['local_retiming'] == retiming(freeze), 'Stale frozen selection')
    n = b['plan']['numerics']

    def checked_job(job, wave, kind, role):
        path = f"{b['prefix']}/jobs/{job}/"
        claim, receipt = (seal(root, b, path+f) for f in ('claim.json', 'result.json'))
        definition, result = (src.document(**to_source(r))[0] for r in (claim, receipt))
        physical = definition['physical']
        require(signature(definition) == result['run_id'] == job and result['passed'] is True
                and definition['attempt'] == dict(grant=b['completion']['grant'], handoff_sha256=case['handoff_sha256'],
                                                  matrix_payload_sha256=b['prefix'], producer_stage=TRAIN)
                and physical['target'] == kind and physical.get('role') == role and physical['waveform'] == wave
                and physical['arm'] == 'full' and physical['numerics'] == n, 'Training selection claim mismatch')
        return claim, receipt, result

    job = freeze['selection_job']
    claim, result_ref, full = checked_job(job, freeze['waveform'], 'motif', TRAIN)
    winner = min(out['motif_trials'], key=key)
    require(full['endpoint'] is None and winner['job'] == job and winner['slot_idle_delta_ns'] == freeze['slot_idle_delta_ns']
            and all(full[k] == v for k, v in winner.items() if k not in ('job', 'slot_idle_delta_ns')),
            'Training must identify its own selected full-only job without a replay endpoint')
    verify_metrics(full, freeze['waveform'], target(), range(4), 'motif', n)
    for gate, pair in zip(('CZ1', 'CZ2'), PAIRS, strict=True):
        local = freeze['local_cz'][gate]
        require(local['passed'] is True and out['cz'][gate]['winner'] == local['job'] and
                any(x['job'] == local['job'] and x['projection_pass'] for x in out['cz'][gate]['explicit']),
                'Selected local CZ was not a passing explicit finalist')
        _, _, row = checked_job(local['job'], local['waveform'], 'cz', TRAIN)
        verify_metrics(row, local['waveform'], logical_cz(4, pair), pair, 'cz', n)
    for gate in MW_NAMES:
        local = freeze['local_microwave'][gate]
        require(local['passed'] is True and out['microwave'][gate]['winner'] == local['job'], 'Selected microwave is not a passing winner')
        checked_job(local['job'], local['waveform'], 'mw', None)
    selection = dict(campaign=REGISTRATION, matrix=case['matrix_artifact'], matrix_payload_sha256=b['prefix'],
                     handoff_sha256=case['handoff_sha256'], training_completion=b['pin'], training_grant=b['completion']['grant'],
                     training_plan_sha256=grant['plan_sha256'], frozen=frozen_ref, selection_job=job,
                     selection_claim=claim, selection_result=result_ref, waveform_sha256=freeze['waveform_sha256'],
                     frames_sha256=signature(freeze['frames']), local_retiming_sha256=signature(freeze['local_retiming']))
    validate(root, 'selection', selection)
    return dict(selection=selection, frozen=freeze, training_full=full)


def authorize(root, parent, authority_pin, role, case):
    """External coordinator pin, never manufactured from a candidate's status."""
    src = Sources(root)
    auth, pin = src.document(**to_source(authority_pin))
    validate(root, 'authority', auth)
    require(auth['reviewer'].strip() and pin['path'] not in (auth['selection'][k]['path'] for k in
            ('training_completion', 'training_grant', 'frozen', 'selection_claim', 'selection_result')),
            'Freeze authority must be an independent artifact')
    if role == PRIMARY:
        require(parent == auth['selection']['training_completion'], 'Primary does not cite the reviewed training completion')
        inp = training_source(root, bundle(root, parent))
    else:
        primary = bundle(root, parent)
        require(primary['grant']['role'] == PRIMARY and primary['grant']['freeze_authority'] == pin
                and primary['outcome'] is not None and primary['outcome']['status'] == PRIMARY_PASS,
                'WITHHELD_ENGINEERING: no passing independent primary parent')
        inp = authorize(root, primary['grant']['parent_completion'], pin, PRIMARY, case)
        inp['primary_jobs'] = replay_readback(root, primary, inp)
    require(auth['selection'] == inp['selection'] and case['handoff_sha256'] == inp['selection']['handoff_sha256']
            and case['matrix_artifact'] == inp['selection']['matrix'] and
            case['matrix_payload_sha256'] == inp['selection']['matrix_payload_sha256'],
            'Stale authority binding: matrix, controls, or source jobs differ')
    return dict(inp, authority=pin)


def replay_readback(root, b, source):
    out = b['outcome']
    wave, role = source['frozen']['waveform'], b['grant']['role']
    require(out['frozen'] == source['frozen'] and out['selection'] == source['selection']
            and out['freeze_authority'] == source['authority'] and set(out['arms']) == set(ARMS), 'Replay does not implement reviewed freeze')
    verify_dispatch_forecast(root, b)

    def job(arm, controls, row):
        require(not b['grant']['benchmark_only'] and b['plan']['numerics'] == numerics(role), 'Unqualified replay grid')
        result = verify_terminal(root, b, arm, role, controls, row)
        verify_metrics(result, controls, target(), range(4), 'motif', b['plan']['numerics'])
        require(result['numerics'] == b['plan']['numerics'], 'Executed numerics differ')
        return result

    terminal = {arm: job(arm, wave, out['arms'][arm]) for arm in ARMS}
    require(len({r['job'] for r in terminal.values()} | {source['selection']['selection_job']}) == 3,
            'Selection or arm job reused for an independent endpoint')
    ProductionSearch.check_pair(terminal)
    basis = terminal['full']['embedding']['prepared_columns_sha256']
    if role == PRIMARY:
        training = source['training_full']
        require(training['numerics'] == terminal['full']['numerics'] and basis == training['embedding']['prepared_columns_sha256'],
                'Independent primary changed the registered training numerics or preparation')
        move = movement(training, terminal['full'])
        require(move == out['selection_reproduction'] and (out['status'] != PRIMARY_PASS or move['passed']),
                'Primary does not reproduce the frozen selection')
    else:
        moves = {arm: movement(source['primary_jobs'][arm], row) for arm, row in terminal.items()}
        require(moves == out['movement'] and (out['status'] != ROLE_PASS or all(x['passed'] for x in moves.values())),
                'Refinement movement differs from its parent')
    for gate in ('CZ1', 'CZ2'):
        _, arrays = slot_readback(root, b, source, gate)
        require(columns_sha256(arrays['embedding']) == basis, 'Local CZ has different full-derived preparation/readout')
    if out['status'] in (PRIMARY_PASS, ROLE_PASS):
        require(all(x['passed'] for x in (*terminal.values(), *out['cz'].values(), *out['microwave'].values())),
                'Replay marked passing with failed engineering gates')
    return terminal


def verify_terminal(root, b, arm, role, wave, row):
    src = Sources(root)
    job = row['job']
    prefix = f"{b['prefix']}/jobs/{job}/"
    endpoint = seal(root, b, prefix+'endpoint.json') if prefix+'endpoint.json' in b['completion']['files'] else None
    require(endpoint is not None and endpoint == row['endpoint'], 'Endpoint is not from the registered job directory')
    definition, raw_result, ep = (src.document(**to_source(seal(root, b, prefix+name)))[0] for name in
                                  ('claim.json', 'result.json', 'endpoint.json'))
    binder = dict(grant=b['completion']['grant'], matrix_payload_sha256=b['prefix'], handoff_sha256=b['case']['handoff_sha256'])
    physical, frames = definition['physical'], binding_frames(wave)
    basis = row['embedding']['prepared_columns_sha256']
    expected = terminal_binding(physical, frames, binder, job, basis)
    validate(root, 'endpoint_binding', ep['binding'])
    require(signature(definition) == job == raw_result['run_id'] and definition['attempt'] == binder
            and physical == dict(operation='chronological_columns', arm=arm, role=role, target='motif', active=list(range(4)),
                                 numerics=numerics(role), charge_cutoff=CUTOFF, embedding_policy=EMBEDDING_POLICY, waveform=wave)
            and all(raw_result[k] == v for k, v in row.items() if k != 'job')
            and ep == dict(kind=KINDS['endpoint'], binding=expected, binding_sha256=signature(expected), frames=frames,
                           terminal_order=list(TERMINALS), state_coordinates='ISOLATED_IDLE_MODE_PRODUCT_ORDER',
                           endpoint=seal(root, b, prefix+'endpoint.npz'),
                           endpoint_columns_sha256=row['embedding']['endpoint_columns_sha256']), 'Terminal job binding differs')
    blob = (root/ep['endpoint']['path']).read_bytes()
    require(sha256(blob).hexdigest() == ep['endpoint']['sha256'], 'Terminal NPZ byte mismatch')
    with np.load(io.BytesIO(blob), allow_pickle=False) as z:
        require(set(z.files) == SLOT_ARRAYS-{'start_ns'} and len(z.files) == len(SLOT_ARRAYS)-1, 'Unexpected terminal NPZ arrays')
        V, W, token = z['embedding'], z['states'], z['binding_sha256']
        require(V.shape == W.shape == (expected['levels']**4, 16) and V.dtype == W.dtype == np.complex128
                and columns_sha256(V) == basis == row['embedding']['projected_onto_columns_sha256']
                and columns_sha256(W) == ep['endpoint_columns_sha256'] and token.shape == () and token.dtype.kind == 'U'
                and token.item() == ep['binding_sha256'] and np.array_equal(z['bits'], BITS)
                and np.array_equal(z['target'], target()) and z['endpoint_ns'].shape == ()
                and z['endpoint_ns'].item() == wave['end_ns'], 'Terminal NPZ contents differ')
        check_columns(V)
        check_columns(W)
        raw = V.conj().T @ W
        for k, m in [('raw_map', raw), *((f'{f}_map', readout(raw, wave, s)) for f, s in frames.items())]:
            require(z[k].shape == (16, 16) and np.linalg.norm(z[k]-m, 2) <= 1e-12, f'{k}: terminal readback differs')
        require(np.linalg.norm(unpack_map(raw_result['map'])-z['native_map'], 2) <= 1e-12 and
                np.linalg.norm(unpack_map(raw_result['raw_map'])-raw, 2) <= 1e-12, 'Terminal raw result map differs')
    return dict(raw_result, job=job)


def slot_readback(root, b, source, gate):
    src, out, c, role = Sources(root), b['outcome'], b['completion'], b['grant']['role']
    local, p = out['cz'][gate], b['plan']['numerics']
    local_src = seal(root, b, f"{b['prefix']}/certificate-{gate}.json")
    prefix = f"{b['prefix']}/jobs/{local['job']}/"
    expected = dict(kind=CERTIFICATE, role=role, gate=gate, passed=local['passed'], grant=c['grant'],
                    freeze_authority=source['authority'], frozen=source['selection']['frozen'],
                    retiming_sha256=signature(out['frozen']['local_retiming'][gate]), local_job=local['job'],
                    local_claim=seal(root, b, prefix+'claim.json'), local_result=seal(root, b, prefix+'result.json'),
                    local_endpoint=seal(root, b, prefix+'slot-endpoint.npz'))
    report = src.document(**to_source(local_src))[0]
    validate(root, 'certificate', report)
    require(report == expected and out['local_certificates'][gate] == local_src and local['endpoint'] == expected['local_endpoint'],
            f'{gate}: stale local certificate or retiming evidence')
    require(local['job'] != out['frozen']['local_cz'][gate]['job'], 'Training local CZ reused')
    definition, result = (src.document(**to_source(report[k]))[0] for k in ('local_claim', 'local_result'))
    claim = slot_claim(source, gate, role, p)
    require(signature(definition) == result['run_id'] == local['job'] and definition['physical'] == claim
            and definition['attempt'] == dict(grant=c['grant'], matrix_payload_sha256=b['prefix'],
                                              handoff_sha256=b['case']['handoff_sha256'])
            and all(result[k] == v for k, v in local.items() if k != 'job'), 'Retimed local executed job differs')
    segment = claim['segment']
    verify_trace(result, claim['waveform'], p, accumulated=segment['frames']['native']['offsets_in_rad'])
    path = root / src.artifact(report['local_endpoint'])['path']
    blob = path.read_bytes()
    require(sha256(blob).hexdigest() == report['local_endpoint']['sha256'], 'Retimed local NPZ bytes changed')
    with np.load(io.BytesIO(blob), allow_pickle=False) as z:
        require(set(z.files) == SLOT_ARRAYS and len(z.files) == len(SLOT_ARRAYS), 'Retimed local NPZ array names differ')
        arrays = {k: z[k] for k in z.files}
    V, W = arrays['embedding'], arrays['states']
    ideal = logical_cz(4, segment['active'])
    token = arrays['binding_sha256']
    require(V.shape == W.shape == (p['levels']**4, 16) and V.dtype == W.dtype == np.complex128
            and token.shape == () and token.dtype.kind == 'U' and token.item() == local['job']
            and np.array_equal(arrays['bits'], BITS) and np.array_equal(arrays['target'], ideal)
            and all(arrays[k].shape == () and arrays[k].item() == segment[k] for k in ('start_ns', 'endpoint_ns'))
            and columns_sha256(V) == local['embedding']['prepared_columns_sha256'] == local['embedding']['projected_onto_columns_sha256']
            and columns_sha256(W) == local['embedding']['endpoint_columns_sha256'], 'Retimed local NPZ claim mismatch')
    check_columns(V)
    check_columns(W)
    raw = V.conj().T @ W
    for k, m in [('raw_map', raw), *((f'{f}_map', slot_map(raw, segment, f)) for f in ('native', 'common'))]:
        require(arrays[k].shape == (16, 16) and np.linalg.norm(arrays[k]-m, 2) <= 1e-12, f'{gate}: stale {k}')
    native = arrays['native_map']
    checks = compound_metrics(native, ideal, segment['active'], 'cz', max(r['isometry_defect'] for r in result['intervals']))
    require(checks['checks'] == result['checks'] and checks['passed'] == result['passed']
            and np.linalg.norm(unpack_map(result['map'])-native, 2) <= 1e-12 and
            np.linalg.norm(unpack_map(result['raw_map'])-raw, 2) <= 1e-12, f'{gate}: stale retimed local gate result')
    return result, arrays


def export(root, pin):
    doc = Sources(root).document(**to_source(pin))[0]
    result = dict(kind=EXPORT, completion=pin, freeze_authority=None, selection=None, roles={}, stop=None)
    if doc['kind'] == KINDS['completion']:
        c, outcomes, p = read_completion(root, pin)
        cases = []
        for o in outcomes:
            diagnostic = dict(matrix_payload_sha256=o['matrix_payload_sha256'], status=o['status'], arms={})
            if o['arms']:
                freeze = o['frozen']
                placement = retiming(freeze)
                diagnostic['retiming_sha256'] = signature(placement)
                diagnostic['fall_ns'] = {k: v['motif_fall']['at_ns'] for k, v in placement.items()}
                attempt = (root/pin['path']).parent
                src = Sources(root)
                for arm, r in o['arms'].items():
                    path = (root / r['endpoint']['path']).with_name('result.json')
                    row = src.document(path, c['files'][path.relative_to(attempt).as_posix()])[0]
                    verify_trace(row, freeze['waveform'], r['numerics'])
                    diagnostic['arms'][arm] = {m: r['metrics'][m] for m in
                        ('average_target_overlap', 'average_final_leakage', 'worst_final_leakage')}
            cases.append(diagnostic)
        result.update(status='WITHHELD_HISTORICAL_RECEIPT', stop=dict(profile=p['profile'], status=c['status'], cases=cases))
    else:
        b = bundle(root, pin)
        o, role = b['outcome'], b['grant']['role']
        disposition = o['status'] if o else b['completion']['status']
        if role == TRAIN and disposition == TRAIN_PASS:
            result.update(status='REVIEW_REQUIRED_SELECTION', selection=training_source(root, b)['selection'])
        else:
            if role != TRAIN and o and o['arms']:
                inp = authorize(root, b['grant']['parent_completion'], b['grant']['freeze_authority'], role, b['case'])
                replay_readback(root, b, inp)
                result.update(selection=inp['selection'], freeze_authority=inp['authority'])
            if role != TRAIN and disposition == (PRIMARY_PASS if role == PRIMARY else ROLE_PASS):
                result.update(status='VERIFIED_REPLAY_EVIDENCE', roles={role: dict(completion=pin, grant=b['completion']['grant'],
                    arms={a: r['endpoint'] for a, r in o['arms'].items()}, local_cz=o['local_certificates'])})
            else:
                result.update(status='WITHHELD_ENGINEERING', stop=dict(role=role, status=disposition))
    validate(root, 'export', result)
    return result


def normalize_local(root, pin, registration, label):
    """Copy verified at-slot arrays to Agent 8's transport ABI; preserve originals."""
    require(isinstance(label, str) and re.fullmatch('[a-z0-9][a-z0-9-]{0,70}', label), 'Invalid local export label')
    b = bundle(root, pin)
    o, g = b['outcome'], b['grant']
    role = g['role']
    require(role != TRAIN and o is not None and o['status'] == (PRIMARY_PASS if role == PRIMARY else ROLE_PASS),
            'WITHHELD_ENGINEERING: local exports require a passing frozen replay role')
    source = authorize(root, g['parent_completion'], g['freeze_authority'], role, b['case'])
    replay_readback(root, b, source)
    src = Sources(root)
    spec, registration = src.document(**to_source(registration))
    select, freeze = source['selection'], source['frozen']
    n = dict(b['plan']['numerics'], charge_cutoff=CUTOFF)
    require(spec['schema'] == 'BB8_V_RISK_FROZEN_REGISTRATION_V2' and spec['campaign'] == REGISTRATION
            and spec['disposition'] == 'FULL_ONLY_SELECTION_FROZEN_BEFORE_INDEPENDENT_ROLES' and spec['family'] == 'B'
            and spec['matrix'] == select['matrix'] and spec['roles'][role] == n and spec['selection'] == select['frozen']
            and spec['selection_completion'] == select['training_completion'] and spec['freeze_authority'] == source['authority']
            and spec['independent_primary_grant'] == (b['completion']['grant'] if role == PRIMARY else
                                                     bundle(root, g['parent_completion'])['completion']['grant']),
            'Stale local export registration, parent, or matrix')
    wave = src.document(**to_source(spec['waveform']))[0]
    frames = {k: src.document(**to_source(spec['frames'][k]))[0] for k in ('native', 'common')}
    require(wave == freeze['waveform'] and frames == freeze['frames'], 'Stale local export waveform/frame')
    vref = src.artifact(spec['embeddings'][str(n['levels'])]['embedding'])
    prep = src.artifact(spec['preparation'])
    blob = (root/vref['path']).read_bytes()
    require(sha256(blob).hexdigest() == vref['sha256'], 'Registered embedding bytes changed')
    with np.load(io.BytesIO(blob), allow_pickle=False) as z:
        require(z.files == ['embedding'], 'Expected independently registered shared embedding')
        V = z['embedding']
    base = dict(registration_sha256=registration['sha256'], role=role, numerics=n,
                matrix_sha256=spec['matrix']['sha256'], waveform_sha256=spec['waveform']['sha256'],
                preparation_sha256=prep['sha256'], native_frame_sha256=spec['frames']['native']['sha256'],
                common_frame_sha256=spec['frames']['common']['sha256'], embedding_sha256=vref['sha256'],
                arm='full', hamiltonian='all_six_interactions')
    rows = {}
    for gate in ('CZ1', 'CZ2'):
        result, arrays = slot_readback(root, b, source, gate)
        require(result['passed'] and columns_sha256(arrays['embedding']) == columns_sha256(V) and
                arrays['embedding'].shape == V.shape and arrays['embedding'].dtype == V.dtype,
                f'{gate}: registered embedding or producer result differs')
        rows[gate] = (result, arrays)

    dest = root/'results/bb8_production_calibration_exports'/label
    require(dest.resolve() == dest, 'Local export directory must not use symlinks')
    dest.mkdir(parents=True, exist_ok=False)
    normalized = {}
    for gate, (result, arrays) in rows.items():
        link = freeze['local_retiming'][gate]
        segment = link['segment']
        binding = dict(base, gate=gate, local_waveform_sha256=link['local_waveform_sha256'],
                       retimed_segment_sha256=signature(segment))
        claim = dict(schema='BB8_V_RETIMED_LOCAL_CZ_CLAIM_V1', stage='independent-retimed-local-cz',
                     initialization='SHARED_FULL_IDLE_COLUMNS_AT_RETIMED_START', binding=binding, segment=segment)
        claim_path, npz_path, res_path, receipt_path = (dest/f'{gate}-{name}' for name in
                                                         ('claim.json', 'raw.npz', 'result.json', 'receipt.json'))
        immutable_json(claim_path, claim)
        run = signature(claim)
        bound = dict(binding, run_id=run)
        _npz(npz_path, **dict(arrays, binding_sha256=np.asarray(signature(bound))))
        raw_ref = ref(root, npz_path)
        immutable_json(res_path, dict(schema='BB8_V_RETIMED_LOCAL_CZ_RESULT_V1', status='COMPLETE', claim=ref(root, claim_path),
                                      raw_endpoint=raw_ref, run_id=run, intervals=result['intervals']))
        immutable_json(receipt_path, dict(status='PASS_INDEPENDENT_FULL_H_RETIMED_CZ', binding=bound,
                                         raw_endpoint=raw_ref, native_source=ref(root, res_path)))
        normalized[gate] = ref(root, receipt_path)
    manifest = dict(kind=LOCAL_EXPORT, status='VERIFIED_FORMAT_ADAPTER_ONLY', registration=registration,
                    completion=pin, role=role, source_certificates=o['local_certificates'], local_cz=normalized)
    validate(root, 'local_export', manifest)
    immutable_json(dest/'export.json', manifest)
    return dict(manifest, export=ref(root, dest/'export.json'))


def read_grant(root, pin):
    g, anchor = Sources(root).document(**to_source(pin))
    validate(root, 'grant', g)
    require(g['host'] == socket.gethostname() and g['campaign_registration'] == REGISTRATION, 'Wrong dispatch host or campaign')
    p, h = plan(root, g['inputs'], g['role'], g['parent_completion'], g['freeze_authority'], enforce_bindings=True,
                benchmark_only=g['benchmark_only'], host_benchmark=g['host_benchmark'])
    require(g['plan_sha256'] == signature(p) and g['producer_sources'] == p['producer_sources'], 'Stale source/plan')
    forecast = p['benchmark']['forecast_active_seconds']
    require((g['benchmark_only'] and g['active_seconds'] <= 240) or
            (forecast is not None and forecast < g['active_seconds']), 'BLOCKED_MEASURED_FORECAST: missing measurement or grant too small')
    directory = root / BASE / g['attempt']
    require(directory.resolve() == directory, 'Bad attempt directory')
    return g, anchor, directory, p, h[0]


def work(root, g, anchor, d, p, h, started):
    immutable_json(d / 'worker-claim.json', dict(grant=anchor, pid=os.getpid()))
    require(resource.getrlimit(resource.RLIMIT_AS) == (AS_BYTES, AS_BYTES) and all(os.environ[k] == '1' for k in THREADS)
            and len(list(Path('/proc/self/task').iterdir())) == 1, 'Worker resource guard failed')
    role, case = p['role'], p['cases'][0]
    matrix = case['matrix_payload_sha256']
    directory = d / matrix
    directory.mkdir(exist_ok=False)
    immutable_json(directory / 'handoff.json', h.document())
    # Keep the original endpoint claim ABI. Only training needs the extra
    # scope stamp: it has no endpoint reader or risk role.
    binding = dict(grant=anchor, handoff_sha256=h.sha256, matrix_payload_sha256=matrix)
    if role == TRAIN:
        binding['producer_stage'] = TRAIN
    ledger = ReplayLedger(root, directory, binding)
    forecasts = p['benchmark'].get('unit_seconds', {})
    budget = MeasuredBudget(started+g['active_seconds']-3, measured=bool(forecasts))
    for unit in UNITS:
        if forecasts:
            budget.observed[unit, p['numerics']['levels']] = max(max(row[unit]) for row in forecasts.values())
    engine = FrozenSearch(h, ledger, PROFILE, budget, (lambda *_: None) if role == TRAIN else ledger.endpoint)
    out = dict(protocol=PROTOCOL, family=FAMILY, archive=None, role=role, matrix_payload_sha256=matrix,
               status='RUNNING', microwave={}, cz={}, motif_trials=[], arms={})
    try:
        if g['benchmark_only']:
            engine.stage = 'target_host_benchmark'
            out.update(status='HOST_BENCHMARK_MEASURED', measurement_host=host(),
                       unit_seconds=measure(engine, role, budget, p['benchmark']['work_units']))
        elif role == TRAIN:
            engine.train(out)
        else:
            parent = authorize(root, g['parent_completion'], g['freeze_authority'], role, case)
            engine.replay(out, parent, role)
    except (StageStop, BudgetStop, ArithmeticError, MemoryError) as exc:
        tag = (exc.code if isinstance(exc, StageStop) else 'STOPPED_BUDGET_FORECAST' if isinstance(exc, BudgetStop)
               else 'STOPPED_ADDRESS_SPACE' if isinstance(exc, MemoryError) else 'STOPPED_NUMERICAL_GUARD')
        out.update(status=tag, stop=dict(stage=engine.stage, detail=str(exc)))
    immutable_json(directory / 'outcome.json', out)
    immutable_json(d / 'worker-result.json', dict(resource_limits_bytes=list(resource.getrlimit(resource.RLIMIT_AS)),
        threads={k: os.environ[k] for k in THREADS}, process_threads=len(list(Path('/proc/self/task').iterdir())),
        peak_rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, active_seconds=time.monotonic()-started))
