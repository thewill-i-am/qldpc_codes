from pathlib import Path
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from forecast_glass_fine_mesh import column_counts
from forecast_glass_p3 import topology_counts
from glass_geometry import column_tetrahedra


def test_column_forecast_matches_explicit_shared_prism_topology():
    triangles=np.array([[0,1,2],[1,2,3]])
    layers=3
    tets=np.concatenate([column_tetrahedra(triangles,4,k) for k in range(layers)])
    observed=topology_counts(np.empty((16,3)),tets)
    expected=column_counts(4,5,2,4,layers)
    assert all(observed[key]==value for key,value in expected.items())
