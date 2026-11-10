import itertools
from pathlib import Path
import numpy as np
import stim
from qldpc_study.e7_closure_checks import rename_internal_wires,complete_trace_normalize,mix_blocks
from qldpc_study.e7_sampler import compile_sector,characteristics
from qldpc_study.window_context import SectorContext
from qldpc_study.window_interface import FLAGS,moments
from qldpc_study.window_record_alignment import evaluate


def test_internal_wire_permutation_preserves_records_and_conditional_data():
    source=Path(__file__).resolve().parents[1]/'reference/bb8-baseline/qualification/primary_circuit.stim'
    circuit=stim.Circuit.from_file(str(source)); rng=np.random.default_rng(1071)
    contexts=[SectorContext(circuit,f,'randomize',.5) for f in FLAGS]; renamed=[]
    for c in contexts:
        permutation=np.arange(c.next_wire); permutation[16:]=rng.permutation(permutation[16:])
        renamed.append(rename_internal_wires(c,permutation))
    blocks=[np.zeros((2**(4-sum(f)),)*2,complex) for f in FLAGS]
    flag=9; d=blocks[flag].shape[0]; v=rng.normal(size=d)+1j*rng.normal(size=d); v/=np.linalg.norm(v)
    blocks[flag]=np.outer(v,v.conj())
    a,cq=evaluate(contexts,moments(blocks)); b,other=evaluate(renamed,moments(blocks))
    assert max(abs(x['probability']-y['probability']) for x,y in zip(a,b))<1e-12
    assert np.max(abs(cq-other))<1e-12
    queries=rng.integers(0,1<<32,64,dtype=np.uint64)
    x=characteristics(compile_sector(contexts[flag]),blocks[flag],queries)
    y=characteristics(compile_sector(renamed[flag]),blocks[flag],queries)
    assert np.max(abs(x-y))<1e-12


def test_channel_mixture_preserves_all_sector_weights_and_affine_risk():
    rng=np.random.default_rng(1072); ideal=[]; physical=[]; effects=[]
    weights=rng.random(16); weights/=weights.sum()
    for i,f in enumerate(FLAGS):
        d=2**(4-sum(f)); A=rng.normal(size=(d,d))+1j*rng.normal(size=(d,d))
        rho=A@A.conj().T/np.linalg.norm(A)**2
        physical.append(weights[i]*rho); ideal.append(np.eye(d)/d if i==0 else np.zeros((d,d)))
        U=np.linalg.qr(A)[0]; effects.append((U*rng.random(d))@U.conj().T)
    ideal,_=complete_trace_normalize(ideal); physical,_=complete_trace_normalize(physical)
    def risk(blocks): return sum(np.trace(rho@F).real for rho,F in zip(blocks,effects))
    p0,p1=risk(ideal),risk(physical)
    for s in (0.,.1,.25,.5,.75,.9,1.):
        mixed=mix_blocks(ideal,physical,s)
        assert abs(sum(np.trace(r).real for r in mixed)-1)<1e-14
        assert abs(risk(mixed)-((1-s)*p0+s*p1))<1e-14
        assert abs(sum(np.trace(r).real for r in mixed[1:])-s*(1-weights[0]))<1e-14
