import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
import yaml

ROOT=Path(__file__).resolve().parents[1]


def module(name):
    spec=importlib.util.spec_from_file_location(name, ROOT/"scripts"/(name+".py"))
    mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


def test_hardware_contract_and_all_directed_macros():
    c=yaml.safe_load((ROOT/"configs/hardware.yaml").read_text())
    schedule=json.loads((ROOT/c["baseline_schedule"]).read_text())
    report=module("validate_hardware").check_contract(c,schedule)
    assert report["status"]=="PASS"
    assert len(report["interactions"])==32
    assert report["three_round_with_final_readout_ns"]==18140
    # Match the frozen Tanner graph, not just a hand-count of layers.
    code=json.loads((ROOT/"reference/bb8-baseline/qualification/code.json").read_text())
    expected={f"{basis}{r}-D{q}" for basis,key in (("X","matrix_x"),("Z","matrix_z"))
              for r,q in zip(*np.nonzero(code[key]))}
    assert {edge["edge_id"] for edge in report["interactions"]}==expected


def test_unknown_structural_parameter_is_rejected():
    c=yaml.safe_load((ROOT/"configs/hardware.yaml").read_text())
    c["stack"]["substrate_thickness"]["value"]=None
    with pytest.raises(ValueError, match="Unresolved structural input"):
        module("validate_hardware").check_contract(c,{})


def test_two_writes_and_recovery_preserve_history(tmp_path):
    recorder=module("run_e2_smoke")
    first=tmp_path/"run-1"; first.mkdir()
    recorder.write_once(first/"summary.json",dict(status="PASS"))
    before=(first/"summary.json").read_bytes()
    with pytest.raises(FileExistsError):
        recorder.write_once(first/"summary.json",dict(status="FAIL"))
    interrupted=tmp_path/"run-interrupted"; interrupted.mkdir()
    (interrupted/"summary.json").write_text('{"status":')
    second=tmp_path/"run-2"; second.mkdir()
    recorder.write_once(second/"summary.json",dict(status="PASS"))
    assert recorder.rebuild_index(tmp_path)=={"run-1":"PASS","run-2":"PASS","run-interrupted":"INCOMPLETE"}
    assert (first/"summary.json").read_bytes()==before


def test_reference_records_are_original_not_interpolated():
    data=json.loads((ROOT/"data/reference_devices.json").read_text())
    assert data["dataset"]["selected_config"]=="qubit-TransmonCross-cap_matrix"
    assert len(data["candidates"])==5
    assert all(d["evidence_class"]=="original_simulated_record" for d in data["candidates"])
    assert all(d["measured_validation"]=="not established for this row" for d in data["candidates"])
    assert data["candidates"][0]["original_record"]["design"]["design_options"]["hfss_inductance"]==9.686e-9


def test_exported_motif_has_four_real_signal_islands():
    from shapely import wkt
    record=json.loads((ROOT/"docs/experiments/E2_physical_realization/geometry_ownership.json").read_text())
    metal=[wkt.loads(row["wkt"]) for row in record["polygons"] if row["subtract"] is False]
    etches=[row for row in record["polygons"] if row["subtract"] is True]
    assert len(metal)==len(etches)==4
    ground=wkt.loads(record["ground_wkt"])
    assert ground.geom_type=="Polygon"
    assert all(p.area>0 and p.intersection(ground).area<1e-14 for p in metal)
    # Independent edge-to-edge distances in millimetres.
    assert np.isclose(metal[0].distance(metal[1]),0.020)
    assert np.isclose(metal[0].distance(metal[2]),0.100)
