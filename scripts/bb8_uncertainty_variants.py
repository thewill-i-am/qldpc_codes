#!/usr/bin/env python3
"""Read the compact Agent 3 nominal comparison into the signed family ledger."""

import argparse
import csv
import os
from pathlib import Path
import signal
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS', 'BLIS_NUM_THREADS'):
    os.environ[name] = '1'

from qldpc_study.geometry_risk_pipeline import RATE_ARMS, checked, immutable_json, load, require
from qldpc_study.leakage_uncertainty import build_ledger

CAMPAIGN = ROOT / 'docs/experiments/BB8_2026-11-24_leakage-transport'
NOMINAL = 'uncertainty/nominal_ledger.json'
NOMINAL_SHA = '23990a68b6335852711eb778a85fde0b904d9207188e7dbef5e0f9932d14133e'
BARE = 'observables/nominal_reference_rates.csv'
BARE_SHA = 'b0e833f38bb3672f8503740be41e847dc41d220d6b2cadffa3d8ee0f303a8bf8'
AXES = ('basis', 'bridge', 'leaked_one', 'decoder')
COMPACT_GUARD = 1e-12


def analyze():
    nominal = load(checked(CAMPAIGN / NOMINAL, NOMINAL_SHA))['ledger']
    ref = [{**{k: r[k] for k in AXES}, **r['reference_rates']} for r in nominal['rows']]
    index = {tuple(r[k] for k in AXES): r for r in ref}
    bare = []
    with checked(CAMPAIGN / BARE, BARE_SHA).open(newline='') as stream:
        reader = csv.DictReader(stream)
        expect = (*AXES, *(f'{label}_{arm}' for label in ('dressed', 'bare') for arm in RATE_ARMS if arm != 'ideal'))
        require(reader.fieldnames == list(expect), 'Unexpected Agent 3 rate schema')
        for r in reader:
            keys = {k: float(r[k]) if k == 'leaked_one' else r[k] for k in AXES}
            a = index.pop(tuple(keys.values()), None)
            require(a is not None and all(abs(float(r[f'dressed_{arm}']) - a[arm]) <= COMPACT_GUARD
                    for arm in RATE_ARMS if arm != 'ideal'), 'Compact dressed rates do not replay the independent archive ledger')
            rates = {arm: float(r[f'bare_{arm}']) for arm in RATE_ARMS if arm != 'ideal'}
            bare.append(dict(**keys, **rates, ideal=a['ideal']))
    require(not index, 'Incomplete compact bare reference grid')
    out = build_ledger(dict(reference=ref), spacing_um=100, anchor_errors=nominal['anchor']['errors'],
                       required_conventions=('anchored_completion', 'independent_local_observables'),
                       conventions={'independent_local_observables': bare},
                       qualified_conventions=('independent_local_observables',))
    rows = [{**{k: r[k] for k in AXES}, **r['convention']} for r in out['rows']]
    return dict(scope='PARTIAL_NOMINAL_REFERENCE_REPRESENTATION_COMPARISON',
                inputs_sha256={NOMINAL: NOMINAL_SHA, BARE: BARE_SHA}, rows=rows,
                anchor=out['anchor'], required_conventions=out['required_conventions'],
                required_em=out['required_em'], representation_cq_bound=None,
                arithmetic='OBSERVED_HULLS_OF_ARCHIVE_AND_ROUNDED_COMPACT_RATES',
                predecessor_ledger_retains_numerical_roles=True,
                spacing_admitted=False, new_dynamics_jobs=0, new_EM_jobs=0, new_sampling_shots=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    signal.alarm(10)
    immutable_json(args.output, analyze())
    signal.alarm(0)


if __name__ == '__main__':
    main()
