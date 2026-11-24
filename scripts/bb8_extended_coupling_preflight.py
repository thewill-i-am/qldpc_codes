"""Register and run the static-only BB8 extension of the E8A coefficient grid."""

import argparse
from datetime import datetime, timezone
import hashlib
import itertools
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/experiments/BB8_2026-11-24_pre-em-campaign/extended_coupling'
E8A = Path('docs/experiments/E8A_2026-11-10_fixed-control-coupling')
E9S = Path('docs/experiments/E9S_2026-11-10_spacing-preflight')
QUAL = Path('reference/bb8-baseline/qualification')
SCALES = (1.25, 1.5, 2.0)
CROSS = ((0, 2), (0, 3), (1, 2), (1, 3))
CUTOFF = 22
GIB = 1024**3
THREAD_ENV = ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS')


def load(path):
    return json.loads((ROOT / path).read_bytes())


def sha(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def write(path, data):
    with path.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(data, indent=2, allow_nan=False) + '\n')


def now():
    return datetime.now(timezone.utc).isoformat()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def make_registration():
    inputs = {}

    def pin(path, expected=None):
        digest = sha(path)
        require(expected is None or digest == expected, f'Source hash mismatch: {path}')
        inputs[str(path)] = digest

    manifest = load(E8A / 'EXPORT_MANIFEST.json')['files']
    for name in ('registration.json', 'baseline_performance.json', 'closure.json'):
        pin(E8A / name, manifest[name])
    e8a = load(E8A / 'registration.json')
    plan = e8a['plan']
    for job_id in load(E8A / 'baseline_performance.json')['deterministic_job_ids']:
        name = f'jobs/{job_id}/result.json'
        pin(E8A / name, manifest[name])

    em = plan['physical_plan']['em_artifact']
    pin(em, plan['inputs'][em])
    for path in plan['source_embeddings'].values():
        pin(path, plan['inputs'][path])
    physical_name = plan['config']['source_physical_registration']
    physical_path = E8A / 'sources' / physical_name
    pin(physical_path, plan['inputs'][physical_name])
    physical = load(physical_path)
    gate_refs = {row['arm']: row['first_result'] for row in physical['jobs'] if row['role'] == 'reference'}
    for path in gate_refs.values():
        pin(path, physical['plan']['inputs'][path])
    pin(E9S / 'registration.json', load(E9S / 'EXPORT_MANIFEST.json')['files']['registration.json'])

    pin(QUAL / 'manifest.json')
    reference = load(QUAL / 'manifest.json')['artifacts']
    for name in ('code.json', 'schedule.json', 'noise.json', 'decoders.json', 'primary_circuit.stim', 'z_basis_circuit.stim'):
        pin(QUAL / name, reference[name])
    for name in ('src/qldpc_study/hamiltonian.py', 'src/qldpc_study/coupling_sweep.py'):
        pin(name, plan['sources'][name])
    pin(Path(__file__).resolve().relative_to(ROOT))

    nodes = plan['physical_plan']['node_order']
    return {
        'schema_version': 1, 'registered_at_utc': now(),
        'campaign': 'BB8_2026-11-24_pre-em-campaign/extended_coupling',
        'worktree_head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'e8a_source_commit': e8a['source_commit'], 'e8a_source_signature': e8a['source_signature'],
        'e8a_registration': str(E8A / 'registration.json'),
        'scales': list(SCALES), 'anchors': {'physical_no_parasitic': 0.0, 'nominal_full': 1.0},
        'formula': 'H(a) = H_no_parasitic + a * (H_full - H_no_parasitic); apply a only to the four cross-pair inverse-C/charge terms',
        'cross_pairs': [{'indices': list(pair), 'nodes': [nodes[i] for i in pair]} for pair in CROSS],
        'fixed': ['diagonal charging energies', 'intended pairs', 'EJ', 'CJ_total=0',
                  'isolated modes', 'N22 charge cutoff', 'selected waveforms and absolute carrier/frame convention',
                  'same nominal full-arm dressed embedding at each retained-level setting',
                  'BB [[8,2,2]] X/Z three-round schedule', 'SI1000 p=0.001', 'frozen baseline BP+OSD'],
        'nominal_setup': {'em_artifact': em, 'node_order': nodes, 'intended_pairs': plan['physical_plan']['intended_pairs'],
                          'EJ_GHz': plan['physical_plan']['EJ_GHz'], 'charge_cutoff': CUTOFF,
                          'source_embeddings': plan['source_embeddings'], 'gate_references': gate_refs,
                          **{k: plan[k] for k in ('frozen_carriers_GHz', 'base_variant', 'common_output_angles_rad', 'base_extra_angles')}},
        'prospective_e8a_comparable_configurations': plan['config']['configurations'],
        'future_validation': 'If separately authorized: pointwise E8A time/basis and CPTP/isometry/marginal guards, fresh operational matched-marginal controls and frozen decoded-failure contexts. The nominal physical 0 and 1 anchors are distinct from ideal SI1000.',
        'preflight_only': {'wall_limit_seconds': 60, 'threads': 1, 'new_dynamics_jobs': 0,
                           'new_EM_jobs': 0, 'new_sampling_shots': 0, 'expensive_jobs_authorized': False},
        'scope': 'Fixed-control mathematical counterfactual; no hardware or spacing inference. Tier 1 has priority and the coordinator decides any future dynamics.',
        'inputs_sha256': inputs,
    }


def scale_cross_terms(matrix, scale):
    scaled = matrix.copy()
    for i, j in CROSS:
        scaled[i, j] *= scale
        scaled[j, i] *= scale
    return scaled


def charging_row(inverse, couplings, scale):
    import numpy as np

    a = scale_cross_terms(inverse, scale)
    g = scale_cross_terms(couplings, scale)
    eig = np.linalg.eigvalsh(a)
    try:
        np.linalg.cholesky(a)
        cholesky = True
    except np.linalg.LinAlgError:
        cholesky = False
    positive = bool(eig[0] > 0 and cholesky)
    c = np.linalg.inv(a) if positive else None
    return {
        'scale': scale, 'charging_positive_definite': positive, 'cholesky_pass': cholesky,
        'inverse_eigenvalues_per_F': eig.tolist(), 'condition_number_2': float(eig[-1] / eig[0]) if positive else None,
        'inverse_F_inverse': a.tolist(), 'couplings_GHz': g.tolist(),
        'cross_coefficients_MHz': [float(1e3 * g[i, j]) for i, j in CROSS],
        'derived_C_max_offdiag_F': float(c[~np.eye(4, dtype=bool)].max()) if positive else None,
        'derived_C_min_row_sum_F': float(c.sum(axis=1).min()) if positive else None,
    }


def embedding_check(system, path, scales, guard):
    import numpy as np
    from qldpc_study.hamiltonian import apply_local

    with np.load(ROOT / path, allow_pickle=False) as data:
        v = data['embedding']
    levels = system.levels
    require(v.shape == (levels**4, 16) and np.isfinite(v).all(), f'Invalid embedding: {path}')
    loc = np.ravel_multi_index(np.array(list(itertools.product((0, 1), repeat=4))).T, system.dimensions)
    vd = v.conj().T
    isometry = float(np.linalg.norm(vd @ v - np.eye(16), 2))
    weight = float(np.min(abs(v[loc, range(16)])**2))

    hv = np.zeros_like(v)
    cross_hv = np.zeros_like(v)
    charge_v = [apply_local(v, mode.charge, i, system.dimensions) for i, mode in enumerate(system.modes)]
    for i, mode in enumerate(system.modes):
        hv += apply_local(v, np.diag(mode.energies), i, system.dimensions)
    for i, j in itertools.combinations(range(4), 2):
        pair_hv = system.couplings_GHz[i, j] * apply_local(charge_v[i], system.modes[j].charge, j, system.dimensions)
        hv += pair_hv
        if (i, j) in CROSS:
            cross_hv += pair_hv

    def outside_norm(hv_at_scale):
        return float(np.linalg.norm(hv_at_scale - v @ (vd @ hv_at_scale), 2))

    return {
        'levels': levels, 'archive': path, 'shape': list(v.shape), 'isometry_defect_2': isometry,
        'isometry_guard': guard, 'minimum_nominal_assignment_weight': weight,
        'static_input_check_pass': isometry < guard and weight >= 0.5,
        'idle_outside_subspace_norm_GHz': [
            {'scale': a, 'value': outside_norm(hv + (a - 1.0) * cross_hv)} for a in scales],
        'interpretation': 'Same sealed V at all scales. ||(I - VV†) H(a, idle) V||_2 is a static mixing diagnostic, not a propagated leakage estimate or admission criterion.',
    }


def gate_screen(result, criteria):
    best = result['best']
    metrics = {k: best['cycles'][0]['metrics'][k] for k in
               ('average_target_overlap', 'average_final_leakage', 'worst_final_leakage')}
    checks = {
        'overlap': metrics['average_target_overlap'] >= criteria['minimum_average_target_overlap'],
        'average_leakage': metrics['average_final_leakage'] <= criteria['maximum_average_final_leakage'],
        'worst_leakage': metrics['worst_final_leakage'] <= criteria['maximum_worst_final_leakage'],
    }
    return {'status': 'PASS' if all(checks.values()) else 'FAIL_INHERITED_ASPIRATIONS',
            'metrics': metrics, 'checks': checks, 'duration_ns': best['physical_duration_ns']}


def resource_screen(plan, scales):
    performance = load(E8A / 'baseline_performance.json')
    closure = load(E8A / 'closure.json')
    rows = [load(E8A / f'jobs/{key}/result.json') for key in performance['deterministic_job_ids']]
    by_role = {}
    for config in plan['config']['configurations']:
        role, levels = config['role'], config['levels']
        samples = [r for r in rows if r['job']['role'] == role]
        wall = [r['worker_wall_seconds'] for r in samples]
        by_role[role] = {
            'levels': levels, 'dt_ns': config['dt'], 'hilbert_dimension': levels**4,
            'one_complex128_16_column_block_bytes': levels**4 * 16 * 16,
            'E8A_observed_seconds': wall, 'E8A_min_seconds': min(wall), 'E8A_max_seconds': max(wall),
            'E8A_max_worker_RSS_GiB': max(r['worker_peak_RSS_KiB'] for r in samples) * 1024 / GIB,
        }
    parallel = plan['parallel']
    limits = plan['limits']
    per_worker_peak = max(v['E8A_max_worker_RSS_GiB'] for v in by_role.values())
    mem_allowance = per_worker_peak * parallel['workers'] * parallel['memory_safety_factor']
    mem_available = next(int(line.split()[1]) * 1024 / GIB for line in Path('/proc/meminfo').read_text().splitlines()
                         if line.startswith('MemAvailable:'))
    mem_budget = min(parallel['aggregate_memory_GiB'], mem_available * parallel['available_memory_fraction'])
    cpus = len(os.sched_getaffinity(0))
    disk_free = shutil.disk_usage(ROOT).free / 1024**2
    return {
        'e8a_observed': {'scales': plan['config']['new_scales'], 'new_jobs': closure['defined_jobs'],
                         'reused_endpoint_configurations': closure['reused_endpoint_configurations'],
                         'batch_wall_seconds': performance['wall_seconds'], 'active_seconds': closure['active_seconds'],
                         'worker_elapsed_sum_seconds': sum(r['worker_wall_seconds'] for r in rows),
                         'sampled_parent_plus_workers_RSS_GiB': performance['sampled_peak_parent_plus_workers_RSS_bytes'] / GIB,
                         'raw_output_MiB': closure['raw_output_MiB'], 'by_role': by_role},
        'extension_cost_comparison': {
            'same_shape_new_jobs': len(scales) * len(by_role), 'possible_additional_finer_checks_if_authorized': len(scales),
            'E8A_proxy_one_scale_serial_seconds_min_to_max': [sum(v[key] for v in by_role.values())
                                                             for key in ('E8A_min_seconds', 'E8A_max_seconds')],
            'E8A_proxy_same_shape_active_seconds': closure['active_seconds'],
            'E8A_proxy_same_shape_raw_output_MiB': closure['raw_output_MiB'],
            'proxy_only': 'Same dimensions, time steps and schedule, not measured extended-scale costs. Stationary eigensolver/convergence, caches, compression and host contention can change cost. Refinements are extra.',
            'any_e8a_full_motif_job_under_60s': min(r['worker_wall_seconds'] for r in rows) < 60,
        },
        'e8a_caps_for_comparison_only': {'limits': limits, 'parallel': parallel, 'analysis_reserve_seconds': 180},
        'local_snapshot_not_tier1_clearance': {
            'available_CPU_affinity_count': cpus, 'linux_MemAvailable_GiB': mem_available, 'workspace_free_MiB': disk_free,
            'e8a_style_memory_budget_GiB': mem_budget, 'historical_per_worker_max_times_workers_times_safety_GiB': mem_allowance,
            'arithmetic_cpu_check': cpus >= parallel['workers'] * parallel['threads'],
            'arithmetic_memory_check': mem_budget >= mem_allowance and mem_available >= parallel['host_memory_reserve_GiB'],
            'arithmetic_disk_check': disk_free >= limits['disk_MiB'],
        },
    }


def preflight(registration):
    import numpy as np
    import scipy
    from qldpc_study.hamiltonian import TransmonSystem

    for path, expected in registration['inputs_sha256'].items():
        require(sha(path) == expected, f'Registered source changed: {path}')
    require(registration['scales'] == list(SCALES), 'Unexpected registered grid')
    e8a = load(registration['e8a_registration'])
    plan = e8a['plan']
    physical = plan['physical_plan']
    em = load(physical['em_artifact'])
    require(em['status'] == 'OWNER_ACCEPTED_FINAL' and em['terminal_order'] == physical['node_order'], 'Wrong nominal matrix')
    require(physical['intended_pairs'] == [[0, 1], [2, 3]], 'Unexpected intended-pair partition')
    systems = {int(level): TransmonSystem(em['C_F'], physical['EJ_GHz'], int(level), CUTOFF)
               for level in plan['source_embeddings']}
    nominal = systems[min(systems)]
    old_grid = [charging_row(nominal.inverse, nominal.couplings_GHz, row['scale']) for row in e8a['coefficient_reports']]
    relative_inverse_defect = max(float(np.max(abs(np.asarray(a['inverse_F_inverse']) - b['inverse_F_inverse'])) /
                                        np.max(abs(np.asarray(b['inverse_F_inverse']))))
                                  for a, b in zip(old_grid, e8a['coefficient_reports']))
    coefficient_defect = max(float(np.max(abs(np.asarray(a['couplings_GHz']) - b['couplings_GHz'])))
                             for a, b in zip(old_grid, e8a['coefficient_reports']))
    require(relative_inverse_defect < 1e-12 and coefficient_defect < 1e-12, 'E8A coefficient anchor mismatch')
    scales = (0.0, 1.0, *SCALES)
    charging = [charging_row(nominal.inverse, nominal.couplings_GHz, a) for a in scales]
    embedding = [embedding_check(system, plan['source_embeddings'][str(level)], scales, plan['config']['admission']['isometry_guard'])
                 for level, system in systems.items()]
    gate_criteria = {k: v for k, v in load(E9S / 'registration.json')['functionality'].items()
                     if k.startswith(('minimum_', 'maximum_'))}
    gate = {arm: gate_screen(load(path), gate_criteria) for arm, path in registration['nominal_setup']['gate_references'].items()}
    static_pass = all(row['charging_positive_definite'] for row in charging) and all(row['static_input_check_pass'] for row in embedding)
    return {
        'schema_version': 1, 'evaluated_at_utc': now(), 'registration_sha256': sha(OUT / 'registration.json'),
        'status': 'PASS_STATIC_PREFLIGHT_ONLY' if static_pass else 'FAIL_STATIC_PREFLIGHT',
        'environment': {'python': platform.python_version(), 'executable': sys.executable,
                        'numpy': np.__version__, 'scipy': scipy.__version__, 'thread_environment': {k: os.environ[k] for k in THREAD_ENV}},
        'baseline_anchor_check': {'e8a_grid': [row['scale'] for row in old_grid],
                                  'max_relative_inverse_C_entry_defect': relative_inverse_defect,
                                  'max_charge_coefficient_entry_defect_GHz': coefficient_defect},
        'charging': charging, 'embedding': embedding,
        'gate_admission': {'criteria': gate_criteria, 'inherited_anchors': gate,
                           'new_scales': [{'scale': a, 'status': 'NOT_MEASURED', 'admitted': False} for a in SCALES],
                           'engineering_admitted': False, 'logical_risk_admitted': False},
        'resources': resource_screen(plan, SCALES),
        'execution': {'decision': 'DEFER_NO_OPTIONAL_DYNAMICS', 'new_dynamics_jobs': 0, 'new_EM_jobs': 0,
                      'new_sampling_shots': 0, 'tier_1_priority': True,
                      'reason': 'No full-motif configuration has a sub-60-second E8A precedent; extended runtime is unmeasured and nominal gate aspirations fail. Coordinator approval is required for any diagnostic propagation.'},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('register', 'preflight'))
    parser.add_argument('--stdout', action='store_true', help='Recheck without writing another evidence file')
    args = parser.parse_args()
    started = time.monotonic()
    if args.action == 'register':
        OUT.mkdir(parents=True, exist_ok=True)
        write(OUT / 'registration.json', make_registration())
        print(OUT / 'registration.json')
        return
    for key in THREAD_ENV:
        os.environ[key] = '1'
    sys.path.insert(0, str(ROOT / 'src'))
    result = preflight(load(OUT / 'registration.json'))
    result['execution']['script_elapsed_seconds'] = time.monotonic() - started
    result['execution']['script_peak_RSS_KiB'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if args.stdout:
        print(json.dumps(result, indent=2, allow_nan=False))
    else:
        write(OUT / 'preflight.json', result)
        print(f"{result['status']}: {result['execution']['decision']} ({result['execution']['script_elapsed_seconds']:.3f} s)")
    if result['status'] == 'FAIL_STATIC_PREFLIGHT':
        sys.exit(1)


if __name__ == '__main__':
    main()
