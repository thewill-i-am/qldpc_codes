import importlib.util
from pathlib import Path
import sys

import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import analyze_e4_adaptive as analysis


def test_native_reader_rejects_unreviewed_mesh_format(tmp_path):
    path=tmp_path/"mesh";path.write_text("MFEM mesh v1.3\n")
    with pytest.raises(ValueError,match="Unreviewed mesh format"):
        analysis.read_native_mesh(path)


def test_indicator_cardinality_is_checked(tmp_path):
    path=tmp_path/"indicator"
    path.write_text("FiniteElementSpace\nFiniteElementCollection: L2_3D_P0\nVDim: 1\nOrdering: 0\n\n0.1\n0.2\n")
    assert len(analysis.read_indicator(path,2))==2
    with pytest.raises(ValueError,match="size mismatch"):
        analysis.read_indicator(path,3)


def test_native_linear_nodal_coordinate_block(tmp_path):
    path=tmp_path/"mesh"
    path.write_text("MFEM mesh v1.0\ndimension\n3\nelements\n1\n7 4 0 1 2 3\n"
        "boundary\n1\n5 2 0 1 2\nvertices\n4\nnodes\nFiniteElementSpace\n"
        "FiniteElementCollection: H1_3D_P1\nVDim: 3\nOrdering: 1\n"
        "0 0 0\n1 0 0\n0 1 0\n0 0 1\n")
    xyz,tets,materials,boundary=analysis.read_native_mesh(path)
    assert xyz.shape==(4,3) and xyz[3,2]==1
    assert tets.tolist()==[[0,1,2,3]] and materials.tolist()==[7]


def test_material_change_fails_native_conservation(tmp_path):
    common="MFEM mesh v1.0\ndimension\n3\nelements\n1\n{attr} 4 0 1 2 3\n" \
        "boundary\n1\n5 2 0 1 2\nvertices\n4\n3\n0 0 0\n1 0 0\n0 1 0\n0 0 1\n"
    before=tmp_path/"before";after=tmp_path/"after"
    before.write_text(common.format(attr=7));after.write_text(common.format(attr=6))
    result=analysis.mesh_conservation(before,after)
    assert result["status"]=="FAIL"
    assert result["checks"]["material_attributes"] is False


def test_cumulative_budget_does_not_reset_prior_work(tmp_path):
    import json
    from run_e4_adaptive import remaining
    (tmp_path/"registration.json").write_text(json.dumps(dict(prior_cost=dict(total_seconds=1100),plan=dict(cumulative_active_seconds=2700))))
    case=tmp_path/"cases/a";case.mkdir(parents=True)
    (case/"result.json").write_text(json.dumps(dict(whole_case_wall_seconds=200)))
    (tmp_path/"analysis-01.json").write_text(json.dumps(dict(analysis_wall_seconds=10)))
    assert remaining(tmp_path)==1390
