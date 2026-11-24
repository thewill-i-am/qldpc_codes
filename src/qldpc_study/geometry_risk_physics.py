"""Fixed physical waveform, genuine C(d) embedding and flagged process construction."""

from dataclasses import asdict, dataclass, replace

import numpy as np

from .dynamics import logical_cnot, map_difference, map_metrics
from .geometry_risk_pipeline import ARMS, EXACT, GUARD, ROLES, require, signature
from .hamiltonian import TransmonSystem, apply_local
from .memory_dynamics import ContinuousPropagator, shifted_cycle
from .pulse_calibration import CalibrationContext, IQPulse, PlateauFlux
from .spacing_study import inverse_jacobian
from .window_codec_stable import port_states
from .window_interface import FLAGS, apply_channels, channels, density, pair_channels, physical_blocks, split_density

EJ_GHZ = (24, 18, 25, 19)
PAIRS = ((0, 1), (2, 3))
TARGET = logical_cnot(4, 2, 3) @ logical_cnot(4, 0, 1)


def make_model(matrix, levels, arm='full'):
    require(arm in ARMS, 'Unknown physical arm')
    return TransmonSystem(matrix, EJ_GHZ, levels, 22, PAIRS if arm == 'no_parasitic' else None)


def embedding(system, anchor):
    """Assign in the full Hamiltonian, then guard labels against the nominal point.

    Compare in charge coordinates via four local cross-basis maps, never by
    assuming equal isolated-mode eigenvectors at two geometries.
    """
    data = system.computational_embedding()
    V, Q = data['embedding'], anchor.computational_embedding()['embedding']
    mapped = V
    local = []
    for i, (m, base) in enumerate(zip(system.modes, anchor.modes)):
        overlap = base.charge_vectors.T @ m.charge_vectors
        weights = abs(overlap)**2
        require(np.array_equal(weights.argmax(axis=0), np.arange(system.levels)) and np.min(weights.diagonal()) > .5,
                'Ambiguous isolated-mode continuation from nominal')
        local.append(float(np.min(weights.diagonal())))
        mapped = apply_local(mapped, overlap, i, system.dimensions)
    dress = abs(Q.conj().T @ mapped)**2
    require(np.array_equal(dress.argmax(axis=0), np.arange(16)) and dress.diagonal().min() > .5,
            'Ambiguous dressed-state continuation from nominal')
    require(np.linalg.norm(V.conj().T @ V - np.eye(16), 2) < GUARD, 'Dressed embedding is not an isometry')
    H = system.sparse_hamiltonian()
    residual = float(np.linalg.norm(H @ V - V * data['energies_GHz'], 2))
    require(residual < GUARD, 'Dressed eigensolver residual exceeds guard')
    return V, dict(minimum_bare_weight=data['minimum_assignment_weight'], minimum_nominal_dressed_weight=float(dress.diagonal().min()),
                   minimum_nominal_local_weights=local, eigensolver_residual_GHz=residual,
                   local_f01_GHz=[float(m.energies[1]) for m in system.modes],
                   charge_interactions_GHz=system.couplings_GHz.tolist())


def model_analytical(matrix, system, control):
    """Analytical C^-1 and mask checks; not decoded-risk sensitivities."""
    report = inverse_jacobian(matrix)
    err = 0.
    for row in report['directions']:
        i, j = row['indices']
        direction = np.zeros((4, 4)); direction[i, j] = direction[j, i] = 1
        h = 1e-17
        fd = (np.linalg.inv(matrix + h * direction) - np.linalg.inv(matrix - h * direction)) / (2 * h)
        reference = np.asarray(row['derivative_per_F2'])
        err = max(err, float(np.linalg.norm(fd - reference) / np.linalg.norm(reference)))
    require(err < 1e-7, 'Inverse Jacobian finite-difference check failed')
    expected = system.couplings_GHz.copy()
    for i, j in ((0, 2), (0, 3), (1, 2), (1, 3)):
        expected[i, j] = expected[j, i] = 0.
    require(np.array_equal(expected, control.couplings_GHz) and np.array_equal(system.inverse, control.inverse)
            and all(np.array_equal(x.charge, y.charge) and np.array_equal(x.cosine, y.cosine) and np.array_equal(x.energies, y.energies)
                    for x, y in zip(system.modes, control.modes)), 'No-parasitic arm changed local/intended model')
    return dict(inverse_condition=report['condition_number_2'], maximum_relative_inverse_derivative_error=err,
                no_parasitic_interactions_GHz=expected.tolist())


def explicit_waveform(base, events, angles, best):
    """Compare independently recompiled controls to the full archived waveform."""
    observed = dict(microwave=[asdict(p) for p in base.microwave], flux=[asdict(p) for p in base.flux],
                    frames=[[t, list(a)] for t, a in base.frames], events=events,
                    physical_duration_ns=base.end_ns - base.start_ns, output_calibration_angles_rad=list(angles))
    require(all(best[key] == value for key, value in observed.items()), 'Explicit waveform fails archived ML anchor')
    return dict(**observed, start_ns=base.start_ns, end_ns=base.end_ns)


def wave_context(frozen, system, nominal):
    """Return the worker's pulse representation, preserving actual drive / nominal n01.

    The FusedChargeSplit worker divides by its own n01. Compensate only that
    representation factor; physical voltage, carrier and virtual-Z stay fixed.
    """
    pulses = []
    for data in frozen['microwave']:
        p = IQPulse(**data)
        n = nominal.modes[p.node].charge[0, 1]
        new = system.modes[p.node].charge[0, 1]
        require(n > 0 and new > 0, 'Invalid microwave charge gauge')
        actual = replace(p, scale=p.scale * (new / n))
        require(replace(actual, scale=p.scale) == p and np.isclose(actual.scale/new, p.scale/n, rtol=1e-14, atol=0),
                'Compiled microwave phase or physical charge-drive coefficient changed')
        pulses.append(actual)
    return CalibrationContext(frozen['start_ns'], frozen['end_ns'], [PlateauFlux(**p) for p in frozen['flux']],
                              pulses, frozen['frames'])


def _demodulate(raw_map, offsets, duration, f01):
    bits = np.asarray(list(FLAGS))
    energies = sum(bits[:, i] * f01[i] for i in range(4))
    return np.exp(2j * np.pi * energies * duration - 1j * (bits @ offsets))[:, None] * raw_map


def endpoint_map(raw_map, offsets, duration, nominal):
    return _demodulate(raw_map, offsets, duration, [mode.energies[1] for mode in nominal.modes])


@dataclass(frozen=True)
class FixedFrame:
    duration_ns: float
    offsets_rad: tuple
    nominal_f01_GHz: tuple
    waveform_sha256: str

    def __post_init__(self):
        require(np.isfinite(self.duration_ns) and self.duration_ns > 0 and len(self.offsets_rad) == len(self.nominal_f01_GHz) == 4
                and np.isfinite(self.offsets_rad).all() and np.isfinite(self.nominal_f01_GHz).all(), 'Invalid fixed endpoint frame')


def frame_from_waveform(frozen, nominal):
    """Independently rebuild the cycle-one endpoint frame from the frozen ML clock."""
    start, end = frozen['start_ns'], frozen['end_ns']
    duration = end - start
    require(duration == frozen['physical_duration_ns'], 'Frozen control clock/duration mismatch')
    offsets = np.zeros(4)
    for t, angles in [*sorted(frozen['frames'], key=lambda row: row[0]), (end, frozen['output_calibration_angles_rad'])]:
        values = np.asarray(angles)
        require(start <= t <= end and values.shape == (4,) and np.isfinite(values).all(), 'Malformed frozen virtual-Z event')
        offsets += values
    return FixedFrame(duration, tuple(offsets.tolist()), tuple(float(m.energies[1]) for m in nominal.modes), signature(frozen))


def propagate(system, V, anchor, frozen, role, settings):
    """One complete first-layer block with the existing full-H worker kernel."""
    base = wave_context(frozen, system, anchor)
    context = shifted_cycle(base, 0, frozen['output_calibration_angles_rad'])
    dt = ROLES[role][1]
    result = ContinuousPropagator(system, settings).cycle(context, V, V, dt, np.zeros(4), base.start_ns)
    frame = frame_from_waveform(frozen, anchor)
    require(np.array_equal(result['offsets'], frame.offsets_rad), 'Worker accumulated a different virtual-Z frame')
    M = endpoint_map(result['raw_map'], result['offsets'], frozen['physical_duration_ns'], anchor)
    require(result['isometry_defect'] < GUARD and np.isfinite(M).all(), 'Propagation failed isometry guard')
    return dict(states=result['states'], embedding=V, computational_map=M, raw_map=result['raw_map'], target=TARGET,
                frame_duration_ns=np.array(base.end_ns-base.start_ns), frame_offsets_rad=result['offsets'],
                nominal_f01_GHz=np.asarray(frame.nominal_f01_GHz), waveform_sha256=np.array(frame.waveform_sha256)), result


def process(arrays, levels, frame, *, require_worker_metadata=False):
    """Rebuild the physical endpoint map before computing any gates or channels."""
    require(isinstance(frame, FixedFrame), 'Endpoint readback requires an independently resolved fixed frame')
    W, V, saved_map = (arrays[k] for k in ('states', 'embedding', 'computational_map'))
    raw = arrays['raw_map']
    for name, value, shape in (('states', W, (levels**4, 16)), ('embedding', V, (levels**4, 16)),
                               ('map', saved_map, (16, 16)), ('raw_map', raw, (16, 16))):
        require(value.shape == shape and value.dtype.kind in 'cf' and np.isfinite(value).all(), f'Malformed {name} array')
    require(np.array_equal(arrays['target'], TARGET), 'Wrong computational target')
    if require_worker_metadata:
        for key, expected in (('frame_duration_ns', frame.duration_ns), ('frame_offsets_rad', frame.offsets_rad),
                              ('nominal_f01_GHz', frame.nominal_f01_GHz), ('waveform_sha256', frame.waveform_sha256)):
            require(key in arrays and np.array_equal(arrays[key], expected), f'Endpoint metadata disagrees with frozen waveform/frame: {key}')
    iso = float(max(np.linalg.norm(X.conj().T @ X - np.eye(16), 2) for X in (W, V)))
    require(iso < GUARD, 'Endpoint isometry defect')
    independent_raw = V.conj().T @ W
    raw_error = float(np.linalg.norm(independent_raw - raw, 2))
    require(raw_error < EXACT, 'Incorrect raw computational map')
    M = _demodulate(independent_raw, frame.offsets_rad, frame.duration_ns, frame.nominal_f01_GHz)
    framed_error = float(np.linalg.norm(M - saved_map, 2))
    require(framed_error < EXACT, 'Incorrect fixed-frame computational map')
    port, codec = port_states(W, V, M, levels)
    blocks, cp = channels(port, levels)
    return port, blocks, dict(codec=codec, channel=cp, metrics=map_metrics(M, TARGET),
                              endpoint_readback=dict(raw_map_error=raw_error, fixed_frame_map_error=framed_error,
                                                     isometry_defect=iso, **asdict(frame))), M


def gate_numerical_checks(endpoints, numerics):
    """Reuse ML's one-cycle map/operator, average and worst leakage rule."""
    rows = []
    for arm in ARMS:
        for kind, left, right in (('time', 'time', 'reference'), ('basis', 'time', 'basis')):
            _, _, a, A = endpoints[arm, left]
            _, _, b, B = endpoints[arm, right]
            diff = map_difference(A, B)
            deltas = {k: abs(a['metrics'][k] - b['metrics'][k]) for k in
                      ('average_target_overlap', 'average_final_leakage', 'worst_final_leakage')}
            iso = max(a['endpoint_readback']['isometry_defect'], b['endpoint_readback']['isometry_defect'])
            passed = (diff['global_phase_aligned_operator_norm'] <= numerics['map_tolerance']
                      and max(deltas['average_final_leakage'], deltas['worst_final_leakage']) <= numerics['leakage_tolerance']
                      and iso <= numerics['isometry_guard'])
            rows.append(dict(arm=arm, kind=kind, roles=[left, right], passed=passed, **diff,
                             metric_absolute_differences=deltas, maximum_isometry_defect=iso))
    return dict(rule='ML one-cycle fixed-frame map and leakage; overlap changes reported, all role gates screened separately',
                tolerances={k: numerics[k] for k in ('map_tolerance', 'leakage_tolerance', 'isometry_guard')},
                comparisons=rows, passed=all(x['passed'] for x in rows))


def process_states(port, blocks, levels, sigma):
    """Reduce actual prepared states and explicitly verify full flagged pair marginals."""
    rho = np.kron(*sigma)
    physical, coherence = physical_blocks(port, levels, rho)
    correlated = apply_channels(blocks, rho)
    equivalence = max(float(np.linalg.norm(a - b, 2)) for a, b in zip(physical, correlated))
    pair, pair_cp = pair_channels(blocks, *sigma)
    pair_states = [np.einsum('oipj,ij->op', J, s, optimize=True) for J, s in zip(pair, sigma)]
    matched = split_density(np.kron(*pair_states))
    a, b = (density(x).reshape(9, 9, 9, 9) for x in (correlated, matched))
    error = max(float(np.linalg.norm(np.trace(a - b, axis1=i, axis2=i+2), 2)) for i in range(2))
    require(max(error, equivalence) < GUARD, 'Physical/flagged process or complete pair-marginal check failed')
    return (correlated, matched), dict(marginal_error=error, physical_choi_error=equivalence, pair_channel=pair_cp,
                                      intersector_trace_distance_lower_bound=coherence)
