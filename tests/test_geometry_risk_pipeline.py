from dataclasses import replace
from pathlib import Path
import socket
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from qldpc_study.geometry_risk_exact import circuit, decoder_tables, exact_context, joint_rate, rate_row
from qldpc_study.geometry_risk_physics import (TARGET, FixedFrame, embedding, endpoint_map, frame_from_waveform, gate_numerical_checks,
                                              make_model, model_analytical, process, process_states, wave_context)
from qldpc_study.geometry_risk_pipeline import (CONTEXTS, DECODERS, NOMINAL, checkpoint, load, point_decision,
                                               immutable_json, read_checkpoint, required_em_comparisons,
                                               sha, signature, validate_matrix)
from qldpc_study.pulse_calibration import IQPulse

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def artifact():
    return dict(load(ROOT / NOMINAL), spacing_um=100)


@pytest.mark.parametrize('change, message', [
    ({'spacing_um': True}, 'registered finite grid'),
    ({'spacing_um': 90}, 'registered finite grid'),
    ({'units': {'C_F': 'fF', 'C_inverse_per_F': '1/F'}}, 'Expected F'),
    ({'terminal_order': ['D4', 'X0', 'X1', 'D5']}, 'terminal_order'),
    ({'C_F': [['1e-6'] * 4] * 4}, 'finite numeric 4x4'),
    ({'C_inverse_per_F': [[1, 0, 0, 0]] * 4}, 'disagrees'),
    ({'mesh_sha256': 'not-a-sha256'}, 'mesh_sha256'),
])
def test_strict_matrix_rejection(artifact, change, message):
    with pytest.raises(ValueError, match=message):
        validate_matrix(artifact | change)


def test_strict_json_and_maxwell(artifact, tmp_path):
    path = tmp_path / 'input.json'
    for text in ('{"C_F":1,"C_F":2}', '{"v":NaN}', '{"v":1e3000}'):
        path.write_text(text)
        with pytest.raises(ValueError):
            load(path)
    validate_matrix(artifact)
    C = np.asarray(artifact['C_F'])
    C[0, 2] = C[2, 0] = abs(C[0, 2])
    with pytest.raises(ValueError, match='signed Maxwell'):
        validate_matrix(artifact | {'C_F': C.tolist()})


def test_immutable_restart(tmp_path):
    spec = {'name': 'physical-arm', 'matrix': 'sha'}
    raw = tmp_path / 'endpoint.npz'
    raw.write_bytes(b'archived state')
    assert read_checkpoint(tmp_path, spec) is None
    checkpoint(tmp_path, spec, {'ok': True}, [raw])
    assert read_checkpoint(tmp_path, spec) == {'ok': True}
    with pytest.raises(ValueError, match='Immutable checkpoint differs'):
        checkpoint(tmp_path, spec, {'ok': False}, [raw])
    with pytest.raises(ValueError, match='Invalid checkpoint'):
        read_checkpoint(tmp_path, spec | {'matrix': 'different input'})
    raw.write_bytes(b'a corrupt physical state')
    with pytest.raises(ValueError, match='SHA256 mismatch'):
        read_checkpoint(tmp_path, spec)


def test_geometry_reembedding_and_physical_voltage(artifact):
    C = validate_matrix(artifact)['C']
    perturbed = C.copy()
    perturbed[1, 1] *= 1.04
    perturbed[0, 1] = perturbed[1, 0] = .85 * C[0, 1]
    L = 4
    nominal = make_model(C, L)
    system = make_model(perturbed, L)
    control = make_model(perturbed, L, 'no_parasitic')
    V, tracking = embedding(system, nominal)
    assert np.linalg.norm(V - nominal.computational_embedding()['embedding']) > 1e-4
    assert tracking['eigensolver_residual_GHz'] < 1e-9
    assert system.modes[1].energies[1] != nominal.modes[1].energies[1]
    assert system.couplings_GHz[0, 1] != nominal.couplings_GHz[0, 1]
    assert model_analytical(perturbed, system, control)['maximum_relative_inverse_derivative_error'] < 1e-7
    pulse = IQPulse(1, 10., 80., np.pi, .1, nominal.modes[1].energies[1], drag_ns=.3, origin_ns=10.)
    frozen = dict(microwave=[vars(pulse)], flux=[], frames=[], start_ns=10., end_ns=90.)
    p = wave_context(frozen, system, nominal).microwave[0]
    np.testing.assert_allclose(p.value(33.) / system.modes[1].charge[0, 1], pulse.value(33.) / nominal.modes[1].charge[0, 1], rtol=1e-14)
    assert replace(p, scale=pulse.scale) == pulse
    assert np.linalg.norm(endpoint_map(np.eye(16), np.zeros(4), 80., nominal)
                          - endpoint_map(np.eye(16), np.zeros(4), 80., system), 2) > .1


def test_matched_controls_can_remove_joint_flags_without_losing_marginals():
    # A balanced coherent map sends half of every basis input to the flag
    # (in both pairs), creating strong two-pair coupling in the flag outcomes.
    n = 3
    bare = np.zeros((n**4, 16), complex)
    positions = [np.unravel_index(i, (2,)*4) for i in range(16)]
    bare[np.ravel_multi_index(np.asarray(positions).T, (n,)*4), np.arange(16)] = 1.
    W = bare.copy()
    for i, (a, b, c, d) in enumerate(positions):
        if not a and not c:
            W[:, i] /= np.sqrt(2)
            W[np.ravel_multi_index((2, b, 2, d), (n,)*4), i] = 1/np.sqrt(2)
    M = bare.conj().T @ W
    frame = FixedFrame(1., (0.,)*4, (0.,)*4, 'test')
    port, choi, _, _ = process(dict(states=W, embedding=bare, computational_map=M, raw_map=M, target=TARGET), n, frame)
    sigma = (np.diag([1, 0, 0, 0]),) * 2
    (full, matched), checks = process_states(port, choi, n, sigma)
    assert checks['marginal_error'] < 1e-12
    assert np.trace(full[10]) == pytest.approx(.5)  # flag 1010
    assert np.trace(matched[10]) == pytest.approx(.25)


def test_gate_readback_rejects_forged_map_phase_target_and_offsets():
    n = 3
    V = np.zeros((n**4, 16), complex)
    indexes = np.ravel_multi_index(np.array(list(np.ndindex((2,)*4))).T, (n,)*4)
    V[indexes, np.arange(16)] = 1
    eye = np.eye(16, dtype=complex)
    frame = FixedFrame(2., (.07, .13, -.21, .04), (.2, .3, .4, .5), 'test')
    phase = [np.exp(2j*np.pi*frame.duration_ns*np.dot(bits, frame.nominal_f01_GHz) - 1j*np.dot(bits, frame.offsets_rad))
             for bits in np.ndindex((2,)*4)]
    M = np.diag(phase)
    arrays = dict(states=V, embedding=V, raw_map=eye, computational_map=M, target=TARGET,
                  frame_duration_ns=np.asarray(frame.duration_ns), frame_offsets_rad=np.asarray(frame.offsets_rad),
                  nominal_f01_GHz=np.asarray(frame.nominal_f01_GHz), waveform_sha256=np.asarray(frame.waveform_sha256))
    _, _, report, recomputed = process(arrays, n, frame, require_worker_metadata=True)
    np.testing.assert_allclose(recomputed, M, atol=1e-13, rtol=0)
    assert report['metrics']['average_target_overlap'] < 1
    for edits, message in [({'computational_map': TARGET}, 'Incorrect fixed-frame'),
                           ({'computational_map': np.exp(.01j)*M}, 'Incorrect fixed-frame'),
                           ({'raw_map': np.exp(.01j)*eye}, 'Incorrect raw'),
                           ({'target': eye}, 'Wrong computational target'),
                           ({'frame_offsets_rad': np.zeros(4)}, 'frozen waveform/frame')]:
        with pytest.raises(ValueError, match=message):
            process(arrays | edits, n, frame, require_worker_metadata=True)


def test_saved_nominal_endpoint_checks_all_roles_and_ml_gate_stability(monkeypatch):
    from qldpc_study.geometry_risk_archive import History, restore_endpoints

    monkeypatch.syspath_prepend(str(ROOT / 'scripts'))
    h = History(ROOT)
    try:
        sources = h.nominal_sources()
    except FileNotFoundError:
        pytest.skip('Historical ML bulk states unavailable')
    frozen, _ = h.waveform()
    paths = {k: info[0] for k, info in sources.items()}
    rows = {k: info[2] for k, info in sources.items()}
    endpoints = restore_endpoints(paths, frozen, h.C, archive_rows=rows)
    assert len(endpoints) == 6
    assert max(x[2]['endpoint_readback']['fixed_frame_map_error'] for x in endpoints.values()) < 1e-10
    result = gate_numerical_checks(endpoints, h.gate_numerics)
    assert result['passed'] and len(result['comparisons']) == 4
    key = ('full', 'basis')
    port, blocks, report, M = endpoints[key]
    changed = dict(report, metrics=dict(report['metrics'], worst_final_leakage=0.02))
    assert not gate_numerical_checks(endpoints | {key: (port, blocks, changed, M)}, h.gate_numerics)['passed']
    with np.load(paths[key], allow_pickle=False) as data:
        frame = frame_from_waveform(frozen, make_model(h.C, 11))
        arrays = dict(data)
        arrays['computational_map'] *= np.exp(.05j)
        with pytest.raises(ValueError, match='Incorrect fixed-frame'):
            process(arrays, 11, frame)


def rates(delta):
    return [dict(basis=b, bridge=bridge, leaked_one=p, decoder=d, ideal=.08, full=.08+delta,
                 independent_full=.08, no_parasitic=.081, independent_no_parasitic=.081)
            for b, bridge, p in CONTEXTS for d in DECODERS]


def test_point_admission_requires_all_evidence_and_sums_without_cancellation():
    labels = required_em_comparisons(80)
    compare = {label: rates(1.02e-4) for label in labels}
    def decide(*args, **kwargs):
        return point_decision(*args, required_em=labels, em_provenance_pass=True, interface_pass=True, **kwargs)
    a, b, c = rates(1e-4), rates(1.01e-4), rates(1.02e-4)
    assert decide(a, b, c, compare, gate_pass=True)['admitted']
    assert not decide(a, b, c, compare, gate_pass=False)['admitted']
    assert not decide(a, b, c, {}, gate_pass=True)['admitted']
    failed = decide(a, rates(1.3e-4), c, compare, gate_pass=True)
    assert not failed['admitted']
    assert failed['comparisons'][0]['time_contrast_variation'] + failed['comparisons'][0]['basis_contrast_variation'] > 4e-5
    assert failed['safe_spacing_um'] is None
    with pytest.raises(ValueError, match='Incomplete point rate grid'):
        decide(a[:-1], b, c, compare, gate_pass=True)


def test_nominal_sensitivity_does_not_require_a_second_primary_palace_solve():
    labels = required_em_comparisons(100)
    assert labels == ('h4_p3', 'h2_p2', 'tight_linear')
    a = rates(1e-4)
    for have, complete in (({}, False), ({label: a for label in labels}, True)):
        verdict = point_decision(a, a, a, have, required_em=labels, em_provenance_pass=True,
                                 gate_pass=False, interface_pass=True)
        assert verdict['em_precision_evidence_complete'] is complete
        assert verdict['status'] == 'DIAGNOSTIC_ONLY'


def test_frozen_lookup_replication_from_independent_joint_archive():
    from qldpc_study.geometry_risk_archive import History
    h = History(ROOT)
    context = ('z', 'randomize', 1.)
    c = circuit(ROOT, 'z')
    raw = ROOT / next(row['joint_archive'] for row in h.e8_plan['contexts'] if
                      (row['basis'], row['bridge'], row['leaked_one']) == context)
    if not raw.is_file():
        pytest.skip('Historical exact-joint bulk archive is unavailable')
    sources = h.context_sources(joint=True)
    tables, reachable, _ = decoder_tables(c, h.decoder_sources()['z'])
    _, ideal, effects = exact_context(c, *context[1:], tables, reachable, *sources[context][:2])
    with np.load(sources[context][0], allow_pickle=False) as compiled, np.load(raw, allow_pickle=False) as joint:
        arms = ('full', 'independent_full', 'no_parasitic', 'independent_no_parasitic')
        states = {arm: [compiled[f'rho_{arm}_s{i}'] for i in range(16)] for arm in arms}
        states['ideal'] = ideal
        for d in DECODERS:
            row = rate_row(context, d, states, effects)
            for arm in arms:
                assert abs(joint_rate(joint[f'joint_{arm}'], tables[d], reachable) - row[arm]) < 1e-10


def test_failed_reservations_resume_only_with_explicit_retry(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / 'scripts'))
    import bb8_geometry_risk_worker as worker

    case = {'case': 'mock physical attempt'}
    host, python = socket.gethostname(), sha(sys.executable)
    forecast = dict(forecast_wall_seconds=1, forecast_memory_bytes=1024**2, forecast_disk_bytes=8*1024**2)
    bench = tmp_path / 'forecast.json'
    immutable_json(bench, dict(hostname=host, python_sha256=python, threads=1, forecasts={'full/reference': forecast}))
    grant = tmp_path / 'grant.json'
    immutable_json(grant, dict(schema_version=1, status='COORDINATOR_REGISTERED', campaign_id='test', hostname=host,
        python_sha256=python, threads=1, max_attempts=2, cumulative_wall_seconds=4, cumulative_disk_bytes=64*1024**2,
        benchmark=dict(path=bench.name, sha256=sha(bench), hostname=host), jobs=[dict(case_id=signature(case),
        arm='full', role='reference', wall_seconds=2, address_space_bytes=2*1024**2, disk_bytes=16*1024**2, **forecast)]))

    calls = []
    class MockWorker:
        pid = 1
        def __init__(self, target, args):
            self.directory = args[1]
        def start(self):
            calls.append(self.directory)
            self.exitcode = int(len(calls) == 1)
            if not self.exitcode:
                immutable_json(self.directory / 'result.json', {'mocked': True})
                (self.directory / 'endpoint.npz').write_bytes(b'mock endpoint')
        def join(self, _timeout=None):
            return None
        def is_alive(self):
            return False

    monkeypatch.setattr(worker.mp, 'get_context', lambda _: SimpleNamespace(Process=MockWorker))
    ledger = tmp_path / 'ledger'; dest = ledger / 'case'
    args = (tmp_path, ledger, dest, case, {}, SimpleNamespace(C=None, settings={}), {}, 'full', 'reference', grant)
    with pytest.raises(ValueError, match='without a valid checkpoint'):
        worker.launch(*args, False)
    with pytest.raises(ValueError, match='--retry'):
        worker.launch(*args, False)
    assert worker.launch(*args, True)['mocked']
    assert worker.launch(*args, False)['mocked']
    assert len(calls) == 2
    assert len(list((ledger / 'attempts').glob('*.json'))) == 2
