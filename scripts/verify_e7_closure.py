"""Read-only sector-reference, endpoint-distribution and diagnostic-count audit."""

import itertools
import json
import sys
import numpy as np
import stim
from pulse_calibration_worker import ROOT,load,sha
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.window_context import SectorContext
from qldpc_study.window_interface import FLAGS,PAULIS,tensor
from qldpc_study.e7_sampler import compile_sector
from qldpc_study.e7_closure_checks import characteristic_operators


def verify(record):
    run=ROOT/'results/e7'/record.name
    manifest=load(record/'EXPORT_MANIFEST.json')['files']
    for name,digest in manifest.items(): assert sha(record/name)==digest,name
    for name,digest in load(record/'raw_inventory.json').items(): assert sha(run/name)==digest,name
    registration=load(record/'registration.json'); plan=registration['plan']
    for name,digest in {**plan['sources'],**plan['inputs']}.items(): assert sha(ROOT/name)==digest,name
    review=load(record/'review.json'); assert load(record/'closure.json')['resource_status']=='PASS'
    if review['status']!='PASS_E7_SECTOR_AND_CHANNEL_MIXTURE_CLOSURE':
        result=dict(status='PASS',scientific_status=review['status'],scope='Partial-artifact seals only')
        print(json.dumps(result)); return result
    sector_count=0; state_count=0; affine_count=0; shots=0; midpoint_count=0
    for case in review['cases']:
        job=case['job']; source=plan['contexts'][job['context_index']]
        name='primary_circuit.stim' if job['basis']=='x' else 'z_basis_circuit.stim'
        circuit=stim.Circuit.from_file(str(ROOT/'reference/bb8-baseline/qualification'/name))
        path=run/case['result_path']; row=load(path)
        assert sha(path)==load(path.parent/'result_digest.json')['sha256']
        archive=path.parent/row['best']['archive']; assert sha(archive)==row['best']['sha256']
        with np.load(ROOT/source['decoder_archive']) as parent:
            table=parent['table']; endpoint0=parent['baseline_joint']
        indices=np.arange(1<<18,dtype=np.uint64); bad=(indices>>16)!=table[(indices&65535).astype(int)]
        p0=float(endpoint0[bad].sum())
        with np.load(ROOT/source['joint_archive']) as parent:
            endpoints={arm:parent['joint_'+arm] for arm in plan['physical_arms']}
        with np.load(archive) as data:
            queries=data['queries']
            for i,flags in enumerate(FLAGS):
                context=SectorContext(circuit,flags,job['bridge'],job['leaked_one'])
                permutation=data[f'permutation_s{i}']
                assert np.array_equal(permutation[:16],np.arange(16))
                assert np.array_equal(np.sort(permutation),np.arange(context.next_wire))
                independent=[]
                for query in queries:
                    wires=tuple(q for j,q in enumerate(context.records) if int(query)>>j&1)
                    label,weight=context.response(wires)
                    digits=[(label//4**j)%4 for j in reversed(range(len(context.live)))]
                    independent.append(weight*tensor([PAULIS[a] for a in digits]))
                independent=np.array(independent)
                actual=characteristic_operators(compile_sector(context),queries)
                assert abs(np.linalg.eigvalsh(actual-independent)).max()<=1e-10
                for family in plan['config']['state_families']:
                    rho=data[f'{family}_rho_s{i}']; values=data[f'{family}_characters_s{i}']
                    assert abs(np.trace(rho)-1)<1e-12 and np.linalg.eigvalsh(rho).min()>=-1e-12
                    assert abs(values-values[0]).max()<=1e-10
                    expected=np.einsum('ij,qji->q',rho,independent).real
                    assert abs(expected-values[0]).max()<=1e-10
                    state_count+=1
                sector_count+=1
            for family in plan['config']['state_families']:
                assert abs(data[family+'_cq']-data[family+'_cq_renamed']).max()<=1e-10
                assert abs(data[family+'_cq']-data[family+'_cq_direct']).max()<=1e-10
            for check in case['mixture']['cases']:
                p1=float(endpoints[check['arm']][bad].sum()); expected=(1-check['s'])*p0+check['s']*p1
                assert abs(expected-check['decoded_rate'])<=1e-10 and check['status']=='PASS'
                affine_count+=1
            if job['bridge']=='dark' and job['leaked_one']==.5:
                for arm in plan['physical_arms']:
                    expected=(endpoint0+endpoints[arm])/2
                    assert abs(data['midpoint_joint_'+arm]-expected).max()<=1e-10
                    midpoint_count+=1
            for sample in case['mixture']['sampling']:
                prefix=f"sample_{sample['arm']}_{sample['s']}_{sample['method']}"
                records=data[prefix+'_records']; flags=data[prefix+'_flags']
                bits=np.unpackbits(records.astype('<u4').view(np.uint8).reshape(-1,4),axis=1,bitorder='little').astype(bool)
                converted=circuit.compile_m2d_converter().convert(measurements=bits,append_observables=True)
                syndrome=np.sum(converted[:,:16].astype(np.uint32)*(np.uint32(1)<<np.arange(16,dtype=np.uint32)),axis=1)
                logical=converted[:,16].astype(np.uint8)+2*converted[:,17].astype(np.uint8)
                failures=int(np.count_nonzero(logical!=table[syndrome]))
                assert failures==sample['failures'] and len(records)==sample['shots'] and sample['discarded_shots']==0
                assert int((flags!=0).sum())==sample['leaked_shots']
                if sample['method']=='branch': assert not np.any(flags[data[prefix+'_branch']==0])
                shots+=len(records)
    assert sector_count==192 and state_count==384 and affine_count==336 and shots==196608 and midpoint_count==8
    result=dict(status='PASS',scientific_status=review['status'],sealed_files=len(manifest),
        sector_operators_independently_recomputed=sector_count,unit_trace_sector_states_checked=state_count,
        affine_rates_recomputed=affine_count,full_midpoint_distributions_checked=midpoint_count,
        diagnostic_records_reconverted_and_redecoded=shots,original_main_cohort_unchanged=True,
        qualification='Software channel-mixture and semantic-wire closure; not physical coupling scaling or hardware calibration.')
    print(json.dumps(result,indent=2)); return result


if __name__=='__main__':
    verify(ROOT/'docs/experiments'/load(ROOT/'configs/e7_closure_audit.json')['run_id'])
