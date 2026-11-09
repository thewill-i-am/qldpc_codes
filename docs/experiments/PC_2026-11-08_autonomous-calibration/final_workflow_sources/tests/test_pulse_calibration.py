import json
from pathlib import Path
import sys

import numpy as np
import pytest

from qldpc_study.hamiltonian import TransmonSystem
from qldpc_study.dynamics import (Propagator,EvolutionContext,MicrowavePulse,FluxPulse,logical_rotation)
from qldpc_study.pulse_calibration import IQPulse,PlateauFlux,CalibrationContext,CachedPropagator

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))


def test_zero_drag_hard_gaussian_is_the_original_waveform():
    original=MicrowavePulse(0,0,20,np.pi,0,2.15,.65)
    new=IQPulse(0,0,20,np.pi,0,2.15,.65,'hard_gaussian')
    assert max(abs(original.value(t)-new.value(t)) for t in np.linspace(-1,21,1001))<1e-15


def test_smooth_I_and_DRAG_quadrature_are_zero_at_endpoints():
    pulse=IQPulse(0,0,40,np.pi,0,2.15,1,'sin2',5)
    for t in (0,40):
        assert pulse.value(t)==0
        assert pulse.shape(t)==(0,0)
    t=9.3
    delta=1e-5
    derivative=(pulse.shape(t+delta)[0]-pulse.shape(t-delta)[0])/(2*delta)
    assert abs(derivative-pulse.shape(t)[1])<1e-10


def test_pulse_centered_detuning_transfers_without_accumulating_schedule_phase():
    f=2.15
    shift=163.7
    pulse=IQPulse(0,0,40,np.pi,0,f,1,'sin2',3,1.2)
    moved=IQPulse(0,shift,40,np.pi,0,f,1,'sin2',3,1.2,phase_offset=-2*np.pi*f*shift)
    assert max(abs(pulse.value(t)-moved.value(t+shift)) for t in np.linspace(1,39,51))<1e-12


def test_cached_split_preserves_original_frame_free_dynamics():
    system=TransmonSystem([[150e-15,-2e-15],[-2e-15,160e-15]],[18,23],3,8)
    old=EvolutionContext(0,2,flux=[FluxPulse(0,0,2,.1)],microwave=[MicrowavePulse(1,0,2,np.pi,0,system.modes[1].energies[1],.7)])
    new=CalibrationContext(0,2,flux=old.flux,microwave=[IQPulse(1,0,2,np.pi,0,system.modes[1].energies[1],.7,'hard_gaussian')])
    a=Propagator(system).evolve(old,.01,sample_interval_ns=10)
    b=CachedPropagator(system).evolve(new,.01,sample_interval_ns=10)
    assert np.max(abs(a['final_states']-b['final_states']))<1e-10


def test_software_frame_does_not_jump_physical_state_or_leakage():
    system=TransmonSystem([[150e-15,-2e-15],[-2e-15,160e-15]],[18,23],3,8)
    a=CachedPropagator(system).evolve(CalibrationContext(0,2),.01,sample_interval_ns=10)
    angles=[.3,-.2]
    b=CachedPropagator(system).evolve(CalibrationContext(0,2,frames=[(1,angles)]),.01,sample_interval_ns=10)
    bits=system.computational_embedding()['bits']
    assert np.max(abs(a['final_states']-b['final_states']))<1e-10
    assert np.max(abs(np.exp(-1j*(bits@angles))[:,None]*a['map']-b['map']))<1e-10
    assert abs(a['metrics']['worst_final_leakage']-b['metrics']['worst_final_leakage'])<1e-10


def test_plateau_knots_and_physical_flux_are_consistent():
    pulse=PlateauFlux(0,10,.22,20,160)
    assert pulse.duration_ns==200
    assert pulse.knots()==[10,30,190,210]
    assert pulse.value(0)==pulse.value(210)==0
    assert pulse.value(30)==pulse.value(100)==.22
    context=CalibrationContext(0,220,flux=[pulse])
    assert context.boundaries()==[0,10,30,190,210,220]


@pytest.mark.parametrize('optimized',[False,True])
def test_small_spawn_pool_is_resumable_and_preserves_results(tmp_path,optimized):
    from pulse_calibration_pool import BoundedPool
    from pulse_pool_optimized import IncrementalPool
    plan=json.loads((ROOT/'configs/e5_pulse_calibration.json').read_text())
    jobs=[dict(kind='single_evaluate',parameters=dict(node=node,gate='x_pi',duration_ns=2,
        scale=.7,envelope='sin2',drag_ns=0,detuning_MHz=0,phase_offset=0),
        numerics=dict(levels=3,cutoff=8,dt=.1)) for node in (1,3)]
    pool=(IncrementalPool if optimized else BoundedPool)(tmp_path,plan,'synthetic-smoke',workers=2,threads=1)
    try:
        first,measured=pool.batch(jobs,'smoke')
        second,reused=pool.batch(jobs,'resume')
        assert measured['jobs']==2 and all(row['status']=='PASS' for row in first)
        assert reused['jobs_reused']==2
        assert first==second
        assert measured['sampled_peak_parent_plus_workers_RSS_bytes']<8*1024**3
    finally:
        pool.close()
