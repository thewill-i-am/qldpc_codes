from pathlib import Path
import sys
from dataclasses import asdict

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from cz_local_loop_worker import make_local_context
from second_cz_worker import make_second_context


def test_second_cz_changes_preserve_first_pair_and_laboratory_carriers():
    singles={f'{node}:{gate}':dict(parameters=dict(duration_ns=80,scale=1,envelope='sin2',drag_ns=1.5,detuning_MHz=.2))
        for node in (1,3) for gate in ('x_pi','y_half_pi')}
    czs={pair:dict(parameters=dict(shape='plateau',amplitude=.2,ramp_ns=20,hold_ns=100),phase_corrections_rad=[.1,-.1]) for pair in ('0-1','2-3')}
    plan=dict(local_controls=dict(singles=singles,czs=czs),physical_plan=dict(intended_pairs=[[0,1],[2,3]],
        schedule=dict(local_start_ns=540,settling_idle_ns=10,external_slot_idle_ns=150)),frozen_carriers_GHz=[0,2.1,0,2.2])
    baseline,_=make_local_context(None,plan,{'hold_delta_ns':1})
    changed,_=make_second_context(None,plan,{'hold_delta_ns':1,'second_hold_delta_ns':.25})
    assert asdict(changed.flux[0])==asdict(baseline.flux[0])
    assert changed.flux[1].hold_ns==baseline.flux[1].hold_ns+.25
    assert changed.end_ns==baseline.end_ns+.25
    assert [p.carrier_GHz for p in changed.microwave]==[p.carrier_GHz for p in baseline.microwave]
    assert [asdict(p) for p in changed.microwave[:6]]==[asdict(p) for p in baseline.microwave[:6]]
