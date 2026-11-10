import itertools
from pathlib import Path
import numpy as np
import stim
from qldpc_study.window_codec_stable import port_states
from qldpc_study.window_context import SectorContext,preparation,evaluate
from qldpc_study.window_interface import FLAGS,moments,tensor
from qldpc_study.dynamics import logical_cnot


def test_nearly_bare_imperfect_eigenvectors_define_a_unitary_without_state_repair():
    rng=np.random.default_rng(1729)
    E=np.zeros((81,16),complex)
    rows=[np.ravel_multi_index(b,(3,)*4) for b in itertools.product(range(2),repeat=4)]
    E[rows,np.arange(16)]=1
    Q=np.linalg.qr(E+1e-6*(rng.normal(size=E.shape)+1j*rng.normal(size=E.shape)))[0]
    for i,row in enumerate(rows): Q[:,i]*=np.exp(-1j*np.angle(Q[row,i]))
    V=Q*(1+np.linspace(-1e-13,1e-13,16))
    M=V.conj().T@Q
    states,checks=port_states(Q,V,M,3)
    assert max(checks.values())<1e-9
    assert np.linalg.norm(states.conj().T@states-Q.conj().T@Q,2)<1e-12


def test_z_memory_identity_recovers_frozen_dem():
    circuit=stim.Circuit.from_file(str(Path(__file__).resolve().parents[1]/'reference/bb8-baseline/qualification/z_basis_circuit.stim'))
    contexts=[SectorContext(circuit,f) for f in FLAGS]
    local,_=preparation(contexts[0]); U=logical_cnot(4,2,3)@logical_cnot(4,0,1)
    blocks=[np.zeros((2**(4-sum(f)),)*2,complex) for f in FLAGS]; blocks[0]=U@tensor(local)@U.conj().T
    rows,cq=evaluate(contexts,moments(blocks)); values={r['event']:r['probability'] for r in rows}
    dem=circuit.detector_error_model(decompose_errors=False)
    for i in range(16):
        factor=1.
        for instruction in dem.flattened():
            if instruction.type=='error' and sum(t.is_relative_detector_id() and t.val==i for t in instruction.targets_copy())%2:
                factor*=1-2*instruction.args_copy()[0]
        assert abs(values[f'D{i}']-(1-factor)/2)<1e-12
    assert abs(values['M0']-.5)<1e-12 and abs(values['M0_M1']-.25)<1e-12
