"""Native-domain, no-filtering and off-support noninterference certificate."""

import json
import sys
import numpy as np
import stim
from pulse_calibration_worker import ROOT,load,sha,canonical
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.decoder_domain import reachable_syndromes
from qldpc_study.e7_sampler import load_kernels,failure_effect
from verify_e8_decoder_comparison import verify


def verify_domain(record):
    registration=load(record/'registration.json'); plan=registration['plan']; run=ROOT/'results/e8'/record.name
    review=load(record/'review.json'); valid_masks={}
    for job in registration['decoder_jobs']:
        file='primary_circuit.stim' if job['basis']=='x' else 'z_basis_circuit.stim'
        c=stim.Circuit.from_file(str(ROOT/'reference/bb8-baseline/qualification'/file))
        mask,certificate=reachable_syndromes(c); assert certificate['rank']==15 and certificate['reachable_count']==32768
        valid_masks[job['basis']]=mask
        path=run/'jobs'/canonical(dict(job=job,source=registration['source_signature']))/'result.json'
        if path.exists():
            row=load(path)
            with np.load(path.parent/row['best']['archive']) as data:
                assert np.array_equal(data['reachable'],mask)
                assert np.all(data['native_lsd'][~mask]==255)
                assert np.array_equal(data['native_lsd'][mask],data['lsd'][mask])
                assert np.array_equal(data['lsd'][~mask],data['osd'][~mask])
                assert np.count_nonzero(data['native_lsd'][mask]!=data['osd'][mask])==row['best']['table_disagreements']
    result=verify(record)
    manifest=load(record/'DOMAIN_RECOVERY_MANIFEST.json')
    assert manifest['parent_manifest_sha256']==sha(record/'EXPORT_MANIFEST.json')
    for name,digest in manifest['files'].items(): assert sha(record/name)==digest,name
    closure=load(record/'DOMAIN_RECOVERY_CLOSURE.json')
    assert closure['cumulative_active_seconds']<=3600 and closure['cumulative_worker_definitions']<=14
    if review['status'] in ('PASS_REGISTERED_DECODER_COMPARISON','PAIRED_PASS_SECONDARY_GRID_LIMITED'):
        records=0
        for view in plan['sampling_views']:
            path=ROOT/view['result']; row=load(path)
            file='primary_circuit.stim' if view['basis']=='x' else 'z_basis_circuit.stim'
            c=stim.Circuit.from_file(str(ROOT/'reference/bb8-baseline/qualification'/file))
            with np.load(path.parent/row['best']['archive']) as data:
                for repeat in row['best']['rows']:
                    raw=data[f"{repeat['arm']}_r{repeat['repeat']}_records"]
                    bits=np.unpackbits(raw.astype('<u4').view(np.uint8).reshape(-1,4),axis=1,bitorder='little').astype(bool)
                    det=c.compile_m2d_converter().convert(measurements=bits,append_observables=True)[:,:16]
                    words=np.sum(det.astype(np.uint32)*(np.uint32(1)<<np.arange(16,dtype=np.uint32)),axis=1)
                    assert np.all(valid_masks[view['basis']][words]); records+=len(raw)
        assert records==2600000
        effect_checks=0; maximum=0.
        for job in registration['context_jobs']:
            path=run/'jobs'/canonical(dict(job=job,source=registration['source_signature']))/'result.json'; row=load(path)
            assert row['context_view'] and not (path.parent/'definition.json').exists()
            decoder=load(ROOT/job['decoder_result'])
            with np.load((ROOT/job['decoder_result']).parent/decoder['best']['archive']) as data:
                decision=data['lsd']; reachable=data['reachable']
            with np.load(ROOT/plan['contexts'][job['context_index']]['archive']) as data: kernels=load_kernels(data)
            alternate=decision.copy(); alternate[~reachable]=(alternate[~reachable]+1)%4
            selected=(job['context_index']*7)%16
            actual,_=failure_effect(kernels[selected],alternate)
            with np.load(path.parent/row['best']['archive']) as data:
                difference=float(np.linalg.norm(actual-data[f'BP_LSD_s{selected}'],2))
                assert difference<=1e-10; maximum=max(maximum,difference)
            effect_checks+=1
        result.update(native_valid_detector_words_per_basis=32768,detectors_retained=16,reachable_raw_records_verified=records,
            discarded_records=0,off_support_operator_spot_checks=effect_checks,maximum_off_support_spot_difference=maximum,
            cumulative_active_seconds=closure['cumulative_active_seconds'],cumulative_worker_definitions=closure['cumulative_worker_definitions'],
            Fourier_extension_not_native_prediction=True)
    print(json.dumps(result,indent=2)); return result


if __name__=='__main__': verify_domain(ROOT/'docs/experiments'/load(ROOT/'configs/e8_decoder_domain_recovery.json')['run_id'])
