"""Score fixed, one-at-a-time delivery errors on the frozen two-CNOT screens."""
import csv
import gc
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
from copy import deepcopy

ROOT = Path(__file__).resolve().parents[3]
HERE = ROOT / 'experiments/leakage_retune'
OUT = ROOT / 'results/leakage_retune/sensitivity'
START = time.monotonic()
if os.sched_getaffinity(0) != {8} or not 0 < resource.getrlimit(resource.RLIMIT_AS)[1] <= 2**31:
    raise SystemExit('Use the taskset/prlimit invocation in README.md.')
signal.alarm(1500)
for name in ('OPENBLAS', 'OMP', 'MKL', 'NUMEXPR', 'BLIS'):
    os.environ[name + '_NUM_THREADS'] = '1'
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))

import scipy
from experiments.leakage_retune.final_grid import PINS
from experiments.leakage_retune.modulation.model import (
    FIELD, KEYS, LIMIT, Modulated, digest, load, metrics, np, validate,
)

# These are absolute increments to the two base amplitudes (Phi0) and a
# common gain on all eight IQ scales, respectively. No simultaneous errors.
CASES = [('zero', 0., 1.), ('flux_minus', -.0001, 1.), ('flux_plus', .0001, 1.),
         ('iq_minus', 0., .999), ('iq_plus', 0., 1.001)]
SETTINGS = dict(ramp_steps=256, iq_dt=.25, knots=41, local_levels=9, exact=True)
COARSE, FINE = 16, 32  # midpoint exponentials per anchor interval


def perturbed(w, offset, gain):
    test = deepcopy(w)
    for p in test['flux']:
        p['amplitude'] += offset
    for p in test['microwave']:
        p['scale'] *= gain
    # Validates outer clock, flux shapes/anchor bounds, and IQ bounds.
    validate(test)
    return test


def nominal_archive(rec, model):
    """Use a matching exact-spectral zero row rather than rescoring it."""
    d = ROOT / rec['convergence_source']
    rows = {rec['screen_substeps_per_interval']: rec['fine_screen_metrics']}
    if d.is_dir():
        assert digest(d / 'convergence.json') == rec['convergence_sha256']
        assert load(d / 'input.json') == {'gap_um': rec['gap_um'], 'waveform': rec['waveform']}
        spec = load(d / 'method.json')['model']
        assert all(spec[k] == v for k, v in model.spec.items() if k not in ('substeps', 'exact_exp'))
        rows.update({r['substeps']: r['metrics'] for r in load(d / 'convergence.json') if r['exact_spectral']})
    return rows


def checks(m):
    if not all(np.isfinite(list(m.values()))) or m['isometry_defect'] >= 1e-9:
        raise ArithmeticError(f'invalid endpoint: {m}')
    return (m['average_target_overlap'] >= .99, m['average_final_leakage'] <= .001,
            m['worst_final_leakage'] <= .001)


def one_gap(gap):
    name, pin = PINS[gap]
    path = HERE / 'modulation/pilots' / (name + '.json')
    assert digest(path) == pin
    rec = load(path)
    w = rec['waveform']
    assert (rec['gap_um'], w['start_ns'], w['end_ns'], w['physical_duration_ns']) == (
        gap, 540, 2571.735662024877, 2031.735662024877)
    assert len(w['flux']) == 2 and len(w['microwave']) == 8
    model = Modulated(gap, substeps=FINE, **SETTINGS)
    assert model.m.dim == 210
    archived = nominal_archive(rec, model)
    rows = []
    for case, offset, gain in CASES:
        test = perturbed(w, offset, gain)
        scores = []
        for sub in (COARSE, FINE):
            if case == 'zero' and sub in archived:
                scores.append(archived[sub])
            else:
                model.sub = sub
                W, M, *_ = model.endpoint(test, direct=range(8))
                assert W.shape == (210, 16) and M.shape == (16, 16)
                scores.append(metrics(W, M))
        coarse, fine = scores
        flags = checks(fine)
        row = dict(gap_um=gap, case=case, base_delta_Phi0=offset, iq_gain=gain,
                   fine_source='archived_zero' if case == 'zero' and FINE in archived else 'new',
                   **fine, pass_overlap=flags[0], pass_mean=flags[1], pass_worst=flags[2],
                   pass_all=all(flags), flags_stable_vs_16=(flags == checks(coarse)))
        for k in KEYS:
            row[k + '_32_minus_16'] = fine[k] - coarse[k]
        rows.append(row)
        print(gap, case, *(fine[k] for k in KEYS), flags, flush=True)
    nonzero = sum(r['pass_all'] for r in rows if r['case'] != 'zero')
    total = sum(r['pass_all'] for r in rows)
    summary = dict(gap_um=gap, nonzero_pass=nonzero, nonzero_n=4, nonzero_fraction=nonzero / 4,
                   incl_zero_pass=total, incl_zero_n=5, incl_zero_fraction=total / 5)
    provenance = dict(candidate=str(path.relative_to(ROOT)), sha256=pin, model=model.spec,
                      peak_abs_anchor_Phi0=max(abs(c) for p in w['flux'] for c in p[FIELD]),
                      nominal_archive=rec['convergence_source'], nominal_archive_sha256=rec['convergence_sha256'],
                      zero_substeps_reused=sorted({COARSE, FINE}.intersection(archived)))
    return rows, summary, provenance


def write_csv(name, rows):
    with (OUT / name).open('x', newline='') as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    if any((OUT / n).exists() for n in ('panel.csv', 'summary.csv', 'run.json')):
        raise SystemExit('Panel outputs already exist; preserve or move them before rerunning.')
    rows, summaries, sources = [], [], {}
    for gap in PINS:
        batch, summary, source = one_gap(gap)
        rows.extend(batch)
        summaries.append(summary)
        sources[gap] = source
        gc.collect()  # release model-owned caches before constructing the next geometry
    assert any(1.001 * s['peak_abs_anchor_Phi0'] > LIMIT for s in sources.values())
    write_csv('panel.csv', rows)
    write_csv('summary.csv', summaries)
    with (OUT / 'run.json').open('x') as f:
        json.dump(dict(gaps=sources, hold_substeps=[COARSE, FINE], python=sys.version, numpy=np.__version__,
                       scipy=scipy.__version__, script_sha256=digest(Path(__file__)), cpu=8,
                       address_space_limit_bytes=resource.getrlimit(resource.RLIMIT_AS)[0],
                       elapsed_s=time.monotonic()-START, peak_rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
                  f, indent=2, allow_nan=False)
        f.write('\n')


if __name__ == '__main__':
    main()
