"""Frozen BB8 record-index and reachable-domain exact decoder evaluation."""

import numpy as np
import stim

from .decoder_domain import reachable_syndromes
from .e7_sampler import compile_sector, convert_masks, failure_effect, load_kernels
from .geometry_risk_physics import TARGET
from .geometry_risk_pipeline import DECODERS, EXACT, GUARD, RATE_ARMS, require
from .window_context import SUPPORT, SectorContext, preparation
from .window_interface import FLAGS, tensor

BITS = np.arange(1 << 18, dtype=np.uint64)
SYNDROME = (BITS & 65535).astype(int)
LOGICAL = BITS >> 16


def circuit(root, basis):
    require(basis in ('x', 'z'), 'Unknown memory basis')
    name = 'primary_circuit.stim' if basis == 'x' else 'z_basis_circuit.stim'
    return stim.Circuit.from_file(str(root / 'reference/bb8-baseline/qualification' / name))


def decoder_tables(c, path):
    reachable, certificate = reachable_syndromes(c)
    with np.load(path, allow_pickle=False) as data:
        saved = data['reachable']; primary = data['osd']; secondary = data['lsd']; native = data['native_lsd']
    require(saved.dtype == bool and np.array_equal(saved, reachable) and int(saved.sum()) == 32768,
            'Saved reachable-domain certificate does not match Stim')
    require(all(a.shape == (65536,) and a.dtype == np.uint8 and a[0] == 0 for a in (primary, secondary, native))
            and np.all(primary < 4) and np.all(secondary < 4) and np.all(native[~reachable] == 255)
            and np.array_equal(secondary[reachable], native[reachable]) and np.array_equal(secondary[~reachable], primary[~reachable]),
            'Malformed frozen BP+OSD / native-domain BP+LSD tables')
    return dict(zip(DECODERS, (primary, secondary))), reachable, certificate


def probe_native_decoders(c, contract, tables, reachable):
    """Bounded reordered native probes, all drawn from the certified domain."""
    from qldpc.decoders import SinterDecoder

    values = np.flatnonzero(reachable)
    ids = values[np.linspace(len(values)-1, 0, 65, dtype=int)]
    packed = np.column_stack([ids & 255, ids >> 8]).astype(np.uint8)
    dem = c.detector_error_model(decompose_errors=False)
    for name, key in zip(DECODERS, ('primary', 'secondary')):
        cfg = contract[key]
        obj = SinterDecoder(**contract['sinter_settings'], **cfg['constructor_kwargs']).compile_decoder_for_dem(dem)
        require(obj.num_detectors == 16, 'Unexpected decoder detector extent')
        for field, expected in cfg['effective_settings'].items():
            actual = getattr(obj.decoder, field)
            if isinstance(actual, np.ndarray):
                actual = actual.tolist()
            require(actual == expected, f'Effective decoder setting changed: {name}/{field}')
        pred = obj.decode_shots_bit_packed(packed)[:, 0]
        require(np.array_equal(tables[name][ids], pred), f'Native lookup probe differs: {name}')
    return len(ids)


def _same_kernel(a, b):
    simple = ('uniform', 'quantum_masks', 'projectors', 'converter_masks', 'record_count', 'independent')
    return all(np.array_equal(a[k], b[k]) for k in simple) and len(a['groups']) == len(b['groups']) and all(
        np.array_equal(m, n) and np.array_equal(p, q) for (m, p), (n, q) in zip(a['groups'], b['groups']))


def exact_context(c, bridge, leaked_one, tables, reachable, kernel_file, effect_file):
    require(tuple(SUPPORT) == (8, 4, 9, 5) and (c.num_measurements, c.num_detectors, c.num_observables) == (32, 16, 2),
            'Unexpected BB8 schedule/interface')
    sectors = [SectorContext(c, f, bridge, leaked_one) for f in FLAGS]
    # The zero record and all 32 unit vectors certify the entire affine map.
    records = np.r_[np.uint64(0), np.left_shift(np.uint64(1), np.arange(32, dtype=np.uint64))]
    bits = ((records[:, None] >> np.arange(32, dtype=np.uint64)) & 1).astype(bool)
    expected = c.compile_m2d_converter().convert(measurements=bits, append_observables=True)
    with np.load(kernel_file, allow_pickle=False) as data:
        kernels = load_kernels(data)
        ideal_saved = [data[f'rho_ideal_window_s{i}'] for i in range(16)]
        primary_saved = [data[f'effect_s{i}'] for i in range(16)]
    with np.load(effect_file, allow_pickle=False) as data:
        effects = {d: [data[f'{d}_s{i}'] for i in range(16)] for d in DECODERS}
    local, prefix_error = preparation(sectors[0])
    require(prefix_error < GUARD, 'BB8 prefix does not factor at the insertion')
    sigma = [tensor(local[:2]), tensor(local[2:])]
    ideal = [np.zeros((2**len(s.live),) * 2, complex) for s in sectors]
    ideal[0] = TARGET @ np.kron(*sigma) @ TARGET.conj().T
    require(all(np.linalg.norm(x - y, 2) < EXACT for x, y in zip(ideal, ideal_saved)), 'Ideal insertion does not reproduce frozen preparation')
    for i, (context, k) in enumerate(zip(sectors, kernels)):
        masks = k['converter_masks']
        position = {q: i for i, q in enumerate(context.records)}
        wires = context.detectors + [context.logicals[j] for j in sorted(context.logicals)]
        from_context = [sum(1 << position[q] for q in set(w) if w.count(q) % 2) for w in wires]
        require(np.array_equal(masks, from_context), f'Recompiled semantic record map changed: sector {i}')
        converted = convert_masks(records, masks)
        actual = ((converted[:, None] >> np.arange(18, dtype=np.uint64)) & 1).astype(bool)
        require(np.array_equal(actual, expected), f'Incorrect semantic record-index mapping: sector {i}')
        # Reachability is linear (a span); verifying each possible generator
        # certifies that the off-support mathematical extension has no effect.
        for raw in (k['uniform'], k['quantum_masks'], *[g[0] for g in k['groups']],
                    np.asarray([m for m, _ in k['independent']], dtype=np.uint64)):
            require(np.all(reachable[(convert_masks(raw, masks) & 65535).astype(int)]), f'Unreachable decoder input: sector {i}')
        for decoder in tables:
            F = effects[decoder][i]
            require(F.shape == ideal[i].shape and np.isfinite(F).all() and np.linalg.norm(F - F.conj().T, 2) < EXACT,
                    f'Malformed frozen {decoder} effect, sector {i}')
            eigen = np.linalg.eigvalsh(F)
            require(eigen.min() > -GUARD and eigen.max() < 1 + GUARD, 'Frozen failure effect outside [0,I]')
        require(np.linalg.norm(effects['BP_OSD'][i] - primary_saved[i], 2) < EXACT, 'Primary failure effect disagrees with E7R')
        # Replay one actual Fourier contraction per basis for both decoders;
        # the other sealed effects are independently checked by saved joints.
        if bridge == 'dark' and leaked_one == 0 and i == 0:
            require(_same_kernel(compile_sector(context), k), 'Recompiled unflagged E7R kernel changed')
            for decoder, table in tables.items():
                require(np.linalg.norm(failure_effect(k, table)[0] - effects[decoder][i], 2) < EXACT,
                        'Recomputed unflagged decoder effect changed')
    return sigma, ideal, effects


def rate(blocks, effects):
    require(len(blocks) == len(effects) == 16, 'Incomplete sector bundle')
    mass = sum(np.trace(rho).real for rho in blocks)
    require(abs(mass - 1) < GUARD and all(np.linalg.eigvalsh(rho).min() >= -GUARD for rho in blocks),
            'Malformed flagged state (trace/positivity)')
    value = sum(np.trace(rho @ F).real for rho, F in zip(blocks, effects)) / mass
    require(0 <= value <= 1, 'Invalid exact failure probability')
    return float(value)


def joint_rate(joint, table, reachable):
    require(joint.shape == (1 << 18,) and np.isfinite(joint).all() and joint.min() > -EXACT
            and abs(joint.sum() - 1) < GUARD and np.max(abs(joint[~reachable[SYNDROME]])) < EXACT,
            'Malformed archived exact joint distribution')
    return float(joint[LOGICAL != table[SYNDROME]].sum())


def rate_row(context, decoder, states, effects):
    values = {arm: rate(states[arm], effects[decoder]) for arm in RATE_ARMS}
    def ratio(a, b):
        return a / b if b else None
    return dict(basis=context[0], bridge=context[1], leaked_one=context[2], decoder=decoder, **values,
                full_minus_matched=values['full'] - values['independent_full'],
                no_parasitic_minus_matched=values['no_parasitic'] - values['independent_no_parasitic'],
                full_over_ideal=ratio(values['full'], values['ideal']),
                full_over_no_parasitic=ratio(values['full'], values['no_parasitic']))
