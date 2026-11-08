import json
from pathlib import Path

import numpy as np
from scipy.constants import e, h
from scipy.integrate import solve_ivp
from scipy.linalg import expm

from qldpc_study.hamiltonian import TransmonSystem, tensor_operator
from qldpc_study.dynamics import (EvolutionContext, FluxPulse, MicrowavePulse, Propagator,
    average_overlap, logical_rotation, logical_cnot, logical_cz, map_metrics)
from qldpc_study.controls import compile_schedule, restrict_coefficients

ROOT = Path(__file__).resolve().parents[1]


def system(levels=3, mask=None):
    return TransmonSystem([[150e-15, -2e-15], [-2e-15, 160e-15]], [18, 23], levels, 8, mask)


def test_full_basis_hamiltonian_matches_independent_charge_basis_spectrum():
    C = np.array([[150e-15, -2e-15], [-2e-15, 160e-15]])
    inverse = np.linalg.inv(C)
    cutoff = 3
    n = np.diag(np.arange(-cutoff, cutoff+1, dtype=float))
    cosine = (np.diag(np.ones(6), 1)+np.diag(np.ones(6), -1))/2
    local = [4*e*e*inverse[i,i]/(2*h)*1e-9*(n@n)-ej*cosine for i,ej in enumerate([18,23])]
    exact = np.kron(local[0], np.eye(7))+np.kron(np.eye(7), local[1])+4*e*e/h*inverse[0,1]*1e-9*np.kron(n,n)
    projected = TransmonSystem(C, [18,23], 7, cutoff)
    a = np.linalg.eigvalsh(exact)
    b = np.linalg.eigvalsh(projected.sparse_hamiltonian([0,0]).toarray())
    assert np.max(abs((a-a[0])-(b-b[0]))) < 1e-11
    # The full projected cosine also reproduces a changed flux, not just idle f01.
    changed = exact + 18*(1-np.cos(np.pi*.2))*np.kron(cosine,np.eye(7))
    a = np.linalg.eigvalsh(changed)
    b = np.linalg.eigvalsh(projected.sparse_hamiltonian([.2,0]).toarray())
    assert np.max(abs((a-a[0])-(b-b[0]))) < 1e-11


def test_charge_interaction_split_equals_dense_exponential():
    model = system()
    state = np.random.default_rng(2).normal(size=(9,4)).astype(complex)
    interaction = model.couplings_GHz[0,1]*np.kron(model.modes[0].charge, model.modes[1].charge)
    exact = expm(-2j*np.pi*.7*interaction) @ state
    actual = Propagator(model).interaction(state, .7)
    assert np.max(abs(exact-actual)) < 1e-12


def test_time_dependent_split_matches_independent_DOP853():
    model = system()
    context = EvolutionContext(0, 2, flux=[FluxPulse(0, 0, 2, .15)])
    embedding = model.computational_embedding()['embedding']
    base = model.sparse_hamiltonian().toarray()
    cosine = np.kron(model.modes[0].cosine, np.eye(3))
    def rhs(t, flat):
        H = base + model.modes[0].EJ_GHz*(1-np.cos(np.pi*context.flux[0].value(t)))*cosine
        return (-2j*np.pi*H @ flat.reshape(9,4)).ravel()
    exact = solve_ivp(rhs, (0,2), embedding.ravel(), method='DOP853', rtol=1e-11, atol=1e-12).y[:,-1].reshape(9,4)
    fine = Propagator(model).evolve(context, .005, sample_interval_ns=2)['final_states']
    coarse = Propagator(model).evolve(context, .01, sample_interval_ns=2)['final_states']
    assert np.linalg.norm(fine-exact,2) < 2e-6
    assert np.linalg.norm(coarse-exact,2) > 8*np.linalg.norm(fine-exact,2)


def test_uncoupled_idle_map_removes_only_local_precession():
    model = system(mask=[])
    result = Propagator(model).evolve(EvolutionContext(0, 30), .3, sample_interval_ns=30)
    M = result['map']
    M *= np.exp(-1j*np.angle(M[0,0]))
    assert np.max(abs(M-np.eye(4))) < 1e-10
    assert result['propagated_isometry_defect'] < 1e-10
    assert result['metrics']['worst_final_leakage'] < 1e-10


def test_leakage_is_not_renormalized_out_of_overlap():
    metrics = map_metrics(.5*np.eye(4), np.eye(4))
    assert abs(metrics['average_target_overlap']-.25) < 1e-14
    assert abs(metrics['average_final_leakage']-.75) < 1e-14
    assert abs(metrics['worst_final_leakage']-.75) < 1e-14


def test_virtual_frame_is_unitary_without_removing_conditional_idle_dynamics():
    model = system()
    theta = [.12,-.25]
    context = EvolutionContext(0,2,frames=[(2,theta)])
    evolved = Propagator(model).evolve(context,.01,sample_interval_ns=2)
    idle = Propagator(model).evolve(EvolutionContext(0,2),.01,sample_interval_ns=2)
    bits = model.computational_embedding()['bits']
    assert np.max(abs(evolved['map']-np.exp(-1j*(bits@theta))[:,None]*idle['map'])) < 1e-10
    assert evolved['propagated_isometry_defect'] < 1e-10
    assert abs(idle['phases']['0-1']['ground_spectator_diagonal_phase_rad']) > 1e-7


def test_four_mode_static_model_reproduces_preserved_full_charge_diagnostic():
    import sys
    import yaml
    sys.path.insert(0,str(ROOT/'scripts'))
    from e4_diagnostics import static_model
    artifact = json.loads((ROOT/'data/em/bb8_glass_h2_p3_final.json').read_text())
    contract = yaml.safe_load((ROOT/'configs/hardware.yaml').read_text())
    model = TransmonSystem(artifact['C_F'],[24,18,25,19],3,18)
    ours = model.static_report()['lambda_over_2pi_Hz']
    old = static_model(np.array(artifact['C_F']),contract,3,18)['lambda_over_2pi_Hz']
    assert max(abs(ours[key]-old[key]) for key in old) < .001


def test_pair_coefficient_restriction_preserves_full_inverse_diagonal():
    C = np.full((4,4), -1e-15)
    np.fill_diagonal(C, 200e-15)
    full = TransmonSystem(C, [18,20,23,25], 3, 8)
    pair = restrict_coefficients(full, [0,2])
    assert np.allclose(pair.inverse, full.inverse[np.ix_([0,2],[0,2])], rtol=1e-14)
    control = TransmonSystem(C, [18,20,23,25], 3, 8, [[0,1],[2,3]])
    assert np.array_equal(full.inverse, control.inverse)
    assert control.couplings_GHz[0,2] == 0 and control.couplings_GHz[0,1] == full.couplings_GHz[0,1]


def test_negative_carrier_quadrature_produces_positive_y_rotation():
    model = TransmonSystem([[150e-15]], [18], 2, 8, [])
    pulse = MicrowavePulse(0, 0, 200, np.pi/2, -np.pi/2, model.modes[0].energies[1])
    target = logical_rotation(1,0,np.pi/2,'y')
    result = Propagator(model).evolve(EvolutionContext(0,200,microwave=[pulse]), .05, target=target, sample_interval_ns=200)
    assert average_overlap(result['map'], target) > .9999


def test_ideal_directed_H_CZ_H_and_saved_schedule_compilation():
    H = np.array([[1,1],[1,-1]])/np.sqrt(2)
    ht = np.kron(np.eye(2),H)
    assert np.allclose(ht @ logical_cz(2,[0,1]) @ ht, logical_cnot(2,0,1))
    import yaml
    contract = yaml.safe_load((ROOT/'configs/hardware.yaml').read_text())
    plan = json.loads((ROOT/'configs/e5_dynamics.json').read_text())
    schedule = json.loads((ROOT/plan['schedule']).read_text())
    controls = {key: dict(amplitude_Phi0=.2, phase_corrections_rad=[0,0]) for key in ('0-1','2-3')}
    rotations = {str(i): {key: dict(angle_rad=angle, phase_rad=phase, scale=1) for key,angle,phase in
        [('x_pi',np.pi,0),('y_half_pi',np.pi/2,-np.pi/2)]} for i in (1,3)}
    context, target, record = compile_schedule(schedule,contract,controls,rotations,[2.5,2.1,2.6,2.2],plan['controls'])
    assert [(p.start_ns,p.start_ns+p.duration_ns) for p in context.flux] == [(580,640),(880,940)]
    assert (context.start_ns,context.end_ns) == (540,990)
    assert len(context.microwave) == 8 and len(context.frames) == 2
    assert np.allclose(target.conj().T@target,np.eye(16))


def test_case_worker_persists_map_when_cases_directory_does_not_exist(tmp_path,monkeypatch):
    import sys
    sys.path.insert(0,str(ROOT/'scripts'))
    import run_e5_dynamics as runner
    synthetic = TransmonSystem(np.eye(4)*200e-15,[18,20,23,25],2,8,[])
    monkeypatch.setattr(runner,'model',lambda *args,**kwargs:synthetic)
    (tmp_path/'controls.json').write_text(json.dumps(dict(flux={'0-1':dict(amplitude_Phi0=0,phase_corrections_rad=[0,0])})))
    plan = json.loads((ROOT/'configs/e5_dynamics.json').read_text())
    job = dict(context='cz01',arm='full',levels=2,dt=.5,cutoff=8)
    runner.case_stage(tmp_path,plan,job)
    directory = tmp_path/'cases'/runner.case_id('cz01','full',2,.5,8)
    row = json.loads((directory/'result.json').read_text())
    arrays = np.load(directory/'evolution.npz')
    assert row['numerical_isometry_check']=='PASS'
    assert np.max(abs(arrays['computational_map']-np.eye(16))) < 1e-9
