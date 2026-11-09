import numpy as np
import stim
from qldpc_study.clifford_context import CliffordContext


def test_deferred_measurements_resets_and_noise_have_known_exact_response():
    circuit=stim.Circuit('''
        R 0 1
        H 0
        CX 0 1
        X_ERROR(0.1) 1
        M 0 1
        DETECTOR rec[-1] rec[-2]
        R 1
        M(0.2) 1
        OBSERVABLE_INCLUDE(0) rec[-1]
    ''')
    context=CliffordContext(circuit,support=(0,1),insertion_pairs=((0,1),))
    result={row['event']:row['probability'] for row in context.events(np.eye(4))}
    assert abs(result['D0_and_return']-.1)<1e-12
    assert abs(result['L0_and_return']-.2)<1e-12
    assert abs(result['computational_return']-1)<1e-12


def test_trace_decreasing_context_keeps_flag_without_normalization():
    circuit=stim.Circuit('R 0 1\nCX 0 1\nM 0 1\nDETECTOR rec[-1]')
    context=CliffordContext(circuit,support=(0,1),insertion_pairs=((0,1),))
    result={row['event']:row['probability'] for row in context.events(np.sqrt(.9)*np.eye(4))}
    assert abs(result['erasure_flag']-.1)<1e-12
    assert abs(result['computational_return']-.9)<1e-12
    assert abs(result['D0_and_return'])<1e-12


def test_pauli_response_keeps_unconditional_weights():
    circuit=stim.Circuit('R 0 1\nCX 0 1\nM 0 1\nDETECTOR rec[-1]')
    context=CliffordContext(circuit,support=(0,1),insertion_pairs=((0,1),))
    weights=[dict(label='II',weight=.85),dict(label='IX',weight=.10)]
    result={row['event']:row['probability'] for row in context.events_with_response(lambda wires:context.expectation_pauli(weights,wires))}
    assert abs(result['erasure_flag']-.05)<1e-12
    assert abs(result['D0_and_return']-.10)<1e-12


def test_complex_y_basis_response_matches_analytic_rotation():
    circuit=stim.Circuit('R 0 1\nH 0\nS 0\nCX 0 1\nMY 0\nMX 1\nDETECTOR rec[-1] rec[-2]')
    context=CliffordContext(circuit,support=(0,1),insertion_pairs=((0,1),))
    X=np.array([[0,1],[1,0]])
    error=np.kron(np.cos(.1)*np.eye(2)-1j*np.sin(.1)*X,np.eye(2))
    result={row['event']:row['probability'] for row in context.events(error)}
    assert abs(result['D0_and_return']-np.sin(.1)**2)<1e-12


def test_noncontiguous_physical_support_uses_declared_tensor_order():
    circuit=stim.Circuit('R 0 1 2 3 4 5\nH 3 5\nCX 3 0 5 2\nX_ERROR(0.1) 0\nM 0 1 2 3 4 5\nDETECTOR rec[-6] rec[-3]\nDETECTOR rec[-4] rec[-1]')
    context=CliffordContext(circuit,support=(3,0,5,2),insertion_pairs=((3,0),(5,2)))
    P=np.kron(np.eye(8),np.array([[0,1],[1,0]]))
    result={row['event']:row['probability'] for row in context.events(P)}
    assert abs(result['D0_and_return']-.1)<1e-12
    assert abs(result['D1_and_return']-1)<1e-12
    assert abs(result['D0_D1_and_return']-.1)<1e-12
