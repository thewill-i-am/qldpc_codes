#!/usr/bin/env python3
"""Bounded BB8 transport probes; never execute a complete motif."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import socket
from statistics import median
import sys
from time import perf_counter, process_time

ROOT = Path(__file__).resolve().parents[1]
PRE = Path('docs/experiments/BB8_2026-11-24_pre-em-campaign')
FOLLOWUP = PRE / 'em_sensitivity/h12_full_h_followup/registration.json'
SETTINGS = Path('configs/e5_stationary_acceleration.json')
WINDOW_NS = .125
THREAD_VARS = ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
               'BLIS_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def load(path, expected=None):
    path = ROOT / path
    raw = path.read_bytes()
    if expected is not None and hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f'Input hash mismatch: {path}')
    return json.loads(raw)


def bounded():
    for key in THREAD_VARS:
        os.environ[key] = '1'
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    cap = min(v for v in (2**31, soft, hard) if v != resource.RLIM_INFINITY)
    resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.alarm(90)
    return cap


def timed(fn):
    start = perf_counter()
    result = fn()
    return result, perf_counter() - start


def compare_timings(left, right, repeat, calls=1):
    """Alternating order, with median and all observed times in seconds/call."""
    samples = [[], []]
    last = [None, None]
    functions = (left, right)
    for i in range(repeat):
        for j in ((0, 1) if i % 2 == 0 else (1, 0)):
            start = perf_counter()
            for _ in range(calls):
                last[j] = functions[j]()
            samples[j].append((perf_counter() - start) / calls)
    a, b = map(median, samples)
    return last, dict(baseline_seconds=samples[0], comparison_seconds=samples[1],
                      baseline_median_seconds=a, comparison_median_seconds=b, baseline_over_comparison=a / b)


def physics(matrix, arm, role, split_only=False):
    from dataclasses import replace
    import numpy as np
    from qldpc_study.fused_charge_propagation import FusedChargeSplit
    from qldpc_study.geometry_risk_physics import embedding, make_model, wave_context
    from qldpc_study.geometry_risk_pipeline import EXACT, GUARD, ROLES, require
    from qldpc_study.stationary_propagation import SegmentContext, StationaryPropagator

    manifest = load(PRE / 'EXPORT_MANIFEST.json')
    reg = load(FOLLOWUP, manifest['files'][str(FOLLOWUP)])
    h2_path, h12_path = reg['h2_canonical'], reg['h12_result']
    h2 = load(h2_path, reg['hashes'][h2_path])['C_F']
    used_matrix = h2_path if matrix == 'h2' else h12_path
    C = h2 if matrix == 'h2' else load(h12_path, reg['hashes'][h12_path])['matrix']['C_F']
    settings = load(SETTINGS, reg['hashes'][str(SETTINGS)])
    frozen = reg['controls']
    levels, dt = ROLES[role]

    def models():
        full = make_model(C, levels)
        used = full if arm == 'full' else make_model(C, levels, arm)
        anchor = full if matrix == 'h2' else make_model(h2, levels)
        return full, used, anchor

    (full, system, anchor), model_seconds = timed(models)
    (V, embed_report), embedding_seconds = timed(lambda: embedding(full, anchor))
    wave = wave_context(frozen, system, anchor)
    stationary = StationaryPropagator(system, settings)
    bounds = wave.boundaries()
    horizon = dict(microwave_steps=0, ramp_steps=0, constant_fallback_steps=0,
                   constant_intervals=0)
    constant_keys = set()
    for low, high in zip(bounds, bounds[1:]):
        flux = stationary.constant_flux(wave, low, high)
        count = max(1, math.ceil((high - low) / dt))
        if flux is not None:
            horizon['constant_fallback_steps'] += count
            horizon['constant_intervals'] += 1
            constant_keys.add(tuple(float(x) for x in flux))
        elif any(low < p.start_ns + p.duration_ns - 1e-9 and high > p.start_ns + 1e-9 for p in wave.microwave):
            horizon['microwave_steps'] += count
        else:
            horizon['ramp_steps'] += count

    def window(low):
        high = low + WINDOW_NS
        require(any(a < low < high < b for a, b in zip(bounds, bounds[1:])), 'Window overlaps a knot')
        offsets = sum((np.asarray(angles) for t, angles in wave.frames if t <= low), start=np.zeros(4))
        pulses = [replace(p, phase_offset=p.phase_offset - offsets[p.node]) for p in wave.microwave]
        return SegmentContext(low, high, wave.flux, pulses, [])

    def probe(context):
        samples = []
        defects = []
        for _ in range(3):
            result, elapsed = timed(lambda: FusedChargeSplit(system).evolve(context, dt, embedding=V))
            samples.append(elapsed)
            defects.append(result['propagated_isometry_defect'])
        count = result['steps']
        require(max(defects) < GUARD and np.isfinite(result['final_states']).all(), 'Short split probe failed')
        return dict(start_ns=context.start_ns, duration_ns=WINDOW_NS, steps=count, samples_seconds=samples,
                    median_seconds_per_step=median(samples) / count, maximum_input_gram_change=max(defects)), result

    p, f = wave.microwave[0], wave.flux[0]
    microwave = window(p.start_ns + p.duration_ns / 2 - WINDOW_NS / 2)
    ramp = window(f.start_ns + f.ramp_ns / 2 - WINDOW_NS / 2)
    mw_report, _ = probe(microwave)
    ramp_report, ramp_result = probe(ramp)
    # Distinct 16-column inputs at a common clock. The ramp output is a
    # nontrivial test input, not the physical state at this microwave window.
    alt = ramp_result['final_states']

    def repeated():
        worker = FusedChargeSplit(system)
        return tuple(worker.evolve(microwave, dt, embedding=x)['final_states'] for x in (V, alt))

    def batched():
        joined = np.concatenate((V, alt), axis=1)
        result = FusedChargeSplit(system).evolve(microwave, dt, embedding=joined)
        return np.split(result['final_states'], 2, axis=1), result['propagated_isometry_defect']

    (reference, (batch, gram_change)), batch_report = compare_timings(repeated, batched, repeat=3)
    state_error = max(float(np.linalg.norm(x - y, 2)) for x, y in zip(reference, batch))
    iso = max(float(np.linalg.norm(x.conj().T @ x - np.eye(16), 2)) for x in (*reference, *batch))
    require(state_error < EXACT and max(iso, gram_change) < GUARD, 'Batched split numerical check failed')
    batch_report.update(maximum_state_error_2=state_error, maximum_per_input_isometry_defect_2=iso,
                        combined_input_gram_change_2=gram_change)

    low = f.start_ns + f.ramp_ns
    flux = stationary.constant_flux(wave, low, low + f.hold_ns)
    require(flux is not None, 'First plateau is not stationary')
    constant = None
    if not split_only:
        prefix = settings['eigenvector_prefixes'][0]
        built, cold = timed(lambda: stationary.eigensystem(flux, prefix))
        vals, Q, residual, orthogonality, _ = built
        require(len(vals) == prefix and max(residual, orthogonality) < GUARD, 'Stationary probe failed')
        start = perf_counter()
        for _ in range(100):
            require(stationary.eigensystem(flux, prefix) is built, 'No exact spectrum cache hit')
        hit = (perf_counter() - start) / 100
        constant = dict(start_ns=low, duration_ns=f.hold_ns, prefix=prefix, cold_seconds=cold,
                        cache_hit_mean_seconds=hit, eigensolver_residual_Frobenius_GHz=residual,
                        orthogonality_Frobenius=orthogonality, cached_arrays_bytes=Q.nbytes + vals.nbytes)
    H = system.sparse_hamiltonian(flux)
    horizon.update(unique_constant_flux_keys=len(constant_keys),
                   split_only_component_seconds=sum(horizon[k + '_steps'] * r['median_seconds_per_step']
                                                    for k, r in [('microwave', mw_report), ('ramp', ramp_report)]),
                   possible_cached_real_spectra_bytes=len(constant_keys) * (system.dimension + 1) * 8
                   * sum(settings['eigenvector_prefixes']))
    return dict(matrix=matrix, arm=arm, role=role, levels=levels, dt_ns=dt, D=system.dimension,
                model_seconds=model_seconds, shared_dressed_embedding_seconds=embedding_seconds,
                embedding_eigensolver_residual_GHz=embed_report['eigensolver_residual_GHz'],
                minimum_bare_assignment_weight=embed_report['minimum_bare_weight'],
                microwave=mw_report, ramp=ramp_report, same_window_batch=batch_report,
                constant_prefix_probe=constant, horizon=horizon, one_state_bundle_bytes=V.nbytes,
                two_bundles_bytes=V.nbytes * 2, dense_real_H_bytes=system.dimension**2 * 8,
                plateau_H_nnz=H.nnz, plateau_H_csr_bytes=H.data.nbytes + H.indices.nbytes + H.indptr.nbytes,
                sources={path: reg['hashes'][path] for path in (h2_path, used_matrix, str(SETTINGS))}
                | {str(FOLLOWUP): manifest['files'][str(FOLLOWUP)]})


def exact():
    import numpy as np
    from qldpc_study.bb8_transport_performance_exact import PreparedBB8TransportEffects
    from qldpc_study.geometry_risk_archive import History, restore_endpoints
    from qldpc_study.geometry_risk_exact import circuit, decoder_tables, exact_context, joint_rate, rate
    from qldpc_study.geometry_risk_physics import process_states
    from qldpc_study.geometry_risk_pipeline import ARMS, DECODERS, EXACT, RATE_ARMS, ROLES, require

    start = perf_counter()
    history = History(ROOT)
    frozen, _ = history.waveform()
    decoder_paths = history.decoder_sources()
    contexts = history.context_sources(joint=True)
    nominal = {key: row for key, row in history.nominal_sources().items() if key[1] == 'reference'}
    endpoints = restore_endpoints({key: data[0] for key, data in nominal.items()}, frozen, history.C,
                                  archive_rows={key: data[2] for key, data in nominal.items()})
    source_resolution_seconds = perf_counter() - start
    rows = []
    for key in [('x', 'dark', 0.), ('z', 'randomize', .5)]:
        c = circuit(ROOT, key[0])
        tables, reachable, _ = decoder_tables(c, decoder_paths[key[0]])
        kfile, efile, jfile = contexts[key]
        (sigma, ideal, effects), context_seconds = timed(lambda: exact_context(c, *key[1:], tables, reachable, kfile, efile))
        states = {'ideal': ideal}
        for arm in ARMS:
            port, blocks, _, _ = endpoints[arm, 'reference']
            (states[arm], states[f'independent_{arm}']), _ = process_states(port, blocks, ROLES['reference'][0], sigma)
        bundles = tuple(states[arm] for arm in RATE_ARMS)
        prepared, prepare_seconds = timed(lambda: PreparedBB8TransportEffects(effects))

        def baseline():
            return np.array([[rate(rho, effects[d]) for d in DECODERS] for rho in bundles])

        (slow, fast), perf = compare_timings(baseline, lambda: prepared.rates(bundles), repeat=10, calls=30)
        discrepancy = float(np.max(np.abs(slow - fast)))
        joint_discrepancy = 0.
        with np.load(jfile, allow_pickle=False) as data:
            for i, arm in enumerate(RATE_ARMS):
                if arm != 'ideal':
                    for j, d in enumerate(DECODERS):
                        expected = joint_rate(data['joint_' + arm], tables[d], reachable)
                        joint_discrepancy = max(joint_discrepancy, abs(expected - fast[i, j]))
        require(max(discrepancy, joint_discrepancy) < EXACT, 'Exact rate benchmark disagrees with independent check')
        perf.update(context=list(key), context_validation_seconds=context_seconds, preparation_seconds=prepare_seconds,
                    baseline_maximum_error=discrepancy, archived_joint_maximum_error=joint_discrepancy,
                    rates={arm: dict(zip(DECODERS, row.tolist())) for arm, row in zip(RATE_ARMS, fast)},
                    source_paths=[str(p.relative_to(ROOT)) for p in (kfile, efile, jfile)])
        rows.append(perf)
    return dict(source_resolution_seconds=source_resolution_seconds, contexts=rows, sources=history.inputs)


def main():
    start, cpu = perf_counter(), process_time()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='Write a new JSON record (fails if it already exists)')
    sub = parser.add_subparsers(dest='probe', required=True)
    p = sub.add_parser('physics', help='Measure a single matrix/arm/role')
    p.add_argument('--matrix', choices=('h2', 'h12'), required=True)
    p.add_argument('--arm', choices=('full', 'no_parasitic'), required=True)
    p.add_argument('--role', choices=('reference', 'time', 'basis'), required=True)
    p.add_argument('--split-only', action='store_true', help='Omit stationary eigensolve; still profile dressed embedding and split')
    sub.add_parser('exact', help='Benchmark archived nominal exact rate contractions')
    args = parser.parse_args()
    cap = bounded()
    sys.path.insert(0, str(ROOT / 'src'))
    import numpy as np
    import scipy

    files = [Path(__file__).resolve(), *(ROOT / 'src/qldpc_study' / (name + '.py') for name in (
        'bb8_transport_performance_exact', 'geometry_risk_physics', 'geometry_risk_pipeline',
        'geometry_risk_archive', 'geometry_risk_exact', 'window_interface', 'window_codec_stable',
        'fused_charge_propagation', 'validated_propagation', 'hamiltonian', 'pulse_calibration', 'stationary_propagation'))]
    result = physics(args.matrix, args.arm, args.role, args.split_only) if args.probe == 'physics' else exact()
    status = Path('/proc/self/status').read_text().splitlines()
    threads = int(next(line.split()[1] for line in status if line.startswith('Threads:')))
    if threads != 1:
        raise RuntimeError(f'Unexpected process thread count: {threads}')
    report = dict(schema_version=1, probe=args.probe, status='PASS', scope='BOUNDED_MICROBENCHMARK',
                  recorded_at_utc=datetime.now(timezone.utc).isoformat(), command=sys.argv,
                  hostname=socket.gethostname(), python=sys.version, executable=sys.executable,
                  python_sha256=sha(Path(sys.executable)), numpy=np.__version__, scipy=scipy.__version__,
                  code_sha256={str(path.relative_to(ROOT)): sha(path) for path in files},
                  address_space_cap_bytes=cap, deadline_seconds=90, thread_environment={key: '1' for key in THREAD_VARS},
                  observed_threads_at_readout=threads, peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  wall_seconds=perf_counter() - start, cpu_seconds=process_time() - cpu,
                  new_full_motifs=0, new_EM_jobs=0, new_shots=0, **result)
    text = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + '\n'
    if args.output:
        with args.output.open('x') as stream:
            stream.write(text)
        print(f'{args.probe}: PASS ({report["wall_seconds"]:.2f} s, {report["peak_RSS_KiB"]} KiB peak RSS) -> {args.output}')
    else:
        sys.stdout.write(text)
    signal.alarm(0)


if __name__ == '__main__':
    main()
