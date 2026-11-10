"""Stable construction of the same canonical rank-one unitary completion."""

import itertools
import numpy as np


def port_states(W,V,M,n):
    locations=[np.ravel_multi_index(bits,(n,)*4) for bits in itertools.product(range(2),repeat=4)]
    bare=np.zeros_like(V); bare[locations,np.arange(16)]=1
    states=V@M+(W-V@(V.conj().T@W))
    frame=V.copy()
    for i,location in enumerate(locations):
        # Only the direction defining a unitary is orthogonalized. Neither
        # propagated states nor the frozen embedding are projected/repaired.
        v=frame[:,i].copy()
        v[locations[:i]]=0
        v/=np.linalg.norm(v)
        delta=bare[:,i]-v
        norm2=float(np.vdot(delta,delta).real)
        if norm2<1e-24: continue
        # For unit v, Re(<e|v>-1)=-||e-v||²/2. This avoids subtracting
        # nearly equal numbers and makes the rank-one update unitary by design.
        denominator=-norm2/2+1j*v[location].imag
        states+=delta[:,None]*(delta.conj()@states)[None,:]/denominator
        frame+=delta[:,None]*(delta.conj()@frame)[None,:]/denominator
    checks=dict(codec_assignment_defect=float(np.linalg.norm(frame-bare,2)),
        port_map_defect=float(np.linalg.norm(bare.conj().T@states-M,2)),
        isometry_defect=float(np.linalg.norm(states.conj().T@states-np.eye(16),2)))
    assert max(checks.values())<1e-9
    return states,checks
