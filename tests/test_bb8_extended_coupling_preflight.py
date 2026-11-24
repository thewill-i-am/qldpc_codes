from pathlib import Path
import sys

import numpy as np
import pytest

from qldpc_study.hamiltonian import TransmonSystem

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from bb8_extended_coupling_preflight import charging_row, embedding_check, gate_screen


def test_extrapolation_checks_positive_definiteness_at_the_requested_point():
    # The 0 and 1 anchors are positive, but convexity does not imply anything at 2.
    inverse = np.eye(4)
    inverse[0, 2] = inverse[2, 0] = .6
    inverse[0, 1] = inverse[1, 0] = .1
    inverse[2, 3] = inverse[3, 2] = .05
    couplings = 3 * (inverse - np.eye(4))
    admitted = charging_row(inverse, couplings, 1.25)
    rejected = charging_row(inverse, couplings, 2.)
    assert admitted['charging_positive_definite']
    assert not rejected['charging_positive_definite']
    assert rejected['derived_C_min_row_sum_F'] is None
    assert np.diag(admitted['inverse_F_inverse']).tolist() == [1.] * 4
    assert admitted['couplings_GHz'][0][1] == couplings[0, 1]
    assert admitted['couplings_GHz'][2][3] == couplings[2, 3]
    assert admitted['couplings_GHz'][0][2] == pytest.approx(2.25)
    assert inverse[0, 2] == .6


def test_sealed_nominal_input_can_be_isometric_without_being_idle_invariant(tmp_path):
    c = np.diag([90., 88., 93., 89.])
    c[0, 2] = c[2, 0] = -.4
    system = TransmonSystem(c * 1e-15, [24, 18, 25, 19], 3, 12)
    archive = tmp_path / 'embedding.npz'
    np.savez(archive, embedding=system.computational_embedding()['embedding'])
    result = embedding_check(system, str(archive), (1., 1.5, 2.), 1e-9)
    nominal, half, full = [row['value'] for row in result['idle_outside_subspace_norm_GHz']]
    assert result['static_input_check_pass']
    assert nominal < 1e-10
    assert full > 1e-6
    assert half == pytest.approx(full / 2, abs=1e-10)


def test_gate_screen_keeps_worst_leakage_failure_even_if_overlap_and_average_pass():
    result = {'best': {'physical_duration_ns': 10, 'cycles': [{'metrics': {
        'average_target_overlap': .99, 'average_final_leakage': .001, 'worst_final_leakage': .002,
    }}]}}
    criteria = {'minimum_average_target_overlap': .99, 'maximum_average_final_leakage': .001,
                'maximum_worst_final_leakage': .001}
    screen = gate_screen(result, criteria)
    assert screen['checks'] == {'overlap': True, 'average_leakage': True, 'worst_leakage': False}
    assert screen['status'] == 'FAIL_INHERITED_ASPIRATIONS'
