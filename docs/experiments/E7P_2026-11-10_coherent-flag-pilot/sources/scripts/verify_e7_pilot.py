"""Independent complete-record/decoder/count audit of the E7 fixed cohort."""

import json
from pathlib import Path
import sys
import numpy as np
import stim
from pulse_calibration_worker import ROOT,load,sha,canonical
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.e7_sampler import load_kernels,characteristics,fwht
from qldpc_study.e7_support import intervals


def verify(record):
    run=ROOT/'results/e7'/record.name
    manifest=load(record/'EXPORT_MANIFEST.json')['files']
    for name,digest in manifest.items(): assert sha(record/name)==digest,name
    for name,digest in load(record/'raw_inventory.json').items(): assert sha(run/name)==digest,name
    registration=load(record/'registration.json'); plan=registration['plan']; config=plan['config']
    for name,digest in {**plan['sources'],**plan['inputs']}.items(): assert sha(ROOT/name)==digest,name
    review=load(record/'review.json'); closure=load(record/'closure.json'); assert closure['resource_status']=='PASS'
    if review['status']!='PASS_SCOPED_E7_INTEGRATION_AND_FIXED_SAMPLING':
        result=dict(status='PASS',scientific_status=review['status'],sealed_files=len(manifest),scope='Partial-delivery seals only; scientific gates not inferred')
        print(json.dumps(result,indent=2)); return result
    tables={}; observed={b:np.zeros(65536,dtype=bool) for b in ('x','z')}; circuits={}
    def path_for(job): return run/'jobs'/canonical(dict(job=job,source=registration['source_signature']))/'result.json'
    def sealed(job):
        path=path_for(job); row=load(path)
        assert sha(path)==load(path.parent/'result_digest.json')['sha256']
        file=path.parent/row['best']['archive']; assert sha(file)==row['best']['sha256']
        return row,file
    for job in registration['decoder_jobs']:
        row,file=sealed(job)
        with np.load(file) as data: tables[job['basis']]=data['table']
        assert len(tables[job['basis']])==65536
        name='primary_circuit.stim' if job['basis']=='x' else 'z_basis_circuit.stim'
        circuits[job['basis']]=stim.Circuit.from_file(str(ROOT/'reference/bb8-baseline/qualification'/name))
    rows={}; raw_shots=0; conversions=0
    for stage in registration['sampling_stages']:
        for job in stage['jobs']:
            row,file=sealed(job); c=circuits[job['basis']]
            with np.load(file) as data:
                for repeat in row['best']['rows']:
                    arm=repeat['arm']; index=repeat['repeat']; records=data[f'{arm}_r{index}_records']; flags=data[f'{arm}_r{index}_flags']
                    bits=np.unpackbits(records.astype('<u4').view(np.uint8).reshape(-1,4),axis=1,bitorder='little').astype(bool)
                    result=c.compile_m2d_converter().convert(measurements=bits,append_observables=True)
                    syndrome=np.sum(result[:,:16].astype(np.uint32)*(np.uint32(1)<<np.arange(16,dtype=np.uint32)),axis=1)
                    logical=result[:,16].astype(np.uint8)+2*result[:,17].astype(np.uint8)
                    failed=logical!=tables[job['basis']][syndrome]
                    assert len(records)==repeat['shots'] and int(failed.sum())==repeat['failures']
                    assert int(((flags!=0)&failed).sum())==repeat['failures_with_leakage']
                    assert int(((flags==0)&failed).sum())==repeat['failures_without_leakage']
                    assert int((flags!=0).sum())==repeat['leaked_shots'] and repeat['discarded_shots']==0
                    observed[job['basis']][syndrome]=True
                    key=(job['basis'],'baseline' if job.get('baseline') else job['bridge'],None if job.get('baseline') else job['leaked_one'],arm)
                    accumulator=rows.setdefault(key,[0,0]); accumulator[0]+=len(records); accumulator[1]+=int(failed.sum())
                    raw_shots+=len(records); conversions+=len(records)
    assert raw_shots==review['total_main_shots']==2600000
    for r in review['summary']:
        key=(r['basis'],r['bridge'],r['leaked_one'],r['arm']); assert rows[key]==[r['shots'],r['failures']]
        assert np.max(abs(np.asarray(intervals(r['failures'],r['shots'])['wilson'])-r['Wilson95']))<1e-14
        assert np.max(abs(np.asarray(intervals(r['failures'],r['shots'],alpha=.05/52)['clopper_pearson'])-r['simultaneous95']))<1e-14
    from qldpc.decoders import SinterDecoder
    decoder_config=load(ROOT/'reference/bb8-baseline/qualification/decoders.json'); decisions=0
    for basis,c in circuits.items():
        decoder=SinterDecoder(**decoder_config['sinter_settings'],**decoder_config['primary']['constructor_kwargs']).compile_decoder_for_dem(c.detector_error_model(decompose_errors=False))
        indices=np.flatnonzero(observed[basis]); packed=np.column_stack([indices&255,indices>>8]).astype(np.uint8)
        actual=decoder.decode_shots_bit_packed(packed)[:,0]
        assert np.array_equal(actual,tables[basis][indices]); decisions+=len(indices)
    joint_checks=0; character_checks=0
    for job in registration['integration_jobs']:
        row,file=sealed(job)
        with np.load(file) as data:
            kernels=load_kernels(data)
            blocks={arm:[data[f'rho_{arm}_s{i}'] for i in range(16)] for arm in config['physical_arms']}
        path=path_for(job).parent/row['best']['exact_joint_file']; assert sha(path)==row['best']['exact_joint_sha256']
        indices=np.arange(1<<18,dtype=np.uint64); bad=(indices>>16)!=tables[job['basis']][(indices&65535).astype(int)]
        with np.load(path) as data:
            for arm in config['physical_arms']:
                distribution=data['joint_'+arm]
                assert distribution.min()>-1e-10 and abs(distribution.sum()-1)<1e-9
                assert abs(float(distribution[bad].sum())-row['best']['exact_rates'][arm])<1e-10
                joint_checks+=1
            queries=np.random.default_rng(77109).integers(0,1<<18,64,dtype=np.uint64)
            raw=np.zeros(len(queries),dtype=np.uint64)
            for i,mask in enumerate(kernels[0]['converter_masks']): raw^=((queries>>np.uint64(i))&1)*mask
            for arm in ('full','independent_full'):
                weights=np.array([np.trace(rho).real for rho in blocks[arm]]); weights/=weights.sum()
                values=np.zeros(len(queries))
                for weight,kernel,rho in zip(weights,kernels,blocks[arm]):
                    if weight: values+=weight*characteristics(kernel,rho/np.trace(rho).real,raw)
                assert np.max(abs(values-fwht(data['joint_'+arm])[queries]))<1e-9
                character_checks+=len(queries)
    result=dict(status='PASS',scientific_status=review['status'],sealed_files=len(manifest),
        raw_records_reconverted=conversions,decoded_counts_recomputed=raw_shots,fresh_decoder_decisions_rechecked=decisions,
        full_joint_distributions_checked=joint_checks,categorical_vs_binary_noise_characters=character_checks,
        final_arm_count=52,discarded_shots=0,
        qualification='Conditional single-window model and fixed baseline decoder only; no unique hardware risk, coupling grid or spacing crossover.')
    print(json.dumps(result,indent=2),flush=True)
    return result


if __name__=='__main__': verify(ROOT/'docs/experiments'/load(ROOT/'configs/e7_circuit_pilot.json')['run_id'])
