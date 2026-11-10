"""Stable-codec numerical adapter; preserve original codec failures as diagnostics."""

import e6_window_worker as legacy
from qldpc_study.window_codec_stable import port_states

_BASE_RUN=legacy.run_window
_BASE_CODEC=legacy.port_states


def codec(W,V,M,n):
    previous=None
    try:
        _,previous=_BASE_CODEC(W,V,M,n)
    except AssertionError as exc:
        tb=exc.__traceback__
        while tb:
            if tb.tb_frame.f_code.co_name=='port_states' and 'checks' in tb.tb_frame.f_locals:
                previous=dict(tb.tb_frame.f_locals['checks'])
            tb=tb.tb_next
    states,checks=port_states(W,V,M,n)
    return states,dict(stable=checks,legacy=previous,qualification='Same rank-one unitary convention, stable direction/denominator construction. No propagated-state normalization or projection.')


def run_window(payload):
    legacy.port_states=codec
    return _BASE_RUN(payload)
