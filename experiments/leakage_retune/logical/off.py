"""Propagate the physical cross-terms-off control of one already-frozen full endpoint."""
import argparse
import io
import json
import math
from pathlib import Path
import sys
import time

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
EXP=HERE.parent
ROOT=EXP.parents[1]
sys.path[:0]=[str(EXP/'validation'),str(EXP)]
from runtime import setup
cap=setup()
import numpy as np
from spec import archived_wave, check_wave, context, matrix
from final_grid import OUT as FULL, PINS, ROLES, sha
from endpoint import audit
from qldpc_study.geometry_risk_physics import (TARGET, endpoint_map, frame_from_waveform, make_model, model_analytical)
from qldpc_study.geometry_risk_pipeline import immutable_json, require, signature
from qldpc_study.memory_dynamics import ContinuousPropagator

OUT=ROOT/'results/leakage_retune/logical/off-v1'

def run(gap,role):
    started=time.monotonic(); src=FULL/f'd{gap}-{role}'; dst=OUT/src.name
    fn,pin=PINS[gap]; cand=EXP/'modulation/pilots'/(fn+'.json')
    require(sha(cand)==pin,'Wrong candidate file')
    w=json.loads(cand.read_text())['waveform']; level,dt=ROLES[role]
    result=json.loads((src/'result.json').read_text()); plan=json.loads((src/'plan.json').read_text())
    require(result['gate']['passed'] and result['role']==role and result['gap_um']==gap and plan['arm']=='full' and
            plan['candidate_source']['sha256']==pin and plan['waveform_sha256']==signature(w) and
            all(sha(src/n)==v for n,v in result['files'].items()),'Invalid corresponding full-arm receipt')
    receipt=dst/'result.json'; endpoint=dst/'endpoint.npz'
    if receipt.exists():
        saved=json.loads(receipt.read_text()); require(saved['endpoint_sha256']==sha(endpoint) and saved['waveform_sha256']==signature(w)
                and saved['parent_sha256']==sha(src/'result.json'),'Previous off endpoint mismatch'); return
    dst.mkdir(parents=True,exist_ok=False)
    C,m=matrix(gap); C0,_=matrix(100); full=make_model(C,level); system=make_model(C,level,'no_parasitic'); nominal=make_model(C0,level)
    model_analytical(C, full, system)
    with np.load(src/'endpoint.npz',allow_pickle=False) as a: V=a['embedding']
    ctx=context(w,check_wave(w,archived_wave()),system,nominal); frame=frame_from_waveform(w,nominal)
    metadata=json.loads((src/'controls.json').read_text()); bounds=ctx.boundaries()
    require(bounds==metadata['pulse_boundaries_ns'] and list(frame.offsets_rad)==metadata['frame']['offsets_rad'] and
            [vars(p) for p in ctx.microwave]==metadata['compiled_iq'],'Changed drive, frame or slot boundaries')
    immutable_json(dst/'plan.json',dict(full_parent=str(src.relative_to(ROOT)),parent_sha256=sha(src/'result.json'),matrix=m,
                  waveform_sha256=signature(w),candidate_sha256=pin,level=level,dt_ns=dt,arm='no_parasitic',
                  only_intervention='four off-pair charge coefficients set to zero after inversion',source_sha256=sha(Path(__file__))))
    def progress(_w,t,kind):
        require(kind=='driven_or_ramp','Unexpected propagation method'); print(f'{gap} {role} absolute ns={t:.6f}',flush=True)
    out=ContinuousPropagator(system,{'eigenvector_prefixes':[]}).cycle(ctx,V,V,dt,np.zeros(4),ctx.start_ns,observer=progress)
    require(out['steps']==result['steps']==sum(math.ceil((b-a)/dt) for a,b in zip(bounds,bounds[1:])) and
            np.array_equal(out['offsets'],frame.offsets_rad),'Wrong timing or frame')
    M=endpoint_map(out['raw_map'],out['offsets'],frame.duration_ns,nominal)
    checks,_=audit(V,out['states'],out['raw_map'],M,frame.nominal_f01_GHz,frame.duration_ns,out['offsets'],level)
    with endpoint.open('xb') as f:
        np.savez_compressed(f,states=out['states'],embedding=V,raw_map=out['raw_map'],computational_map=M,target=TARGET,
                            frame_duration_ns=np.array(frame.duration_ns),frame_offsets_rad=out['offsets'],
                            nominal_f01_GHz=np.array(frame.nominal_f01_GHz),waveform_sha256=np.array(signature(w)))
    immutable_json(receipt,dict(arm='no_parasitic',status='COMPLETE',gap_um=gap,role=role,endpoint_sha256=sha(endpoint),
                   parent_sha256=sha(src/'result.json'),plan_sha256=sha(dst/'plan.json'),waveform_sha256=signature(w),
                   steps=out['steps'],gate=checks['gate'],isometry=checks['states_isometry_defect'],seconds=time.monotonic()-started))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('gap',type=int,choices=PINS); p.add_argument('role',choices=ROLES)
    a=p.parse_args(); run(a.gap,a.role)
