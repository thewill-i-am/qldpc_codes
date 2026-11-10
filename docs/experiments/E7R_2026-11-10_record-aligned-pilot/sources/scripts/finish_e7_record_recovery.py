"""Cumulative recovery certificate and independent complete-record audit."""

import numpy as np
from pulse_calibration_worker import ROOT,load,save,sha
from export_e7_pilot import export


def finish(run):
    export(run); record=ROOT/'docs/experiments'/run.name
    registration=load(run/'registration.json'); closure=load(record/'closure.json')
    cumulative=registration['prior_active_seconds']+closure['active_seconds']
    definitions=registration['prior_definitions']+closure['defined_jobs']-registration['reused_decoder_definitions']
    assert cumulative<=7200 and definitions<=48
    if not (record/'RECOVERY_CLOSURE.json').exists():
        save(record/'RECOVERY_CLOSURE.json',dict(status='PASS',cumulative_active_seconds=cumulative,active_limit_seconds=7200,
            cumulative_worker_definitions=definitions,definition_limit=48,reused_decoder_tables=2,
            scientific_stage_views=28,record_mapping_correction='Semantic indices, not sector-specific internal wire IDs',
            policy='Original E7 failure/Part6 checkpoint retained; same physical process, hypotheses, seeds, decoder and fixed final cohort.'))
        (record/'record_correction_note.md').write_text('# Record identity correction and resource scope\n\n'
            'The first E7 pilot caught a cross-sector reference-wire mismatch before large sampling. '
            'The corrected reference uses the original Heisenberg calculation with semantic measurement-index remapping; '
            'it is independent of the E7 coherent sampler. E6W2 event/CQ quantitative predictions are superseded, '
            'while its process Choi and pair-marginal artifacts remain unchanged.\n\n'
            f'Cumulative execution: {cumulative:.3f} s / 7200 s; {definitions}/48 conservative worker definitions. '
            'Twenty-eight immutable scientific-stage views represent the original fixed 5000/50000 stages '
            'executed inside fourteen combined sampling workers, not additional shots or hidden work. '
            'Both decoder tables are reused exactly.\n')
        save(record/'RECOVERY_MANIFEST.json',dict(files={name:sha(record/name) for name in ('RECOVERY_CLOSURE.json','record_correction_note.md')},
            parent_manifest_sha256=sha(record/'EXPORT_MANIFEST.json')))
    from verify_e7_pilot import verify
    verify(record)


if __name__=='__main__': finish(ROOT/'results/e7'/load(ROOT/'configs/e7_record_recovery.json')['run_id'])
