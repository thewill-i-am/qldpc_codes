"""Saved physical process construction and exact scheduled-sector comparisons."""

import itertools
import os
from pathlib import Path
import resource
import sys
import time
import numpy as np
import stim
from pulse_calibration_worker import ROOT,load,save,sha
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.window_interface import (FLAGS,PAULIS,tensor,port_states,channels,apply_channels,
    physical_blocks,density,split_density,moments,pair_channels)
from qldpc_study.window_context import SectorContext,preparation,evaluate
from qldpc_study.dynamics import logical_cnot
from validate_memory_contexts import dem_parity


def circuit(basis):
    return stim.Circuit.from_file(str(ROOT/'reference/bb8-baseline/qualification'/('primary_circuit.stim' if basis=='x' else 'z_basis_circuit.stim')))


def flat(blocks):
    return np.concatenate(moments(blocks))


def unpack(values):
    result=[]; low=0
    for flags in FLAGS:
        count=4**(4-sum(flags)); result.append(values[low:low+count]); low+=count
    assert low==625
    return result


def build_process(job,attempt):
    source=ROOT/job['source_result']
    result=load(source)
    item=result['best']['archives'][0]
    file=source.parent/item['file']
    assert sha(file)==item['sha256']
    with np.load(file) as data:
        W,V,M=data['states'],data['embedding'],data['computational_map']
    port,codec=port_states(W,V,M,job['levels'])
    blocks,cp=channels(port,job['levels'])
    arrays={'port_states':port}
    for flags,J in zip(FLAGS,blocks): arrays['J_'+''.join(map(str,flags))]=J
    contexts=[]
    for basis in ('x','z'):
        local,prefix_error=preparation(SectorContext(circuit(basis),(0,0,0,0)))
        sigma1=tensor(local[:2]); sigma2=tensor(local[2:]); rho=np.kron(sigma1,sigma2)
        physical,coherence=physical_blocks(port,job['levels'],rho)
        reduced=apply_channels(blocks,rho)
        error=max(np.max(abs(a-b)) for a,b in zip(physical,reduced))
        assert error<1e-9
        pair,pair_cp=pair_channels(blocks,sigma1,sigma2)
        pair_states=[np.einsum('oipj,ij->op',J,sigma,optimize=True) for J,sigma in zip(pair,(sigma1,sigma2))]
        actual=density(reduced).reshape(9,9,9,9)
        marginals=[np.trace(actual,axis1=1,axis2=3),np.trace(actual,axis1=0,axis2=2)]
        marginal_error=max(float(np.linalg.norm(a-b,2)) for a,b in zip(pair_states,marginals))
        assert marginal_error<1e-9
        independent=split_density(np.kron(*pair_states))
        population=[np.diag(np.diag(a)) for a in reduced]
        for name,states in (('reference',physical),('local_flags',reduced),('population',population),('independent',independent)):
            arrays[basis+'_'+name]=flat(states)
        arrays[basis+'_rho']=rho
        arrays[basis+'_pair0']=pair[0]; arrays[basis+'_pair1']=pair[1]
        contexts.append(dict(basis=basis,prefix_product_error=prefix_error,physical_vs_Choi_maximum= float(error),
            operational_pair_marginal_error=marginal_error,pair_channel_checks=pair_cp,
            intersector_trace_distance_lower_bound=coherence,
            full_state_claim='FAIL' if coherence>.001 else 'NOT_ESTABLISHED',
            interpretation='Local-flag observable algebra only; no claim that comp/leak coherence can be discarded before arbitrary later Hamiltonian evolution'))
    file=attempt/'process.npz'
    np.savez_compressed(file,**arrays)
    return dict(archive=file.name,sha256=sha(file),codec=codec,process_checks=cp,contexts=contexts)


def expected(event,dem,basis):
    if event.startswith('D'):
        indices=[int(piece[1:]) for piece in event.split('_')]
        if len(indices)==1: return (1-dem_parity(dem,detectors=indices))/2
        a,b=indices
        return (1-dem_parity(dem,detectors=[a])-dem_parity(dem,detectors=[b])+dem_parity(dem,detectors=[a,b]))/4
    if event=='L0_or_L1': return (3-dem_parity(dem,logicals=[0])-dem_parity(dem,logicals=[1])-dem_parity(dem,logicals=[0,1]))/4
    if event.startswith('L'): return (1-dem_parity(dem,logicals=[int(event[1:])]))/2
    if basis=='z': return .25 if event=='M0_M1' else .5
    return expected(event.replace('M','D'),dem,basis)


def identity_audit(contexts,source,basis,rho):
    U=logical_cnot(4,2,3)@logical_cnot(4,0,1)
    maximum=0.
    for letter,q in (('I',None),('X',5),('Z',4)):
        P=np.eye(16) if q is None else tensor([PAULIS['IXYZ'.index(letter)] if target==q else PAULIS[0] for target in (8,4,9,5)])
        empty=[np.zeros((2**(4-sum(f)),)*2,complex) for f in FLAGS]
        empty[0]=P@U@rho@U.conj().T@P.conj().T
        rows,cq=evaluate(contexts,moments(empty))
        changed=stim.Circuit(); inserted=False
        for instruction in source.flattened():
            changed.append(instruction)
            if not inserted and instruction.name=='CX':
                if q is not None: changed.append(letter+'_ERROR',[q],1)
                inserted=True
        dem=changed.detector_error_model(decompose_errors=False)
        maximum=max(maximum,max(abs(r['probability']-expected(r['event'],dem,basis)) for r in rows))
        assert abs(np.trace(cq,axis1=-2,axis2=-1).sum()-1)<1e-9
    assert maximum<1e-10,maximum
    return maximum


def cq_distance(a,b):
    return float(.5*abs(np.linalg.eigvalsh(a-b)).sum())


def window(job,plan,attempt):
    basis=job['basis']; source=circuit(basis)
    contexts=[SectorContext(source,f,job['bridge'],job['leaked_one']) for f in FLAGS]
    local,_=preparation(contexts[0]); rho=tensor(local)
    identity=identity_audit(contexts,source,basis,rho)
    arrays={}; cases=[]
    for i,name in enumerate(job['process_results']):
        path=ROOT/name
        result=load(path)
        assert sha(path)==load(path.parent/'result_digest.json')['sha256']
        archive=path.parent/result['best']['archive']
        assert sha(archive)==result['best']['sha256']
        values={}; quantum={}
        with np.load(archive) as data:
            for label in ('reference','local_flags','population','independent'):
                rows,cq=evaluate(contexts,unpack(data[basis+'_'+label]))
                assert np.linalg.eigvalsh(cq).min()>=-1e-9
                assert abs(np.trace(cq,axis1=-2,axis2=-1).sum()-1)<1e-9
                values[label]=rows; quantum[label]=cq
                arrays[f'case{i}_{label}']=cq
        reference=np.array([r['probability'] for r in values['reference']])
        row=dict(arm=result['job']['arm'],role=result['job']['role'],process_result=str(path.relative_to(ROOT)),events=values,
            local_flag_maximum_event_error=float(max(abs(reference-np.array([r['probability'] for r in values['local_flags']])))),
            population_maximum_event_error=float(max(abs(reference-np.array([r['probability'] for r in values['population']])))),
            local_flag_cq_distance=cq_distance(quantum['reference'],quantum['local_flags']),
            population_cq_distance=cq_distance(quantum['reference'],quantum['population']),
            correlation_maximum_event_difference=float(max(abs(reference-np.array([r['probability'] for r in values['independent']])))),
            correlation_cq_distance=cq_distance(quantum['reference'],quantum['independent']))
        row['local_flags_status']='PASS' if max(row['local_flag_maximum_event_error'],row['local_flag_cq_distance'])<=.001 else 'FAIL'
        row['population_status']='PASS' if max(row['population_maximum_event_error'],row['population_cq_distance'])<=.001 else 'FAIL'
        cases.append(row)
    numerics=[]
    for arm in ('full','no_parasitic'):
        for kind,roles in (('time',('reference','time')),('basis',('basis','time'))):
            a,b=[next((i,c) for i,c in enumerate(cases) if c['arm']==arm and c['role']==role) for role in roles]
            difference=max(abs(x['probability']-y['probability']) for x,y in zip(a[1]['events']['reference'],b[1]['events']['reference']))
            distance=cq_distance(arrays[f'case{a[0]}_reference'],arrays[f'case{b[0]}_reference'])
            numerics.append(dict(arm=arm,kind=kind,maximum_event_difference=float(difference),cq_distance=distance,
                status='PASS' if max(difference,distance)<=plan['config']['acceptance']['reference_variation'] else 'FAIL'))
    contrast=[]
    for role in ('reference','time','basis'):
        full,control=[next(c for c in cases if c['arm']==arm and c['role']==role) for arm in ('full','no_parasitic')]
        actual=np.array([a['probability']-b['probability'] for a,b in zip(full['events']['reference'],control['events']['reference'])])
        mask=abs(actual)>=.0004
        for model in ('local_flags','population'):
            predicted=np.array([a['probability']-b['probability'] for a,b in zip(full['events'][model],control['events'][model])])
            delta=abs(predicted-actual)
            contrast.append(dict(role=role,model=model,resolved_events=int(mask.sum()),maximum_contrast_error=float(delta.max()),
                relative_failures=int(np.count_nonzero(mask & (delta>.2*abs(actual))))))
    np.savez_compressed(attempt/'window_outputs.npz',**arrays)
    save(attempt/'window_review.json',dict(job=job,cases=cases,numerics=numerics,contrasts=contrast,
        identity_and_Pauli_vs_DEM_maximum_error=identity,boundary_log=contexts[8].boundary_log))
    return dict(archive='window_outputs.npz',sha256=sha(attempt/'window_outputs.npz'),review='window_review.json',
        review_sha256=sha(attempt/'window_review.json'),maximum_flag_error=max(max(c['local_flag_cq_distance'],c['local_flag_maximum_event_error']) for c in cases),
        numerical_failures=sum(n['status']=='FAIL' for n in numerics),contrast_failures=sum(c['relative_failures'] for c in contrast if c['model']=='local_flags'))


def run_window(payload):
    started=time.monotonic(); job=payload['job']; plan=payload['plan']
    directory=Path(payload['directory']); attempts=directory/'attempts'; attempts.mkdir(exist_ok=True)
    attempt=attempts/f'{len(list(attempts.iterdir()))+1:04d}'; attempt.mkdir()
    save(attempt/'started.json',dict(job=job,pid=os.getpid()))
    try:
        for name,digest in {**plan['sources'],**plan['inputs']}.items(): assert sha(ROOT/name)==digest,name
        best=build_process(job,attempt) if job['kind']=='process' else window(job,plan,attempt)
        for key in ('archive','review'):
            if key in best: best[key]=str((attempt/best[key]).relative_to(directory))
        output=dict(status='PASS',job=job,best=best,source_signature=payload['source_signature'],pid=os.getpid(),history=[],cache_hits=0,
            worker_wall_seconds=time.monotonic()-started,worker_peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    except Exception as exc:
        import traceback
        (attempt/'traceback.txt').write_text(traceback.format_exc())
        output=dict(status='FAIL',job=job,source_signature=payload['source_signature'],pid=os.getpid(),history=[],
            error=f'{type(exc).__name__}: {exc}',worker_wall_seconds=time.monotonic()-started)
    save(attempt/'result.json',output)
    if output['status']=='PASS':
        save(directory/'result.json',output); save(directory/'result_digest.json',dict(sha256=sha(directory/'result.json')))
    return output
