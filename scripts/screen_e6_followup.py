"""Conditional E6 local reduction screen; no propagation or QEC sampling."""

import csv
from datetime import datetime,timezone
import json
import sys
import time

import numpy as np

from pulse_calibration_worker import ROOT,load,save,sha,canonical,map_json

sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.channel_screen import local_screen,flagged_choi
from qldpc_study.dynamics import logical_cnot


def main():
    started=time.monotonic()
    config=load(ROOT/'configs/e5_validation_followup.json')
    run=ROOT/'results/pulse_calibration'/config['run_id']
    if (run/'e6_screen_review.json').exists():
        registered=load(run/'e6_screen_registration.json')
        if sha(run/'e6_admission.json')!=registered['admission_sha256']:
            raise ValueError('E6 input changed since the completed screen')
        for name,digest in registered['sources'].items():
            if sha(ROOT/name)!=digest:
                raise ValueError('E6 source changed since the completed screen: '+name)
        print('Completed E6 screen reused: '+load(run/'e6_screen_review.json')['status'])
        return
    admission=load(run/'e6_admission.json')
    if admission['status']!='ADMITTED_LOCAL_REDUCTION_SCREEN':
        print('E6 blocked by numerical admission')
        return
    names=['scripts/screen_e6_followup.py','src/qldpc_study/channel_screen.py','tests/test_channel_screen.py']
    save(run/'e6_screen_registration.json',dict(at=datetime.now(timezone.utc).isoformat(),
        sources={name:sha(ROOT/name) for name in names},admission_sha256=sha(run/'e6_admission.json'),
        reduction='Flagged computational-return instrument Q=I-NdaggerN, N=Uideal_dagger M; Pauli twirl of computational return plus state-independent erasure approximation',
        inputs='All 6^4 tensor products of 0,1,+,-,+i,-i, plus worst-leakage spectral witness',
        observables='All 16 local ideal-relative X/Z output bit-pattern probabilities and erasure-flag probability; these are not BB8 detector/logical events',
        tolerances=config['E6'],range='One selected nominal schedule and its no-parasitic arm; no repeated-physical-cycle or parameter-range validity assumed',
        stopping='If single-pass reduction fails, reject it before repeated-cycle/QEC use; retain coherent and state-dependent leakage reference'))
    for name in names:
        target=run/'e6_sources'/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes())
    U=logical_cnot(4,2,3)@logical_cnot(4,0,1)
    screens={}
    results={}
    channels={}
    registration=load(run/'registration.json')
    for row in admission['selected']:
        arm=row['job']['arm']
        values=row['best']['corrected_map']
        M=np.array(values['real'])+1j*np.array(values['imag'])
        screen=local_screen(U.conj().T@M)
        _,instrument=flagged_choi(U.conj().T@M)
        identity=canonical(dict(job=row['job'],source=registration['source_signature']))
        archive=run/'jobs'/identity/row['best']['evolution_file']
        if sha(archive)!=row['best']['evolution_sha256']:
            raise ValueError('Saved physical isometry changed')
        with np.load(archive) as saved:
            W=saved['final_isometry']
            V=saved['idle_embedding']
            B=V.conj().T@W
            physical_Q=W.conj().T@W-B.conj().T@B
            declared_Q=np.eye(16)-M.conj().T@M
            instrument['physical_leakage_effect_difference']=float(np.linalg.norm(physical_Q-declared_Q,2))
            instrument['input_isometry_defect']=float(np.linalg.norm(W.conj().T@W-np.eye(16),2))
        channels[arm]=dict(error_map=map_json(U.conj().T@M),leakage_effect=map_json(declared_Q),
            physical_isometry_archive_sha256=row['best']['evolution_sha256'],job=row['job'],
            output='16 ideal-relative computational states plus one measured erasure flag',
            insertion_convention='M=Uideal N: N is the pre-ideal error-frame map, not a post-ideal fault map',
            flag_compression='Joint computational departure; leaked node identity and leakage coherences are not retained',
            validity='Nominal single-pass block-diagonal computational/flag measurements only; no memoryless repeated-cycle or BB8 detector/logical validation')
        screens[arm]=screen
        fields=list(screen['rows'][0])
        with (run/f'e6_local_inputs_{arm}.csv').open('x',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=fields)
            writer.writeheader()
            writer.writerows(screen['rows'])
        results[arm]={key:value for key,value in screen.items() if key not in ('reference_probabilities','reduced_probabilities','rows')}
        results[arm]['flagged_instrument_checks']=instrument
        results[arm]['single_pass_absolute_status']='PASS' if screen['maximum_outcome_difference']<=config['E6']['event_tolerance'] else 'FAIL'
        results[arm]['worst_case_local_input']=max(screen['rows'],key=lambda item:item['maximum_outcome_difference'])
    contrast=abs(screens['full']['reference_probabilities']-screens['no_parasitic']['reference_probabilities'])
    resolved=contrast>2*config['numerics']['map_tolerance']
    for arm in screens:
        approximation_error=abs(screens[arm]['reference_probabilities']-screens[arm]['reduced_probabilities'])
        results[arm]['resolved_contrast_events']=int(resolved.sum())
        results[arm]['events_failing_twenty_percent_resolved_contrast']=int((resolved & (approximation_error>config['E6']['contrast_fraction']*contrast)).sum())
    rejected=any(row['single_pass_absolute_status']=='FAIL' or row['events_failing_twenty_percent_resolved_contrast'] for row in results.values())
    save(run/'e6_channels.json',channels)
    save(run/'e6_screen_review.json',dict(status='PAULI_REDUCTION_REJECTED' if rejected else 'LOCAL_SINGLE_PASS_SCREEN_ONLY',arms=results,
        nominal_maximum_reference_contrast=float(contrast.max()),
        G6='NOT PASSED: local screen is not full BB8 detector/logical/repeated-context validation',
        repeated_operations='NOT RUN: candidate rejected on single-pass evidence' if rejected else 'NOT YET VALIDATED',
        matched_marginal_QEC_control='NOT IMPLEMENTED',QEC='NOT RUN',
        leakage_policy='No computational projection renormalization; loss is state-dependent in coherent reference. Erasure instrument discards computational/leakage coherences and does not validate memoryless reuse.',
        wall_seconds=time.monotonic()-started))
    print(json.dumps({arm:dict(maximum_outcome_difference=row['maximum_outcome_difference'],leakage_witness_lower_bound=row['state_dependent_leakage_witness_lower_bound'],status=row['single_pass_absolute_status']) for arm,row in results.items()},indent=2))


if __name__=='__main__':
    main()
