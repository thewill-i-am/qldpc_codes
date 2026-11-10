"""Explicit dressed-coordinate codec and locally flagged observable interface."""

import itertools
import numpy as np

PAULIS=(np.eye(2),np.array([[0,1],[1,0]]),np.array([[0,-1j],[1j,0]]),np.diag([1,-1]))
FLAGS=tuple(itertools.product((0,1),repeat=4))


def tensor(parts):
    result=np.array([[1.]])
    for part in parts:
        result=np.kron(result,part)
    return result


def port_states(W,V,M,n):
    """Canonical rank-one unitary completion V->bare binary coordinates.

    This is an explicit logical-interface/readout convention, not a physical
    undressing pulse or an inferred isolated-level hardware measurement.
    """
    bare=np.zeros_like(V)
    locations=[np.ravel_multi_index(bits,(n,)*4) for bits in itertools.product(range(2),repeat=4)]
    bare[locations,np.arange(16)]=1
    states=V@M+(W-V@(V.conj().T@W))
    frame=V.copy()
    for i in range(16):
        v=frame[:,i].copy()
        e=bare[:,i]
        delta=e-v
        alpha=np.vdot(e,v)
        if np.linalg.norm(delta)<1e-12:
            continue
        denominator=alpha-1
        assert abs(denominator)>1e-16
        states+=delta[:,None]*(delta.conj()@states)[None,:]/denominator
        frame+=delta[:,None]*(delta.conj()@frame)[None,:]/denominator
    checks=dict(codec_assignment_defect=float(np.linalg.norm(frame-bare,2)),
        port_map_defect=float(np.linalg.norm(bare.conj().T@states-M,2)),
        isometry_defect=float(np.linalg.norm(states.conj().T@states-np.eye(16),2)))
    assert max(checks.values())<1e-9
    return states,checks


def sector_kraus(W,n,flags):
    choices=[np.arange(2,n) if flag else np.arange(2) for flag in flags]
    selected=W.reshape((n,)*4+(16,))[np.ix_(*choices,np.arange(16))]
    leaked=[i for i,f in enumerate(flags) if f]
    live=[i for i,f in enumerate(flags) if not f]
    return selected.transpose(leaked+live+[4]).reshape((n-2)**sum(flags),2**len(live),16)


def sector_indices(flags,base=3):
    live=4-sum(flags)
    rows=[]
    for bits in itertools.product(range(2),repeat=live):
        iterator=iter(bits)
        digits=[2 if flag else next(iterator) for flag in flags]
        rows.append(np.ravel_multi_index(tuple(digits),(base,)*4))
    return np.array(rows)


def channels(W,n):
    result=[]
    for flags in FLAGS:
        K=sector_kraus(W,n,flags)
        J=np.einsum('moi,mpj->oipj',K,K.conj(),optimize=True)
        result.append(J)
    normalization=sum(np.einsum('oioj->ji',J) for J in result)
    defect=float(np.linalg.norm(normalization-np.eye(16),2))
    minimum=min(float(np.linalg.eigvalsh(J.reshape(J.shape[0]*16,-1)).min()) for J in result)
    assert defect<1e-9 and minimum>=-1e-9
    return result,dict(trace_preservation_defect=defect,minimum_Choi_eigenvalue=minimum)


def apply_channels(blocks,rho):
    return [np.einsum('oipj,ij->op',J,rho,optimize=True) for J in blocks]


def physical_blocks(W,n,rho):
    values,vectors=np.linalg.eigh(rho)
    assert values.min()>-1e-12
    L=W@(vectors*np.sqrt(np.maximum(values,0)))
    blocks=[]
    gram_squares=0.
    for flags in FLAGS:
        K=sector_kraus(L,n,flags)
        A=K.transpose(1,0,2).reshape(K.shape[1],-1)
        blocks.append(A@A.conj().T)
        B=K.reshape(-1,16)
        G=B.conj().T@B
        gram_squares+=float(np.trace(G@G).real)
    G=L.conj().T@L
    lower=.5*np.sqrt(max(0.,float(np.trace(G@G).real)-gram_squares))
    return blocks,float(lower)


def density(blocks):
    out=np.zeros((81,81),complex)
    for flags,rho in zip(FLAGS,blocks):
        idx=sector_indices(flags)
        out[np.ix_(idx,idx)]=rho
    return out


def split_density(rho):
    return [rho[np.ix_(sector_indices(f),sector_indices(f))] for f in FLAGS]


def moments(blocks):
    result=[]
    for flags,rho in zip(FLAGS,blocks):
        labels=list(itertools.product(range(4),repeat=4-sum(flags)))
        result.append(np.array([np.trace(rho@tensor([PAULIS[a] for a in label])).real for label in labels]))
    return result


def pair_channels(blocks,sigma1,sigma2):
    pair=[np.zeros((9,4,9,4),complex),np.zeros((9,4,9,4),complex)]
    for flags,J in zip(FLAGS,blocks):
        d1=2**(2-sum(flags[:2])); d2=2**(2-sum(flags[2:]))
        T=J.reshape(d1,d2,4,4,d1,d2,4,4)
        left=np.einsum('abikcbjl,kl->aicj',T,sigma2,optimize=True)
        right=np.einsum('abikadjl,ij->bkdl',T,sigma1,optimize=True)
        for which,(data,fs) in enumerate(((left,flags[:2]),(right,flags[2:]))):
            idx=[]
            for bits in itertools.product(range(2),repeat=2-sum(fs)):
                iterator=iter(bits)
                idx.append(np.ravel_multi_index(tuple(2 if f else next(iterator) for f in fs),(3,3)))
            pair[which][np.ix_(idx,np.arange(4),idx,np.arange(4))]+=data
    checks=[]
    for J in pair:
        norm=np.einsum('oioj->ji',J)
        checks.append(dict(trace_preservation_defect=float(np.linalg.norm(norm-np.eye(4),2)),
            minimum_Choi_eigenvalue=float(np.linalg.eigvalsh(J.reshape(36,36)).min())))
        assert checks[-1]['trace_preservation_defect']<1e-9 and checks[-1]['minimum_Choi_eigenvalue']>=-1e-9
    return pair,checks
