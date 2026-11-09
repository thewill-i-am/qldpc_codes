"""Supplemental second-CZ controls; initial ML numerical kernels stay frozen."""

import copy
import cz_local_loop_worker
from pulse_calibration_worker import ROOT,sha

_ORIGINAL=cz_local_loop_worker.make_local_context


def make_second_context(parent,plan,variant):
    extra={'second_amplitude_delta','second_hold_delta_ns'}
    unknown={name for name in variant if name.startswith('second_')}-extra
    if unknown:
        raise ValueError('Unknown second-CZ coordinate')
    changed=copy.deepcopy(plan)
    p=changed['local_controls']['czs']['2-3']['parameters']
    p['amplitude']+=variant.get('second_amplitude_delta',0)
    p['hold_ns']+=variant.get('second_hold_delta_ns',0)
    if not 0<p['amplitude']<=.3 or p['hold_ns']<0:
        raise ValueError('Invalid second-CZ pulse')
    original={key:value for key,value in variant.items() if key not in extra}
    return _ORIGINAL(parent,changed,original)


def run_second(payload):
    for name,digest in payload['job']['supplemental_kernel_hashes'].items():
        assert sha(ROOT/name)==digest,name
    from memory_loop_worker import run_memory
    old=cz_local_loop_worker.make_local_context
    cz_local_loop_worker.make_local_context=make_second_context
    try:
        return run_memory(payload)
    finally:
        cz_local_loop_worker.make_local_context=old
