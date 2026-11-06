import importlib.util
import json
from pathlib import Path

import pytest
import yaml

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("e3_validator",ROOT/"scripts/validate_e3_geometry.py")
validator=importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)


@pytest.fixture
def planar_fixture(tmp_path):
    geometry=json.loads((ROOT/"docs/experiments/E2_physical_realization/geometry_ownership.json").read_text())
    (tmp_path/"geometry.json").write_text(json.dumps(geometry))
    (tmp_path/"placement.json").write_text(json.dumps(dict(spacing_um=100,
        centers_mm={"X0":[-.22,-.26],"D4":[.22,-.26],"X1":[-.22,.26],"D5":[.22,.26]})))
    hardware=yaml.safe_load((ROOT/"configs/hardware.yaml").read_text())
    plan=json.loads((ROOT/"configs/e3_geometry.json").read_text())
    return tmp_path,hardware,plan


def test_independent_rectangular_reference_accepts_saved_e2_geometry(planar_fixture):
    path,hardware,plan=planar_fixture
    report,_,_=validator.verify_planar(path,hardware,plan,100,validator.Checks())
    assert report["intended_gaps_um"] == pytest.approx([20,20])
    assert report["row_gaps_um"] == pytest.approx([100,100])


def test_empty_or_misclassified_signal_set_fails(planar_fixture):
    path,hardware,plan=planar_fixture
    geometry=json.loads((path/"geometry.json").read_text())
    for polygon in geometry["polygons"]:
        polygon["subtract"]=True
    (path/"geometry.json").write_text(json.dumps(geometry))
    with pytest.raises(ValueError,match="four-islands"):
        validator.verify_planar(path,hardware,plan,100,validator.Checks())


def test_reversed_junction_endpoint_mapping_fails(planar_fixture):
    path,hardware,plan=planar_fixture
    geometry=json.loads((path/"geometry.json").read_text())
    geometry["jj_rows"][0]["wkt"]="LINESTRING (-0.22 -0.05, -0.22 -0.02)"
    (path/"geometry.json").write_text(json.dumps(geometry))
    with pytest.raises(ValueError,match="shape-and-JJ"):
        validator.verify_planar(path,hardware,plan,100,validator.Checks())


def test_config_comparison_does_not_hide_material_changes():
    a={"Model":{"Mesh":"a.msh","L0":.001},"Problem":{"Output":"a"},"Domains":{"epsilon":11.45}}
    b={"Model":{"Mesh":"b.msh","L0":.001},"Problem":{"Output":"b"},"Domains":{"epsilon":11.45}}
    assert validator.normalized_config(a)==validator.normalized_config(b)
    b["Domains"]["epsilon"]=1.0
    assert validator.normalized_config(a)!=validator.normalized_config(b)


def test_swapped_terminal_order_is_rejected():
    hardware=yaml.safe_load((ROOT/"configs/hardware.yaml").read_text())
    terminals={"signals":{"X0":[5],"D4":[3],"X1":[4],"D5":[2]}}
    config={"Model":{"L0":.001},"Problem":{"Type":"Electrostatic"},"Solver":{"Order":1},
            "Boundaries":{"Terminal":[{"Index":1,"Attributes":[3]},{"Index":2,"Attributes":[5]},
                                        {"Index":3,"Attributes":[4]},{"Index":4,"Attributes":[2]}]}}
    with pytest.raises(ValueError,match="terminal-order"):
        validator.verify_config(config,terminals,hardware,validator.Checks())
