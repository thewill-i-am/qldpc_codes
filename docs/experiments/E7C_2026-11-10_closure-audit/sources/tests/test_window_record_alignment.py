from pathlib import Path
import itertools
import numpy as np
import stim
from qldpc_study.window_context import SectorContext,evaluate as original
from qldpc_study.window_interface import FLAGS,moments
from qldpc_study.window_record_alignment import evaluate
from qldpc_study.e7_sampler import compile_sector
from qldpc_study.e7_support import exact_events,event_description

ROOT=Path(__file__).resolve().parents[1]


def test_sector_mixture_record_probabilities_match_independent_sampler():
    c=stim.Circuit.from_file(str(ROOT/'reference/bb8-baseline/qualification/primary_circuit.stim'))
    contexts=[SectorContext(c,f,'randomize',1.) for f in FLAGS]
    rng=np.random.default_rng(912)
    blocks=[]
    for flags in FLAGS:
        n=2**(4-sum(flags)); A=rng.normal(size=(n,n))+1j*rng.normal(size=(n,n))
        blocks.append((A@A.conj().T)/np.linalg.norm(A)**2/16)
    actual,_=evaluate(contexts,moments(blocks))
    expected,_=exact_events([compile_sector(x) for x in contexts],blocks,event_description(contexts[0]))
    legacy,_=original(contexts,moments(blocks))
    assert max(abs(a['probability']-b['probability']) for a,b in zip(actual,expected))<1e-12
    assert max(abs(a['probability']-b['probability']) for a,b in zip(legacy,expected))>.001


def test_conditional_data_uses_actual_first_readout_records_for_leaked_ancillas():
    c=stim.Circuit.from_file(str(ROOT/'reference/bb8-baseline/qualification/primary_circuit.stim'))
    blocks=[np.zeros((2**(4-sum(f)),)*2,complex) for f in FLAGS]; blocks[-1][0,0]=1
    for p in (0.,.5,1.):
        contexts=[SectorContext(c,f,'dark',p) for f in FLAGS]
        rows,cq=evaluate(contexts,moments(blocks))
        noisy=.005+.99*p
        expected=np.array([(noisy if a else 1-noisy)*(noisy if b else 1-noisy) for a,b in itertools.product((0,1),repeat=2)])
        assert np.max(abs(cq[:,8,8]-expected))<1e-12
        remainder=cq.copy(); remainder[:,8,8]=0
        assert np.max(abs(remainder))<1e-12
