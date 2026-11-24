"""Diagnostic adapter contracts, using toy states or explicitly sealed archives."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
import pytest

from qldpc_study.leakage_risk_integration import (coverage, endpoint_instruments, evaluate_instruments, event_effect,
                                                 exact_effect_value, prepared_matched_states, sector_input_effects)
from qldpc_study.window_interface import FLAGS, apply_channels, channels, density, split_density

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/run_bb8_transport_risk.py'
PRE_EM = ROOT / 'docs/experiments/BB8_2026-11-24_pre-em-campaign'


def invoke(*args):
    return subprocess.run([sys.executable, '-B', str(SCRIPT), *map(str, args)],
                          cwd=ROOT, text=True, capture_output=True, timeout=65)


def result(proc):
    assert proc.returncode == 0, proc.stderr
    report = json.loads(proc.stdout)
    assert report['schema'] == 'BB8_TRANSPORT_DIAGNOSTIC_V1'
    assert report['decision'] == dict(status='DIAGNOSTIC_ONLY', admitted=False, safe_spacing_um=None,
                                      distance_factor_two_threshold_um=None)
    assert report['adapter_provenance']['predecessor']['files_verified'] == 69
    assert report['new_EM_jobs'] == report['new_dynamics_jobs'] == report['new_sampling_shots'] == 0
    assert 'risk' not in report and 'evaluation_checkpoint' not in report
    return report


def test_synthetic_cli_known_sign_reversal_and_immutable_typed_results():
    with TemporaryDirectory(dir='/tmp/opencode') as tmp:
        output = Path(tmp) / 'fixture'
        f = result(invoke('--fixture', '--output', output))
        assert f['evidence_kind'] == 'SYNTHETIC_TRANSPORT_FIXTURE'
        report = f['findings']
        assert report['computational_survival'] == .96
        c = report['contrast']['BP_LSD']
        assert c['observed'] == pytest.approx({'joint_flag': .04-.04**2, 'exclusive_flags': -(.04/2)**2})
        assert c['robust_sign_veto'] and not c['resolved_on_both_sides']
        for rows in report['contexts'].values():
            assert len(rows) == 12
            assert rows[0]['unflagged_mass']['full'] == pytest.approx(.96)
            assert rows[0]['complete_pair_marginal_error']['full'] < 1e-14
        checkpoint = output / 'checkpoint.json'
        original = checkpoint.read_bytes()
        assert result(invoke('--fixture', '--output', output)) == f
        collision = invoke('--recalibration-status', '--output', output)
        assert collision.returncode == 2 and 'Invalid checkpoint' in collision.stderr
        assert checkpoint.read_bytes() == original


def test_preparation_specific_control_preserves_coherences_not_just_flag_bits():
    x = np.zeros((9, 9), complex)
    x[0, 0], x[1, 1] = 1 / np.sqrt(2), 1j / np.sqrt(2)
    # Put a coherent superposition in pair-A output rows 0 and 1 (both live), with
    # pair B on a single live index; then mix a different output flag sector.
    a = np.zeros(81, complex)
    a[[0, 9]] = x[[0, 1], [0, 1]]
    b = np.zeros(81, complex)
    b[np.ravel_multi_index((6, 2), (9, 9))] = 1
    joint = .7*np.outer(a, a.conj()) + .3*np.outer(b, b.conj())
    matched, error = prepared_matched_states(split_density(joint))
    d = density(matched).reshape(9, 9, 9, 9)
    assert error < 1e-14
    assert np.trace(d, axis1=1, axis2=3)[0, 1] == pytest.approx(-.35j)
    assert not np.allclose(d.reshape(81, 81), joint)


def test_sector_effect_on_complex_input_and_missing_mass_refused():
    W = np.zeros((81, 16), complex)
    binary = np.ravel_multi_index(np.array(FLAGS).T, (3,)*4)
    W[binary, np.arange(16)] = 1
    W[:, :2] = 0
    W[0, :2] = [1, -1j]
    W[2, :2] = [1, 1j]
    W[:, :2] /= np.sqrt(2)
    choi, _ = channels(W, 3)
    v = np.array([1, -1j, *([0]*14)]) / np.sqrt(2)
    rho = np.outer(v, v.conj())
    effect = sector_input_effects(choi)[1]
    assert np.trace(rho @ effect).real == pytest.approx(1)
    states = apply_channels(choi, rho)
    fair = [np.eye(len(a)) / 2 for a in states]
    assert exact_effect_value(states, fair) == pytest.approx(.5)
    with pytest.raises(ValueError, match='mass one'):
        exact_effect_value([a/2 for a in states], fair)


def test_walsh_effect_bit_order_and_noise_on_exact_events():
    # One quantum record bit contributes logical bit 1; independent noise
    # contributes detector bit 0. The exact event is their conjunction.
    masks = np.zeros(18, dtype=np.uint64)
    masks[[0, 17]] = [1, 2]
    k = dict(record_count=2, converter_masks=masks, independent=[(1, .125)], uniform=[],
             quantum_masks=np.array([0, 2], dtype=np.uint64), projectors=np.array([np.diag([1, 0]), np.diag([0, 1])]))
    words = np.arange(1 << 18)
    event = ((words & 1) != 0) & ((words >> 17) != 0)
    assert np.allclose(event_effect(k, event), np.diag([0, .125]), atol=1e-14)


def test_two_representation_apis_and_one_arm_tail_grid():
    n = 3
    V = np.zeros((n**4, 16), complex)
    V[np.ravel_multi_index(np.array(FLAGS).T, (n,)*4), np.arange(16)] = 1
    W = V.copy()
    W[0, 0], W[18, 0] = np.sqrt(.95), np.sqrt(.05)
    M = V.conj().T @ W
    frame = dict(duration_ns=8, offsets_rad=[0., .2, 0., 0.], nominal_f01_GHz=[2.] * 4)
    instruments, checks = endpoint_instruments(W, V, M, V, n, frame)
    assert checks['anchor_identity'] == dict(port=0., choi=0.)
    assert checks['survival']['bare_leakage'] == checks['survival']['dressed_leakage']
    assert checks['maximum_local_phase_flag_effect_defect'] < 1e-14
    pair = np.diag([1., 0., 0., 0.])
    ideal = apply_channels(channels(V, n)[0], np.kron(pair, pair))
    ops = [np.zeros_like(ideal[0]), *(np.eye(len(a)) for a in ideal[1:])]
    contexts = [(('z', 'dark', .5), [pair, pair], ideal, {'BP_OSD': ops, 'BP_LSD': ops})]
    report = evaluate_instruments(contexts, {('full', 'time'): instruments})[0]
    assert report['observed_numerical_role_shifts'] == dict(time=None, basis=None)
    scored = report['by_role']['time']['anchored_completion']['events']['BP_OSD']
    assert scored['full'] == pytest.approx(.05)
    assert 'no_parasitic' not in scored and 'independent_no_parasitic' not in scored


def test_covering_checkpoint_variants_alone_cannot_fill_transport_evidence():
    c = coverage(120, checkpoint_variants=['h4_p3', 'h2_p2'], tested_representations=['anchored_completion'])
    assert c['missing_strict_checkpoint_em_variants'] == []
    assert c['missing_representations'] == ['independent_local_observables']
    assert c['transported_em_margin'] is None


def test_sealed_handoff_preflight_accepts_nominal_and_refuses_empty_dan_return():
    matrices = PRE_EM / 'spacing/examples'
    # Dry run intentionally uses the originally archived context sources.
    if not (ROOT / 'results/e7').is_dir():
        pytest.skip('Prior raw archive is not installed')
    report = result(invoke('--dry-run', '--matrix', matrices / 'nominal_100.json'))
    assert report['findings']['matrix']['is_accepted_nominal'] is True
    assert report['findings']['physical_execution_admitted'] is False
    assert set(report['findings']['coverage']['missing_strict_checkpoint_em_variants']) == {'h2_p2', 'h4_p3', 'tight_linear'}
    bad = invoke('--dry-run', '--matrix', matrices / 'dan_80.template.json')
    assert bad.returncode == 2 and 'BB8 geometry risk refused' in bad.stderr
    assert not bad.stdout
    assert invoke('--dry-run', '--output', '/tmp/opencode/should-not-write').returncode == 2
    assert invoke('--h12-prefix', '--representations').returncode == 2


def test_archived_prefix_does_not_become_a_complete_motif():
    if not (ROOT / 'results/bb8_archived_em_h12_followup/attempt-01/boundary-07.npz').is_file():
        pytest.skip('Prior raw prefix is not installed')
    report = result(invoke('--h12-prefix'))
    p = report['findings']
    assert report['evidence_kind'] == 'ARCHIVED_H12_FIRST_CNOT_PREFIX'
    assert p['stop_ns'] < p['full_motif_end_ns']
    assert p['computational_survival'] == pytest.approx(.9831561304489203)
    assert p['tail_endpoint'] is None and p['exact_BB8_risk'] is None


def test_completed_tail_is_verified_in_its_own_frame_without_inventing_missing_roles():
    docs = ROOT / 'docs/experiments/BB8_2026-11-24_leakage-transport/em_sensitivity'
    raw = ROOT / 'results/bb8_h12_tail/attempt-01/endpoint.npz'
    if not (docs / 'h12_tail_result.json').is_file() or not raw.is_file():
        pytest.skip('Completed tail archive is not installed')
    report = result(invoke('--h12-tail'))
    tail = report['findings']
    assert report['evidence_kind'] == 'ARCHIVED_H12_FIXED_CONTROL_TAIL_DIAGNOSTIC'
    assert tail['status'] == 'FULL_MOTIF_DIAGNOSTIC_COMPLETE'
    assert tail['endpoint_checks']['metrics']['average_target_overlap'] == pytest.approx(.06584608552475826)
    assert not any(tail['worker_gate_checks'].values())
    assert tail['missing_arms'] == ['no_parasitic'] and set(tail['missing_roles']) == {'reference', 'basis'}
    assert tail['registered_em_comparison'] is False and tail['coverage']['transported_em_margin'] is None
