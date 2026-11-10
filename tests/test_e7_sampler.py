import itertools
import numpy as np
import stim
from qldpc_study.e7_sampler import quantum_kernel,characteristics,noise_channels,fwht,parity
from qldpc_study.window_interface import PAULIS,tensor
from qldpc_study.clifford_context import Noise


def test_commuting_global_measurements_preserve_a_noncommuting_coherent_core():
    # Global XX and ZZ commute; their core X and Z do not. The environment
    # elimination must produce an independent fair bit, not dephase the input.
    observables=[stim.PauliString('XX'),stim.PauliString('ZZ')]
    kernel=quantum_kernel(observables,[0]); kernel['groups']=[]
    v=np.array([np.sqrt(.8),1j*np.sqrt(.2)]); rho=np.outer(v,v.conj())
    queries=np.arange(4,dtype=np.uint64)
    actual=characteristics(kernel,rho,queries)
    full=np.kron(rho,np.diag([1.,0.]))
    expected=[]
    for mask in range(4):
        P=stim.PauliString(2)
        for i,O in enumerate(observables):
            if mask>>i&1: P*=O
        matrix=P.sign.real*tensor([PAULIS[int(a)] for a in P])
        expected.append(np.trace(full@matrix).real)
    assert np.max(abs(actual-expected))<1e-13


def test_random_clifford_joint_measurements_match_dense_born_rule():
    rng=np.random.default_rng(771)
    for trial in range(8):
        circuit=stim.Circuit('H 0\nS 1\nCX 0 2\nCX 1 3\nH 3\nCX 2 1\nS 2')
        if trial%2: circuit.append('S',[0])
        observables=[]
        for q in range(4):
            P=stim.PauliString(4); P[q]=3; observables.append(P.before(circuit))
        kernel=quantum_kernel(observables,[0,1]); kernel['groups']=[]
        A=rng.normal(size=(4,3))+1j*rng.normal(size=(4,3)); rho=A@A.conj().T/np.linalg.norm(A)**2
        full=np.kron(rho,np.diag([1.,0.,0.,0.]))
        actual=characteristics(kernel,rho,np.arange(16,dtype=np.uint64))
        expected=[]
        for mask in range(16):
            P=stim.PauliString(4)
            for i,O in enumerate(observables):
                if mask>>i&1: P*=O
            expected.append(np.trace(full@(P.sign.real*tensor([PAULIS[int(a)] for a in P]))).real)
        assert np.max(abs(actual-expected))<1e-13


def test_categorical_depolarization_matches_exact_independent_factorization():
    # A complete classical Pauli-label map is sufficient to compare the two
    # noise constructions on every character, including complete depolarization.
    P=[stim.PauliString(s) for s in ('XI','ZI','IX','IZ')]
    for name,targets,values in (('DEPOLARIZE2',[0,1],[.001,.23]),('DEPOLARIZE1',[0],[.001,.75])):
        for p in values:
            groups,independent=noise_channels(Noise(name,targets,[p]),P)
            for query in range(16):
                categorical=np.prod([sum(prob*(-1)**((int(m)&query).bit_count()%2) for m,prob in zip(masks,probs)) for masks,probs in groups])
                binary=np.prod([1-2*q if (m&query).bit_count()%2 else 1 for m,q in independent])
                assert abs(categorical-binary)<2e-14
    v=np.arange(16,dtype=float)
    assert np.max(abs(fwht(fwht(v))/16-v))<1e-14
