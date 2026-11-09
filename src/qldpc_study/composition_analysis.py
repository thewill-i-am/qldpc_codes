"""Classical common output-frame calibration of preserved computational maps."""

import itertools
import numpy as np
from scipy.optimize import minimize

from .dynamics import map_metrics


def common_frame_fit(matrix,target):
    n=int(round(np.log2(len(matrix))))
    bits=np.array(list(itertools.product(range(2),repeat=n)))
    trials=[]
    def objective(angles):
        M=np.exp(-1j*(bits@angles))[:,None]*matrix
        value=map_metrics(M,target)['average_target_overlap']
        trials.append(dict(angles_rad=list(map(float,angles)),overlap=value))
        return 1-value
    objective(np.zeros(n))
    result=minimize(objective,np.zeros(n),method='Powell',bounds=[[-np.pi,np.pi]]*n,
        options=dict(maxfev=180,xtol=1e-6,ftol=1e-10))
    chosen=max(trials,key=lambda row:row['overlap'])
    return dict(angles_rad=chosen['angles_rad'],optimizer_success=bool(result.success),
        optimizer_message=str(result.message),trials=trials,
        scope='Fit only the full-arm exploratory map; freeze and apply identical additional output angles to both confirmation arms. No physical state change or leakage removal; not held-out hardware validation.')


def apply_common_frame(matrix,angles):
    bits=np.array(list(itertools.product(range(2),repeat=len(angles))))
    return np.exp(-1j*(bits@np.asarray(angles)))[:,None]*matrix
