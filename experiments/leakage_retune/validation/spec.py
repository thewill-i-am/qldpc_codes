"""Input contract for one Q2 fixed-clock, full-arm gate replay (GHz, ns, Phi0)."""
from dataclasses import replace
from pathlib import Path

from qldpc_study.bb8_cz_search import ShapedFlux
from qldpc_study.geometry_risk_pipeline import (
    NOMINAL, checked, load, number, require, signature, validate_matrix,
)
from qldpc_study.pulse_calibration import CalibrationContext, IQPulse, PlateauFlux

from plateau import CorrectedFlux

ROOT = Path(__file__).resolve().parents[3]
ML = ROOT / 'docs/experiments/ML_2026-11-09_coherent-memory-loop'
MATRIX_PINS = {
    80: '8c7cdc59066bb0074a5563faea9d9c0932d7b06882c59bf9e811fd2a44f49a40',
    100: '40a152806b611634137862c09c4e21d9e0204ccfd174432eb530edb8ed5c7235',
    120: '7998e241dc32446345df6516b4d4707222665f55cf515c8e25bd76acbd5e2a5b',
    160: '30034ccea674d535c8e70dd009f300e1377bcf95092f66a6b076d21fe66c1c43',
}
SELECTION_PIN = 'e73f53d5dad4349e875de1c5a595b575290a40791581fdf03d8a577eba4f3fa0'
FULL_PIN = '1ee87170ce0bb7e37c37be95a2ba9e12d96f8e237e837edf6736bce217e41998'
Q2_WAVE_PIN = '55908634bd0ac3c22e47d4714a0ae0dadcaebf5714700cdb23f544ca445fe322'
OUT_ROOT = ROOT / 'results/leakage_retune/validation'


def matrix(gap):
    require(type(gap) is int and gap in MATRIX_PINS, 'Expected integer gap 80, 100, 120 or 160')
    path = ROOT / (NOMINAL if gap == 100 else
                   f'docs/experiments/E9S_2026-11-27_spacing-em/d{gap}/dan_{gap}.json')
    data = load(checked(path, MATRIX_PINS[gap]))
    row = validate_matrix(data, historical_nominal=gap == 100)
    require(row['spacing_um'] == gap, 'Wrong primary matrix')
    return row['C'], dict(path=str(path.relative_to(ROOT)), sha256=MATRIX_PINS[gap],
                          status=data['status'], inverse_residual=row['inverse_residual'])


def archived_wave():
    selected = load(checked(ML / 'selected_reference.json', SELECTION_PIN))
    best = load(checked(ML / selected['finest_results']['full'], FULL_PIN))['best']
    w = {k: best[k] for k in ('physical_duration_ns', 'flux', 'microwave', 'frames', 'events',
                              'output_calibration_angles_rad')}
    w.update(start_ns=w['events'][0]['start_ns'], end_ns=w['events'][-1]['end_ns'])
    require(signature(w) == Q2_WAVE_PIN, 'ML best reconstruction differs from the published Q2 waveform')
    return w


def check_wave(w, ref):
    required = set(ref) - {'events'}
    require(isinstance(w, dict) and required <= w.keys() <= ref.keys(), 'Incomplete or unknown waveform fields')
    for k in ('start_ns', 'end_ns', 'physical_duration_ns'):
        require(number(w[k]) and w[k] == ref[k], f'Changed Q2 outer clock: {k}')
    require(w.get('events', ref['events']) == ref['events'], 'Changed physical events')
    require(isinstance(w['flux'], list) and len(w['flux']) == 2, 'Expected two CZ slots')
    flux = []
    for i, (p, base) in enumerate(zip(w['flux'], ref['flux'])):
        require(isinstance(p, dict) and p.keys()-{'shape', 'plateau_correction_Phi0'} == base.keys() and
                all(number(p[k]) for k in base), f'Invalid CZ{i+1} fields')
        require(type(p['node']) is int and p['node'] == base['node'] and p['start_ns'] == base['start_ns'],
                f'Changed CZ{i+1} placement')
        require(0 <= p['amplitude'] <= .3 and p['ramp_ns'] > 0 and p['hold_ns'] >= 0, 'CZ parameter out of range')
        shape = p.get('shape', 'sin2')
        require(shape in ('sin2', 'quintic'), f'Unsupported CZ edge: {shape}')
        fields = {k: p[k] for k in base}
        pulse = PlateauFlux(**fields) if shape == 'sin2' else ShapedFlux(**fields, shape=shape)
        if 'plateau_correction_Phi0' in p:
            pulse = CorrectedFlux(pulse, p['plateau_correction_Phi0'])
        require(abs(pulse.knots()[-1] - ref['events'][2*i]['cz_end_ns']) <= 1e-12,
                f'Changed CZ{i+1} end; preserve 2*ramp_ns + hold_ns')
        flux.append(pulse)
    require(isinstance(w['microwave'], list) and len(w['microwave']) == 8, 'Expected eight IQ pulses')
    for i, (p, base) in enumerate(zip(w['microwave'], ref['microwave'])):
        require(isinstance(p, dict) and p.keys() == base.keys() and type(p['node']) is int and
                all(number(v) for k, v in p.items() if k != 'envelope'), f'Invalid IQ{i+1} fields')
        for k in ('node', 'angle', 'phase', 'origin_ns', 'carrier_GHz', 'start_ns', 'duration_ns', 'envelope'):
            require(p[k] == base[k], f'Changed fixed IQ{i+1} {k}')
        require(.5 <= p['scale'] <= 1.5 and -5 <= p['detuning_MHz'] <= 5, 'IQ scale or detuning out of ML range')
    require(isinstance(w['frames'], list) and len(w['frames']) == len(ref['frames']), 'Wrong virtual-Z count')
    def angles(a):
        return isinstance(a, list) and len(a) == 4 and all(number(x) for x in a)
    for row, base in zip(w['frames'], ref['frames']):
        require(isinstance(row, list) and len(row) == 2 and number(row[0]) and row[0] == base[0]
                and angles(row[1]), 'Wrong virtual-Z clock or vector')
    require(angles(w['output_calibration_angles_rad']), 'Expected four predeclared final angles')
    return flux


def context(w, flux, full, nominal):
    """Q2 drive is voltage in units of *nominal* n01; split divides by *local* n01."""
    microwave = []
    for row in w['microwave']:
        p = IQPulse(**row)
        n0, nd = (s.modes[p.node].charge[0, 1] for s in (nominal, full))
        require(min(n0, nd) > 0, 'Wrong isolated charge gauge')
        microwave.append(replace(p, scale=p.scale*(nd/n0)))
    # Software events affect subsequent carrier phases; no kick on the physical state.
    frames = [*w['frames'], (w['end_ns'], w['output_calibration_angles_rad'])]
    return CalibrationContext(w['start_ns'], w['end_ns'], flux, microwave, frames)
