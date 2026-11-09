"""Read-only follow-up evidence, numerical and E6 counterexample verification."""

import itertools
import json
from pathlib import Path
import re
import sys

import numpy as np

from pulse_calibration_worker import ROOT,load,sha,canonical
from run_validation_followup import comparison

sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.channel_screen import flagged_choi
from qldpc_study.hamiltonian import TransmonSystem
from qldpc_study.dynamics import logical_cnot


def main():
    config=load(ROOT/'configs/e5_validation_followup.json')
    run=ROOT/'results/pulse_calibration'/config['run_id']
    record=ROOT/'docs/experiments'/config['run_id']
    files=load(record/'EXPORT_MANIFEST.json')['files']
    for name,digest in files.items():
        assert sha(record/name)==digest,name
    raw=load(record/'raw_inventory.json')
    for name,digest in raw.items():
        assert sha(run/name)==digest,name
    registration=load(run/'registration.json')
    def rows(name):
        return [load(run/row['result_path']) for row in load(run/name)['results']]
    coarse=rows('01_fused_coarse.json')
    fine=rows('02_fused_fine.json')
    basis=rows('03_full_basis.json')
    finer=rows('04_additional_time.json')
    selected_fine=rows('07_finalist_confirmation.json')
    selected_finer=rows('08_finalist_time.json')
    reference=load(run/'numerical_review.json')
    finalist=load(run/'finalist_confirmation_review.json')
    comparisons=0
    def verify(a,b,expected):
        nonlocal comparisons
        actual=comparison(a,b,registration['plan'])
        for key,value in actual.items():
            if isinstance(value,float):
                assert abs(value-expected[key])<1e-12,key
        assert actual['status']==expected['status']
        comparisons+=1
    for i,arm in enumerate(('full','no_parasitic')):
        verify(coarse[i],fine[i],reference['initial_time_checks'][arm])
        verify(fine[i],finer[i],reference['final_time_checks'][arm])
        verify(fine[i],basis[i],reference['basis_checks'][arm])
        matching=[row for row in selected_fine if row['job']['arm']==arm]
        verify(matching[0],matching[1],finalist['checks'][arm]['basis'])
        verify(matching[0],selected_finer[i],finalist['checks'][arm]['time'])
    channels=load(record/'candidate_e6_channels.json')
    review=load(record/'candidate_e6_review.json')
    physical=registration['plan']['physical_plan']
    artifact=load(ROOT/physical['em_artifact'])
    static=TransmonSystem(artifact['C_F'],physical['EJ_GHz'],9,22)
    bits=np.array(list(itertools.product(range(2),repeat=4)))
    local_energy=sum(bits[:,i]*mode.energies[1] for i,mode in enumerate(static.modes))
    target=logical_cnot(4,2,3)@logical_cnot(4,0,1)
    for row in finalist['selected']:
        identity=canonical(dict(job=row['job'],source=registration['source_signature']))
        with np.load(run/'jobs'/identity/row['best']['evolution_file']) as saved:
            offsets=sum((np.array(frame['angles_rad']) for frame in row['best']['frames']),np.zeros(4))
            M=np.exp(2j*np.pi*local_energy*row['best']['duration_ns']-1j*(bits@offsets))[:,None]*saved['raw_map']
            for angles in (registration['plan']['common_output_angles_rad'],row['best']['additional_common_output_angles_rad']):
                M=np.exp(-1j*(bits@np.array(angles)))[:,None]*M
            values=channels[row['job']['arm']]['error_map']
            expected=np.array(values['real'])+1j*np.array(values['imag'])
            assert np.max(abs(target.conj().T@M-expected))<1e-12,'Physical/raw-map reference-frame bookkeeping mismatch'
    states={'0':np.array([1,0]),'1':np.array([0,1]),'+':np.array([1,1])/np.sqrt(2),
        '-':np.array([1,-1])/np.sqrt(2),'+i':np.array([1,1j])/np.sqrt(2),'-i':np.array([1,-1j])/np.sqrt(2)}
    I=np.eye(2,dtype=complex)
    X=np.array([[0,1],[1,0]],complex)
    Y=np.array([[0,-1j],[1j,0]],complex)
    Z=np.diag([1,-1]).astype(complex)
    def tensor(items):
        result=np.array([1.0])
        for item in items:
            result=np.kron(result,item)
        return result
    H=tensor([(X+Z)/np.sqrt(2)]*4)
    witnesses={}
    for arm,data in channels.items():
        N=np.array(data['error_map']['real'])+1j*np.array(data['error_map']['imag'])
        Q=np.eye(16)-N.conj().T@N
        encoded=np.array(data['leakage_effect']['real'])+1j*np.array(data['leakage_effect']['imag'])
        assert np.max(abs(Q-encoded))<1e-12
        case=review['arms'][arm]['worst_case_local_input']
        psi=tensor([states[label] for label in case['input'].split('|')])
        T=H if case['basis']=='X' else np.eye(16)
        observed=np.r_[abs(T@N@psi)**2,np.vdot(psi,Q@psi).real]
        predicted=np.zeros(17)
        for label in itertools.product(range(4),repeat=4):
            P=tensor([[I,X,Y,Z][i] for i in label])
            weight=abs(np.trace(P@N)/16)**2
            predicted[:16]+=weight*abs(T@P@psi)**2
        predicted[-1]=np.trace(Q).real/16
        difference=float(abs(observed-predicted).max())
        assert abs(difference-case['maximum_outcome_difference'])<1e-12
        assert difference>.001
        _,properties=flagged_choi(N)
        assert properties['minimum_Choi_eigenvalue']>=-1e-9
        assert properties['trace_preservation_defect']<1e-9
        lower=float(np.linalg.eigvalsh(Q).max()-np.trace(Q).real/16)
        assert abs(lower-review['arms'][arm]['state_dependent_leakage_witness_lower_bound'])<1e-12
        witnesses[arm]=dict(direct_Pauli_matrix_outcome_difference=difference,leakage_lower_bound=lower)
    links=0
    for path in (record/'note.md',ROOT/'docs/reviews/NAVNIL_VC_2026-11-08/README.md'):
        for link in re.findall(r'\]\(([^)]+)\)',path.read_text()):
            assert (path.parent/link).resolve().exists(),(str(path),link)
            links+=1
    closure=load(record/'closure.json')
    assert closure['worker_jobs']==24 and closure['active_limit_status']=='WITHIN_REGISTERED_LIMIT'
    assert closure['numerical_status']=='PASS' and closure['composition_status']=='CONFIRMED_IMPROVEMENT'
    assert closure['E6_status']=='PAULI_REDUCTION_REJECTED'
    print(json.dumps(dict(status='PASS',scope='Artifact/readback and declared counterexample verification; not G6 or hardware validation',
        export_files_verified=len(files),raw_files_verified=len(raw),numerical_comparisons_recomputed=comparisons,
        report_links_verified=links,physical_raw_map_to_error_frame_verified=True,
        direct_matrix_E6_counterexamples=witnesses,resource_limits_preserved=True),indent=2))


if __name__=='__main__':
    main()
