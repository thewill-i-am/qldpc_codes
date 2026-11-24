"""Additive BB8 transport diagnostics on the frozen 16-sector interface."""

from enum import StrEnum

import numpy as np

from .geometry_risk_pipeline import (ARMS, DECODERS, EXACT, GUARD, RATE_ARMS,
                                     require, required_em_comparisons)
from .window_interface import FLAGS, apply_channels, density, split_density


class EvidenceKind(StrEnum):
    DAN_PREFLIGHT = 'STRICT_DAN_HANDOFF_PREFLIGHT'
    LEGACY_NOMINAL = 'ARCHIVED_NOMINAL_CODEC_REGRESSION'
    LEGACY_CHECKPOINT = 'STRICT_GEOMETRY_CHECKPOINT_BASELINE'
    TRANSPORTED_CHECKPOINT = 'STRICT_GEOMETRY_TRANSPORT_DIAGNOSTIC'
    H12_PREFIX = 'ARCHIVED_H12_FIRST_CNOT_PREFIX'
    H12_TAIL = 'ARCHIVED_H12_FIXED_CONTROL_TAIL_DIAGNOSTIC'
    SYNTHETIC = 'SYNTHETIC_TRANSPORT_FIXTURE'
    RECALIBRATION = 'SEPARATE_RECALIBRATION_FAMILY_STATUS'


REQUIRED_REPRESENTATIONS = ('anchored_completion', 'independent_local_observables')


def diagnostic_report(kind, findings):
    """An adapter report is never the old exact-evaluation or risk-export type."""
    require(isinstance(kind, EvidenceKind), 'Explicit BB8 transport evidence kind required')
    return dict(schema='BB8_TRANSPORT_DIAGNOSTIC_V1', evidence_kind=kind.value,
                control_family=('recalibration' if kind is EvidenceKind.RECALIBRATION else 'fixed_control'),
                decision=dict(status='DIAGNOSTIC_ONLY', admitted=False,
                              safe_spacing_um=None, distance_factor_two_threshold_um=None),
                new_EM_jobs=0, new_dynamics_jobs=0, new_sampling_shots=0, findings=findings)


def coverage(spacing=None, *, checkpoint_variants=(), tested_representations=()):
    """List missing inputs; neither baseline coverage nor a family fills a gap."""
    variants = required_em_comparisons(spacing) if spacing is not None else None
    return dict(required_em_variants=variants,
                strict_checkpoint_em_variants=sorted(checkpoint_variants),
                missing_strict_checkpoint_em_variants=(None if variants is None else
                    sorted(set(variants) - set(checkpoint_variants))),
                transported_em_margin=None, required_representations=REQUIRED_REPRESENTATIONS,
                missing_representations=sorted(set(REQUIRED_REPRESENTATIONS) - set(tested_representations)))


def _sectors(blocks, *, effects=False):
    label = 'effect' if effects else 'state'
    require(len(blocks) == len(FLAGS), f'Incomplete flagged {label} bundle')
    result = []
    for flags, value in zip(FLAGS, blocks):
        a = np.asarray(value)
        n = 2 ** (4 - sum(flags))
        require(a.shape == (n, n) and a.dtype.kind in 'ficu' and np.isfinite(a).all(),
                f'Malformed flagged {label}: {flags}')
        require(np.linalg.norm(a - a.conj().T, 2) < EXACT, f'Non-Hermitian flagged {label}: {flags}')
        eig = np.linalg.eigvalsh(a)
        require(eig.min() >= -GUARD and (not effects or eig.max() <= 1 + GUARD),
                f'Flagged {label} outside positive bounds: {flags}')
        result.append(a)
    if not effects:
        require(abs(sum(np.trace(a).real for a in result) - 1) < GUARD, 'Flagged states must retain total mass one')
    return result


def exact_effect_value(blocks, effects):
    """The unconditioned probability sum_s Tr(E_s rho_s), with no renormalization."""
    terms = [np.trace(rho @ op) for rho, op in zip(_sectors(blocks), _sectors(effects, effects=True))]
    value = sum(terms)
    require(abs(value.imag) < GUARD and -GUARD <= value.real <= 1 + GUARD, 'Invalid exact event probability')
    # Do not hide numerical loss or postselect. Tiny endpoint roundoff is retained.
    return float(value.real)


def prepared_matched_states(blocks):
    """Trace complete flagged pair states and tensor them, for one preparation.

    This works for either representation without assuming a global unitary
    completion. It is a state comparison, not a preparation-independent channel.
    """
    correlated = _sectors(blocks)
    joint = density(correlated).reshape(9, 9, 9, 9)
    pair_a, pair_b = (np.trace(joint, axis1=i, axis2=i + 2) for i in (1, 0))
    matched = _sectors(split_density(np.kron(pair_a, pair_b)))
    residual = joint - density(matched).reshape(9, 9, 9, 9)
    error = max(float(np.linalg.norm(np.trace(residual, axis1=i, axis2=i + 2), 2)) for i in (0, 1))
    require(error < GUARD, 'Incomplete flagged pair-marginal matching')
    return matched, error


def sector_input_effects(choi_blocks):
    """Pull back sector probability to the 16-dimensional prepared input.

    Input is the predecessor's J[o,i,p,j] convention. The transpose in the
    output trace is needed for Tr(E rho) on complex preparations.
    """
    require(len(choi_blocks) == len(FLAGS), 'Incomplete sector Choi bundle')
    effects = []
    for flags, block in zip(FLAGS, choi_blocks):
        a = np.asarray(block)
        n = 2 ** (4 - sum(flags))
        require(a.shape == (n, 16, n, 16) and a.dtype.kind in 'ficu' and np.isfinite(a).all(),
                f'Malformed Choi block: {flags}')
        flat = a.reshape(n * 16, n * 16)
        require(np.linalg.norm(flat - flat.conj().T, 2) < EXACT and np.linalg.eigvalsh(flat).min() >= -GUARD,
                f'Choi block is not positive Hermitian: {flags}')
        effects.append(np.einsum('oioj->ji', a))
    require(np.linalg.norm(sum(effects) - np.eye(16), 2) < GUARD, 'Sector Choi bundle is not trace preserving')
    return effects


def event_effect(kernel, event, *, chi=None):
    """Pull a Boolean event on corrected E7R detector/logical words to one sector."""
    from .e7_sampler import convert_masks, fwht, noise_characteristic

    event = np.asarray(event)
    masks = kernel['converter_masks']
    dim = 1 << 18  # 16 detector bits followed by two logical bits
    require(len(masks) == 18 and event.shape == (dim,) and event.dtype == bool, 'Expected a BB8 event on 18 bits')
    if chi is None:
        chi = noise_characteristic(kernel, masks)
    require(chi.shape == event.shape and np.isfinite(chi).all(), 'Invalid exact noise characteristic')
    response = fwht(chi * fwht(event)) / dim
    require(response.min() >= -EXACT and response.max() <= 1 + EXACT, 'Invalid exact event response')
    indices = convert_masks(kernel['quantum_masks'], masks).astype(int)
    return np.einsum('a,aij->ij', response[indices], kernel['projectors'], optimize=True)


def frozen_contexts(history):
    """Yield preparation, ideal state and exact effects from the strict archives.

    The two decoder effects use the predecessor's schedule, native reachability
    and semantic converter checks. Additional events are inclusive, not sampled.
    """
    from .e7_sampler import load_kernels, noise_characteristic
    from .geometry_risk_exact import circuit, decoder_tables, exact_context, probe_native_decoders
    from .geometry_risk_pipeline import CONTEXTS, load

    decoder_paths, contexts = history.decoder_sources(), history.context_sources()
    contract = load(history.root / 'reference/bb8-baseline/qualification/decoders.json')
    circuits = {b: circuit(history.root, b) for b in ('x', 'z')}
    tables = {b: decoder_tables(circuits[b], decoder_paths[b])[:2] for b in circuits}
    for b, c in circuits.items():
        probe_native_decoders(c, contract, *tables[b])
    words = np.arange(1 << 18)
    events = {'any_detector': (words & 65535) != 0, 'any_raw_logical': (words >> 16) != 0}
    for key in CONTEXTS:
        basis, bridge, p = key
        kernel_path, effect_path = contexts[key]
        sigma, ideal, effects = exact_context(circuits[basis], bridge, p, *tables[basis], kernel_path, effect_path)
        with np.load(kernel_path, allow_pickle=False) as data:
            kernels = load_kernels(data)
        effects.update({name: [] for name in events})
        for kernel in kernels:
            chi = noise_characteristic(kernel, kernel['converter_masks'])
            for name, event in events.items():
                effects[name].append(event_effect(kernel, event, chi=chi))
        yield key, sigma, ideal, effects


def score_preparations(key, ideal, correlated, effects):
    """Score the same named effects across both arms and fresh matched controls."""
    require(set(correlated) in (set(ARMS), {'full'}) and set(DECODERS) <= set(effects), 'Invalid arms or decoder effects')
    states, match_errors = {'ideal': ideal, **correlated}, {}
    for arm in correlated:
        states[f'independent_{arm}'], match_errors[arm] = prepared_matched_states(correlated[arm])
    events = {name: {arm: exact_effect_value(states[arm], ops) for arm in RATE_ARMS if arm in states}
              for name, ops in effects.items()}
    for values in events.values():
        for arm in correlated:
            values[f'{arm}_minus_matched'] = values[arm] - values[f'independent_{arm}']
    masses = {arm: [float(np.trace(block).real) for block in blocks] for arm, blocks in states.items()}
    return dict(basis=key[0], bridge=key[1], leaked_one=key[2], events=events,
                complete_pair_marginal_error=match_errors, sector_masses=masses,
                unflagged_mass={arm: row[0] for arm, row in masses.items()})


def contrast_diagnostic(values):
    """A within-family summary, kept separate from missing variants and other axes."""
    from .geometry_risk_pipeline import number

    require(bool(values) and all(number(v) and -1 <= v <= 1 for v in values.values()), 'Invalid contrast family')
    low, high = min(values.values()), max(values.values())
    return dict(observed=values, conditional_family_envelope=[low, high],
                sign_reversal=low < 0 < high, robust_sign_veto=low < 0 < high,
                resolved_on_both_sides=low < -4e-4 and high > 4e-4)


def endpoint_instruments(W, V, M, anchor, levels, frame):
    """Call the registered source APIs on already qualified fixed-frame arrays."""
    from .leakage_observables import archived_live_phases, bare_instrument, survival_comparison
    from .leakage_transport import AnchoredTransport
    from .window_codec_stable import port_states
    from .window_interface import channels

    is_anchor = np.array_equal(V, anchor)
    # A one-step native retained-level identification is explicit. No physical
    # path, charge-coordinate continuation, or path sensitivity is inferred.
    codec = AnchoredTransport(anchor, levels, () if is_anchor else (V,))
    require(np.linalg.norm(codec.embedding - V, 2) <= EXACT, 'Transport changed the fixed input labels')
    legacy, legacy_checks = port_states(W, V, M, levels)
    anchored, anchor_checks = codec.port_states(W, M)
    legacy_blocks, legacy_cp = channels(legacy, levels)
    anchored_blocks, anchored_cp = channels(anchored, levels)
    identity = None
    if is_anchor:
        identity = dict(port=float(np.linalg.norm(legacy-anchored, 2)), choi=max(
            float(np.max(abs(a-b))) for a, b in zip(legacy_blocks, anchored_blocks)))
        require(max(identity.values()) <= EXACT, 'Nominal anchored instrument did not replay the archive codec')
    _, local, local_checks = bare_instrument(W, levels, output_phases_rad=archived_live_phases(**frame))
    _, phase_zero, phase_zero_checks = bare_instrument(W, levels)
    blocks = dict(legacy_anchor_codec=legacy_blocks, anchored_completion=anchored_blocks,
                  independent_local_observables=local, local_phase_identity_probe=phase_zero)
    sector_ops = {key: sector_input_effects(b) for key, b in blocks.items()}
    phase_defect = max(np.linalg.norm(a-b, 2) for a, b in zip(sector_ops['independent_local_observables'],
                                                             sector_ops['local_phase_identity_probe']))
    require(phase_defect <= EXACT, 'Live phases altered local sector probabilities')
    return blocks, dict(anchor_identity=identity, transport=codec.diagnostics, transport_path='one_step_native_levels',
        path_step_comparison=None, survival=survival_comparison(W, V, levels),
        maximum_local_phase_flag_effect_defect=float(phase_defect),
        maximum_sector_effect_opnorm_shift_vs_legacy={key: max(float(np.linalg.norm(a-b, 2)) for a, b in
            zip(rows, sector_ops['legacy_anchor_codec'])) for key, rows in sector_ops.items()},
        checks=dict(legacy=legacy_checks | legacy_cp, anchored=anchor_checks | anchored_cp,
                    local=local_checks, phase_zero=phase_zero_checks))


def evaluate_instruments(contexts, instruments):
    """Use the same preparation/effects for all models, roles and representations."""
    from .geometry_risk_pipeline import ROLES

    roles = {}
    for (arm, role), blocks in instruments.items():
        require(arm in ARMS and role in ROLES, 'Invalid physical endpoint arm/role')
        for name, choi in blocks.items():
            roles.setdefault(role, {}).setdefault(name, {})[arm] = choi
    output = []
    for key, sigma, ideal, effects in contexts:
        rho = np.kron(*sigma)
        scored = {role: {name: score_preparations(key, ideal,
            {arm: apply_channels(choi, rho) for arm, choi in arms.items()}, effects)
            for name, arms in reps.items()} for role, reps in roles.items()}
        contrasts = {role: {name: contrast_diagnostic({rep: row['events'][name]['full_minus_matched']
                     for rep, row in reps.items()}) for name in effects} for role, reps in scored.items()}
        shifts = {}
        for axis, left, right in (('time', 'reference', 'time'), ('basis', 'time', 'basis')):
            shifts[axis] = None if left not in scored or right not in scored else exact_event_shifts(scored[left], scored[right])
        output.append(dict(context=key, by_role=scored, conditional_representation_contrasts=contrasts,
                           observed_numerical_role_shifts=shifts))
    return output


def exact_event_shifts(left, right):
    """Keep same-representation event and contrast displacements signed and separate."""
    require(left.keys() == right.keys(), 'Representation comparison scope differs')
    result = {}
    for rep in left:
        a, b = left[rep]['events'], right[rep]['events']
        require(a.keys() == b.keys(), 'Event comparison scope differs')
        result[rep] = {}
        for name in a:
            require(a[name].keys() == b[name].keys(), 'Event comparison arm scope differs')
            result[rep][name] = {arm: b[name][arm] - a[name][arm] for arm in a[name]}
    return result


def synthetic_fixture():
    """Analytic sign reversal at fixed survival, with exact prepared controls."""
    from .geometry_risk_pipeline import CONTEXTS
    from .window_interface import channels

    levels, p = 3, .04
    columns = np.arange(16)
    bare = np.zeros((levels**4, 16), complex)
    bare[np.ravel_multi_index(np.array(FLAGS).T, (levels,)*4), columns] = 1
    rho = np.diag([1.] + [0.] * 15)
    ideal = apply_channels(channels(bare, levels)[0], rho)
    events = {name: [np.eye(2**(4 - sum(f))) * float(
        (f[0] and f[2]) if name in DECODERS else any(f)) for f in FLAGS]
        for name in (*DECODERS, 'any_detector', 'any_raw_logical')}
    outputs, effect_rows = {}, {}
    for label, lost in {'joint_flag': {(2, 0, 2, 0): p},
                        'exclusive_flags': {(2, 0, 0, 0): p/2, (0, 0, 2, 0): p/2}}.items():
        # Both toy representations have the same raw computational map and
        # differ only on the leak output of the |0000> column.
        port = bare.copy()
        port[0, 0] = np.sqrt(1 - p)
        for address, weight in lost.items():
            port[np.ravel_multi_index(address, (levels,)*4), 0] = np.sqrt(weight)
        choi, _ = channels(port, levels)
        effects = sector_input_effects(choi)
        states = {'full': apply_channels(choi, rho), 'no_parasitic': ideal}
        outputs[label] = [score_preparations(key, ideal, states, events) for key in CONTEXTS]
        effect_rows[label] = [float(np.trace(e @ rho).real) for e in effects]
        require(max(abs(a-b) for a,b in zip(effect_rows[label], outputs[label][0]['sector_masses']['full'])) < EXACT,
                'Toy sector input effects disagree with state probabilities')
    contrast = {d: contrast_diagnostic({label: rows[0]['events'][d]['full_minus_matched']
                                        for label, rows in outputs.items()}) for d in DECODERS}
    require(all(v['sign_reversal'] for v in contrast.values()), 'Toy representation sign reversal failed')
    return diagnostic_report(EvidenceKind.SYNTHETIC,
        dict(contexts=outputs, sector_input_effect_expectations=effect_rows, contrast=contrast,
             computational_survival=1-p, coverage=coverage(),
             scope='Analytic toy endpoints and toy effects; context labels exercise the grid, not the frozen decoder physics'))
