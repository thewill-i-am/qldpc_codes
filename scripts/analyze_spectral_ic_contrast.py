"""Saved-map local-input absolute and contrast accuracy, separately from BB8."""

import sys
import time
from pathlib import Path
import numpy as np
from pulse_calibration_worker import ROOT,load,save,sha
from analyze_memory_loop import M,probabilities
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.dynamics import logical_cnot


def main():
    started=time.monotonic()
    run=ROOT/'results/pulse_calibration'/load(ROOT/'configs/e6_spectral_closure.json')['run_id']
    save(run/'local_IC_contrast_registration.json',dict(script_sha256=sha(Path(__file__)),
        policy='Same predeclared 6^4 inputs, X/Z output patterns and flag, 1e-3 absolute tolerance and 20% of contrasts above 4e-4; no full-state admission or parameter fitting'))
    selection=load(run/'selected_reference.json')
    candidates=load(run/'diagnostic_memory_model_review.json')['selected']
    references={arm:load(run/path) for arm,path in selection['finest_results'].items()}
    models={arm:load(run/path) for arm,path in candidates.items()}
    U=logical_cnot(4,2,3)@logical_cnot(4,0,1)
    rows=[]
    for k in (1,2,3):
        target=np.linalg.matrix_power(U,k)
        exact={arm:probabilities(target.conj().T@M(row['best']['cycles'][k-1]['map'])) for arm,row in references.items()}
        predicted={arm:probabilities(target.conj().T@M(row['best']['cycles'][k-1]['map'])) for arm,row in models.items()}
        signal=exact['full']-exact['no_parasitic']
        resolved=abs(signal)>.0004
        contrast_error=abs((predicted['full']-predicted['no_parasitic'])-signal)
        entry=dict(cycle=k,resolved_events=int(resolved.sum()),maximum_contrast_error=float(contrast_error.max()),
            contrast_failures=int((resolved & (contrast_error>.2*abs(signal))).sum()),arms={})
        for arm in exact:
            error=abs(exact[arm]-predicted[arm])
            entry['arms'][arm]=dict(maximum_absolute_error=float(error.max()),absolute_status='PASS' if error.max()<=.001 else 'FAIL',
                relative_failures=int((resolved & (error>.2*abs(signal))).sum()))
        rows.append(entry)
    save(run/'local_IC_contrast_review.json',dict(cycles=rows,all_absolute_pass=all(a['absolute_status']=='PASS' for row in rows for a in row['arms'].values()),
        all_relative_pass=all(row['contrast_failures']==0 and all(a['relative_failures']==0 for a in row['arms'].values()) for row in rows),
        wall_seconds=time.monotonic()-started,scope='Local input/readout diagnostics; BB8 context agreement is recorded separately. No full-state criterion changed.'))
    print(rows)


if __name__=='__main__':
    main()
