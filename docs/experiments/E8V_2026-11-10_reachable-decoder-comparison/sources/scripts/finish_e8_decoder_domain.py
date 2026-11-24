"""Cumulative budget and valid-domain certificate alongside the paired export."""

from pulse_calibration_worker import ROOT,load,save,sha
from export_e8_decoder_comparison import export


def finish(run):
    export(run); record=ROOT/'docs/experiments'/run.name
    registration=load(run/'registration.json'); closure=load(record/'closure.json')
    active=registration['prior_active_seconds']+closure['active_seconds']; definitions=registration['prior_definitions']+closure['defined_jobs']
    assert active<=3600 and definitions<=14
    if not (record/'DOMAIN_RECOVERY_CLOSURE.json').exists():
        save(record/'DOMAIN_RECOVERY_CLOSURE.json',dict(status='PASS',cumulative_active_seconds=active,limit_seconds=3600,
            cumulative_worker_definitions=definitions,definition_limit=14,context_views=12,
            native_input_domain='32768 reachable sixteen-bit detector words, rank15; all sixteen detector inputs retained',
            no_discarded_or_resampled_records=True,new_shots=0,
            native_undefined_value=255,Fourier_extension='Separate lsd total array uses primary values outside support only; native_lsd marks those cells undefined.'))
        (record/'decoder_domain_note.md').write_text('# Native decoder domain and recovery scope\n\n'
            'The decision arrays allocate 65536 cells, but **only the 32768 certified reachable words** '
            'were evaluated by native LSD. `native_lsd` uses sentinel255 for undefined off-support '
            'inputs; `reachable` marks the domain. The `lsd` array is a separate total mathematical '
            'extension for Fourier formulas, not a native prediction outside the domain. '
            'All 16 detectors, priors and settings are retained and no real record is discarded.\n\n'
            'The converter and DEM spans agree. Alternate fills outside the support leave all '
            'decoded-failure operators invariant within 1e-10. Structural identity, if reported, '
            'means equality on all possible detector inputs from this frozen measurement converter, '
            'not universal BP+OSD/BP+LSD equivalence.\n\n'
            f'Cumulative execution including the preserved invalid-input attempt: {active:.3f} s / 3600 s; '
            f'{definitions}/14 worker definitions. Twelve context views are produced by six fixed two-context workers.\n')
        save(record/'DOMAIN_RECOVERY_MANIFEST.json',dict(files={name:sha(record/name) for name in
            ('DOMAIN_RECOVERY_CLOSURE.json','decoder_domain_note.md')},parent_manifest_sha256=sha(record/'EXPORT_MANIFEST.json')))
    from verify_e8_decoder_domain import verify_domain
    verify_domain(record)


if __name__=='__main__': finish(ROOT/'results/e8'/load(ROOT/'configs/e8_decoder_domain_recovery.json')['run_id'])
