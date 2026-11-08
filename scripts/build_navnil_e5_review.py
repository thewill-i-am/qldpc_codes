"""Build read-only review tables/capsule from the preserved Part 5 evidence."""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
E5 = ROOT/'docs/experiments/E5_2026-11-08_nominal-dynamics-02'
H2 = ROOT/'docs/experiments/GF_2026-11-07_h2-p3-rs02'
DEFAULT = ROOT/'docs/reviews/NAVNIL_E5_2026-11-08/tables'


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path,value):
    with path.open('x') as stream:
        json.dump(value,stream,indent=2,allow_nan=False)
        stream.write('\n')


def table(path,rows):
    with path.open('x',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def build(output):
    hashes={}
    def read(path):
        hashes[str(path.relative_to(ROOT))]=sha(path)
        return load(path)
    counts={}
    for record in (H2,E5,ROOT/'docs/experiments/E5_2026-11-08_nominal-dynamics'):
        manifest=read(record/'EXPORT_MANIFEST.json')['files']
        for name,digest in manifest.items():
            if sha(record/name)!=digest:
                raise ValueError(f'Preserved record changed: {record.name}/{name}')
        counts[record.name]=len(manifest)
    artifact=read(ROOT/'data/em/bb8_glass_h2_p3_final.json')
    for key in ('source_result','acceptance_record','physics_contract','static_circuit_contract'):
        if sha(ROOT/artifact[key])!=artifact[key+'_sha256']:
            raise ValueError(f'Accepted EM provenance changed: {key}')
        hashes[artifact[key]]=artifact[key+'_sha256']
    protocol=read(ROOT/'configs/e5_dynamics.json')
    summary=read(E5/'summary.json')
    controls=read(E5/'controls.json')
    static=read(E5/'static.json')
    time=read(E5/'time_step_review.json')
    report=read(E5/'delivery_verification.json')
    for relative in ('src/qldpc_study/hamiltonian.py','src/qldpc_study/dynamics.py','src/qldpc_study/controls.py',
                     'scripts/run_e5_dynamics.py','docs/HARDWARE_CONTRACT.md','PROJECT_PLAN.md'):
        hashes[relative]=sha(ROOT/relative)
    hashes[str(Path(__file__).relative_to(ROOT))]=sha(Path(__file__))
    names=protocol['node_order']
    cases={path.parent.name:read(path) for path in sorted((E5/'cases').glob('*/result.json'))}
    if len(cases)!=36 or summary['status']!='COMPLETED':
        raise ValueError('Expected the completed 36-case initial experiment')
    if summary['numerical_dynamics']!='FAIL' or summary['gate_functionality']!='FAIL':
        raise ValueError('Historical assessment unexpectedly changed')
    case_rows=[]
    for name,row in cases.items():
        case_rows.append(dict(case=name,**row['job'],
            average_target_overlap=row['metrics']['average_target_overlap'],
            average_final_leakage_probability=row['metrics']['average_final_leakage'],
            worst_final_leakage_probability=row['metrics']['worst_final_leakage'],
            peak_sampled_instantaneous_isolated_departure=row['peak_sampled_instantaneous_leakage'],
            isometry_defect=row['propagated_isometry_defect'],
            numerical_isometry_check=row['numerical_isometry_check'],gate_functionality=row['gate_functionality']))
    numerical=[]
    groups=[('initial_time_step_L7',time['history'][0]['checks']),
            ('selected_time_step_L7',summary['time_step_checks']),
            ('selected_time_step_L9',summary['high_level_time_step_checks']),
            ('retained_levels_7_to_9',summary['basis_checks']),
            ('charge_cutoff_18_to_22',summary['charge_cutoff_checks'])]
    for group,entries in groups:
        for entry in entries:
            a,b=[cases[entry[key]] for key in ('reference','compared')]
            worst=abs(a['metrics']['worst_final_leakage']-b['metrics']['worst_final_leakage'])
            if not math.isclose(worst,entry['worst_final_leakage_difference'],abs_tol=1e-14):
                raise ValueError('Saved worst-leakage difference inconsistent with case metrics')
            numerical.append(dict(comparison_group=group,reference=entry['reference'],compared=entry['compared'],
                reported_global_phase_aligned_map_operator_norm=entry['global_phase_aligned_operator_norm'],
                absolute_average_leakage_difference=abs(a['metrics']['average_final_leakage']-b['metrics']['average_final_leakage']),
                absolute_worst_leakage_difference=worst,worst_leakage_difference_percentage_points=100*worst,
                absolute_target_overlap_difference=abs(a['metrics']['average_target_overlap']-b['metrics']['average_target_overlap']),
                original_registered_status=entry['status']))
    single=[]
    for node,entries in controls['rotations'].items():
        for pulse,row in entries.items():
            T=row['duration_ns']
            sigma=T/4
            area=sigma*math.sqrt(2*math.pi)*math.erf(T/(2*math.sqrt(2)*sigma))
            single.append(dict(node=names[int(node)],pulse=pulse,duration_ns=T,Gaussian_sigma_ns=sigma,
                scale=row['scale'],carrier_GHz=row['carrier_GHz'],quadrature_phase_rad=row['phase_rad'],
                peak_normalized_charge_drive_MHz=1000*row['scale']*row['angle_rad']/(2*math.pi*area),
                average_target_overlap=row['metrics']['average_target_overlap'],
                average_final_leakage=row['metrics']['average_final_leakage'],
                worst_final_leakage=row['metrics']['worst_final_leakage'],search_trials=len(row['trials'])))
    pair=[]
    for key,row in controls['flux'].items():
        indices=list(map(int,key.split('-')))
        pair.append(dict(pair='--'.join(names[i] for i in indices),duration_ns=row['duration_ns'],
            amplitude_Phi0=row['amplitude_Phi0'],check_phase_correction_rad=row['phase_corrections_rad'][0],
            data_phase_correction_rad=row['phase_corrections_rad'][1],
            pair_only_corrected_CZ_overlap=row['corrected_CZ_average_overlap'],search_trials=len(row['trials']),
            isolated_crossing_Phi0=static['pair_flux_scans'][key]['isolated_11_20_crossing_flux']))
    spectrum=[]
    reference=static['models']['9']
    for i,row in enumerate(reference['isolated']):
        spectrum.append(dict(node=names[i],C_diagonal_fF=artifact['C_F'][i][i]*1e15,
            ground_row_sum_fF=sum(artifact['C_F'][i])*1e15,f01_GHz=row['f01_Hz']/1e9,
            anharmonicity_MHz=row['alpha_Hz']/1e6,EC_over_h_MHz=row['EC_over_h_Hz']/1e6,n01=row['n01']))
    output.mkdir(parents=True,exist_ok=False)
    table(output/'all_36_cases.csv',case_rows)
    table(output/'numerical_comparisons.csv',numerical)
    table(output/'single_qubit_controls.csv',single)
    table(output/'pair_controls.csv',pair)
    table(output/'spectrum.csv',spectrum)
    save(output/'review_capsule.json',dict(accepted_EM=artifact,protocol=protocol,
        selected_controls_and_all_search_trials=controls,registered_summary=summary,
        source_evidence_verification=report,
        relation_to_new_review='Original FAIL statuses retained. Exploratory pulse-development direction is a subsequent proposal, not a threshold change or new executed experiment.',
        new_physical_simulations=0))
    save(output/'MANIFEST.json',dict(at=datetime.now(timezone.utc).isoformat(),
        verified_compact_record_file_counts=counts,source_sha256=hashes,
        files={path.name:sha(path) for path in sorted(output.iterdir()) if path.is_file()},
        numerical_rows=len(numerical),case_rows=len(case_rows),scope='Read-only review extraction and scalar arithmetic; no new EM/dynamics/QEC run',
        report_policy='The authored parent README.md is a separate interpretation, outside this table manifest'))
    print(json.dumps(dict(output=str(output),cases=len(case_rows),numerical_comparisons=len(numerical),
        single_qubit_controls=single,pair_controls=pair),indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=DEFAULT)
    build(parser.parse_args().output)
