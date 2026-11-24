"""Frozen native LSD on certified support; transparent two-context packaging."""

from pathlib import Path
import os
import numpy as np
from pulse_calibration_worker import ROOT,load,save,sha,canonical
import e8_decoder_worker as legacy
from qldpc_study.decoder_domain import reachable_syndromes
from qldpc_study.e7_sampler import load_kernels,failure_effect,convert_masks
from qldpc_study.e7_support import seed_for

_BASE_RUN=legacy.run_job
_BASE_COMPARE=legacy.compare_context


def build_valid_decoder(job,plan,attempt):
    from qldpc.decoders import SinterDecoder
    c=legacy.circuit(job['basis']); reachable,certificate=reachable_syndromes(c)
    config=load(ROOT/plan['config']['decoder_contract']); dem=c.detector_error_model(decompose_errors=False)
    decoder=SinterDecoder(**config['sinter_settings'],**config['secondary']['constructor_kwargs']).compile_decoder_for_dem(dem)
    assert decoder.num_detectors==16
    settings={}
    for key,expected in config['secondary']['effective_settings'].items():
        value=getattr(decoder.decoder,key); value=value.tolist() if isinstance(value,np.ndarray) else value
        assert value==expected,(key,value,expected); settings[key]=value
    source=next(s for s in plan['decoder_sources'] if s['basis']==job['basis'])
    with np.load(ROOT/source['archive']) as data: osd=data['table']
    ids=np.flatnonzero(reachable).astype(np.uint32); packed=np.column_stack([ids&255,ids>>8]).astype(np.uint8)
    predictions=decoder.decode_shots_bit_packed(packed)[:,0]
    assert predictions.max()<4 and predictions[0]==0
    native=np.full(65536,255,dtype=np.uint8); native[ids]=predictions
    # A mathematical extension only. All actual input words are in `reachable`.
    extended=osd.copy(); extended[ids]=predictions
    choices=np.random.default_rng(seed_for(plan['config']['master_seed'],job['basis'],'valid-domain')).choice(len(ids),512,replace=False)
    fresh=SinterDecoder(**config['sinter_settings'],**config['secondary']['constructor_kwargs']).compile_decoder_for_dem(dem)
    assert np.array_equal(fresh.decode_shots_bit_packed(packed[choices[::-1]])[:,0],predictions[choices[::-1]])
    primary=SinterDecoder(**config['sinter_settings'],**config['primary']['constructor_kwargs']).compile_decoder_for_dem(dem)
    assert np.array_equal(primary.decode_shots_bit_packed(packed[choices])[:,0],osd[ids[choices]])
    rows,count=legacy.paired_record_counts(job['basis'],[v for v in plan['sampling_views'] if v['basis']==job['basis'] and v['baseline']],osd,extended)
    file=attempt/'decoder_tables.npz'
    np.savez_compressed(file,osd=osd,lsd=extended,native_lsd=native,reachable=reachable,
        different_syndromes=ids[predictions!=osd[ids]].astype(np.uint16))
    return dict(archive=file.name,sha256=sha(file),rows=rows,paired_raw_records=count,settings=settings,
        decoder_type=type(decoder.decoder).__module__+'.'+type(decoder.decoder).__qualname__,
        table_disagreements=int(np.count_nonzero(predictions!=osd[ids])),structurally_identical=bool(np.array_equal(predictions,osd[ids])),
        identity_domain='All 32768 reachable sixteen-detector strings; no native claim outside that domain',
        native_prediction_sentinel=255,Fourier_extension='Primary values outside reachable support only; operator noninterference is separately certified',
        support_certificate=certificate,fresh_probes=512)


def compare_or_bundle(job,plan,attempt):
    if job['kind']!='context_bundle': return _BASE_COMPARE(job,plan,attempt)
    signature=canonical(plan); run=ROOT/'results/e8'/plan['config']['run_id']; stages=[]; maximum=0.
    for index,subjob in enumerate(job['sub_jobs']):
        directory=attempt/f'context_{index}'; directory.mkdir()
        best=_BASE_COMPARE(subjob,plan,directory)
        decoder=load(ROOT/subjob['decoder_result'])
        with np.load((ROOT/subjob['decoder_result']).parent/decoder['best']['archive']) as data:
            decision=data['lsd']; reachable=data['reachable']
        source=plan['contexts'][subjob['context_index']]
        with np.load(ROOT/source['archive']) as data: kernels=load_kernels(data)
        alternate=decision.copy(); alternate[~reachable]=(alternate[~reachable]+1)%4
        with np.load(directory/best['archive']) as data:
            for i,kernel in enumerate(kernels):
                # Native record conversion maps every possible raw record to
                # the certified domain, independently of state/noise/decoder.
                for masks in [kernel['quantum_masks'],kernel['uniform'],*[m for m,p in kernel['groups']]]:
                    converted=convert_masks(masks,kernel['converter_masks'])
                    assert np.all(reachable[(converted&65535).astype(int)])
                effect,_=failure_effect(kernel,alternate)
                difference=float(np.linalg.norm(effect-data[f'BP_LSD_s{i}'],2))
                assert difference<=1e-10; maximum=max(maximum,difference)
        identity=canonical(dict(job=subjob,source=signature)); alias=run/'jobs'/identity; alias.mkdir(exist_ok=False)
        file=alias/'decoder_effects.npz'; file.write_bytes((directory/best['archive']).read_bytes())
        report=alias/'comparison_review.json'; report.write_bytes((directory/best['review']).read_bytes())
        best=dict(best,archive=file.name,sha256=sha(file),review=report.name,review_sha256=sha(report),off_support_operator_guard='PASS')
        row=dict(status='PASS',job=subjob,best=best,source_signature=signature,pid=os.getpid(),history=[],cache_hits=0,
            worker_wall_seconds=0.,context_view=True,bundle_definition=canonical(dict(job=job,source=signature)))
        save(alias/'result.json',row); save(alias/'result_digest.json',dict(sha256=sha(alias/'result.json')))
        stages.append(dict(context_index=subjob['context_index'],result=str((alias/'result.json').relative_to(ROOT))))
    file=attempt/'bundle_index.npz'; np.savez_compressed(file,contexts=np.array([s['context_index'] for s in stages]))
    save(attempt/'domain_effect_checks.json',dict(status='PASS',contexts=stages,maximum_off_support_effect_difference=maximum,
        qualification='Native undefined inputs were never evaluated or used by real records; Fourier completion is mathematically unobservable.'))
    return dict(archive=file.name,sha256=sha(file),review='domain_effect_checks.json',review_sha256=sha(attempt/'domain_effect_checks.json'),
        maximum_off_support_effect_difference=maximum,contexts=stages)


def run_job(payload):
    legacy.build_decoder=build_valid_decoder
    legacy.compare_context=compare_or_bundle
    return _BASE_RUN(payload)
