"""Local control variants dispatched through the unchanged validated propagator."""

import copy

from pulse_calibration_worker import compile_context


def make_local_context(parent, plan, variant):
    """Recompile physical timing from frozen controls; never infer new carriers."""
    allowed = {'amplitude_delta', 'ramp_delta_ns', 'hold_delta_ns',
               'D4_detuning_delta_MHz', 'D4_drag_delta_ns'}
    if set(variant) - allowed:
        raise ValueError('Unknown local control coordinate')
    inputs = copy.deepcopy(plan['local_controls'])
    p = inputs['czs']['0-1']['parameters']
    p['amplitude'] += variant.get('amplitude_delta', 0)
    ramp_delta = variant.get('ramp_delta_ns', 0)
    p['ramp_ns'] += ramp_delta
    p['hold_ns'] += variant.get('hold_delta_ns', 0) - 2*ramp_delta
    if not (0 < p['amplitude'] <= .3 and p['ramp_ns'] > 0 and p['hold_ns'] >= 0):
        raise ValueError('Invalid local CZ waveform')
    for gate in ('x_pi', 'y_half_pi'):
        q = inputs['singles']['1:'+gate]['parameters']
        q['detuning_MHz'] += variant.get('D4_detuning_delta_MHz', 0)
        q['drag_ns'] += variant.get('D4_drag_delta_ns', 0)
    context, _, events = compile_context(plan['physical_plan'], inputs['singles'],
        inputs['czs'], plan['frozen_carriers_GHz'])
    return context, events


def run_local(payload):
    import validation_followup_worker as worker
    from validation_fused_worker import run_fused
    previous = worker.make_context
    worker.make_context = make_local_context
    try:
        return run_fused(payload)
    finally:
        worker.make_context = previous
