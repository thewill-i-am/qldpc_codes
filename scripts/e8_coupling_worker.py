"""One complete fixed-control motif with new cross-pair charge coefficients."""

import itertools
import sys
import numpy as np
from pulse_calibration_worker import ROOT,load,sha,model as nominal_model
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.coupling_sweep import scaled_system
import memory_loop_worker

_BASE_RUN=memory_loop_worker.run_memory
_PLAN=None
_SCALE=None
_SYSTEMS={}
_EMBEDDINGS={}


def model(physical_plan,levels,cutoff,nodes=None,arm='full'):
    assert nodes is None
    nominal=nominal_model(physical_plan,levels,cutoff,arm='full')
    if levels not in _EMBEDDINGS:
        path=ROOT/_PLAN['source_embeddings'][str(levels)]
        with np.load(path) as data: V=data['embedding']
        assert np.linalg.norm(V.conj().T@V-np.eye(16),2)<1e-9
        bits=np.array(list(itertools.product(range(2),repeat=4)))
        locations=[np.ravel_multi_index(tuple(b),(levels,)*4) for b in bits]
        energies=np.diag(V.conj().T@(nominal.sparse_hamiltonian()@V)).real
        nominal._logical=dict(embedding=V,energies_GHz=energies,bits=bits,
            minimum_assignment_weight=float(min(abs(V[locations[i],i])**2 for i in range(16))))
        _EMBEDDINGS[levels]=nominal._logical
    nominal._logical=_EMBEDDINGS[levels]
    if arm=='full': return nominal
    assert arm=='scaled'
    key=(float(_SCALE),levels)
    if key not in _SYSTEMS: _SYSTEMS[key]=scaled_system(nominal,float(_SCALE))
    return _SYSTEMS[key]


def run_job(payload):
    global _PLAN,_SCALE
    _PLAN=payload['plan']; _SCALE=payload['job']['scale']
    for name,digest in {**_PLAN['sources'],**_PLAN['inputs']}.items(): assert sha(ROOT/name)==digest,name
    memory_loop_worker.model=model
    return _BASE_RUN(payload)
