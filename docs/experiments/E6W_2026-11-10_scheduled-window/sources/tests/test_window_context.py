from pathlib import Path
import numpy as np
import stim
from qldpc_study.window_context import SectorContext,preparation,evaluate
from qldpc_study.window_interface import FLAGS,moments,tensor
from qldpc_study.dynamics import logical_cnot


def test_real_schedule_identity_and_leaked_ancilla_reset_order():
    circuit=stim.Circuit.from_file(str(Path(__file__).resolve().parents[1]/'reference/bb8-baseline/qualification/primary_circuit.stim'))
    contexts=[SectorContext(circuit,f) for f in FLAGS]
    local,error=preparation(contexts[0])
    U=logical_cnot(4,2,3)@logical_cnot(4,0,1)
    blocks=[np.zeros((2**(4-sum(f)),)*2,complex) for f in FLAGS]
    blocks[0]=U@tensor(local)@U.conj().T
    rows,cq=evaluate(contexts,moments(blocks))
    result={r['event']:r['probability'] for r in rows}
    dem=circuit.detector_error_model(decompose_errors=False)
    def parity(detectors=(),logicals=()):
        value=1.
        for instruction in dem.flattened():
            if instruction.type!='error': continue
            odd=sum((t.is_relative_detector_id() and t.val in detectors) or (t.is_logical_observable_id() and t.val in logicals) for t in instruction.targets_copy())%2
            if odd: value*=1-2*instruction.args_copy()[0]
        return value
    for i in range(16): assert abs(result[f'D{i}']-(1-parity([i]))/2)<1e-12
    for i in (0,1): assert abs(result[f'L{i}']-(1-parity(logicals=[i]))/2)<1e-12
    assert abs(np.trace(cq,axis1=-2,axis2=-1).real.sum()-1)<1e-12
    leaked=SectorContext(circuit,(1,0,0,0))
    measurements=[r for r in leaked.boundary_log if r['operation']=='M']
    assert measurements[0]['was_leaked'] and not measurements[8]['was_leaked']
    reset=next(r for r in leaked.boundary_log if r['operation']=='R' and r['qubit']==8 and r['records_before']==8)
    assert measurements[0]['instruction']<reset['instruction']<measurements[8]['instruction']


def test_two_qubit_noise_on_one_leaked_leg_has_correct_live_marginal():
    from qldpc_study.window_interface import PAULIS
    p=.17
    v=np.array([1,1j])/np.sqrt(2)
    rho=np.outer(v,v.conj())
    lifted=[np.pad(P,((0,1),(0,1)))+np.diag([0,0,1]) for P in PAULIS]
    initial=np.kron(np.pad(rho,((0,1),(0,1))),np.diag([0,0,1]))
    out=(1-p)*initial
    for i in range(4):
        for j in range(4):
            if i==j==0: continue
            U=np.kron(lifted[i],lifted[j])
            out+=p/15*(U@initial@U.conj().T)
    marginal=np.trace(out.reshape(3,3,3,3),axis1=1,axis2=3)[:2,:2]
    expected=(1-4*p/5)*rho+4*p/15*sum(P@rho@P.conj().T for P in PAULIS[1:])
    assert np.max(abs(marginal-expected))<1e-14
