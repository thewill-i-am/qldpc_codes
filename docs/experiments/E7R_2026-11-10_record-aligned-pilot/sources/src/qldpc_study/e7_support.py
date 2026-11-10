"""Frozen decoder, physical process states, event maps and uncertainty helpers."""

import hashlib
import itertools
import numpy as np
import stim
from scipy.stats import beta,norm
from .window_interface import FLAGS,PAULIS,tensor,apply_channels,split_density
from .window_context import event_queries
from .e7_sampler import characteristics


def seed_for(master,*labels):
    text='|'.join(map(str,(master,*labels))).encode()
    return int.from_bytes(hashlib.sha256(text).digest()[:8],'little')


def state_bundle(data,basis,arm):
    rho=data[basis+'_rho']
    blocks=[data['J_'+''.join(map(str,f))] for f in FLAGS]
    physical=apply_channels(blocks,rho)
    pair_input=rho.reshape(4,4,4,4)
    sigma=[np.trace(pair_input,axis1=1,axis2=3),np.trace(pair_input,axis1=0,axis2=2)]
    output=[np.einsum('oipj,ij->op',data[f'{basis}_pair{i}'],sigma[i],optimize=True) for i in range(2)]
    return {arm:physical,'independent_'+arm:split_density(np.kron(*output))}


def event_description(context):
    position={q:i for i,q in enumerate(context.records)}
    def mask(wires):
        return sum(1<<position[q] for q in set(wires) if wires.count(q)%2)
    return [(name,[mask(w) for w in queries],coefficients) for name,queries,coefficients in event_queries(context)]


def normalized_weights(blocks):
    weights=np.array([np.trace(rho).real for rho in blocks])
    assert weights.min()>=-1e-12 and abs(weights.sum()-1)<1e-9
    correction=float(abs(weights.sum()-1)+abs(np.minimum(weights,0)).sum())
    weights=np.maximum(weights,0); weights/=weights.sum()
    return weights,correction


def exact_events(kernels,blocks,description):
    queries=np.array(sorted(set(q for name,qs,cs in description for q in qs)),dtype=np.uint64)
    weights,correction=normalized_weights(blocks)
    values=np.zeros(len(queries))
    for weight,kernel,rho in zip(weights,kernels,blocks):
        if weight: values+=weight*characteristics(kernel,rho/np.trace(rho).real,queries)
    lookup=dict(zip(map(int,queries),values))
    return [dict(event=name,probability=float(cs[0]+sum(c*lookup[q] for c,q in zip(cs[1:],qs)))) for name,qs,cs in description],correction


def empirical_events(converted,records):
    bits=((converted[:,None]>>np.arange(18,dtype=np.uint64))&1).astype(np.uint8)
    result={f'D{i}':float(bits[:,i].mean()) for i in range(16)}
    for i in range(16):
        for j in range(i): result[f'D{j}_D{i}']=float((bits[:,j]*bits[:,i]).mean())
    result.update(L0=float(bits[:,16].mean()),L1=float(bits[:,17].mean()),L0_or_L1=float(np.any(bits[:,16:],axis=1).mean()),
        M0=float((records&1).mean()),M1=float(((records>>1)&1).mean()),M0_M1=float(((records&1)*((records>>1)&1)).mean()))
    return result


def intervals(failures,shots,alpha=.05):
    p=failures/shots; z=norm.ppf(1-alpha/2)
    denominator=1+z*z/shots; center=(p+z*z/(2*shots))/denominator
    radius=z*np.sqrt(p*(1-p)/shots+z*z/(4*shots*shots))/denominator
    exact=(0. if failures==0 else float(beta.ppf(alpha/2,failures,shots-failures+1)),
        1. if failures==shots else float(beta.ppf(1-alpha/2,failures+1,shots-failures)))
    return dict(wilson=[float(center-radius),float(center+radius)],clopper_pearson=list(exact))
