"""Independent paired-record counts and endpoint/decoder decision readback."""

import json
import sys
import numpy as np
import stim
from pulse_calibration_worker import ROOT,load,sha,canonical
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.decoder_comparison import paired_statistics,holm_adjust


def verify(record):
    run=ROOT/'results/e8'/record.name; manifest=load(record/'EXPORT_MANIFEST.json')['files']
    for name,digest in manifest.items(): assert sha(record/name)==digest,name
    for name,digest in load(record/'raw_inventory.json').items(): assert sha(run/name)==digest,name
    registration=load(record/'registration.json'); plan=registration['plan']; review=load(record/'review.json')
    for name,digest in {**plan['sources'],**plan['inputs']}.items(): assert sha(ROOT/name)==digest,name
    assert load(record/'closure.json')['resource_status']=='PASS'
    if review['status'] not in ('PASS_REGISTERED_DECODER_COMPARISON','PAIRED_PASS_SECONDARY_GRID_LIMITED'):
        result=dict(status='PASS',scientific_status=review['status'],scope='Partial-delivery seals only')
        print(json.dumps(result)); return result
    tables={}; observed={b:np.zeros(65536,dtype=bool) for b in ('x','z')}; circuits={}
    for job in registration['decoder_jobs']:
        path=run/'jobs'/canonical(dict(job=job,source=registration['source_signature']))/'result.json'; row=load(path)
        assert sha(path)==load(path.parent/'result_digest.json')['sha256']
        archive=path.parent/row['best']['archive']; assert sha(archive)==row['best']['sha256']
        with np.load(archive) as data: tables[job['basis']]=(data['osd'],data['lsd'])
        a,b=tables[job['basis']]; assert int((a!=b).sum())==row['best']['table_disagreements']
        file='primary_circuit.stim' if job['basis']=='x' else 'z_basis_circuit.stim'
        circuits[job['basis']]=stim.Circuit.from_file(str(ROOT/'reference/bb8-baseline/qualification'/file))
    counts={}; raw_count=0
    for view in plan['sampling_views']:
        path=ROOT/view['result']; row=load(path)
        assert sha(path)==load(path.parent/'result_digest.json')['sha256']
        with np.load(path.parent/row['best']['archive']) as data:
            for repeat in row['best']['rows']:
                records=data[f"{repeat['arm']}_r{repeat['repeat']}_records"]
                bits=np.unpackbits(records.astype('<u4').view(np.uint8).reshape(-1,4),axis=1,bitorder='little').astype(bool)
                value=circuits[view['basis']].compile_m2d_converter().convert(measurements=bits,append_observables=True)
                syndrome=np.sum(value[:,:16].astype(np.uint32)*(np.uint32(1)<<np.arange(16,dtype=np.uint32)),axis=1)
                logical=value[:,16].astype(np.uint8)+2*value[:,17].astype(np.uint8)
                a=tables[view['basis']][0][syndrome]!=logical; b=tables[view['basis']][1][syndrome]!=logical
                assert int(a.sum())==repeat['failures']
                key=(view['basis'],'baseline' if view['baseline'] else view['bridge'],None if view['baseline'] else view['leaked_one'],repeat['arm'])
                counts.setdefault(key,np.zeros(4,dtype=np.int64)); counts[key]+=np.bincount(2*a.astype(np.uint8)+b.astype(np.uint8),minlength=4)
                observed[view['basis']][syndrome]=True; raw_count+=len(records)
    assert raw_count==2600000 and len(counts)==52
    fresh_decisions=0
    from qldpc.decoders import SinterDecoder
    decoder_config=load(ROOT/plan['config']['decoder_contract'])
    for basis,c in circuits.items():
        decoder=SinterDecoder(**decoder_config['sinter_settings'],**decoder_config['secondary']['constructor_kwargs']).compile_decoder_for_dem(c.detector_error_model(decompose_errors=False))
        ids=np.flatnonzero(observed[basis]); packed=np.column_stack([ids&255,ids>>8]).astype(np.uint8)
        assert np.array_equal(decoder.decode_shots_bit_packed(packed)[:,0],tables[basis][1][ids]); fresh_decisions+=len(ids)
    stats=[]
    for row in review['summary']:
        key=tuple(row[k] for k in ('basis','bridge','leaked_one','arm'))
        assert np.array_equal(counts[key],row['counts'])
        checked=paired_statistics(counts[key]); stats.append(checked)
        for k,v in checked.items():
            if isinstance(v,(int,float,list)): assert np.max(abs(np.asarray(v)-np.asarray(row[k])))<1e-13,k
            else: assert v==row[k]
    adjusted=holm_adjust(stats)
    assert all(abs(a-r['McNemar_Holm_p'])<1e-13 for a,r in zip(adjusted,review['summary']))
    endpoint_checks=0
    for job in registration['context_jobs']:
        path=run/'jobs'/canonical(dict(job=job,source=registration['source_signature']))/'result.json'; row=load(path)
        report=load(path.parent/row['best']['review']); source=plan['contexts'][job['context_index']]
        ids=np.arange(1<<18,dtype=np.uint64); syndrome=(ids&65535).astype(int); actual=ids>>16
        with np.load(ROOT/source['joint_archive']) as parent:
            for arm,scale,process in (('full',1.,'correlated'),('independent_full',1.,'matched_independent'),
                ('no_parasitic',0.,'correlated'),('independent_no_parasitic',0.,'matched_independent')):
                rate=next(r for r in report['grid_rates'] if r['scale']==scale and r['role']=='reference' and r['arm']==process)
                for method,decision in zip(('BP_OSD','BP_LSD'),tables[job['basis']]):
                    assert abs(float(parent['joint_'+arm][actual!=decision[syndrome]].sum())-rate[method])<1e-10
                    endpoint_checks+=1
        for check in report['numerical_checks']:
            subset=[r for r in report['grid_rates'] if r['scale']==check['scale'] and r['arm']==check['arm']]
            role='finer' if any(r['role']=='finer' for r in subset) else 'reference'
            fine=next(r for r in subset if r['role']==role); time=next(r for r in subset if r['role']==('reference' if role=='finer' else 'time'))
            high=next(r for r in subset if r['role']=='basis'); low=next(r for r in subset if r['role']=='time'); method=check['decoder']
            assert abs(abs(fine[method]-time[method])-check['time_variation'])<1e-13
            assert abs(abs(high[method]-low[method])-check['basis_variation'])<1e-13
    result=dict(status='PASS',scientific_status=review['status'],sealed_files=len(manifest),paired_raw_records_recomputed=raw_count,
        paired_arm_counts=52,fresh_secondary_decisions_rechecked=fresh_decisions,full_joint_endpoint_checks=endpoint_checks,
        original_primary_counts_unchanged=True,new_monte_carlo_shots=0,
        qualification='Frozen algorithm comparison under common baseline priors; no oracle/hardware or spacing inference.')
    print(json.dumps(result,indent=2)); return result


if __name__=='__main__': verify(ROOT/'docs/experiments'/load(ROOT/'configs/e8_decoder_comparison.json')['run_id'])
