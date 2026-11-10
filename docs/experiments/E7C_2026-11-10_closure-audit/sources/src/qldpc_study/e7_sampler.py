"""Exact raw-record sampler for a small coherent core in a flagged Clifford circuit.

No coherent process is Pauli-twirled. Commuting output records are reduced to
uniform environment bits and joint Born probabilities on at most four qubits.
Only the explicitly declared Pauli noise is sampled as classical XOR masks.
"""

import itertools
import numpy as np
import stim
from .clifford_context import Noise
from .window_context import SUPPORT
from .window_interface import PAULIS,tensor

_PARITY=np.array([i.bit_count()%2 for i in range(256)],dtype=np.uint8)


def parity(values):
    a=np.asarray(values,dtype=np.uint64)
    return _PARITY[a.reshape(-1,1).view(np.uint8)].sum(axis=1).reshape(a.shape)%2


def inverse_binary(rows):
    n=len(rows); work=list(rows); inverse=[1<<i for i in range(n)]
    for col in range(n):
        pivot=next(i for i in range(col,n) if work[i]>>col&1)
        work[col],work[pivot]=work[pivot],work[col]; inverse[col],inverse[pivot]=inverse[pivot],inverse[col]
        for i in range(n):
            if i!=col and work[i]>>col&1:
                work[i]^=work[col]; inverse[i]^=inverse[col]
    assert work==[1<<i for i in range(n)]
    return inverse


def quantum_kernel(paulis,core):
    rows=[p.copy() for p in paulis]; count=len(rows); transform=[1<<i for i in range(count)]
    assert count<=63 and all(a.commutes(b) for a in rows for b in rows)
    environment=[q for q in range(len(rows[0])) if q not in core]
    rank=0
    for q in environment:
        candidates=[i for i in range(rank,count) if rows[i][q] in (1,2)]
        if not candidates: continue
        p=candidates[0]
        rows[rank],rows[p]=rows[p],rows[rank]; transform[rank],transform[p]=transform[p],transform[rank]
        for i in range(count):
            if i!=rank and rows[i][q] in (1,2):
                rows[i]*=rows[rank]; transform[i]^=transform[rank]
        rank+=1
    inverse=inverse_binary(transform)
    def encode(bits):
        return sum(((row&bits).bit_count()%2)<<i for i,row in enumerate(inverse))
    uniform=np.array([encode(1<<i) for i in range(rank)],dtype=np.uint64)
    basis=[]; relations=[]
    for row in rows[rank:]:
        assert all(row[q] not in (1,2) for q in environment)
        P=stim.PauliString(len(core)); P.sign=row.sign
        for i,q in enumerate(core): P[i]=row[q]
        found=None
        for mask in range(1<<len(basis)):
            product=stim.PauliString(len(core))
            for i,B in enumerate(basis):
                if mask>>i&1: product*=B
            if tuple(P)==tuple(product):
                sign=P.sign/product.sign
                assert abs(sign.imag)<1e-12
                found=(mask,int(sign.real<0)); break
        if found is None:
            assert len(basis)<len(core)
            found=(1<<len(basis),0); basis.append(P)
        relations.append(found)
    dim=2**len(core)
    matrices=[float(P.sign.real)*tensor([PAULIS[int(a)] for a in P]) for P in basis]
    projectors=[]; masks=[]
    for value in range(1<<len(basis)):
        projector=np.eye(dim,dtype=complex)
        for i,B in enumerate(matrices): projector=projector@(np.eye(dim)+(-1 if value>>i&1 else 1)*B)/2
        projectors.append(projector)
        y=sum((((mask&value).bit_count()%2)^constant)<<(rank+i) for i,(mask,constant) in enumerate(relations))
        masks.append(encode(y))
    projectors=np.array(projectors)
    assert np.linalg.norm(projectors.sum(axis=0)-np.eye(dim),2)<1e-12
    return dict(uniform=uniform,quantum_masks=np.array(masks,dtype=np.uint64),projectors=projectors,
        environment_rank=rank,core_measurement_rank=len(basis),record_count=count)


def environment_prefix(context):
    operations=[]
    for operation in context.prefix:
        if isinstance(operation,Noise):
            targets=[q for q in operation.targets if q not in SUPPORT]
            if targets: operations.append(Noise(operation.name,targets,operation.probabilities))
            continue
        circuit=stim.Circuit()
        for instruction in operation:
            targets=[t.value for t in instruction.targets_copy()]
            if instruction.name=='SWAP':
                targets=[q for pair in zip(targets[::2],targets[1::2]) if not any(q in SUPPORT for q in pair) for q in pair]
            else:
                assert instruction.name in ('H','S','S_DAG','X','Y','Z','I')
                targets=[q for q in targets if q not in SUPPORT]
            if targets: circuit.append(instruction.name,targets)
        if len(circuit): operations.append(circuit)
    return operations


def noise_channels(noise,paulis):
    def mask(q,axis):
        if axis==0: return 0
        return sum((int(P[q]!=0 and P[q]!=axis))<<i for i,P in enumerate(paulis))
    p=float(noise.probabilities[0]); groups=[]; independent=[]
    if noise.name=='DEPOLARIZE2':
        assert 0<=p<=15/16
        q=(1-(1-16*p/15)**(1/8))/2
        for a,b in zip(noise.targets[::2],noise.targets[1::2]):
            masks=[0]+[mask(a,i)^mask(b,j) for i,j in itertools.product(range(4),repeat=2) if i or j]
            groups.append((masks,[1-p]+[p/15]*15)); independent.extend((m,q) for m in masks[1:])
    elif noise.name=='DEPOLARIZE1':
        assert 0<=p<=.75
        q=(1-np.sqrt(1-4*p/3))/2
        for a in noise.targets:
            masks=[0]+[mask(a,i) for i in (1,2,3)]
            groups.append((masks,[1-p]+[p/3]*3)); independent.extend((m,q) for m in masks[1:])
    elif noise.name in ('X_ERROR','Y_ERROR','Z_ERROR'):
        axis={'X_ERROR':1,'Y_ERROR':2,'Z_ERROR':3}[noise.name]
        for a in noise.targets:
            m=mask(a,axis); groups.append(([0,m],[1-p,p])); independent.append((m,p))
    else:
        raise ValueError('Unregistered noise channel '+noise.name)
    collapsed=[]
    for masks,probabilities in groups:
        merged={}
        for m,probability in zip(masks,probabilities): merged[m]=merged.get(m,0.)+probability
        if len(merged)>1:
            collapsed.append((np.array(list(merged),dtype=np.uint64),np.array(list(merged.values()))))
    return collapsed,independent


def compile_sector(context):
    paulis=[]
    for q in context.records:
        P=stim.PauliString(context.next_wire); P[q]=3; paulis.append(P)
    groups=[]; independent=[]
    operations=environment_prefix(context)+context.suffix
    for operation in reversed(operations):
        if isinstance(operation,Noise):
            g,b=noise_channels(operation,paulis); groups.extend(g); independent.extend(b)
        else:
            paulis=[P.before(operation) for P in paulis]
    core=[SUPPORT[i] for i in context.live]
    kernel=quantum_kernel(paulis,core)
    kernel['groups']=groups; kernel['independent']=independent
    position={q:i for i,q in enumerate(context.records)}
    wires=context.detectors+[context.logicals[k] for k in sorted(context.logicals)]
    kernel['converter_masks']=np.array([sum(1<<position[q] for q in set(w) if w.count(q)%2) for w in wires],dtype=np.uint64)
    return kernel


def probabilities(kernel,rho):
    values=np.einsum('aij,ji->a',kernel['projectors'],rho).real
    assert values.min()>=-1e-10 and abs(values.sum()-1)<1e-9
    correction=float(abs(np.minimum(values,0)).sum()+abs(values.sum()-1))
    values=np.maximum(values,0); values/=values.sum()
    return values,correction


def characteristics(kernel,rho,queries):
    queries=np.asarray(queries,dtype=np.uint64)
    probs,_=probabilities(kernel,rho)
    values=(1.-2*parity(queries[:,None]&kernel['quantum_masks'][None,:]))@probs
    if len(kernel['uniform']): values*=np.all(parity(queries[:,None]&kernel['uniform'][None,:])==0,axis=1)
    for masks,p in kernel['groups']:
        values*=(1.-2*parity(queries[:,None]&masks[None,:]))@p
    return values


def sample_sector(kernel,rho,shots,rng):
    p,_=probabilities(kernel,rho)
    result=kernel['quantum_masks'][rng.choice(len(p),shots,p=p)].copy()
    for mask in kernel['uniform']: result^=rng.integers(0,2,shots,dtype=np.uint64)*mask
    for masks,probs in kernel['groups']:
        nonzero=masks!=0; probability=float(probs[nonzero].sum())
        count=rng.binomial(shots,probability)
        if count:
            locations=rng.choice(shots,count,replace=False)
            result[locations]^=rng.choice(masks[nonzero],count,p=probs[nonzero]/probability)
    return result


def sample_mixture(kernels,blocks,shots,seed):
    weights=np.array([np.trace(rho).real for rho in blocks])
    assert weights.min()>=-1e-12 and abs(weights.sum()-1)<1e-9
    correction=float(abs(weights.sum()-1)+abs(np.minimum(weights,0)).sum())
    weights=np.maximum(weights,0); weights/=weights.sum()
    rng=np.random.default_rng(seed); flags=rng.choice(16,shots,p=weights).astype(np.uint8)
    records=np.zeros(shots,dtype=np.uint64)
    for i,(kernel,block) in enumerate(zip(kernels,blocks)):
        locations=np.flatnonzero(flags==i)
        if len(locations): records[locations]=sample_sector(kernel,block/np.trace(block).real,len(locations),rng)
    return records,flags,correction


def convert_masks(records,masks):
    records=np.asarray(records,dtype=np.uint64)
    result=np.zeros(records.shape,dtype=np.uint64)
    for i,mask in enumerate(masks): result|=parity(records&mask).astype(np.uint64)<<np.uint64(i)
    return result


def fwht(values):
    result=np.asarray(values,dtype=float).copy(); step=1
    while step<len(result):
        view=result.reshape(-1,2*step); a=view[:,:step].copy(); b=view[:,step:].copy()
        view[:,:step]=a+b; view[:,step:]=a-b; step*=2
    return result


def noise_characteristic(kernel,masks):
    count=len(masks); size=1<<count; coefficients=np.zeros(size); offset=0; fair=[]
    columns=[sum((int(mask)>>i&1)<<j for j,mask in enumerate(masks)) for i in range(kernel['record_count'])]
    cache={}
    def project(raw):
        raw=int(raw)
        if raw not in cache:
            work=raw; result=0
            while work:
                bit=work&-work; result^=columns[bit.bit_length()-1]; work^=bit
            cache[raw]=result
        return cache[raw]
    for raw,p in kernel['independent']:
        m=project(raw)
        if not m: continue
        if p>.5: offset^=m; p=1-p
        if p==.5: fair.append(m)
        elif p: coefficients[m]+=np.log1p(-2*p)
    total=coefficients.sum(); values=np.exp((total-fwht(coefficients))/2)
    queries=np.arange(size,dtype=np.uint64)
    for raw in kernel['uniform']:
        fair.append(project(raw))
    for m in fair:
        if m: values[parity(queries&np.uint64(m))!=0]=0
    if offset: values*=1.-2*parity(queries&np.uint64(offset))
    return values


def failure_effect(kernel,decoder_table):
    masks=kernel['converter_masks']; assert len(masks)==18
    indices=np.arange(1<<18,dtype=np.uint64)
    failure=((indices>>np.uint64(16))!=decoder_table[(indices&65535).astype(np.int64)]).astype(float)
    chi=noise_characteristic(kernel,masks)
    response=fwht(chi*fwht(failure))/(1<<18)
    assert response.min()>-1e-10 and response.max()<1+1e-10
    projected=convert_masks(kernel['quantum_masks'],masks).astype(np.int64)
    effect=np.einsum('a,aij->ij',response[projected],kernel['projectors'],optimize=True)
    assert np.linalg.eigvalsh(effect).min()>-1e-9 and np.linalg.eigvalsh(effect).max()<1+1e-9
    return effect,chi


def exact_distribution(kernel,rho,chi):
    size=len(chi); vector=np.zeros(size)
    p,_=probabilities(kernel,rho)
    for mask,probability in zip(convert_masks(kernel['quantum_masks'],kernel['converter_masks']),p): vector[int(mask)]+=probability
    result=fwht(fwht(vector)*chi)/size
    assert result.min()>-1e-10 and abs(result.sum()-1)<1e-9
    return result


def save_kernels(path,kernels,extra=None):
    arrays={} if extra is None else dict(extra)
    for i,kernel in enumerate(kernels):
        prefix=f's{i}_'
        for key in ('uniform','quantum_masks','projectors','converter_masks'):
            arrays[prefix+key]=kernel[key]
        arrays[prefix+'record_count']=np.array(kernel['record_count'])
        arrays[prefix+'binary_masks']=np.array([m for m,p in kernel['independent']],dtype=np.uint64)
        arrays[prefix+'binary_probs']=np.array([p for m,p in kernel['independent']])
        arrays[prefix+'offsets']=np.cumsum([0]+[len(m) for m,p in kernel['groups']])
        arrays[prefix+'noise_masks']=np.concatenate([m for m,p in kernel['groups']]) if kernel['groups'] else np.array([],dtype=np.uint64)
        arrays[prefix+'noise_probs']=np.concatenate([p for m,p in kernel['groups']]) if kernel['groups'] else np.array([])
    np.savez_compressed(path,**arrays)


def load_kernels(data):
    result=[]
    for i in range(16):
        prefix=f's{i}_'; kernel={key:data[prefix+key] for key in ('uniform','quantum_masks','projectors','converter_masks')}
        offsets=data[prefix+'offsets']; masks=data[prefix+'noise_masks']; probs=data[prefix+'noise_probs']
        kernel['groups']=[(masks[a:b],probs[a:b]) for a,b in zip(offsets,offsets[1:])]
        kernel['record_count']=int(data[prefix+'record_count'])
        kernel['independent']=list(zip(data[prefix+'binary_masks'],data[prefix+'binary_probs']))
        result.append(kernel)
    return result
