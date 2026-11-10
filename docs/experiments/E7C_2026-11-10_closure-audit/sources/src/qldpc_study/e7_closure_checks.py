"""Representation-only checks for the completed single-window E7 interface."""

import copy
import numpy as np
import stim
from .clifford_context import Noise
from .e7_sampler import parity


def rename_internal_wires(context,permutation):
    permutation=np.asarray(permutation,dtype=int)
    assert len(permutation)==context.next_wire
    assert np.array_equal(np.sort(permutation),np.arange(context.next_wire))
    assert np.array_equal(permutation[:16],np.arange(16))
    result=copy.copy(context)
    operations=[]
    for operation in context.operations:
        if isinstance(operation,Noise):
            operations.append(Noise(operation.name,[int(permutation[q]) for q in operation.targets],list(operation.probabilities)))
        else:
            circuit=stim.Circuit()
            for instruction in operation:
                targets=instruction.targets_copy()
                assert all(t.is_qubit_target for t in targets)
                circuit.append(instruction.name,[int(permutation[t.value]) for t in targets],instruction.gate_args_copy())
            operations.append(circuit)
    result.operations=operations
    result.prefix=operations[:context.cut]; result.suffix=operations[context.cut:]
    result.window=operations[context.cut:context.window_end]
    result.records=[int(permutation[q]) for q in context.records]
    result.detectors=[[int(permutation[q]) for q in row] for row in context.detectors]
    result.logicals={k:[int(permutation[q]) for q in row] for k,row in context.logicals.items()}
    result.cache={}
    return result


def complete_trace_normalize(blocks,guard=1e-9):
    mass=float(sum(np.trace(rho).real for rho in blocks))
    assert abs(mass-1)<=guard and mass>0
    return [rho/mass for rho in blocks],abs(mass-1)


def mix_blocks(ideal,physical,s):
    assert 0<=s<=1 and len(ideal)==len(physical)==16
    assert all(a.shape==b.shape for a,b in zip(ideal,physical))
    return [(1-s)*a+s*b for a,b in zip(ideal,physical)]


def characteristic_operators(kernel,queries):
    queries=np.asarray(queries,dtype=np.uint64)
    coefficients=1.-2*parity(queries[:,None]&kernel['quantum_masks'][None,:])
    if len(kernel['uniform']):
        coefficients*=np.all(parity(queries[:,None]&kernel['uniform'][None,:])==0,axis=1)[:,None]
    for masks,probs in kernel['groups']:
        coefficients*=((1.-2*parity(queries[:,None]&masks[None,:]))@probs)[:,None]
    return np.einsum('qa,aij->qij',coefficients,kernel['projectors'],optimize=True)
