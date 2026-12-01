#!/usr/bin/env python3
"""Exact BB8 Q2 sector accounting and ideal flag-selective zero reset at 120 µm."""
import argparse
import csv
import hashlib
import itertools
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
DEFAULT = ROOT / 'docs/experiments/E9L_2026-11-30_leakage-reset'
REPORT = ROOT / 'Final_Report_Q2_rates.csv'
FLAGS = tuple(itertools.product((0, 1), repeat=4))  # [X0,D4,X1,D5], live axes in this order
GAPS = (120, 80, 100)
BASES = ('x', 'z')
PACK = 'sector_states_effects.npz'
MANIFEST = 'inputs.json'
ATOL = 1e-10


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def close(a, b, tol=ATOL):
    np.testing.assert_allclose(a, b, rtol=0, atol=tol)


def q2_rates():
    with REPORT.open(newline='') as f:
        rows = [r for r in csv.DictReader(f) if (r['role'], r['leaked_gate_rule'],
                float(r['prob_one_if_leaked']), r['decoder']) == ('reference', 'dark', .5, 'BP_OSD')]
    assert len(rows) == 6 and all((int(r['levels_per_transmon']), float(r['time_step_ns'])) == (9,.00625) for r in rows)
    return {(int(r['gap_um']), r['memory_basis']): float(r['p_full']) for r in rows}


def insert_zeros(rho, flags):
    """Isometry on the live density block; insert |0> on each flagged axis in situ."""
    # Binary computational output labels, not the ternary flag-port labels.
    idx = [i for i, bits in enumerate(FLAGS) if not any(f and v for f,v in zip(flags,bits))]
    assert rho.shape == (len(idx), len(idx))
    recovered = np.zeros((16,16), dtype=complex)
    recovered[np.ix_(idx,idx)] = rho
    # Trace out reset qubits and check all live coherences, even for nonadjacent sites.
    reduced = recovered.reshape((2,)*8)
    n = 4
    for axis in reversed(range(4)):
        if flags[axis]:
            reduced = np.trace(reduced, axis1=axis, axis2=axis+n)
            n -= 1
    close(reduced.reshape(rho.shape), rho)
    return recovered


def rebuild(directory):
    from qldpc_study.geometry_risk_archive import History, restore_endpoints
    from qldpc_study.geometry_risk_pipeline import checked, load, read_checkpoint, signature
    from qldpc_study.geometry_risk_exact import circuit, decoder_tables, exact_context, joint_rate
    from qldpc_study.geometry_risk_physics import process_states
    from qldpc_study.window_context import SUPPORT, SectorContext
    from qldpc_study.window_interface import FLAGS as archived_flags
    from qldpc_study.e7_sampler import compile_sector, exact_distribution, noise_characteristic

    assert FLAGS == archived_flags and SUPPORT == (8,4,9,5)
    h = History(ROOT)
    frozen, _ = h.waveform()
    decoders, contexts = h.decoder_sources(), h.context_sources()
    key = ('full','reference')
    nominal, _, row = h.nominal_sources()[key]
    endpoint_paths = {100: nominal}
    # Nonnominal checkpoints use the pinned reference endpoints from the three-role release.
    published = ROOT / 'docs/experiments/E9S_2026-11-29_q2-intake/lecture-data'
    qroot = ROOT / 'results/bb8_q2_fixed_395d887'
    pin = {80:'bf032ed183d691830af2e9eab9f1e1077a0d9f8d51678dd583592eeed8088c98',
           120:'05983e01b61bb706edf48626b8fc25e639af99c0e480bc31da8feb0259a9ebc9'}
    sources = [REPORT, nominal, h.ml/'selected_reference.json']
    for d in (80,120):
        grid_file = checked(published/f'd{d}-three-role-exact-diagnostic.json', pin[d])
        grid = load(grid_file)
        run = qroot / f'd{d}-full-reference-split-screen'
        cp = checked(run/'checkpoint.json', grid['endpoint_checkpoints']['full/reference'])
        plan = load(run/'attempt-01/plan.json')
        assert (plan['arm'],plan['role']) == key and grid['spacing_um'] == d
        rec = read_checkpoint(run, plan)
        assert rec['waveform_sha256'] == signature(frozen)
        endpoint_paths[d] = run/rec['endpoint']
        sources.extend((grid_file, cp, endpoint_paths[d]))

    arrays, independent = {}, {}
    prepared = {}
    for b in BASES:
        c = circuit(ROOT,b)
        table, reachable, _ = decoder_tables(c, decoders[b])
        ctx = b,'dark',.5
        kernel_path, eff_path = contexts[ctx]
        prep, _, effects = exact_context(c,*ctx[1:],table,reachable,kernel_path,eff_path)
        for i, E in enumerate(effects['BP_OSD']):
            arrays[f'E_{b}_{i}'] = E
        sources.extend((kernel_path,eff_path,decoders[b]))
        prepared[b] = prep, c, table['BP_OSD'], reachable
    for d in GAPS:
        port, blocks, _, M = restore_endpoints({key:endpoint_paths[d]}, frozen, h.C,
                archive_rows={key:row} if d==100 else None)[key]
        for b,(prep,c,lookup,reachable) in prepared.items():
            (full,_), _checks = process_states(port, blocks, 9, prep)
            # Sector zero must coincide with the propagated computational return block.
            close(full[0], M @ np.kron(*prep) @ M.conj().T)
            for i,rho in enumerate(full):
                arrays[f'rho_{d}_{b}_{i}'] = rho
            if d==120:
                # Independent readback of the reset: compile the *unflagged* suffix and
                # score its full joint distribution on the archived detector-only table.
                repaired = sum(insert_zeros(r,f) for r,f in zip(full,FLAGS,strict=True))
                kernel = compile_sector(SectorContext(c,FLAGS[0],'dark',.5))
                chi = noise_characteristic(kernel,kernel['converter_masks'])
                joint = exact_distribution(kernel,repaired/np.trace(repaired).real,chi)
                independent[b] = joint_rate(joint,lookup,reachable)
    np.savez_compressed(directory/PACK,**arrays)
    manifest = {'flags_in_order':FLAGS, 'wire_order':['X0','D4','X1','D5'],
                'arm':'full','decoder':'BP_OSD','bridge':'dark','leaked_one':.5,
                'role':'reference','levels':9,'charge_cutoff':22,'time_step_ns':.00625,
                'waveform_sha256':signature(frozen),'pack_sha256':sha(directory/PACK),
                'reset_120_direct_joint_probability':independent,
                'sources':{p.relative_to(ROOT).as_posix():sha(p) for p in sorted(set(sources))},
                'new_propagations':0, 'new_sampling_shots':0}
    (directory/MANIFEST).write_text(json.dumps(manifest,indent=2)+'\n')


def csv_out(path, rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n'); w.writeheader(); w.writerows(rows)


def analyze(directory):
    manifest=json.loads((directory/MANIFEST).read_text())
    assert sha(directory/PACK)==manifest['pack_sha256'] and sha(REPORT)==manifest['sources'][REPORT.name]
    assert tuple(map(tuple,manifest['flags_in_order']))==FLAGS
    expected=q2_rates(); sectors=[]; summary=[]
    with np.load(directory/PACK, allow_pickle=False) as data:
        for d,b in itertools.product(GAPS,BASES):
            states=[data[f'rho_{d}_{b}_{i}'] for i in range(16)]
            effects=[data[f'E_{b}_{i}'] for i in range(16)]
            # Same trace/isometry guard and global normalization as geometry_risk_exact.rate.
            mass=sum(np.trace(r).real for r in states); close(mass,1,1e-9)
            w=[]; j=[]; jr=[]
            for flags,r,E in zip(FLAGS,states,effects,strict=True):
                r=r/mass  # one common normalization for numerical trace drift only
                close(r,r.conj().T); close(E,E.conj().T)
                assert np.linalg.eigvalsh(r).min()>=-ATOL and E.shape==r.shape
                assert min(np.linalg.eigvalsh(E))>=-ATOL and max(np.linalg.eigvalsh(E))<=1+ATOL
                weight=float(np.trace(r).real); failure=float(np.trace(E@r).real)
                assert weight>=0 and -ATOL<=failure<=weight+ATOL
                w.append(weight); j.append(failure)
                if d==120:
                    jr.append(float(np.trace(effects[0]@insert_zeros(r,flags)).real))
                    assert -ATOL<=jr[-1]<=weight+ATOL
                sectors.append(dict(gap_um=d,basis=b.upper(),flag=''.join(map(str,flags)),p_sector=w[-1],
                                    p_fail_and_sector=j[-1],p_fail_after_reset_and_sector=jr[-1] if d==120 else ''))
            l=sum(w[1:]); fl=sum(j[1:]); f0=j[0]; f=fl+f0; close(f,expected[d,b],1e-12)
            reset=delta=''
            if d==120:
                close(jr[0],f0,1e-15); reset=sum(jr); delta=100*(f-reset)
                close(reset,manifest['reset_120_direct_joint_probability'][b],1e-12)
                close(delta,100*(fl-sum(jr[1:])),1e-12)
            summary.append(dict(gap_um=d,basis=b.upper(),p_L=l,p_F_given_L=fl/l,p_F_given_no_L=f0/w[0],
                                p_F_and_L=fl,p_F_and_no_L=f0,p_L_given_F=fl/f,p_F=f,
                                archived_p_F=expected[d,b],residual=f-expected[d,b],p_F_reset=reset,delta_pp=delta))
    csv_out(directory/'sector_breakdown.csv',sectors); csv_out(directory/'summary.csv',summary)
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory',type=Path,default=DEFAULT)
    parser.add_argument('--rebuild-from-endpoints',action='store_true',help='Requires local upstream wavefunction and kernel archives')
    args=parser.parse_args()
    if args.rebuild_from_endpoints:
        args.directory.mkdir(exist_ok=True,parents=True)
        rebuild(args.directory)
    print(json.dumps(analyze(args.directory),indent=2))
