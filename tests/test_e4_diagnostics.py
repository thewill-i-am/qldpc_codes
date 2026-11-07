import importlib.util
from pathlib import Path
import sys

import numpy as np
from scipy.constants import epsilon_0

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import e4_diagnostics as diagnostics


def cube_problem(length=1.0,epsilon=1.0):
    nodes=np.array([[0,0,0],[1,0,0],[1,1,0],[0,1,0],
                    [0,0,1],[1,0,1],[1,1,1],[0,1,1]],dtype=float)*length
    tets=np.array([[0,1,2,6],[0,2,3,6],[0,3,7,6],
                   [0,7,4,6],[0,4,5,6],[0,5,1,6]])
    for tet in tets:
        if np.linalg.det(nodes[tet[1:]]-nodes[tet[0]])<0:
            tet[1],tet[2]=tet[2],tet[1]
    return diagnostics.solve_p1(nodes,tets,np.full(6,epsilon),np.array([0,1,2,3]),
                                [np.array([4,5,6,7])],[np.array([[4,5,6],[4,6,7]])])


def test_independent_fem_reproduces_analytic_parallel_plates():
    result=cube_problem(length=1e-3,epsilon=11.45)
    expected=epsilon_0*11.45*1e-3
    for key in ("C_energy_F","C_reaction_F","C_direct_flux_F"):
        assert np.isclose(result[key][0][0],expected,rtol=1e-12,atol=0)
    assert result["energy_reaction_relative"]<1e-12
    assert abs(result["total_reaction_charge_C"][0])<expected*1e-12


def test_fem_preserves_absolute_si_scaling():
    a=cube_problem(length=1e-3,epsilon=1)
    b=cube_problem(length=2e-3,epsilon=3)
    assert np.isclose(b["C_energy_F"][0][0]/a["C_energy_F"][0][0],6,rtol=1e-12)


def test_coupling_convention_phase_budget_is_not_hz_radians_confusion():
    plan={"conditional_static_model":{"unintended_pairs":[[0,2]]},
          "numerical_acceptance":{"declared_window_ns":60}}
    first={"5":{"lambda_over_2pi_Hz":{"0-2":0}}}
    second={"5":{"lambda_over_2pi_Hz":{"0-2":1/(2*np.pi*60e-9)}}}
    assert np.isclose(diagnostics.phase_movement(first,second,plan)["max_phase_rad"],1)


def test_uncoupled_four_mode_static_model_has_zero_conditional_lambda():
    contract={"geometry":{"terminal_order":["a","b","c","d"]},
              "electrical":{"EJmax_over_h":{"value":{"a":18,"b":21,"c":25,"d":29}}}}
    matrix=np.diag([140e-15,150e-15,160e-15,170e-15])
    result=diagnostics.static_model(matrix,contract,levels=3,charge_cutoff=12)
    assert result["minimum_assignment_weight"]>0.999
    assert max(abs(x) for x in result["lambda_over_2pi_Hz"].values())<1e-3
