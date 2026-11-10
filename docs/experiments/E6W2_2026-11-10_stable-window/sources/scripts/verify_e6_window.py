"""Read-only E6W seals, real boundary positions and physical pair-marginal audit."""

import itertools
import json
from pathlib import Path
import numpy as np
import stim
from pulse_calibration_worker import ROOT,load,sha


def pair_output(amplitudes,n,which):
    A=amplitudes.reshape(n*n,n*n,-1)
    if which: A=A.transpose(1,0,2)
    A=A.reshape(n,n,-1)
    output=np.zeros((9,9),complex)
    for flags in itertools.product((0,1),repeat=2):
        choices=[np.arange(2,n) if f else np.arange(2) for f in flags]
        chosen=A[np.ix_(*choices,np.arange(A.shape[-1]))]
        live=[i for i,f in enumerate(flags) if not f]; leaked=[i for i,f in enumerate(flags) if f]
        B=chosen.transpose(live+leaked+[2]).reshape(2**len(live),-1)
        idx=[]
        for bits in itertools.product(range(2),repeat=len(live)):
            iterator=iter(bits); idx.append(np.ravel_multi_index(tuple(2 if f else next(iterator) for f in flags),(3,3)))
        output[np.ix_(idx,idx)]=B@B.conj().T
    return output


def verify(record):
    run=ROOT/'results/e6'/record.name
    manifest=load(record/'EXPORT_MANIFEST.json')['files']
    for name,digest in manifest.items(): assert sha(record/name)==digest,name
    for name,digest in load(record/'raw_inventory.json').items(): assert sha(run/name)==digest,name
    registration=load(record/'registration.json')
    for name,digest in {**registration['plan']['sources'],**registration['plan']['inputs']}.items(): assert sha(ROOT/name)==digest,name
    review=load(record/'review.json'); closure=load(record/'closure.json')
    assert closure['resource_status']=='PASS'
    physical_checks=0; source_processes=0
    one=[np.array([1,0]),np.array([0,1]),np.ones(2)/np.sqrt(2),np.array([1,-1])/np.sqrt(2),np.array([1,1j])/np.sqrt(2),np.array([1,-1j])/np.sqrt(2)]
    probes=[np.kron(a,b) for a,b in itertools.product(one,repeat=2)]+[np.array([1,0,0,1])/np.sqrt(2)]
    for p in review.get('processes',[]):
        path=run/p['result_path']; row=load(path)
        assert sha(path)==load(path.parent/'result_digest.json')['sha256']
        archive=path.parent/row['best']['archive']; assert sha(archive)==row['best']['sha256']
        with np.load(archive) as data:
            W=data['port_states']; n=p['job']['levels']
            assert np.linalg.norm(W.conj().T@W-np.eye(16),2)<1e-9
            norm=np.zeros((16,16),complex)
            for flags in itertools.product((0,1),repeat=4):
                J=data['J_'+''.join(map(str,flags))]
                norm+=np.einsum('oioj->ji',J)
                assert np.linalg.eigvalsh(J.reshape(J.shape[0]*16,-1)).min()>=-1e-9
            assert np.linalg.norm(norm-np.eye(16),2)<1e-9
            if p['job']['role']=='reference':
                for basis in ('x','z'):
                    rho=data[basis+'_rho'].reshape(4,4,4,4)
                    sigma=[np.trace(rho,axis1=1,axis2=3),np.trace(rho,axis1=0,axis2=2)]
                    for which in (0,1):
                        J=data[f'{basis}_pair{which}']
                        assert np.linalg.eigvalsh(J.reshape(36,36)).min()>=-1e-9
                        assert np.linalg.norm(np.einsum('oioj->ji',J)-np.eye(4),2)<1e-9
                        for psi in probes:
                            varied=np.outer(psi,psi.conj())
                            initial=np.kron(varied,sigma[1]) if which==0 else np.kron(sigma[0],varied)
                            values,vectors=np.linalg.eigh(initial)
                            assert values.min()>-1e-12
                            actual=pair_output(W@(vectors*np.sqrt(np.maximum(values,0))),n,which)
                            predicted=np.einsum('oipj,ij->op',J,varied,optimize=True)
                            assert np.linalg.norm(actual-predicted,2)<1e-9
                            physical_checks+=1
        source_processes+=1
    contexts=0; cq_checks=0
    for w in review.get('windows',[]):
        source=stim.Circuit.from_file(str(ROOT/'reference/bb8-baseline/qualification'/('primary_circuit.stim' if w['job']['basis']=='x' else 'z_basis_circuit.stim')))
        instructions=list(source.flattened())
        log=w['boundary_log']
        for r in log:
            instruction=instructions[r['instruction']]
            assert instruction.name==r['operation'] and r['qubit'] in [t.value for t in instruction.targets_copy()]
        measurements=[r for r in log if r['operation']=='M']
        assert measurements[0]['was_leaked'] and not measurements[8]['was_leaked']
        reset=next(r for r in log if r['operation']=='R' and r['qubit']==8 and r['records_before']==8)
        assert measurements[0]['instruction']<reset['instruction']<measurements[8]['instruction']
        assert w['identity_and_Pauli_vs_DEM_maximum_error']<1e-10
        path=run/w['result_path']; row=load(path); archive=path.parent/row['best']['archive']
        assert sha(archive)==row['best']['sha256']
        with np.load(archive) as data:
            for i,c in enumerate(w['cases']):
                a=data[f'case{i}_reference']; b=data[f'case{i}_local_flags']
                distance=float(.5*abs(np.linalg.eigvalsh(a-b)).sum())
                assert abs(distance-c['local_flag_cq_distance'])<1e-13
                assert np.linalg.eigvalsh(a).min()>=-1e-9 and abs(np.trace(a,axis1=-2,axis2=-1).sum()-1)<1e-9
                delta=max(abs(x['probability']-y['probability']) for x,y in zip(c['events']['reference'],c['events']['local_flags']))
                assert abs(delta-c['local_flag_maximum_event_error'])<1e-14
                cq_checks+=1
        contexts+=1
    result=dict(status='PASS',scientific_status=review['status'],sealed_files=len(manifest),source_processes_checked=source_processes,
        independent_physical_pair_input_probes=physical_checks,real_schedule_contexts_checked=contexts,quantum_record_readbacks=cq_checks,
        qualifier='Conditional logical-coordinate/flag algebra only; no calibration or full-state/hardware admission.')
    print(json.dumps(result,indent=2),flush=True)
    return result


if __name__=='__main__': verify(ROOT/'docs/experiments'/load(ROOT/'configs/e6_window_validation.json')['run_id'])
