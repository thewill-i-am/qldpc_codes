from pathlib import Path
import itertools
import numpy as np
import stim
from qldpc_study.e7_sampler import compile_sector,characteristics,convert_masks
from qldpc_study.window_context import SectorContext,preparation
from qldpc_study.window_interface import PAULIS,tensor
from qldpc_study.clifford_context import CliffordContext,pullback
from qldpc_study.dynamics import logical_cnot

ROOT=Path(__file__).resolve().parents[1]


def test_full_raw_record_distribution_and_converter_recover_both_baselines():
    rng=np.random.default_rng(881)
    for basis,file in (('x','primary_circuit.stim'),('z','z_basis_circuit.stim')):
        circuit=stim.Circuit.from_file(str(ROOT/'reference/bb8-baseline/qualification'/file))
        context=SectorContext(circuit,(0,0,0,0)); full=CliffordContext(circuit)
        local,_=preparation(context); U=logical_cnot(4,2,3)@logical_cnot(4,0,1)
        rho=U@tensor(local)@U.conj().T; kernel=compile_sector(context)
        queries=np.r_[np.array([1<<i for i in range(32)],dtype=np.uint64),rng.integers(0,1<<32,64,dtype=np.uint64)]
        actual=characteristics(kernel,rho,queries); expected=[]
        for mask in queries:
            P=stim.PauliString(full.next_wire)
            for i,q in enumerate(full.records):
                if int(mask)>>i&1: P[q]=3
            P,weight=pullback(P,full.operations)
            expected.append(0. if any(a in (1,2) for a in P) else weight*P.sign.real)
        assert np.max(abs(actual-expected))<1e-12
        raw=rng.integers(0,1<<32,64,dtype=np.uint64)
        bits=((raw[:,None]>>np.arange(32,dtype=np.uint64))&1).astype(bool)
        converted=circuit.compile_m2d_converter().convert(measurements=bits,append_observables=True)
        ours=convert_masks(raw,kernel['converter_masks'])
        assert np.array_equal(converted,((ours[:,None]>>np.arange(18,dtype=np.uint64))&1).astype(bool))


def test_flagged_record_characters_match_independent_heisenberg_pullback():
    circuit=stim.Circuit.from_file(str(ROOT/'reference/bb8-baseline/qualification/primary_circuit.stim'))
    rng=np.random.default_rng(882)
    queries=np.r_[np.array([1<<i for i in range(32)],dtype=np.uint64),rng.integers(0,1<<32,24,dtype=np.uint64)]
    for flags,bridge,p in itertools.product(((1,0,0,1),(0,1,1,0),(1,1,1,1)),('dark','randomize'),(0.,.5,1.)):
        context=SectorContext(circuit,flags,bridge,p); dim=2**len(context.live)
        A=rng.normal(size=(dim,dim))+1j*rng.normal(size=(dim,dim)); rho=A@A.conj().T/np.linalg.norm(A)**2
        kernel=compile_sector(context); actual=characteristics(kernel,rho,queries); expected=[]
        for mask in queries:
            records=tuple(q for i,q in enumerate(context.records) if int(mask)>>i&1)
            label,weight=context.response(records)
            digits=[(label//4**i)%4 for i in reversed(range(len(context.live)))]
            expected.append(weight*np.trace(rho@tensor([PAULIS[a] for a in digits])).real)
        assert np.max(abs(actual-expected))<1e-12


def test_full_syndrome_logical_distribution_matches_decoded_povm():
    from qldpc_study.e7_sampler import failure_effect,exact_distribution,fwht
    circuit=stim.Circuit.from_file(str(ROOT/'reference/bb8-baseline/qualification/primary_circuit.stim'))
    context=SectorContext(circuit,(0,0,0,0)); local,_=preparation(context)
    U=logical_cnot(4,2,3)@logical_cnot(4,0,1); rho=U@tensor(local)@U.conj().T
    kernel=compile_sector(context)
    # A fixed illustrative decision table checks the Fourier/decision algebra;
    # scientific jobs use the exhaustive, unchanged baseline BP+OSD table.
    decision=np.arange(65536,dtype=np.uint64)%4
    effect,chi=failure_effect(kernel,decision)
    distribution=exact_distribution(kernel,rho,chi)
    indices=np.arange(1<<18,dtype=np.uint64)
    actual=distribution[(indices>>16)!=decision[(indices&65535).astype(int)]].sum()
    assert abs(actual-np.trace(rho@effect).real)<1e-12
    rng=np.random.default_rng(883); queries=rng.integers(0,1<<18,32,dtype=np.uint64)
    raw=np.zeros(32,dtype=np.uint64)
    for i,mask in enumerate(kernel['converter_masks']): raw^=((queries>>np.uint64(i))&1)*mask
    assert np.max(abs(fwht(distribution)[queries]-characteristics(kernel,rho,raw)))<1e-12
