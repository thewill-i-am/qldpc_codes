"""Separately registered persistent-coordinate numerical variant dispatcher."""

import sys

from pulse_calibration_worker import ROOT,model,load,sha
import validation_followup_worker as worker


def run_fused(payload):
    sys.path.insert(0,str(ROOT/'src'))
    from qldpc_study.stationary_propagation import StationaryPropagator
    from qldpc_study.fused_charge_propagation import FusedChargeSplit
    job=payload['job']
    for name,digest in job['numerical_variant_hashes'].items():
        if sha(ROOT/name)!=digest:
            raise ValueError('Numerical variant source changed: '+name)
    n=job['numerics']
    system=model(payload['plan']['physical_plan'],n['levels'],n['cutoff'],arm=job['arm'])
    key=(id(system),'fused')
    if key not in worker._PROPS:
        prop=StationaryPropagator(system,load(ROOT/'configs/e5_stationary_acceleration.json'))
        prop.split=FusedChargeSplit(system)
        worker._PROPS[key]=prop
    return worker.run_followup(payload)
