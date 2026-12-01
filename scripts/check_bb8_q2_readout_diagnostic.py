#!/usr/bin/env python3
"""Score a bounded off-anchor readout sensitivity check on the Q2 diagnostic endpoints."""

from dataclasses import asdict
import json
from pathlib import Path
import resource
import signal
import time

from score_bb8_q2_split_diagnostic import OUT, ROLE, ROOT, inputs, reference
import numpy as np
from qldpc_study.geometry_risk_exact import circuit, decoder_tables, exact_context, rate, rate_row
from qldpc_study.geometry_risk_physics import frame_from_waveform, make_model, process_states
from qldpc_study.geometry_risk_pipeline import ARMS, CONTEXTS, DECODERS, EXACT, ROLES, checked, immutable_json, load, require
from qldpc_study.leakage_observables import archived_live_phases, bare_instrument, matched_pair_reduction
from qldpc_study.leakage_risk_integration import prepared_matched_states
from qldpc_study.window_interface import FLAGS


def rotate(blocks, phase):
    return [d[:, None] * block * d.conj()[None, :] for d, block in zip(phase, blocks, strict=True)]


def run():
    primary = checked(OUT / 'single-role-exact-risk-80-100-120.json',
                      '241cb16b559d5ebc1f974929a2d8a06352777e661b61e3e5b1f0d676a515dbb3')
    baseline = load(primary)
    h, cases, refs, decoders, context_sources = inputs()
    require({str(d): ref for d, ref in refs.items()} == baseline['endpoints'], 'Endpoint lineage changed')
    return evaluate_readouts(primary,baseline,h,cases,refs,decoders,context_sources)


def evaluate_readouts(primary,baseline,h,cases,refs,decoders,context_sources):
    """Score only the supplied same-role endpoints, retaining the original three instruments."""
    circuits = {b: circuit(ROOT, b) for b in ('x', 'z')}
    tables = {b: decoder_tables(c, decoders[b])[:2] for b, c in circuits.items()}
    levels = ROLES[ROLE][0]
    frozen, _ = h.waveform()
    frame = asdict(frame_from_waveform(frozen, make_model(h.C, levels)))
    frame.pop('waveform_sha256')
    phase = archived_live_phases(**frame)
    stress = [np.ones(2**(4-sum(f)), complex) if f[0] else np.repeat([1, 1j], 2**(3-sum(f))) for f in FLAGS]

    bare, bare_checks = {}, {}
    for d, source in refs.items():
        for arm, record in source.items():
            endpoint = record if d == 100 else record['endpoint']
            with np.load(checked(ROOT / endpoint['path'], endpoint['sha256']), allow_pickle=False) as data:
                _, bare[d, arm], bare_checks[f'{d}/{arm}'] = bare_instrument(data['states'], levels, output_phases_rad=phase)

    rows = {d: [] for d in cases}
    cached, errors = {}, dict(dressed_replay=0., matched_marginals=0., passive_corotation=0., phase_sector_mass=0.)
    old = {(int(d), r['basis'], r['bridge'], r['leaked_one'], r['decoder']): r for d, v in baseline['rates'].items() for r in v}
    for ctx in CONTEXTS:
        basis, response, leaked_one = ctx
        table, reached = tables[basis]
        prep, ideal, effects = exact_context(circuits[basis], response, leaked_one, table, reached, *context_sources[ctx][:2])
        for d, case in cases.items():
            key = d, basis
            if key not in cached:
                variants = {v: {'ideal': ideal} for v in ('dressed', 'occupation_framed', 'occupation_active_phase_probe')}
                for arm in ARMS:
                    port, blocks, _, _ = case[arm, ROLE]
                    dressed, _ = process_states(port, blocks, levels, prep)
                    (bare_state, bare_match), check = matched_pair_reduction(bare[d, arm], prep)
                    stressed_state = rotate(bare_state, stress)
                    stressed_match, stress_error = prepared_matched_states(stressed_state)
                    errors['matched_marginals'] = max(errors['matched_marginals'], check['marginal_error'], stress_error)
                    for first, second in ((bare_state, stressed_state), (bare_match, stressed_match)):
                        errors['phase_sector_mass'] = max(errors['phase_sector_mass'],
                                                         max(float(abs(np.trace(a)-np.trace(b))) for a,b in zip(first,second,strict=True)))
                    for v, (full, matched) in zip(variants, (dressed, (bare_state, bare_match), (stressed_state, stressed_match)), strict=True):
                        variants[v].update({arm: full, 'independent_'+arm: matched})
                cached[key] = variants
            variants = cached[key]
            for dec in DECODERS:
                result = {v: rate_row(ctx, dec, states, effects) for v, states in variants.items()}
                for arm in ARMS:
                    for label in (arm, 'independent_'+arm):
                        errors['dressed_replay'] = max(errors['dressed_replay'], abs(result['dressed'][label]-old[d,*ctx,dec][label]))
                        passive = rate(variants['occupation_active_phase_probe'][label], rotate(effects[dec], stress))
                        errors['passive_corotation'] = max(errors['passive_corotation'], abs(passive-result['occupation_framed'][label]))
                rows[d].append(result)
    require(max(errors.values()) < EXACT, f'Representation checks failed: {errors}')
    return dict(kind='bb8-q2-single-role-readout-sensitivity-v1', disposition='DIAGNOSTIC_ONLY',
                active_probe_angle='plus pi/2 on live X0 with effect fixed', role=ROLE,
                original_rates=reference(primary), source=reference(Path(__file__).resolve()),
                endpoints=refs, occupation_checks=bare_checks, errors=errors, rates=rows, admitted_tested_spacings_um=[],
                safe_spacing_um=None, distance_factor_two_threshold_um=None, new_dynamics_jobs=0, new_sampling_shots=0)


if __name__ == '__main__':
    cap = 4*1024**3
    _, hard = resource.getrlimit(resource.RLIMIT_AS)
    cap = min(cap, hard) if hard >= 0 else cap
    resource.setrlimit(resource.RLIMIT_AS, (cap, cap))

    def deadline(*_):
        raise TimeoutError('Readout diagnostic exceeded 180 s')

    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(180)
    start = time.monotonic()
    result = run()
    out = OUT / 'single-role-readout-sensitivity-80-100-120.json'
    immutable_json(out, result)
    print(json.dumps(dict(result=reference(out), wall_seconds=time.monotonic()-start, checks=result['errors']), indent=2))
