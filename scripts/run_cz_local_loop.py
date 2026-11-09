"""Registered resumable coordinate search and held-resolution finalist checks."""

import argparse
import copy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from pulse_calibration_worker import ROOT, canonical, load, map_json, save, sha

sys.path.insert(0, str(ROOT/'src'))

CONFIG = ROOT/'configs/e5_cz_local_loop.json'


def objective(metrics):
    return (1-metrics['average_target_overlap'] + .5*metrics['worst_final_leakage']
            + .25*metrics['average_final_leakage'])


def attains(metrics, targets):
    return (metrics['average_target_overlap'] >= targets['average_overlap_min']
            and metrics['average_final_leakage'] <= targets['average_leakage_max']
            and metrics['worst_final_leakage'] <= targets['worst_leakage_max'])


def acceptable(candidate, incumbent, baseline, settings):
    return (objective(candidate) < objective(incumbent)-settings['minimum_objective_improvement']
            and candidate['average_target_overlap'] >= baseline['average_target_overlap']-settings['maximum_overlap_regression']
            and candidate['worst_final_leakage'] <= baseline['worst_final_leakage']+settings['maximum_worst_leakage_regression'])


def neighbors(variant, coordinate, scale=1):
    result = []
    name = coordinate['name']
    for sign in (-1, 1):
        trial = copy.deepcopy(variant)
        value = round(trial.get(name, 0)+sign*coordinate['step']*scale, 12)
        if coordinate['bounds'][0] <= value <= coordinate['bounds'][1]:
            if value:
                trial[name] = value
            else:
                trial.pop(name, None)
            result.append(trial)
    return result


def register(run):
    if (run/'registration.json').exists():
        return load(run/'registration.json')
    config = load(CONFIG)
    parent_run = ROOT/'results/pulse_calibration'/config['parent_run']
    review_path = parent_run/'finalist_confirmation_review.json'
    review = load(review_path)
    if review['status'] != 'CONFIRMED_IMPROVEMENT' or not review['numerical_pass']:
        raise ValueError('A numerically confirmed parent is required')
    parent_registration = load(parent_run/'registration.json')
    plan = copy.deepcopy(parent_registration['plan'])
    plan.update(limits=config['limits'], parallel=config['parallel'], numerics=config['numerics'], local_loop=config)
    original = ROOT/'docs/experiments'/plan['parent']
    full = load(original/'full_review.json')['final']['full']
    controls = copy.deepcopy(full['parameters'])
    refined = load(original/'single_selection_refined.json')['selected']
    for key in ('1:x_pi', '1:y_half_pi'):
        controls['singles'][key] = refined[key]
    plan['local_controls'] = controls
    plan['frozen_carriers_GHz'] = [0.0]*4
    for pulse in full['microwave']:
        plan['frozen_carriers_GHz'][pulse['node']] = pulse['carrier_GHz']
    # Prove that a zero-delta job reconstructs the confirmed physical sequence.
    from cz_local_loop_worker import make_local_context
    from dataclasses import asdict
    context, events = make_local_context(None, plan, {})
    parent = next(row for row in review['selected'] if row['job']['arm'] == 'full')['best']
    assert [asdict(p) for p in context.microwave] == parent['microwave']
    assert [asdict(p) for p in context.flux] == parent['flux']
    assert [dict(time_ns=t, angles_rad=a) for t, a in context.frames] == parent['frames']
    assert events == parent['events']
    names = ['scripts/run_cz_local_loop.py', 'scripts/cz_local_loop_worker.py',
             'configs/e5_cz_local_loop.json', 'tests/test_cz_local_loop.py',
             'src/qldpc_study/composition_analysis.py', 'scripts/validation_fused_worker.py',
             'src/qldpc_study/fused_charge_propagation.py', 'scripts/pulse_pool_optimized.py']
    plan['kernel_hashes'].update({name: sha(ROOT/name) for name in names})
    inputs = dict(parent_registration['input_hashes'])
    for path in (review_path, parent_run/'registration.json', original/'single_selection_refined.json', original/'full_review.json'):
        inputs[str(path.relative_to(ROOT))] = sha(path)
    registration = dict(at=datetime.now(timezone.utc).isoformat(), plan=plan,
        input_hashes=inputs, source_signature=canonical(plan), parent_run=config['parent_run'],
        parent_review_sha256=sha(review_path),
        parent_selected=review['selected'], environment=dict(python=sys.executable,
            versions=json.loads(subprocess.check_output([sys.executable, '-c',
                'import json,numpy,scipy; print(json.dumps(dict(numpy=numpy.__version__,scipy=scipy.__version__)))'], text=True))),
        scientific_scope='New exploratory targets; historical criteria/results retained. Closed-system local motif only. No QEC or hardware validation.')
    run.mkdir(parents=True, exist_ok=False)
    save(run/'registration.json', registration)
    for name in set(plan['kernel_hashes']) | set(inputs):
        target = run/'sources'/name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes())
    return registration


class LocalLoop:
    def __init__(self, run, registration):
        self.run = run
        self.registration = registration
        self.plan = registration['plan']
        self.config = self.plan['local_loop']
        for name, digest in {**registration['input_hashes'], **self.plan['kernel_hashes']}.items():
            if sha(ROOT/name) != digest:
                raise ValueError('Frozen input/source changed: '+name)
        self.started = time.monotonic()
        self.previous = sum(load(p)['wall_seconds'] for p in (run/'sessions').glob('*/completed.json'))
        self.deadline = self.started+self.config['limits']['campaign_wall_seconds']-self.previous
        self.pool = None

    def job(self, variant, arm='full', levels=7, dt=.025):
        return dict(kind='full_followup', kernel='fused',
            numerical_variant_hashes=self.plan['kernel_hashes'], arm=arm,
            numerics=dict(levels=levels, cutoff=22, dt=dt), variant=variant)

    def batch(self, label, jobs):
        import pulse_pool_optimized
        from cz_local_loop_worker import run_local
        pulse_pool_optimized.dispatch = run_local
        if self.pool is None:
            self.pool = pulse_pool_optimized.IncrementalPool(self.run, self.plan,
                self.registration['source_signature'], workers=2, threads=1,
                expected_job_GiB=1.5, deadline=self.deadline)
        print('START '+label, flush=True)
        rows, performance = self.pool.batch(jobs, label)
        path = self.run/(label+'.json')
        if not path.exists():
            save(path, dict(jobs=jobs, performance=performance,
                results=[dict(job=r['job'], result_path=self.result_path(r)) for r in rows]))
        for row in rows:
            if row['best']['isometry_defect'] > self.plan['numerics']['isometry_guard']:
                raise ValueError('Isometry guard failed; preserve result and stop')
        print('DONE '+label, flush=True)
        return rows

    def result_path(self, row):
        identity = canonical(dict(job=row['job'], source=self.registration['source_signature']))
        return f'jobs/{identity}/result.json'

    def fit(self, row, angles=None):
        from qldpc_study.composition_analysis import common_frame_fit, apply_common_frame
        from qldpc_study.dynamics import logical_cnot, map_metrics
        from run_validation_followup import matrix
        target = logical_cnot(4, 2, 3)@logical_cnot(4, 0, 1)
        result = copy.deepcopy(row)
        M = matrix(row['best'])
        fit = common_frame_fit(M, target) if angles is None else None
        angles = fit['angles_rad'] if fit else angles
        changed = apply_common_frame(M, angles)
        result['best'].update(corrected_map=map_json(changed), metrics=map_metrics(changed, target),
            additional_common_output_angles_rad=angles, local_loop_frame_fit=fit,
            derived_map_policy='Additional common output-frame correction; original worker result and evolution archive retained')
        return result

    def search(self):
        path = self.run/'search_review.json'
        if path.exists():
            return load(path)
        settings = self.config['search']
        base = self.fit(self.batch('00_baseline', [self.job({})])[0])
        best = base
        history = []
        reason = 'SEARCH_EXHAUSTED'
        schedule = [(f'sweep_{s+1}_{c["name"]}', c, settings['shrink_per_sweep']**s)
                    for s in range(settings['sweeps']) for c in settings['coordinates']]
        schedule += [('fallback_'+c['name'], c, 1) for c in settings['microwave_fallback']]
        for index, (label, coordinate, scale) in enumerate(schedule):
            if attains(best['best']['metrics'], self.config['practical_targets']):
                reason = 'PRACTICAL_TARGETS_AT_SEARCH_RESOLUTION'
                break
            # Existing batches are replayed from sealed jobs on resume, even if
            # the remaining search admission allowance is now small.
            existing = (self.run/(f'{index+1:02d}_{label}.json')).exists()
            spent = self.previous+time.monotonic()-self.started
            remaining = self.deadline-time.monotonic()
            if not existing and (spent >= self.config['limits']['search_wall_seconds']
                    or remaining < self.config['limits']['confirmation_reserve_seconds']):
                reason = 'SEARCH_ALLOWANCE_PRESERVING_CONFIRMATION_RESERVE'
                break
            variants = neighbors(best['job']['variant'], coordinate, scale)
            rows = self.batch(f'{index+1:02d}_{label}', [self.job(v) for v in variants])
            fitted = [self.fit(r) for r in rows]
            eligible = [r for r in fitted if acceptable(r['best']['metrics'], best['best']['metrics'], base['best']['metrics'], settings)]
            chosen = min(eligible, key=lambda r: objective(r['best']['metrics'])) if eligible else best
            decision = dict(coordinate=coordinate, scale=scale, previous_variant=best['job']['variant'],
                selected_variant=chosen['job']['variant'],
                candidates=[dict(variant=r['job']['variant'], metrics=r['best']['metrics'],
                    objective=objective(r['best']['metrics']), result_path=self.result_path(r),
                    frame_fit=r['best']['local_loop_frame_fit']) for r in fitted])
            history.append(decision)
            journal = self.run/(f'decision_{index+1:02d}.json')
            if journal.exists():
                if load(journal) != decision:
                    raise ValueError('Deterministic search replay mismatch')
            else:
                save(journal, decision)
            best = chosen
            print(json.dumps(dict(stage=label, selected=best['job']['variant'],
                metrics=best['best']['metrics']), sort_keys=True), flush=True)
            if index == len(settings['coordinates'])*settings['sweeps']-1:
                sweep_decisions = history[-len(settings['coordinates'])*settings['sweeps']:]
                if all(d['selected_variant'] == d['previous_variant'] for d in sweep_decisions):
                    # Still admit the registered D4 fallback after no CZ gain.
                    reason = 'NO_CZ_GAIN_TRYING_D4_FALLBACK'
        result = dict(status='EXPLORATORY_SELECTION', stop_reason=reason,
            baseline_metrics=base['best']['metrics'], selected_variant=best['job']['variant'],
            selected_metrics=best['best']['metrics'], selected_result_path=self.result_path(best),
            frozen_additional_output_angles_rad=best['best']['additional_common_output_angles_rad'],
            improved=acceptable(best['best']['metrics'], base['best']['metrics'], base['best']['metrics'], settings),
            history=history)
        save(path, result)
        return result

    def confirm(self, search):
        from run_validation_followup import comparison
        if not search['improved']:
            return dict(status='NO_IMPROVED_CANDIDATE', validated_reference='parent', search=search)
        variant = search['selected_variant']
        angles = search['frozen_additional_output_angles_rad']
        freeze = self.run/'finalist_registration.json'
        if not freeze.exists():
            save(freeze, dict(variant=variant, angles_rad=angles,
                policy=self.config['confirmation_policy'], search_sha256=sha(self.run/'search_review.json')))
        fine = self.batch('20_finalist_basis', [self.job(variant, arm, levels, .0125)
            for levels in (9, 11) for arm in ('full', 'no_parasitic')])
        finer = self.batch('21_finalist_time', [self.job(variant, arm, 9, .00625)
            for arm in ('full', 'no_parasitic')])
        fine = [self.fit(r, angles) for r in fine]
        finer = [self.fit(r, angles) for r in finer]
        checks = {}
        for arm in ('full', 'no_parasitic'):
            same = [r for r in fine if r['job']['arm'] == arm]
            last = next(r for r in finer if r['job']['arm'] == arm)
            checks[arm] = dict(basis=comparison(*same, self.plan), time=comparison(same[0], last, self.plan))
        numeric = all(c['status'] == 'PASS' for tests in checks.values() for c in tests.values())
        parent = next(r for r in self.registration['parent_selected'] if r['job']['arm'] == 'full')
        new = next(r for r in finer if r['job']['arm'] == 'full')
        improvement = acceptable(new['best']['metrics'], parent['best']['metrics'], parent['best']['metrics'], self.config['search'])
        return dict(status='CONFIRMED_IMPROVEMENT' if numeric and improvement else 'FINALIST_NOT_CONFIRMED',
            numerical_pass=numeric, improves_parent=improvement, checks=checks,
            selected_variant=variant, frozen_additional_output_angles_rad=angles,
            results=[dict(arm=r['job']['arm'], metrics=r['best']['metrics'], result_path=self.result_path(r),
                practical_targets=attains(r['best']['metrics'], self.config['practical_targets']),
                original_targets=attains(r['best']['metrics'], self.config['original_targets'])) for r in finer],
            validated_reference='new finalist' if numeric and improvement else 'parent',
            scope='Finite closed-system four-mode sequence; no hardware, channel-reduction or QEC validation')


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('action', choices=['register', 'run'])
    args = parser.parse_args()
    config = load(CONFIG)
    run = ROOT/'results/pulse_calibration'/config['run_id']
    registration = register(run)
    if args.action == 'register':
        print(json.dumps(dict(registered=str(run), signature=registration['source_signature'])), flush=True)
        return
    if (run/'review.json').exists():
        print('Completed review already exists: '+str(run/'review.json'))
        return
    lock = run/'controller.lock'
    with lock.open('a') as stream:
        import fcntl
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        loop = LocalLoop(run, registration)
        sessions = run/'sessions'
        sessions.mkdir(exist_ok=True)
        session = sessions/f'{len(list(sessions.iterdir()))+1:04d}'
        session.mkdir()
        save(session/'started.json', dict(pid=os.getpid(), at=datetime.now(timezone.utc).isoformat()))
        result = None
        try:
            search = loop.search()
            result = loop.confirm(search)
            save(run/'review.json', result)
            print(json.dumps(result, indent=2), flush=True)
        except Exception as error:
            import traceback
            (session/'traceback.txt').write_text(traceback.format_exc())
            save(session/'failure.json', dict(error=f'{type(error).__name__}: {error}'))
            raise
        finally:
            if loop.pool is not None:
                loop.pool.close()
            save(session/'completed.json', dict(status=result['status'] if result else 'STOPPED_WITHOUT_REVIEW',
                wall_seconds=time.monotonic()-loop.started))


if __name__ == '__main__':
    main()
