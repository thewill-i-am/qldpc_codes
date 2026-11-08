import json
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from analyze_glass_convergence import comparison, evaluate
from glass_geometry import inputs, layers_um
from run_glass_convergence import geometry_plan_for_case, load


def test_domain_extension_keeps_physical_glass_and_common_z_planes():
    plan = load(ROOT / "configs/glass_convergence.json")
    original, spec = inputs()
    old_planes = set(layers_um(original, spec))
    for name in ("domain_top_1p5", "domain_top_2p0", "domain_bottom_1p5", "domain_bottom_2p0"):
        changed = geometry_plan_for_case(plan, name)
        new_planes = set(layers_um(changed, spec))
        assert old_planes <= new_planes
        assert changed["mesh"]["glass_z_um"] == [0, 1.1, 2.2]
        assert changed["stack_specification_sha256"] == original["stack_specification_sha256"]


def test_vertical_refinement_changes_resolution_not_layer_thickness():
    plan = load(ROOT / "configs/glass_convergence.json")
    original, spec = inputs()
    changed = geometry_plan_for_case(plan, "vertical_h16")
    assert changed["mesh"]["glass_z_um"] == [0, .55, 1.1, 1.65, 2.2]
    assert layers_um(changed, spec)[[0, -1]].tolist() == layers_um(original, spec)[[0, -1]].tolist()
    assert changed["exterior"] == original["exterior"]


def test_zero_mutual_reference_uses_absolute_change_without_relative_claim():
    values = {key: 0 for key in ("0-2", "1-3", "0-3", "1-2")}
    first = dict(matrix={"C_F": (np.eye(4)*1e-13).tolist()}, static_models={"5": {"lambda_over_2pi_Hz": values}})
    C = np.eye(4)*1e-13
    C[0, 2] = C[2, 0] = -1e-18
    second = dict(matrix={"C_F": C.tolist()}, static_models={"5": {"lambda_over_2pi_Hz": {**values, "0-2": 1000}}})
    report = comparison(first, second)
    assert report["relative_C_change"][0][2] is None
    assert report["max_mutual_relative_change"] is None
    assert report["max_mutual_abs_change_fF"] == pytest.approx(.001)
    assert report["conditional"]["max_phase_rad"] == pytest.approx(2*np.pi*1000*60e-9)


def test_small_absolute_changes_do_not_override_registered_nonmonotone_failure(tmp_path):
    plan = load(ROOT / "configs/glass_convergence.json")
    (tmp_path / "registration.json").write_text(json.dumps(dict(plan=plan)))
    (tmp_path / "method_selection.json").write_text(json.dumps(dict(EstimatorMG=False)))
    def row(frequency):
        values = {key: frequency for key in ("0-2", "1-3", "0-3", "1-2")}
        C = np.full((4, 4), -1e-16)
        np.fill_diagonal(C, 1e-13)
        return dict(status="PASS", matrix={"C_F": C.tolist()},
            static_models={"5": {"lambda_over_2pi_Hz": values}},
            basis_phase_rad=0, charge_phase_rad=0, minimum_assignment_weight=1)
    (tmp_path / "baseline.json").write_text(json.dumps(row(0)))
    for name, value in {"linear_tight": 0, "h16_p2": 10, "h12_p2": 30, "vertical_h16": 10, "h12_p1": 30}.items():
        directory = tmp_path / "cases" / name
        directory.mkdir(parents=True)
        (directory / "result.json").write_text(json.dumps(row(value)))
    report = evaluate(tmp_path)
    mesh = report["gates"]["mesh_and_order"]
    assert mesh["phase_envelope_rad"] < .005
    assert mesh["nonincreasing_conditional_changes"] is False
    assert mesh["status"] == "FAIL"
    assert report["gates"]["domain"]["status"] == "NOT RUN"
    assert report["G4"] == "NOT ESTABLISHED"
