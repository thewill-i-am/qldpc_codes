import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from glass_geometry import column_tetrahedra, inputs, layers_um, palace_config
from validate_glass_geometry import expected_material, quality_metrics


def test_adjacent_prisms_share_the_same_two_interface_triangles():
    # Deliberately opposing local triangle order; only global node IDs determine the split.
    triangles = np.array([[2, 0, 1], [3, 2, 1]])
    tets = column_tetrahedra(triangles, 4, 0)
    faces = np.sort(np.concatenate([tets[:, list(face)] for face in ((0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3))]), axis=1)
    interface = faces[np.isin(faces, [1, 2, 5, 6]).all(axis=1)]
    unique, counts = np.unique(interface, axis=0, return_counts=True)
    assert len(unique) == 2 and counts.tolist() == [2, 2]


def test_layer_plan_cannot_silently_omit_the_glass():
    plan, spec = inputs()
    heights = layers_um(plan, spec)
    assert np.diff(heights).min() == pytest.approx(1.1)
    assert {0, 1.1, 2.2} <= set(heights)
    plan["mesh"]["glass_z_um"] = [0, 0.56]
    with pytest.raises(ValueError, match="Layer coordinates"):
        layers_um(plan, spec)


def test_vacuum_below_bare_substrate_is_not_silicon_or_glass():
    centers = np.array([[0, 0, -.3], [0, 0, -.1], [0, 0, .001], [0, 0, .003], [2, 0, .001]])
    points = np.repeat(centers[:, None, :], 4, axis=1)
    assert expected_material(points, [2.92, 3], .28, .0022).tolist() == [1, 2, 3, 1, 1]


def test_material_interfaces_are_not_accidentally_grounded(tmp_path):
    plan, spec = inputs()
    config = palace_config(tmp_path, plan, spec)
    ground = config["Boundaries"]["Ground"]["Attributes"]
    assert 102 in ground and all(attr not in ground for attr in [201, 202, 203, 204])
    assert [row["Permittivity"] for row in config["Domains"]["Materials"]] == [1, 11.45, 4]
    # Palace v0.16.0 rejects these keys if nested under Model.Refinement.
    for key in ("CrackInternalBoundaryElements", "RefineCrackElements", "AddInterfaceBoundaryElements"):
        assert config["Model"][key] is False
        assert key not in config["Model"]["Refinement"]


def test_shape_metrics_detect_inversion_and_degeneracy():
    tet = np.array([[[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]]], dtype=float)
    det, ratio, aspect = quality_metrics(tet)
    assert det[0] > 0 and ratio[0] > 0 and np.isfinite(aspect[0])
    inverted = tet[:, [0, 2, 1, 3]]
    assert quality_metrics(inverted)[0][0] < 0
    tet[0, 3] = tet[0, 2]
    assert quality_metrics(tet)[0][0] == 0
    assert not np.isfinite(quality_metrics(tet)[2][0])
