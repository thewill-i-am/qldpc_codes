"""Export the recovery with an explicit cumulative owner-budget certificate."""

from pulse_calibration_worker import ROOT,load,save,sha
from export_e6_reset_transfer_8h import export


def finish(run):
    export(run)
    record=ROOT/'docs/experiments'/run.name
    registration=load(run/'registration.json')
    active=sum(load(p)['wall_seconds'] for p in (run/'sessions').glob('*/completed.json'))
    cumulative=registration['prior_active_seconds']+active
    aggregate=dict(prior_campaign=load(ROOT/'configs/e6_reset_transfer_recovery.json')['predecessor'],
        prior_active_seconds=registration['prior_active_seconds'],recovery_active_seconds=active,
        cumulative_active_seconds=cumulative,owner_limit_seconds=registration['owner_total_active_seconds'],
        status='PASS' if cumulative<=registration['owner_total_active_seconds'] else 'FAIL',
        cumulative_conservative_definitions=6+load(record/'closure.json')['defined_jobs']-2,
        qualification='Earlier per-job resource failure remains failed. Recovery uses a prospectively registered exact-control method and new per-job ceiling inside, not beyond, the original aggregate owner allowance. Reused full-arm arrays are charged only to the predecessor.')
    if not (record/'AGGREGATE_CLOSURE.json').exists():
        save(record/'AGGREGATE_CLOSURE.json',aggregate)
        (record/'recovery_scope.md').write_text('# Recovery and cumulative resource scope\n\n'
            f"Scientific status: `{load(run/'review.json')['status']}`.\n\n"
            f"Cumulative active execution: **{cumulative:.3f} s / 28800 s**. "
            f"Predecessor: {registration['prior_active_seconds']:.3f} s; recovery: {active:.3f} s.\n\n"
            'E6R2 closed at its 9000 s/job limit after two complete full-arm L9 results. '
            'Those arrays are reused exactly. E6R3 prospectively validates exact pair factorization '
            'for the already disconnected no-parasitic Hamiltonian and retries only the missing '
            'full-arm L11 reference under a new 12000 s/job ceiling. No aggregate time extension '
            'or scientific tolerance relaxation is applied. The unchanged eight-hour limit '
            'includes both campaigns, not eight hours for each.\n\n'
            'The generated main report uses the owner-wide 28800 s reference; '
            '`closure.json` states the stricter recovery-only remainder. '
            '`AGGREGATE_CLOSURE.json` is the cumulative certificate. '
            'Time/basis numerical variations remain observed probes, and full G6 remains open.\n')
        save(record/'RECOVERY_MANIFEST.json',dict(files={name:sha(record/name) for name in
            ('EXPORT_MANIFEST.json','AGGREGATE_CLOSURE.json','recovery_scope.md')}))
    from verify_e6_reset_transfer_recovery import verify_recovery
    verify_recovery(record)


if __name__=='__main__':
    finish(ROOT/'results/e6'/load(ROOT/'configs/e6_reset_transfer_recovery.json')['run_id'])
