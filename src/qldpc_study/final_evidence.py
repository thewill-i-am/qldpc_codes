"""Compact-evidence synthesis with explicit authority and no spacing inversion."""

import hashlib
import json
from pathlib import Path
import re
import numpy as np
import stim

ROOT=Path(__file__).resolve().parents[2]


def load(path):
    return json.loads(Path(path).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def source_paths(config):
    paths={key:ROOT/name for key,name in config['sources'].items()}
    registration=load(paths['decoder_registration'])
    folder=paths['decoder_registration'].parent
    for job in registration['decoder_jobs']:
        identity=canonical(dict(job=job,source=registration['source_signature']))
        paths['decoder_meta_'+job['basis']]=folder/'jobs'/identity/'result.json'
    artifact=load(paths['nominal_em'])
    paths['em_source_result']=ROOT/artifact['source_result']
    paths['nominal_geometry']=ROOT/'docs/experiments/E3_2026-11-06_deterministic-motif/s100/geometry.json'
    return paths


def spacing_assessment(config,paths):
    artifact=load(paths['nominal_em']); stack=paths['nominal_stack'].read_text()
    assert sha(paths['nominal_stack'])==artifact['physics_contract_sha256']
    assert sha(paths['em_acceptance'])==artifact['acceptance_record_sha256']
    assert sha(paths['em_source_result'])==artifact['source_result_sha256']
    match=re.search(r'nominal_pair_spacing:\s*\{value:\s*([0-9.]+),\s*unit:\s*um\b',stack)
    assert match,'Nominal spacing must be explicitly sourced, not guessed from a mesh label'
    nominal=float(match.group(1))
    geometry=load(paths['geometry']); spaces=sorted({float(c['spacing_um']) for c in geometry['cases']})
    accepted=[]
    for name in config['accepted_em_artifacts']:
        data=load(ROOT/name)
        assert data['status']=='OWNER_ACCEPTED_FINAL' and data['physics_contract']==config['sources']['nominal_stack']
        accepted.append(dict(path=name,run_id=data['run_id'],nominal_spacing_um=nominal))
    assert len(accepted)==1,'A new source set needs a new explicit mapping assessment'
    return dict(status='GEOMETRY_COUPLING_TRANSFER_NOT_ESTABLISHED',audited_geometry_spacings_um=spaces,
        audited_geometry_scope='Historical deterministic polygon/mesh cases, not matched-stack accepted EM spacing samples',
        nominal_spacing_um=nominal,accepted_current_stack_matrices=accepted,
        nominal_near_edge_mesh_um=artifact['near_edge_mesh_length_um'],geometry_coupling_map_validated=False,
        coefficient_grid_is_distance_grid=False,safe_spacing_um=None,distance_factor_two_threshold_um=None,
        reasons=['One accepted current-stack nominal C, not a matched-stack C(distance) series',
            'Numerical mesh/order and exterior variations are not spacing points',
            'Hamiltonian inverse-coefficient interpolation has no validated distance assignment',
            'Risk nonmonotonicity blocks an unsupported unique inversion'])


def summary(config,paths):
    code=load(paths['code']); assert code['parameters']==[8,2,2]
    circuit=stim.Circuit.from_file(str(paths['primary_circuit']))
    z_circuit=stim.Circuit.from_file(str(paths['z_circuit']))
    assert circuit.num_qubits==z_circuit.num_qubits==16 and circuit.num_detectors==z_circuit.num_detectors==16
    assert circuit.num_measurements==z_circuit.num_measurements==32 and circuit.num_observables==2
    checks=load(paths['baseline_checks'])
    assert len(checks)==13 and all(v['status']=='PASS' for v in checks.values())
    for key in ('baseline_build','baseline_independent_build'):
        rebuild=load(paths[key]); assert len(rebuild)==17 and all(rebuild.values())
    em=load(paths['nominal_em']); C=np.array(em['C_F'])
    assert em['status']=='OWNER_ACCEPTED_FINAL' and em['terminal_order']==['X0','D4','X1','D5']
    assert np.linalg.eigvalsh(C).min()>0 and np.max(abs(C-C.T))<1e-25
    assert load(paths['historical_em_evaluation'])['g4']=='NOT PASSED'
    acceptance=load(paths['em_acceptance']); assert acceptance['decision']=='ACCEPTED_FINAL_NOMINAL_EM_SOLUTION'
    g7=load(paths['e7']); grid=load(paths['coupling']); dec=load(paths['decoders'])
    assert g7['status']=='PASS_SCOPED_E7_INTEGRATION_AND_FIXED_SAMPLING' and g7.get('reference_correction')
    assert grid['status']=='PASS_DECLARED_FIXED_CONTROL_COUPLING_GRID'
    assert dec['status']=='PASS_REGISTERED_DECODER_COMPARISON' and dec['input_domain']
    assert g7['total_main_shots']==dec['paired_main_records']==2600000
    assert g7['final_arm_count']==dec['paired_arm_count']==52
    assert all(r['shots']==50000 and r['discarded_shots']==0 for r in g7['summary'])
    assert all(r['shots']==50000 for r in dec['summary'])
    assert sorted({r['scale'] for r in grid['selected']})==[0.,.25,.5,.75,1.]
    assert len(grid['selected'])==120 and len(grid['numerical_checks'])==120
    assert all(r['admitted'] for r in grid['selected'])
    assert all(r['time_status']==r['basis_status']=='PASS' for r in grid['numerical_checks'])
    factor_two=sum(r['factor_two_observed'] and r['admitted'] for r in grid['selected'])
    assert factor_two==grid['factor_two_points']==0
    baselines={basis:next(r for r in g7['summary'] if r['basis']==basis and r['bridge']=='baseline' and r['arm']=='ideal_window') for basis in ('x','z')}
    nominal={}
    for basis in ('x','z'):
        values=[r['exact_finite_model_rate'] for r in g7['summary'] if r['basis']==basis and r['arm']=='full']
        nominal[basis]=dict(minimum=min(values),maximum=max(values))
    physical=load(paths['physical_reference']); metrics=physical['best']['cycles'][0]['metrics']
    window=load(paths['corrected_window'])
    coherence=max(c['intersector_trace_distance_lower_bound'] for p in window['processes'] for c in p['checks']['contexts'])
    ratios=[r['ratio_to_physical_zero'] for r in grid['selected']]
    delta=[r['lsd_minus_osd'] for r in dec['exact_grid'] if r['role']=='reference']
    support={basis:load(paths['decoder_meta_'+basis])['best']['support_certificate'] for basis in ('x','z')}
    assert all(s['rank']==15 and s['reachable_count']==32768 and s['detectors_retained']==16 for s in support.values())
    assert dec['interval_resolutions']=={'LSD_LOWER':0,'LSD_HIGHER':0,'UNRESOLVED':52} and dec['Holm_rejections']==0
    return dict(package_id=config['package_id'],scope=config['scope'],parameters=[8,2,2],data_qubits=8,check_ancillas=8,
        rounds=load(paths['schedule'])['rounds'],detectors=16,measurements=32,logical_observables=2,
        baseline_checks_pass=13,rebuild_artifacts_each=17,em_run=em['run_id'],em_owner_status=em['status'],historical_G4='NOT PASSED',
        em_field_order=em['field_order'],em_mesh_um=em['near_edge_mesh_length_um'],nominal_C_F=em['C_F'],
        physical_metrics=metrics,motif_duration_ns=physical['best']['physical_duration_ns'],
        original_gate_aspirations_met=metrics['average_target_overlap']>=.99 and max(metrics['average_final_leakage'],metrics['worst_final_leakage'])<=.001,
        coherence_lower_bound=coherence,main_shots=g7['total_main_shots'],main_arms=52,shots_per_arm=50000,discarded_shots=0,
        baselines=baselines,nominal_full_envelopes=nominal,
        coupling_grid=grid['selected'],coefficient_ratio_range=[min(ratios),max(ratios)],factor_two_registered_points=0,
        grid_numerical_checks=120,grid_time_variation=max(c['time_difference'] for c in grid['numerical_checks']),
        grid_basis_variation=max(c['basis_difference'] for c in grid['numerical_checks']),
        resolved_contrasts=sum(r['contrast_status']=='WORKING_NUMERICALLY_RESOLVED' for r in grid['selected']),
        subfloor_contrasts=sum(r['contrast_status']=='BELOW_DECLARED_FLOOR' for r in grid['selected']),
        nominal_MC_rows=g7['summary'],MC_correlation_differences_unresolved=all(r['sampling_resolution']=='UNRESOLVED' for r in g7['comparisons'] if r['comparison'] in ('full_minus_independent','no_parasitic_minus_independent','additional_correlation')),
        paired_rows=dec['summary'],paired_arms=52,paired_unresolved=52,holm_rejections=0,
        decoder_exact_difference_range=[min(delta),max(delta)],decoder_decision_differences={r['basis']:r['different_syndromes'] for r in dec['decoder_tables']},
        native_decoder_support=support,spacing=spacing_assessment(config,paths),
        G9='TRACEABLE_CONDITIONAL_REPORT_SPACING_NOT_ESTABLISHED',new_physics=False,new_sampling=False)


def tokens(metrics):
    def envelope(basis):
        x=metrics['nominal_full_envelopes'][basis]; return f"{100*x['minimum']:.4f}–{100*x['maximum']:.4f}"
    p=metrics['physical_metrics']
    return dict(main_shots=f"{metrics['main_shots']:,}",main_arms='52',shots_per_arm='50,000',paired_arms='52',
        baseline_x_pct=f"{100*metrics['baselines']['x']['exact_finite_model_rate']:.4f}",baseline_z_pct=f"{100*metrics['baselines']['z']['exact_finite_model_rate']:.4f}",
        nominal_x_envelope_pct=envelope('x'),nominal_z_envelope_pct=envelope('z'),
        em_mesh_um=f"{metrics['em_mesh_um']:g}",em_field_order=str(metrics['em_field_order']),
        nominal_spacing_um=f"{metrics['spacing']['nominal_spacing_um']:g}",
        gate_overlap_pct=f"{100*p['average_target_overlap']:.5f}",gate_average_leak_pct=f"{100*p['average_final_leakage']:.5f}",
        gate_worst_leak_pct=f"{100*p['worst_final_leakage']:.5f}",motif_duration_ns=f"{metrics['motif_duration_ns']:.6f}",
        coherence_lower_bound=f"{metrics['coherence_lower_bound']:.5f}",
        coefficient_ratio_range=f"[{metrics['coefficient_ratio_range'][0]:.6f}, {metrics['coefficient_ratio_range'][1]:.6f}]",
        grid_numerical_checks='120',grid_time_variation=f"{metrics['grid_time_variation']:.4g}",grid_basis_variation=f"{metrics['grid_basis_variation']:.4g}",
        resolved_contrasts=str(metrics['resolved_contrasts']),subfloor_contrasts=str(metrics['subfloor_contrasts']),
        decoder_exact_difference_range=f"[{metrics['decoder_exact_difference_range'][0]:.4g}, {metrics['decoder_exact_difference_range'][1]:.4g}]",
        decision_differences_x=str(metrics['decoder_decision_differences']['x']),decision_differences_z=str(metrics['decoder_decision_differences']['z']),
        reachable_syndromes='32,768',geometry_spacings_um='/'.join(f'{s:g}' for s in metrics['spacing']['audited_geometry_spacings_um']),
        accepted_em_count=str(len(metrics['spacing']['accepted_current_stack_matrices'])),holm_rejections='0')


def claim_ledger(config):
    def source(key): return config['sources'][key]
    return [
        dict(id='C01',claim='Corrected BB8 software reference, parameters [[8,2,2]], eight data and eight ancillas',status='SOFTWARE_BASELINE_PASS',evidence=source('code'),field='/parameters',limit='Not physical hardware validation'),
        dict(id='C02',claim='Nominal final glass/top-ground matrix accepted by owner',status='OWNER_ACCEPTED',evidence=source('em_acceptance'),field='/decision',limit='Historical G4 convergence not retrospectively passed'),
        dict(id='C03',claim='Full-H selected one-block metrics and finite numerical checks',status='FINITE_NUMERICAL_EVIDENCE',evidence=source('physical_reference'),field='/best/cycles/0/metrics',limit='Gate aspirations and hardware calibration unestablished'),
        dict(id='C04',claim='Semantic measurement-index correction supersedes E6W2 record predictions',status='CORRECTED',evidence=source('e7'),field='/reference_correction',limit='Physical Choi and pair-marginal artifacts unchanged'),
        dict(id='C05',claim='2.6M main records, all sectors included, fixed BP+OSD',status='SCOPED_INTEGRATION_PASS',evidence=source('e7'),field='/summary',limit='Single initial insertion under declared codec/leakage hypotheses'),
        dict(id='C06',claim='Operational matched pair controls, not the no-parasitic arm',status='CONDITIONAL_PROCESS_CONTROL',evidence=source('corrected_window'),field='/processes',limit='Fixed spectator preparations; not universal marginal matching'),
        dict(id='C07',claim='All-sector/wire and software mixture closure',status='SOFTWARE_AUDIT_PASS',evidence=source('e7_closure'),field='/cases',limit='Software mixture s is not physical coupling'),
        dict(id='C08',claim='Registered five-point coefficient grid passes numerical checks',status='CONDITIONAL_GRID_PASS',evidence=source('coupling'),field='/numerical_checks',limit='Observed finite-reference differences are not hardware error bars'),
        dict(id='C09',claim='No factor-two registered point; no threshold interpolation',status='CROSSING_NOT_OBSERVED',evidence=source('coupling'),field='/factor_two_points',limit='No conclusion between/outside tested coefficient points'),
        dict(id='C10',claim='No simultaneous paired decoder advantage or Holm rejection',status='UNRESOLVED_PAIRED_COMPARISON',evidence=source('decoders'),field='/summary',limit='Shared baseline priors; no oracle or universal decoder ranking'),
        dict(id='C11',claim='Native rank15 decoder support, sixteen detectors retained',status='DOMAIN_CERTIFIED',evidence=source('decoder_domain'),field='/native_input_domain',limit='Off-support Fourier completion is not native prediction'),
        dict(id='C12',claim='No validated geometry-to-spacing inversion or safe distance',status='NOT_ESTABLISHED',evidence=source('nominal_em'),field='/validation_scope',limit='One accepted nominal stack matrix; geometry checks alone do not provide C(distance)')]
