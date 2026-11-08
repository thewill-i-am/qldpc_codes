"""Read-only h2/p3 completion audit and finite-difference review; no PDE solves."""
from datetime import datetime, timezone
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil

import numpy as np
from analyze_glass_convergence import spectra, comparison
from e4_diagnostics import read_palace
from validate_e3_geometry import normalized_config

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT/'results/glass_convergence/GF_2026-11-07_h2-p3-rs02'
RECORD = ROOT/'docs/experiments/GF_2026-11-07_h2-p3-rs02'
REFERENCE = ROOT/'docs/experiments/GC_2026-11-07_workstation-02'


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')


def main():
    raw = load(RUN/'result.json')
    assert sha(RUN/'result.json') == load(RUN/'closure.json')['result_sha256']
    assert raw['status']=='PASS' and raw['execution']['returncode']==0
    assert all(raw['algebraic_checks'].values())
    checked = read_palace(RUN/'postpro', load(RUN/'config.json'), (RUN/'solve.stdout.log').read_text())
    assert checked == raw['matrix'], 'Independent table/log readback differs from server result'
    prior_registration = load(REFERENCE/'registration.json')
    registration = load(RUN/'registration.json')
    for name in ['configs/hardware.yaml','configs/hardware_glass_top_ground_v1.yaml','scripts/e4_diagnostics.py','scripts/glass_geometry.py']:
        assert sha(ROOT/name)==registration['remote_source_sha256'][name]==prior_registration['input_hashes'][name]
    assert sha(ROOT/'configs/e4_convergence.json')==prior_registration['input_hashes']['configs/e4_convergence.json']
    assert normalized_config(load(RUN/'config.json'))==normalized_config(load(REFERENCE/'cases/h12_p3/config.json'))
    geometry = load(RUN/'geometry_plan.json')
    reference_geometry = load(ROOT/'docs/experiments/GC_2026-11-06_glass-convergence/cases/h12_p2/geometry_plan.json')
    for key in ['exterior','stack_specification','stack_specification_sha256','tolerances']:
        assert geometry[key]==reference_geometry[key]
    assert {k:v for k,v in geometry['mesh'].items() if k!='in_plane_near_um'}=={k:v for k,v in reference_geometry['mesh'].items() if k!='in_plane_near_um'}
    assert geometry['mesh']['in_plane_near_um']==2
    result = dict(raw, **spectra(raw['matrix']['C_F']))
    refs = {f'h{h}_p3':load(REFERENCE/f'cases/h{h}_p3/result.json') for h in [20,16,12]}
    comparisons = {}
    for name, ref in refs.items():
        diff = comparison(ref,result)
        a,b = np.asarray(ref['matrix']['C_inverse_per_F']),np.asarray(result['matrix']['C_inverse_per_F'])
        diff['delta_inverse_per_F']=(b-a).tolist()
        diff['relative_inverse_change']=[[None if x==0 else float((y-x)/x) for x,y in zip(aa,bb)] for aa,bb in zip(a,b)]
        diff['isolated_f01_change_Hz']=[y['f01_Hz']-x['f01_Hz'] for x,y in zip(ref['static_models']['5']['isolated'],result['static_models']['5']['isolated'])]
        diff['isolated_alpha_change_Hz']=[y['alpha_Hz']-x['alpha_Hz'] for x,y in zip(ref['static_models']['5']['isolated'],result['static_models']['5']['isolated'])]
        diff['all_conditional_signed_changes_Hz']={pair:value-ref['static_models']['5']['lambda_over_2pi_Hz'][pair] for pair,value in result['static_models']['5']['lambda_over_2pi_Hz'].items()}
        comparisons[name+'__h2_p3']=diff
    last = comparisons['h12_p3__h2_p3']
    basis_sum=result['basis_phase_rad']+result['charge_phase_rad']
    self_deficit=(1-np.diag(np.asarray(checked['C_charge_F']))/np.diag(np.asarray(checked['C_F'])))
    prior = load(REFERENCE/'evaluation.json')
    log=(RUN/'solve.stdout.log').read_text()
    review=dict(at=datetime.now(timezone.utc).isoformat(),kind='Post-completion analysis of new server extraction; no new PDE solve or sampling',
        source_result_sha256=sha(RUN/'result.json'),table_readback_matches_server=True,
        fixed_physics_and_normalized_solver_config_match_reference=True,
        cross_build_caveat='Same Palace changeset 869ee5c and six MPI ranks; binaries/dependency builds differ. No same-mesh rs02/workstation solver-build bridge was run, so this h-step comparison includes that implementation change.',
        algebraic_status='PASS', solver_iterations=checked['solver_iterations'],
        static_basis=dict(status='PASS' if basis_sum<=.001 and result['minimum_assignment_weight']>=.5 else 'FAIL',
            basis_phase_rad=result['basis_phase_rad'],charge_cutoff_phase_rad=result['charge_phase_rad'],combined_phase_rad=basis_sum,
            allowance_rad=.001,minimum_assignment_weight=result['minimum_assignment_weight'],assignment_weight_minimum=.5),
        absolute_h12_to_h2_phase_diagnostic=dict(status='WITHIN ALLOWANCE' if last['conditional']['max_phase_rad']<=.005 else 'EXCEEDS ALLOWANCE',
            max_conditional_change_Hz=last['conditional']['max_Hz'],max_phase_rad=last['conditional']['max_phase_rad'],allowance_rad=.005),
        comparisons=comparisons,
        original_registered_p3_mesh_order=dict(status=prior['p3_mesh_order'],nonincreasing_h_changes=prior['p3_nonincreasing_h_changes'],
            historical_status_preserved=True,phase_envelope_rad=prior['p3_mesh_order_phase_envelope_rad']),
        mesh_convergence_status='NOT ESTABLISHED',
        mesh_interpretation='One additional h=2 result does not establish asymptotic convergence. Raw maximum conditional changes are 14.5517, 33.9525 and 81.9592 Hz for 20->16,16->12,12->2 um. The last step has a different size and a different binary build; this is not a new prospectively registered equal-step gate or evidence of mathematical divergence. No universal percentage capacitance tolerance is introduced.',
        domain_status='NOT RUN',G4='NOT ESTABLISHED',
        direct_flux_self_deficit_fraction=self_deficit.tolist(),
        direct_flux_interpretation='Direct normal-field estimates remain separate from energy-derived C. A deficit is estimator disagreement, not a certified true error and is not corrected by rescaling.',
        resources=dict(launcher_seconds=raw['execution']['wall_seconds'],H1_p3=checked['H1_unknowns'][0],
            peak_summed_RSS_GiB_after_monitor_handover=raw['execution']['peak_process_group_RSS_bytes_after_handover']/1024**3,
            solver_reported_peak_per_node=re.search(r'Estimated peak per-node memory usage is: (.*)',log).group(1),
            note='Post-handover sampled summed RSS is not the full-run monitor peak or unique physical memory; solver-reported memory is a separate estimate.'),
        uncertainty='Deterministic finite differences; no sampling confidence interval or certified continuum error bound.',
        input_sha256={str(p.relative_to(ROOT)):sha(p) for p in [RUN/'result.json',RUN/'closure.json',RUN/'config.json',RUN/'registration.json',RUN/'geometry_plan.json',RUN/'solve.stdout.log',ROOT/'configs/hardware.yaml',ROOT/'configs/e4_convergence.json',Path(__file__),ROOT/'scripts/analyze_glass_convergence.py',ROOT/'scripts/e4_diagnostics.py',*[REFERENCE/f'cases/{name}/result.json' for name in refs]]})
    save(RUN/'derived_static_analysis.json',result)
    save(RUN/'convergence_review.json',review)
    with (RUN/'comparisons.csv').open('w') as stream:
        out=csv.writer(stream);out.writerow(['comparison','max_abs_C_change_fF','max_self_relative_change','max_mutual_relative_change','max_conditional_change_Hz','max_60ns_phase_rad','max_isolated_f01_change_MHz'])
        for name,d in comparisons.items():out.writerow([name,d['max_abs_C_change_fF'],d['max_self_relative_change'],d['max_mutual_relative_change'],d['conditional']['max_Hz'],d['conditional']['max_phase_rad'],max(map(abs,d['isolated_f01_change_Hz']))/1e6])
    with (RUN/'matrix_entries.csv').open('w') as stream:
        out=csv.writer(stream);out.writerow(['comparison','row','column','reference_C_F','h2_C_F','signed_delta_C_F','relative_C_change','reference_inverse_per_F','h2_inverse_per_F','signed_delta_inverse_per_F','relative_inverse_change','h2_direct_flux_C_F'])
        for name,ref in refs.items():
            d=comparisons[name+'__h2_p3']
            for i in range(4):
                for j in range(4):out.writerow([name+'__h2_p3',i,j,ref['matrix']['C_F'][i][j],checked['C_F'][i][j],d['delta_C_fF'][i][j]*1e-15,d['relative_C_change'][i][j],ref['matrix']['C_inverse_per_F'][i][j],checked['C_inverse_per_F'][i][j],d['delta_inverse_per_F'][i][j],d['relative_inverse_change'][i][j],checked['C_charge_F'][i][j]])
    print(json.dumps({k:review[k] for k in ['algebraic_status','static_basis','absolute_h12_to_h2_phase_diagnostic','original_registered_p3_mesh_order','domain_status','G4','direct_flux_self_deficit_fraction','resources']},indent=2))


if __name__=='__main__':
    main()
