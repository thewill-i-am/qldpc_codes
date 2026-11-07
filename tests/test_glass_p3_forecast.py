from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from forecast_glass_p3 import topology_counts, h1_dof


def test_single_tetrahedron_polynomial_dimensions():
    counts = topology_counts(np.arange(4), np.array([[0, 1, 2, 3]]))
    assert (counts['edges'], counts['faces']) == (6, 4)
    assert [h1_dof(counts, p) for p in (1, 2, 3, 4)] == [4, 10, 20, 35]


def test_shared_face_dofs_are_counted_once():
    counts = topology_counts(np.arange(5), np.array([[0, 1, 2, 3], [0, 2, 1, 4]]))
    assert (counts['edges'], counts['faces'], counts['exterior_faces']) == (9, 7, 6)
    assert h1_dof(counts, 3) == 30  # 2*20 minus 10 DoFs on the shared triangle.
