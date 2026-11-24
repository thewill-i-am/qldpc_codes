"""Pointwise eligibility of a registered one-variable EM sensitivity comparison."""

from copy import deepcopy

import numpy as np

from .geometry_risk_pipeline import checked, load, number, require, within

PADDING = {'lateral_padding': 'lateral_padding_um', 'below_substrate_padding': 'below_substrate_um',
           'above_top_ground_padding': 'above_top_ground_um'}
ENERGY_CHECKS = ('finite', 'four_terminals', 'H1_dimension', 'positive_energy', 'positive_rows', 'signs', 'symmetry', 'energy', 'inverse')


def variant_settings(label):
    return (4 if label == 'h4_p3' else 2, 2 if label == 'h2_p2' else 3, 1e-11 if label == 'tight_linear' else 1e-10)


def verify_variant_extraction(data, variant, raw, audit, solver, plan, required_audit):
    h, p, tol = variant_settings(variant)
    d = data['spacing_um']; m = data['mesh']; conf = data['solver']['configuration']['sha256']; prov = data['provenance']
    mesh = m['artifact']['sha256']; dof = m['H1_degrees_of_freedom']; terminal = data['terminal_order']
    matrix = raw['matrix']
    require(raw['status'] == 'PASS' and raw['execution']['returncode'] == 0 and matrix['all_terminal_solves_converged'] is True
            and all(raw['algebraic_checks'].get(k) is True for k in ENERGY_CHECKS)
            and (raw['run_id'], raw['spacing_um'], raw['terminal_order'], raw['mesh_sha256'], raw['solver_configuration_sha256'])
            == (prov['run_id'], d, terminal, mesh, conf)
            and matrix['H1_unknowns'] == [dof] and all(matrix[k] == data[k] for k in ('C_F', 'C_inverse_per_F')),
            'Comparison raw extraction failed or does not match signed matrix and identity')
    for key in ('voltage_V', 'energies_J', 'solver_iterations'):
        values = matrix[key]
        require(len(values) == 4 and all(number(x) and (x != 0 if key == 'voltage_V' else x > 0) for x in values),
                f'Invalid comparison {key}')
    require(np.allclose(2*np.asarray(matrix['energies_J'])/np.square(matrix['voltage_V']), np.diag(data['C_F']), rtol=1e-8, atol=0),
            'Comparison Maxwell diagonal disagrees with actual-voltage energy normalization')
    flux = np.asarray(matrix['C_charge_F'], float)
    require(flux.shape == (4, 4) and np.isfinite(flux).all(), 'Comparison lacks the direct-flux diagnostic')
    audit_checks = {r['check_id']: r['status'] for r in audit['checks']}
    needed = set(required_audit) | {'fixed-chip-e9s-polygons-and-gaps', 'variant-solver-and-units'}
    require((audit['status'], audit['mesh_sha256'], audit['spacing_um'], audit['solver_configuration_sha256'],
             audit['geometry'], audit['expected_terminal_order'], audit['numerical_variant'], audit['nodes'], audit['tetrahedra'], audit.get(f'H1_p{p}'))
            == ('PASS', mesh, d, conf, data['geometry'], terminal, variant, m['nodes'], m['tetrahedra'], dof)
            and len(audit_checks) == len(audit['checks']) and needed <= audit_checks.keys() and all(x == 'PASS' for x in audit_checks.values()),
            'EM comparison audit failed mandatory material, geometry, terminal, or solver/units checks')
    pad = data['boundaries']['exterior_padding_um']
    require(solver['Solver']['Order'] == p and solver['Solver']['Linear']['Tol'] == tol and plan['mesh']['in_plane_near_um'] == h
            and solver['Problem']['Type'] == 'Electrostatic' and solver['Model']['L0'] == .001
            and all(plan['exterior'][key] == pad[edge] for edge, key in (('lateral', 'lateral_padding_um'),
                ('below_substrate', 'below_substrate_um'), ('above_top_ground', 'above_top_ground_um'))),
            'Comparison does not have the registered native mesh/order/tolerance/exterior settings')


def _document(root, ref):
    return load(checked(within(root, ref['path']), ref['sha256']))


def require_same_distance_variant(root, primary, other, variant):
    """Fail closed on mixed changes; compare native settings as well as labels."""
    require(primary['spacing_um'] == other['spacing_um'] and primary['geometry'] == other['geometry'],
            'EM variants must retain the same geometry and spacing')
    h, p, tol = variant_settings(variant)
    expected_bounds = deepcopy(primary['boundaries'])
    if variant in PADDING:
        expected_bounds['exterior_padding_um'][variant.removesuffix('_padding')] = 1500
    require(expected_bounds == other['boundaries'], 'EM variant changed other boundary settings')
    pri_mesh, var_mesh = (r['mesh']['artifact']['sha256'] for r in (primary, other))
    require((pri_mesh == var_mesh) == (variant in ('h2_p2', 'tight_linear')), 'Comparison does not retain/change the expected serialized mesh')
    a, b = (r['solver'] for r in (primary, other))
    constant_solver = ('name', 'version', 'changeset', 'mpi_ranks', 'threads_per_rank', 'linear_method', 'linear_max_iterations',
                       'mesh_length_scale_m', 'adaptivity')
    require(a['binary']['sha256'] == b['binary']['sha256'] and all(a[k] == b[k] for k in constant_solver)
            and primary['provenance']['hostname'] == other['provenance']['hostname'], 'EM comparison changes solver binary/build, host, or execution settings')
    base = _document(root, a['configuration']); candidate = _document(root, b['configuration'])
    require((base['Solver']['Order'], base['Solver']['Linear']['Tol']) == (3, 1e-10)
            and (candidate['Solver']['Order'], candidate['Solver']['Linear']['Tol']) == (p, tol),
            'Primary or variant native solver order/tolerance is unregistered')
    for config in (base, candidate):
        config['Problem'].pop('Output', None)
        config['Model'].pop('Mesh', None)
    base['Solver']['Order'] = p
    base['Solver']['Linear']['Tol'] = tol
    require(base == candidate, 'EM comparison changes native solver settings outside the registered variant')

    plans = [_document(root, r['mesh']['geometry_plan']) for r in (primary, other)]
    for plan in plans:
        for key in ('scope', 'limits', 'execution_policy', 'budget_policy'):
            plan.pop(key, None)
        # Native config above, not any stale generator defaults, governs the solve.
        for key in ('field_order', 'linear_tolerance'):
            plan.get('solver', {}).pop(key, None)
    base, candidate = plans
    require((base['mesh']['in_plane_near_um'], candidate['mesh']['in_plane_near_um']) == (2, h),
            'Primary or variant native near-edge mesh length is unregistered')
    base['mesh']['in_plane_near_um'] = h
    if variant in PADDING:
        base['exterior'][PADDING[variant]] = 1500
        layer_key = {'below_substrate_padding': 'lower_vacuum_z_um', 'above_top_ground_padding': 'upper_vacuum_offsets_um'}.get(variant)
        if layer_key is not None:
            z_old = base['mesh'][layer_key]; z_new = candidate['mesh'][layer_key]
            # Permit added exterior layers only. Interior grading and the shared
            # layer coordinates (including the old 1000 um boundary) stay fixed.
            lower = variant == 'below_substrate_padding'
            require(len(z_new) > len(z_old) and np.all(np.diff(z_new) > 0) and
                    ((z_new[-len(z_old):] == z_old and z_new[0] == z_old[0]-500) if lower
                     else (z_new[:len(z_old)] == z_old and z_new[-1] == z_old[-1]+500)),
                    'Padding comparison changed the shared vertical grading')
            base['mesh'][layer_key] = z_new
    require(base == candidate, 'EM comparison changes geometry-plan settings outside the registered variant')
    raws = [_document(root, r['provenance']['raw_result']) for r in (primary, other)]
    require(raws[0]['matrix']['voltage_V'] == raws[1]['matrix']['voltage_V'], 'EM comparison changed excitation voltages')
