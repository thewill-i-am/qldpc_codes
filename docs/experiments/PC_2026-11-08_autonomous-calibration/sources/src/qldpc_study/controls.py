"""Bounded control selection and actual BB8 local schedule compilation."""

from dataclasses import asdict
import numpy as np
from scipy.optimize import minimize_scalar, brentq

from .hamiltonian import TransmonSystem
from .dynamics import (FluxPulse, MicrowavePulse, EvolutionContext, Propagator,
                       logical_rotation, logical_cz, logical_cnot, average_overlap)


def restrict_coefficients(system, nodes, levels=None):
    """Restrict Hamiltonian coefficients, not an EM grounded/floating-node reduction."""
    inverse = system.inverse[np.ix_(nodes, nodes)]
    return TransmonSystem(np.linalg.inv(inverse), [system.modes[i].EJ_GHz for i in nodes],
        levels=system.levels if levels is None else levels, charge_cutoff=system.charge_cutoff)


def phase_corrections(pair_map):
    phases = np.angle(np.diag(pair_map))
    return np.angle(np.exp(1j*np.array([phases[2]-phases[0], phases[1]-phases[0]])))


def corrected_pair_map(pair_map, angles):
    bits = np.array([[0,0], [0,1], [1,0], [1,1]])
    return np.exp(-1j*(bits @ angles))[:, None]*pair_map


def calibrate_rotations(system, targets, settings, levels=9):
    results = {}
    for node in targets:
        local = restrict_coefficients(system, [node], levels)
        carrier = local.modes[0].energies[1]
        results[str(node)] = {}
        for name, angle, phase, axis in [('x_pi', np.pi, 0, 'x'), ('y_half_pi', np.pi/2, -np.pi/2, 'y')]:
            target = logical_rotation(1, 0, angle, axis)
            history = []
            def trial(scale, retain=False):
                pulse = MicrowavePulse(0, 0, settings['rotation_duration_ns'], angle, phase, carrier, scale)
                context = EvolutionContext(0, pulse.duration_ns, microwave=[pulse], name=name)
                result = Propagator(local).evolve(context, .05, target=target, sample_interval_ns=5)
                value = result['metrics']['average_target_overlap']
                if not retain:
                    history.append(dict(scale=float(scale), average_overlap=value))
                return result if retain else 1-value
            optimum = minimize_scalar(trial, bounds=settings['rotation_scale_bounds'], method='bounded',
                options={'maxiter':18, 'xatol':1e-4})
            selected = min(history, key=lambda row: 1-row['average_overlap'])['scale']
            result = trial(selected, retain=True)
            results[str(node)][name] = dict(scale=selected, angle_rad=float(angle), phase_rad=float(phase),
                carrier_GHz=float(carrier), duration_ns=settings['rotation_duration_ns'],
                metrics=result['metrics'], bounded_search_success=bool(optimum.success), trials=history,
                scope='Isolated fixed-EC numerical pulse selection; full carrier and retained leakage, no DRAG')
    return results


def flux_scan(system, pairs, points=41):
    report = {}
    for pair in pairs:
        local = restrict_coefficients(system, pair)
        rows = []
        def detuning(flux):
            check, _ = local.modes[0].spectrum(flux)
            data = local.modes[1].energies
            return check[2]-check[1]-data[1]
        for flux in np.linspace(0, .3, points):
            check, _ = local.modes[0].spectrum(flux)
            H = local.sparse_hamiltonian([flux, 0]).toarray()
            values, vectors = np.linalg.eigh(H)
            l11 = np.ravel_multi_index((1,1), local.dimensions)
            l20 = np.ravel_multi_index((2,0), local.dimensions)
            # At finite flux, express isolated instantaneous |11>,|20> in the fixed basis.
            vc = local.modes[0].spectrum(flux)[1]
            vd = local.modes[1].spectrum(0)[1]
            probes = np.column_stack([np.kron(vc[:,1], vd[:,1]), np.kron(vc[:,2], vd[:,0])])
            weights = np.sum(abs(probes.T @ vectors)**2, axis=0)
            selected = np.argsort(weights)[-2:]
            rows.append(dict(flux_Phi0=float(flux), check_f01_GHz=float(check[1]-check[0]),
                check_alpha_GHz=float(check[2]-2*check[1]+check[0]),
                uncoupled_11_20_detuning_MHz=float(detuning(flux)*1000),
                relevant_dressed_gap_MHz=float(abs(np.diff(values[selected])[0])*1000),
                selected_two_state_weight=float(weights[selected].sum())))
        crossing = brentq(detuning, 0, .3) if detuning(0)*detuning(.3) < 0 else None
        report['-'.join(map(str, pair))] = dict(rows=rows,
            isolated_11_20_crossing_flux=crossing, scope='Pair coefficient-restriction scan; not an optimized pulse or four-mode gate validation')
    return report


def select_flux_controls(system, pairs, settings):
    controls = {}
    for pair in pairs:
        local = restrict_coefficients(system, pair)
        history = []
        target = logical_cz(2, [0,1])
        def trial(amplitude, retain=False):
            pulse = FluxPulse(0, 0, settings['CZ_duration_ns'], float(amplitude))
            result = Propagator(local).evolve(EvolutionContext(0, pulse.duration_ns, flux=[pulse]), .1,
                target=target, sample_interval_ns=5)
            angles = phase_corrections(result['map'])
            corrected = corrected_pair_map(result['map'], angles)
            score = average_overlap(corrected, target)
            if not retain:
                history.append(dict(amplitude=float(amplitude), corrected_CZ_average_overlap=score))
            return (result, angles, score) if retain else 1-score
        grid = np.linspace(*settings['flux_range_Phi0'], 17)
        values = [trial(amplitude) for amplitude in grid]
        best = int(np.argmin(values))
        lower, upper = grid[max(0, best-1)], grid[min(len(grid)-1, best+1)]
        optimum = minimize_scalar(trial, bounds=(lower, upper), method='bounded',
            options={'maxiter':12, 'xatol':1e-5})
        amplitude = max(history, key=lambda row: row['corrected_CZ_average_overlap'])['amplitude']
        result, angles, score = trial(amplitude, True)
        controls['-'.join(map(str, pair))] = dict(amplitude_Phi0=amplitude, duration_ns=settings['CZ_duration_ns'],
            phase_corrections_rad=angles.tolist(), corrected_CZ_average_overlap=score,
            uncorrected_metrics=result['metrics'], uncorrected_phase_diagnostics=result['phases'],
            peak_sampled_instantaneous_leakage=result['peak_sampled_instantaneous_leakage'],
            bounded_search_success=bool(optimum.success), trials=history,
            selection_scope='Fixed-duration pair-only bounded candidate; performance is measured, not assumed to be a CZ')
    return controls


def compile_schedule(schedule, contract, controls, rotation_controls, mode_frequencies_GHz, settings):
    """Compile the first three serial slots using the actual preserved edge ordering."""
    local_ids = {'X0':0, 'D4':1, 'X1':2, 'D5':3}
    cz_time = contract['control']['cz_time']['value']
    rotation_time = settings['rotation_duration_ns']
    h_time = contract['control']['hadamard_time']['value']
    idle_time = contract['control']['settling_idle']['value']
    slot_time = 2*h_time+cz_time+idle_time
    origin = contract['control']['reset_time']['value']+contract['control']['hadamard_time']['value']
    flux, microwave, frames, events = [], [], [], []
    for slot, edge in enumerate(schedule['layers'][0][:3]):
        ancilla = edge['basis']+str(edge['check_row'])
        data = 'D'+str(edge['data_q'])
        start = origin+slot*slot_time
        if ancilla not in local_ids or data not in local_ids:
            events.append(dict(kind='external_operation_local_idle', slot=slot, start_ns=start, end_ns=start+slot_time,
                edge=ancilla+'--'+data, qualification='External modes not included; their local effect is not modeled'))
            continue
        pair = [local_ids[ancilla], local_ids[data]]
        if pair not in ([0,1], [2,3]):
            raise ValueError("Unexpected local schedule edge")
        key = '-'.join(map(str, pair))
        cz_start = start+h_time
        selected = controls[key]
        flux.append(FluxPulse(pair[0], cz_start, cz_time, selected['amplitude_Phi0']))
        angle = np.zeros(4)
        angle[pair] = selected['phase_corrections_rad']
        frames.append((cz_start+cz_time, angle.tolist()))
        target = pair[1]
        for h_start in (start, cz_start+cz_time):
            for offset, pulse_name in ((0, 'y_half_pi'), (rotation_time, 'x_pi')):
                pulse = rotation_controls[str(target)][pulse_name]
                microwave.append(MicrowavePulse(target, h_start+offset, rotation_time, pulse['angle_rad'],
                    pulse['phase_rad'], mode_frequencies_GHz[target], pulse['scale'], origin))
        events.append(dict(kind='local_CNOT_macro', slot=slot, edge=ancilla+'--'+data, control=pair[0], target=target,
            start_ns=start, cz_window_ns=[cz_start, cz_start+cz_time], end_ns=start+slot_time,
            local_H_policy='Finite Gaussian Ry(pi/2) then Rx(pi) on target before/after flux pulse',
            amplitude_Phi0=selected['amplitude_Phi0']))
    end = origin+3*slot_time
    if (origin, end) != (settings['time_origin_ns'], settings['time_end_ns']):
        raise ValueError("Compiled schedule differs from declared experiment context")
    context = EvolutionContext(origin, end, flux, microwave, frames, 'two_CNOT_local_layer1')
    target = logical_cnot(4, 2, 3) @ logical_cnot(4, 0, 1)
    return context, target, dict(events=events, start_ns=origin, end_ns=end,
        flux=[asdict(pulse) for pulse in flux], microwave=[asdict(pulse) for pulse in microwave],
        virtual_frames=[dict(time_ns=t, angles_rad=angles) for t, angles in frames],
        scope='Coherent local map with dynamical spectators and no intermediate reset; not a complete BB8 round')


def single_cz_context(pair, selected, duration=60):
    angles = np.zeros(4)
    angles[pair] = selected['phase_corrections_rad']
    return EvolutionContext(0, duration, flux=[FluxPulse(pair[0], 0, duration, selected['amplitude_Phi0'])],
        frames=[(duration, angles.tolist())], name='CZ_'+str(pair)), logical_cz(4, pair)
