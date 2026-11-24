"""Register/audit spacing candidates without meshing, PDE, propagation or sampling."""

import argparse
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from qldpc_study.spacing_study import load, preflight, sha


def main():
    started=time.monotonic()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'docs/experiments/E9S_2026-11-10_spacing-preflight')
    args=parser.parse_args(); output=args.output.resolve()
    if not output.parent.is_dir(): raise FileNotFoundError(output.parent)
    config_path=ROOT/'configs/e9_spacing_study.json'; config=load(config_path)
    result=preflight(ROOT,config)
    source_files=[config_path,Path(__file__).resolve(),ROOT/'src/qldpc_study/spacing_study.py',ROOT/'docs/PART_9_PHYSICAL_SPACING_STUDY.md']
    result['source_sha256'].update({p.relative_to(ROOT).as_posix():sha(p) for p in source_files})
    if output.exists():
        manifest=load(output/'EXPORT_MANIFEST.json')
        actual={p.relative_to(output).as_posix() for p in output.rglob('*') if p.is_file() and p.name!='EXPORT_MANIFEST.json'}
        if actual!=set(manifest['files']): raise ValueError('Preflight output coverage mismatch')
        for name,digest in manifest['files'].items():
            if sha(output/name)!=digest: raise ValueError('Preflight output hash mismatch: '+name)
        if load(output/'preflight.json')!=result or load(output/'registration.json')!=config:
            raise ValueError('Existing preflight has different inputs; use a new output directory')
        print(json.dumps(dict(status=result['status'],reused=True,readiness=result['readiness']),indent=2)); return
    output.mkdir()
    def save(name,value):
        with (output/name).open('x') as stream: stream.write(json.dumps(value,indent=2,allow_nan=False)+'\n')
    save('registration.json',config); save('preflight.json',result)
    def git(*args):
        return subprocess.check_output(['git','-c','core.filemode=false',*args],cwd=ROOT,text=True).strip()
    save('environment.json',dict(python=sys.version,versions={n:importlib.metadata.version(n) for n in ['numpy','shapely','PyYAML']},
        base_commit=git('rev-parse','HEAD'),branch=git('branch','--show-current'),pending_worktree=git('status','--short'),elapsed_seconds=time.monotonic()-started))
    protocol=os.path.relpath(ROOT/'docs/PART_9_PHYSICAL_SPACING_STUDY.md',output)
    rows='\n'.join(f"| {r['spacing_um']} | {r['interrow_ground_strip_um']:g} | {r['clearance_to_chip_edge_um'][2]:g} | PASS |" for r in result['candidates'])
    (output/'note.md').write_text('# E9S S0 — Spacing-study analytic preflight\n\n'
        'Status: **PASS_REGISTRATION_AND_ANALYTIC_GEOMETRY_ONLY**.\n\n'
        f'[Prospective protocol]({protocol}); [registered configuration](registration.json); '
        '[source/geometry/readiness results](preflight.json); [environment and worktree](environment.json).\n\n'
        '| Signal row-edge spacing (um) | Interrow ground strip (um) | Y clearance-to-chip margin (um) | Analytic geometry |\n'
        '|---|---|---|---|\n'+rows+'\n\n'
        'The chip remains 2920 x 3000 um, intended gaps 20 um and tip overlaps 30 um. '
        'All ten inverse-C derivatives are conditioning diagnostics, not decoded-risk sensitivities.\n\n'
        'The existing nominal gate fails the overlap and average/worst leakage aspirations. '
        'A spacing-aware layered mesh adapter, downstream EM-precision response and measured '
        'host/resource registration remain open. PDE admission is false.\n\n'
        'No mesh, PDE, dynamics or sampling jobs were run. No C(distance) series or '
        'acceptable spacing is established; all distance decisions remain null.\n')
    save('EXPORT_MANIFEST.json',dict(scope='S0 analytic preflight only; no physical matrix series or spacing validation',files={p.name:sha(p) for p in sorted(output.iterdir()) if p.is_file()}))
    print(json.dumps(dict(status=result['status'],output=str(output),distances_um=[r['spacing_um'] for r in result['candidates']],nominal_gate_screen=result['nominal_gate_screen']['status'],readiness=result['readiness']),indent=2))


if __name__=='__main__': main()
