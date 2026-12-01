"""Campaign V grant, immutable job registry, and authenticated endpoint readback."""

from dataclasses import asdict
from hashlib import sha256
import io
import os
from pathlib import Path
import resource
import socket
import time

import numpy as np
from jsonschema import Draft202012Validator

from .bb8_cz_composition import BITS, target
from .bb8_cz_workflow import Sources
from .bb8_general_calibration import AS_BYTES, CUTOFF, GATES, MW_NAMES, PAIRS, THREADS, intake
from .bb8_general_calibration_engine import BudgetStop, WallBudget, columns_sha256, unpack_map
from .bb8_production_calibration_engine import (ARCHIVE_CONTINUATION, ARMS, FAMILY, PHASE_POLICY, PROFILES, ROLES, ProductionSearch,
                                                StageStop, binding_frames, check_columns, readout)
from .dynamics import logical_cz
from .geometry_risk_pipeline import atomic_new, immutable_json, load, require, sha, signature


CAMPAIGN = Path('docs/experiments/BB8_2026-11-24_production-closure')
PREVIOUS = Path('docs/experiments/BB8_2026-11-24_joint-chronology')
REGISTRATION = dict(path=str(CAMPAIGN / 'registration.json'), sha256='007b005f421a031a7a533271c5750ba1f99206ddd7af555ca696e74081720499')
IV_SEAL = dict(path=str(PREVIOUS / 'EXPORT_MANIFEST.json'), sha256='060cd1b9d51c734010c88721c90e4b1f7bf8e36c6334c1abb5ef569c9a8edfb9')
BENCHMARK = dict(path=str(PREVIOUS / 'generalized/shared-native-proof-result.json'),
                 sha256='a336b0b9d7b265e29ae2c6b33b6010f123aa7aeb90928148cef99534a3e763bb')
BASE = Path('results/bb8_production_calibration')
SCHEMAS = {k: f'configs/bb8_production_{k}.schema.json' for k in ('grant', 'endpoint')}
PRODUCER = ('scripts/run_bb8_production_calibration.py', 'src/qldpc_study/bb8_production_calibration.py',
            'src/qldpc_study/bb8_production_calibration_engine.py', *SCHEMAS.values())
KINDS = dict(grant='bb8-v-production-calibration-grant-v1', endpoint='bb8-v-production-endpoint-v1',
             completion='bb8-v-production-producer-completion-v1')
ENDPOINT_KEYS = {'states', 'embedding', 'bits', 'endpoint_ns', 'raw_map', 'native_map', 'common_map', 'target', 'binding_sha256'}
INITIAL_ARCHIVE = dict(path=str(BASE / 'agent7-two-plateau-archive-demo/completion.json'),
                       sha256='497ca9feb10a61c2281d518de238486810d45c6d27876a303c45af607d64155c')


def schema(root, kind, doc):
    Draft202012Validator(load(root / SCHEMAS[kind])).validate(doc)


def ref(root, path):
    return dict(path=path.relative_to(root).as_posix(), sha256=sha(path))


def upstream(root):
    src = Sources(root)
    reg = src.document(**to_source(REGISTRATION))[0]
    iv = src.document(**to_source(IV_SEAL))[0]['files']
    for name in ('bb8_general_calibration', 'bb8_general_calibration_engine', 'bb8_joint_composite'):
        path = f'src/qldpc_study/{name}.py'
        src.file(path, iv[path])
    bench = src.document(**to_source(BENCHMARK))[0]
    return src, reg, bench


def to_source(artifact):
    return dict(name=artifact['path'], expected=artifact['sha256'])


def make_plan(root, inputs, profile, role='primary', *, enforce_bindings=False, parent=None):
    src, reg, bench = upstream(root)
    producer_sources = {k: src.file(k)['sha256'] for k in PRODUCER}
    continuation = profile == 'archive-demo' and parent == INITIAL_ARCHIVE
    p = ARCHIVE_CONTINUATION if continuation else PROFILES[profile]
    bound, handoffs = [], []
    for row in inputs:
        h = intake(root, **{k: v for k, v in row.items() if k != 'matrix_payload_sha256'})
        em = h.document()['em']
        raw = em['canonical'] or em['raw_result']
        if 'archive' in row:
            require(raw['sha256'] == reg['matrix_hashes'][row['archive']], 'Campaign V archive pin differs')
        elif enforce_bindings:
            require(row['matrix'] == raw['path'], 'Grant requires a canonical matrix path')
        matrix = {**row, 'matrix_payload_sha256': em['matrix_payload_sha256']}
        if 'matrix' in row:
            matrix['matrix'] = raw['path']
        require(not enforce_bindings or row == matrix, 'Grant matrix payload differs')
        bound.append(dict(**matrix, handoff_sha256=h.sha256, matrix_artifact=raw))
        handoffs.append(h)
    require(len({x['matrix_payload_sha256'] for x in bound}) == len(bound), 'Repeated matrix in batch')
    n = p.numerics(role)
    cold = 0.
    for h in handoffs:
        template = h.document()['template']
        iq = sum(pulse['duration_ns'] for pulse in template['microwave'])
        if role == ROLES[0]:
            drive_ns = iq*((0 if continuation else len(p.carrier_offsets_MHz)/2) + 1 + len(p.slot_idle_deltas_ns))
            units = len(p.fractions)+len(p.direct_hold_grid_ns[0])+2+p.finalists_per_recipe
            edge_ns = sum(sum(r.edges_ns) for r in p.recipes)*units*2
        else:
            drive_ns, edge_ns = 2.5*iq, 8*sum(max(r.edges_ns[i] for r in p.recipes) for i in range(3))
        cold += 1.5*.0015*(n.levels/4)**4*(drive_ns+edge_ns+2*edge_ns/n.levels)/n.dt_ns
        cold += 12*(n.levels/4)**8
    plan = dict(kind='bb8-v-production-calibration-plan-v1', family=FAMILY, campaign_registration=REGISTRATION,
                profile=profile, cases=bound, role=role, numerics=asdict(n), controls=asdict(p), parent_completion=parent,
                gates=GATES, phase_policy=PHASE_POLICY, producer_sources=producer_sources, charge_cutoff=CUTOFF,
                benchmark=dict(source=BENCHMARK, historical_active_seconds=bench['active_wall_seconds_total'],
                               use='Prior same-kernel archival timing only; no historical propagation is repeated',
                               host=socket.gethostname(), modeled_cold_active_seconds_rounded_up=int(cold)+1),
                stopping=['budget forecast before numerical work units; hard subprocess wall', 'no viable explicit finalist',
                          'isometry or stationary certificate failure', 'failed primary or independent engineering gates withhold qualification'],
                resource_caps=dict(workers=1, numeric_threads=1, address_space_bytes=AS_BYTES))
    return plan, handoffs


def read_grant(root, path, digest):
    src = Sources(root)
    grant, anchor = src.document(path, digest)
    schema(root, 'grant', grant)
    require(grant['host'] == socket.gethostname() and grant['campaign_registration'] == REGISTRATION,
            'Grant host/campaign differs')
    archive_batch = grant['profile'] == 'archive-demo'
    parent = grant['parent_completion']
    if archive_batch:
        require(grant['role'] == ROLES[0] and grant['active_seconds'] <= 260 and
                grant['slot'] == 'agent7-initial' and parent in (None, INITIAL_ARCHIVE) and
                [x.get('archive') for x in grant['inputs']] == ['h2_p3', 'h12_p3'], 'Invalid archive batch or continuation')
    else:
        require(len(grant['inputs']) == 1 and 'matrix' in grant['inputs'][0] and grant['slot'] == 'coordinated-followup',
                'Prospective profile needs a genuine E9S input and a coordinated slot')
        require((grant['role'] == ROLES[0]) == (parent is None), 'Independent roles need a frozen parent')
    plan, handoffs = make_plan(root, grant['inputs'], grant['profile'], grant['role'], enforce_bindings=True, parent=parent)
    require(signature(plan) == grant['plan_sha256'] and grant['producer_sources'] == plan['producer_sources'],
            'Plan or producer bytes differ from dispatch grant')
    require(plan['benchmark']['modeled_cold_active_seconds_rounded_up'] < grant['active_seconds'],
            'Registered forecast does not fit the allocation')
    attempt = root / BASE / grant['attempt']
    require(attempt.resolve() == attempt, 'Invalid attempt directory')
    return grant, anchor, attempt, plan, handoffs


class ProductionLedger:
    def __init__(self, root, path, binding):
        self.root, self.path, self.binding = root, path, binding

    def definition(self, physical):
        definition = dict(attempt=self.binding, physical=physical)
        run_id = signature(definition)
        return definition, run_id, self.path / 'jobs' / run_id

    def evaluate(self, physical, run):
        definition, run_id, d = self.definition(physical)
        # A duplicate propagation is a programming/registration error. All reuse is
        # explicit (selection -> freeze uses its original raw full-arm job).
        d.mkdir(parents=True, exist_ok=False)
        immutable_json(d / 'claim.json', definition)
        result = run()
        immutable_json(d / 'result.json', dict(run_id=run_id, **result))
        return dict(job=run_id, **result)

    def event(self, name, value):
        immutable_json(self.path / (name + '.json'), value)

    def endpoint(self, physical, frames, arrays):
        _, run_id, d = self.definition(physical)
        prep = columns_sha256(arrays['embedding'])
        binding = dict(registration_sha256=self.binding['grant']['sha256'], role=physical['role'], arm=physical['arm'],
                       run_id=run_id, matrix_payload_sha256=self.binding['matrix_payload_sha256'],
                       waveform_sha256=signature(physical['waveform']), native_frame_sha256=signature(frames['native']),
                       common_frame_sha256=signature(frames['common']), preparation_sha256=prep,
                       embedding_sha256=prep, charge_cutoff=physical['charge_cutoff'], **physical['numerics'])
        digest = signature(binding)
        path = d / 'endpoint.npz'
        buffer = io.BytesIO()
        np.savez(buffer, **arrays, binding_sha256=np.asarray(digest))
        atomic_new(path, buffer.getvalue())
        record = dict(kind=KINDS['endpoint'], binding=binding, binding_sha256=digest, frames=frames,
                      terminal_order=['X0', 'D4', 'X1', 'D5'],
                      state_coordinates='ISOLATED_IDLE_MODE_PRODUCT_ORDER',
                      endpoint=ref(self.root, path), endpoint_columns_sha256=columns_sha256(arrays['states']))
        schema(self.root, 'endpoint', record)
        immutable_json(d / 'endpoint.json', record)
        return ref(self.root, d / 'endpoint.json')


def inventory(attempt):
    files = {}
    for path in sorted(attempt.rglob('*')):
        require(not path.is_symlink(), 'Symlink in immutable attempt')
        if path.is_file() and path != attempt / 'completion.json':
            files[path.relative_to(attempt).as_posix()] = sha(path)
    return files


def _covered(root, attempt, files, source):
    p = root / source['path']
    require(p.resolve() == p and p.is_relative_to(attempt) and
            files.get(p.relative_to(attempt).as_posix()) == source['sha256'], 'Unsealed job artifact')
    return p


def verify_endpoint(root, attempt, files, arm, role, wave, row, case, launch_grant, *, local_pair=None):
    record_path = _covered(root, attempt, files, row['endpoint'])
    record = Sources(root).document(**to_source(row['endpoint']))[0]
    schema(root, 'endpoint', record)
    b, frames = record['binding'], binding_frames(wave)
    definition_path = record_path.with_name('claim.json')
    result_path = record_path.with_name('result.json')
    require(record_path == attempt / case['matrix_payload_sha256'] / 'jobs' / row['job'] / 'endpoint.json',
            'Endpoint is not from the registered job directory')
    signed = [Sources(root).document(path, files[path.relative_to(attempt).as_posix()])[0]
              for path in (definition_path, result_path)]
    definition, result = signed
    physical = definition['physical']
    kind, active = ('motif', list(range(4))) if local_pair is None else ('cz', list(local_pair))
    ideal = target() if local_pair is None else logical_cz(4, local_pair)
    require(signature(definition) == b['run_id'] == row['job'] == result['run_id']
            and definition['attempt'] == dict(grant=launch_grant, handoff_sha256=case['handoff_sha256'],
                                              matrix_payload_sha256=case['matrix_payload_sha256'])
            and record['frames'] == frames and record['binding_sha256'] == signature(b)
            and b == dict(registration_sha256=launch_grant['sha256'], role=role, arm=arm, run_id=row['job'],
                          matrix_payload_sha256=case['matrix_payload_sha256'], waveform_sha256=signature(wave),
                          native_frame_sha256=signature(frames['native']), common_frame_sha256=signature(frames['common']),
                          preparation_sha256=row['embedding']['prepared_columns_sha256'],
                          embedding_sha256=row['embedding']['projected_onto_columns_sha256'], charge_cutoff=CUTOFF,
                          **row['numerics'])
            and physical['waveform'] == wave and physical['numerics'] == row['numerics']
            and physical['arm'] == arm and physical['role'] == role and physical['target'] == kind
            and physical['active'] == active and physical['operation'] == 'chronological_columns'
            and all(result[k] == v for k, v in row.items() if k != 'job'), 'Inconsistent endpoint job binding')
    endpoint = _covered(root, attempt, files, record['endpoint'])
    raw_bytes = endpoint.read_bytes()
    require(sha256(raw_bytes).hexdigest() == record['endpoint']['sha256'], 'Endpoint bytes changed during read')
    with np.load(io.BytesIO(raw_bytes), allow_pickle=False) as z:
        require(set(z.files) == ENDPOINT_KEYS and len(z.files) == len(ENDPOINT_KEYS), 'Unexpected endpoint arrays')
        V, W = z['embedding'], z['states']
        require(V.shape == W.shape == (b['levels']**4, 16) and V.dtype == W.dtype == np.complex128
                and np.array_equal(z['bits'], BITS) and np.array_equal(z['target'], ideal)
                and z['endpoint_ns'].shape == () and z['endpoint_ns'].item() == wave['end_ns']
                and z['binding_sha256'].shape == () and z['binding_sha256'].item() == record['binding_sha256']
                and columns_sha256(V) == b['preparation_sha256'] == b['embedding_sha256']
                and columns_sha256(W) == record['endpoint_columns_sha256'] == row['embedding']['endpoint_columns_sha256'],
                'Raw endpoint arrays disagree with job binding')
        check_columns(V)
        check_columns(W)
        raw = V.conj().T @ W
        for name, arr in [('raw_map', raw), *((f'{k}_map', readout(raw, wave, f)) for k, f in frames.items())]:
            require(z[name].shape == (16, 16) and np.linalg.norm(z[name]-arr, 2) <= 1e-12, f'Invalid {name} readback')
        require(np.linalg.norm(unpack_map(result['map'])-z['native_map'], 2) <= 1e-12, 'Job/endpoint map disagreement')
    return dict(result, job=row['job'])


def read_completion(root, source):
    completion, anchor = Sources(root).document(**to_source(source))
    attempt = (root / anchor['path']).parent
    require(completion['kind'] == KINDS['completion'] and attempt.parent == root / BASE and
            (attempt / 'completion.json').relative_to(root).as_posix() == anchor['path'], 'Invalid completion path')
    files = completion['files']
    require(files == inventory(attempt), 'Immutable payload inventory differs')
    grant = completion['grant']
    src = Sources(root)
    registered = src.document(**to_source(grant))[0]
    launch, _ = src.document(attempt / 'launch.json', files['launch.json'])
    require(registered['attempt'] == attempt.name and launch['grant'] == grant and
            launch['plan_sha256'] == registered['plan_sha256'] == signature(launch['plan']) and
            registered['campaign_registration'] == REGISTRATION and
            registered['active_seconds'] == completion['ceiling_active_seconds'], 'Launch binding mismatch')
    src.artifact(REGISTRATION)
    outcomes = []
    for case in launch['plan']['cases']:
        prefix = case['matrix_payload_sha256']
        if f'{prefix}/outcome.json' not in files:
            continue
        src.artifact(case['matrix_artifact'])
        handoff, _ = Sources(root).document(attempt / prefix / 'handoff.json', files[f'{prefix}/handoff.json'])
        require(signature(handoff) == case['handoff_sha256'], 'Handoff bytes do not match registered handoff')
        o, _ = Sources(root).document(attempt / prefix / 'outcome.json', files[f'{prefix}/outcome.json'])
        require(o['matrix_payload_sha256'] == prefix and o['role'] == launch['plan']['role'] and
                completion['outcomes'][prefix] == o['status'], 'Invalid outcome binding')
        if o['arms']:
            freeze = o['frozen']
            wave = freeze['waveform']
            require(signature(wave) == freeze['waveform_sha256'] and set(o['arms']) == set(ARMS), 'Invalid frozen pair')
            jobs = {arm: verify_endpoint(root, attempt, files, arm, o['role'], wave, row, case, grant)
                    for arm, row in o['arms'].items()}
            ProductionSearch.check_pair(jobs)
            if o['role'] == ROLES[0]:
                require(jobs['full']['job'] == freeze['selection_job'] and freeze == load(attempt / prefix / 'frozen.json'),
                        'Full endpoint does not match the immutable full-only selection')
            for i, pair in enumerate(PAIRS, 1):
                name = f'CZ{i}'
                local = freeze['local_cz'][name]
                row = o['cz'][name]
                if o['role'] == ROLES[0]:
                    row = next(p for p in row['explicit'] if p['job'] == local['job'])
                    row = {k: v for k, v in row.items() if k not in ('panel', 'index', 'projection_pass', 'projected_forward_error')}
                if row['endpoint'] is not None:  # Pre-extension diagnostic receipts have sealed maps only.
                    verify_endpoint(root, attempt, files, 'full', o['role'], local['waveform'], row, case, grant,
                                    local_pair=pair)
            o['verified_jobs'] = {k: v['job'] for k, v in jobs.items()}
        outcomes.append(o)
    if completion['status'] == 'WORKER_COMPLETED':
        require(len(outcomes) == len(launch['plan']['cases']), 'Missing completed worker outcomes')
    return completion, outcomes, launch['plan']


def parent_input(root, grant, handoffs):
    if grant['parent_completion'] is None:
        return None
    c, outcomes, plan = read_completion(root, grant['parent_completion'])
    if grant['profile'] == 'archive-demo':
        require(c['status'] == 'WORKER_COMPLETED' and c['active_wall_seconds']+grant['active_seconds'] <= 260 and
                plan['profile'] == 'archive-demo' and plan['role'] == ROLES[0] and
                [r['handoff_sha256'] for r in plan['cases']] == [h.sha256 for h in handoffs] and
                len(outcomes) == 2 and all(o['status'] == 'STOPPED_NO_EXPLICIT_CZ' for o in outcomes),
                'Archive continuation differs from failed screen or exceeds the aggregate grant')
        a = (root / grant['parent_completion']['path']).parent
        reused = {}
        for o in outcomes:
            payload = o['matrix_payload_sha256']
            require(set(o['microwave']) == set(MW_NAMES), 'Missing prior microwave class')
            jobs = {}
            for name, m in o['microwave'].items():
                job = m['winner']
                d = a / payload / 'jobs' / job
                claim, row = (Sources(root).document(d / f, c['files'][(d / f).relative_to(a).as_posix()])[0]
                              for f in ('claim.json', 'result.json'))
                require(signature(claim) == job == row['run_id'] and claim['physical']['target'] == 'mw'
                        and claim['physical']['waveform'] == row['waveform'] and claim['physical']['arm'] == 'full',
                        'Prior MW winner is not the sealed driven job')
                jobs[name] = dict(row, job=job)
            reused[payload] = dict(completion=grant['parent_completion'], jobs=jobs,
                                   **{k: o[k] for k in ('microwave', 'idle_reference')})
        return dict(reuse=reused)
    require(c['status'] == 'WORKER_COMPLETED' and len(outcomes) == len(handoffs) == 1 and
            plan['profile'] == grant['profile'] and plan['role'] == ROLES[0] and
            plan['cases'][0]['handoff_sha256'] == handoffs[0].sha256 and
            outcomes[0]['status'] == 'PRIMARY_GATES_PASS_AWAITING_INDEPENDENT_ROLES', 'Parent is not an eligible same-input freeze')
    out = outcomes[0]
    out['primary_jobs'] = {arm: load(_covered(root, (root / grant['parent_completion']['path']).parent, c['files'],
                                              row['endpoint']).with_name('result.json')) for arm, row in out['arms'].items()}
    return out


def work(root, grant, anchor, attempt, handoffs, started):
    immutable_json(attempt / 'worker-claim.json', dict(grant=anchor, pid=os.getpid()))
    require(all(os.environ[k] == '1' for k in THREADS) and len(list(Path('/proc/self/task').iterdir())) == 1,
            'Worker started with multiple numeric threads')
    budget = WallBudget(started + grant['active_seconds'] - 3.)
    parent = parent_input(root, grant, handoffs)
    reuse = parent.get('reuse') if parent is not None else None
    profile, role = ARCHIVE_CONTINUATION if reuse else PROFILES[grant['profile']], grant['role']
    for h in handoffs:
        em = h.document()['em']
        matrix = em['matrix_payload_sha256']
        directory = attempt / matrix
        directory.mkdir(exist_ok=False)
        immutable_json(directory / 'handoff.json', h.document())
        ledger = ProductionLedger(root, directory, dict(grant=anchor, handoff_sha256=h.sha256, matrix_payload_sha256=matrix))
        search = ProductionSearch(h, ledger, profile, budget, ledger.endpoint)
        outcome = dict(family=FAMILY, matrix_payload_sha256=matrix, archive=em['archive'], role=role,
                       status='RUNNING', microwave={}, cz={}, motif_trials=[], arms={},
                       engineering_disposition='NOT_QUALIFIED_BY_THIS_PRODUCER')
        try:
            if role == ROLES[0]:
                search.primary_search(outcome, reuse.get(matrix) if reuse else None)
            else:
                search.refine(outcome, parent, role)
        except (StageStop, BudgetStop, MemoryError, ArithmeticError) as exc:
            code = (exc.code if isinstance(exc, StageStop) else 'STOPPED_BUDGET_FORECAST' if isinstance(exc, BudgetStop)
                    else 'STOPPED_ADDRESS_SPACE' if isinstance(exc, MemoryError) else 'STOPPED_NUMERICAL_GUARD')
            outcome.update(status=code, stop=dict(stage=search.stage, detail=str(exc)))
        immutable_json(directory / 'outcome.json', outcome)
    immutable_json(attempt / 'worker-result.json', dict(
        resource_limits_bytes=list(resource.getrlimit(resource.RLIMIT_AS)), threads={k: os.environ[k] for k in THREADS},
        process_threads=len(list(Path('/proc/self/task').iterdir())),
        peak_rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, active_seconds=time.monotonic()-started,
        observed_seconds_per_unit={f'{kind}_L{L}': seconds for (kind, L), seconds in budget.observed.items()},
        numpy=np.__version__))
