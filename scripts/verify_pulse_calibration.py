"""Read-only consistency checks of saved calibration evidence; no propagation."""

import argparse
import json
from pathlib import Path
import sys

import numpy as np

from pulse_calibration_worker import load,sha

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.dynamics import map_metrics,map_difference


def matrix(row):
    return np.array(row['map']['real'])+1j*np.array(row['map']['imag'])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id',required=True)
    args=parser.parse_args()
    if Path(args.run_id).name!=args.run_id:
        parser.error('Use a simple identifier')
    run=ROOT/'results/pulse_calibration'/args.run_id
    record=ROOT/'docs/experiments'/args.run_id
    counts={}
    for name in (args.run_id,'E5_2026-11-08_nominal-dynamics','E5_2026-11-08_nominal-dynamics-02'):
        directory=ROOT/'docs/experiments'/name
        manifest=load(directory/'EXPORT_MANIFEST.json')['files']
        for relative,digest in manifest.items():
            assert sha(directory/relative)==digest,(name,relative)
        counts[name]=len(manifest)
    registration=load(run/'registration.json')
    for relative,digest in registration['input_hashes'].items():
        assert sha(ROOT/relative)==digest,relative
    raw=load(run/'raw_inventory.json')
    for relative,digest in raw.items():
        assert sha(run/relative)==digest,relative
    jobs=[name for name in raw if name.endswith('/definition.json')]
    assert len(jobs)==240
    for name in jobs:
        directory=(run/name).parent
        assert sha(directory/'result.json')==load(directory/'result_digest.json')['sha256']
    artifact=load(ROOT/'data/em/bb8_glass_h2_p3_final.json')
    for key in ('source_result','acceptance_record','physics_contract','static_circuit_contract'):
        assert sha(ROOT/artifact[key])==artifact[key+'_sha256']
    baseline=ROOT/'reference/bb8-baseline'
    baseline_manifest=load(baseline/'PROVENANCE.json')['files']
    for relative,digest in baseline_manifest.items():
        assert sha(baseline/relative)==digest
    historical=load(ROOT/'docs/experiments/E4A_2026-11-06_adaptive-investigation/closure.json')
    assert sha(ROOT/'docs/experiments/E4_2026-11-06_bounded-convergence/evaluation.json')==historical['old_evaluation_sha256']
    full=load(run/'full_review.json')
    phases=load(run/'common_phase_review.json')
    bits=np.array(list(__import__('itertools').product(range(2),repeat=4)))
    phase=np.exp(-1j*(bits@np.array(phases['angles_rad'])))[:,None]
    entries=[]
    for name in ('FULL_00_sequential_memory_confirmation','FULL_01_shared_control_arms_and_time_confirmation'):
        entries+=load(run/'iterations'/(name+'.json'))['results']
    arrays={}
    worst_metric_difference=0
    isometry={}
    for entry in entries:
        row=entry['best']
        archive=(run/entry['result_path']).parent/row['evolution_file']
        assert sha(archive)==row['evolution_sha256']
        with np.load(archive) as saved:
            M=saved['computational_map']
            assert np.array_equal(M,matrix(row))
            assert np.max(abs(saved['ideal_relative_map']-saved['target'].conj().T@M))<1e-12
            assert np.max(abs(saved['idle_embedding'].conj().T@saved['final_isometry']-saved['raw_map']))<1e-12
            actual=map_metrics(M,saved['target'])
            worst_metric_difference=max(worst_metric_difference,max(abs(value-row['metrics'][key]) for key,value in actual.items() if isinstance(value,float)))
            defect=float(np.linalg.norm(saved['final_isometry'].conj().T@saved['final_isometry']-np.eye(16),2))
            assert abs(defect-row['isometry_defect'])<1e-12
            key=(entry['job']['parameters']['arm'],entry['job']['numerics']['dt'])
            isometry[str(key)]=defect
            arrays[key]={name:saved[name].copy() for name in ('computational_map','target','idle_embedding')}
            if key[1]==.0125:
                corrected=map_metrics(phase*M,saved['target'])
                for field,value in corrected.items():
                    if isinstance(value,float):
                        assert abs(value-phases['arms'][key[0]]['after_common_postsequence_phase_compensation'][field])<1e-12
                for field in ('average_final_leakage','worst_final_leakage'):
                    assert abs(corrected[field]-actual[field])<1e-12
    assert worst_metric_difference<1e-12
    for dt in (.025,.0125):
        for key in ('target','idle_embedding'):
            assert np.array_equal(arrays[('full',dt)][key],arrays[('no_parasitic',dt)][key])
    for key in ('microwave','flux','frames','events','physical_duration_ns'):
        assert full['final']['full'][key]==full['final']['no_parasitic'][key]
    for arm in ('full','no_parasitic'):
        difference=map_difference(arrays[(arm,.025)]['computational_map'],arrays[(arm,.0125)]['computational_map'])
        assert abs(difference['global_phase_aligned_operator_norm']-full['time_step_checks'][arm]['global_phase_aligned_operator_norm'])<1e-12
    contrast=map_difference(phase*arrays[('no_parasitic',.0125)]['computational_map'],phase*arrays[('full',.0125)]['computational_map'])
    assert abs(contrast['global_phase_aligned_operator_norm']-phases['unchanged_full_vs_control_operator_norm'])<1e-12
    print(json.dumps(dict(status='PASS',scope='Artifact consistency only; recorded numerical and gate failures remain failures',
        compact_manifest_files=counts,raw_files_verified=len(raw),worker_jobs_verified=len(jobs),baseline_files_verified=len(baseline_manifest),
        accepted_EM_and_historical_E4_preserved=True,full_saved_maps_recomputed=len(entries),same_arm_controls_embedding_and_target=True,
        common_frame_leakage_and_map_contrast_invariant=True,maximum_metric_readback_difference=worst_metric_difference,
        isometry_defects=isometry),indent=2))


if __name__=='__main__':
    main()
