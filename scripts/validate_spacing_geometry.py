"""Independent serialized audit of an E9S spacing mesh (GF-style audit.json).

Runs the unchanged glass-stack audit against the independently constructed
shapes at spacing d, then adds the two E9S handoff checks:
``fixed-chip-e9s-polygons-and-gaps`` and ``primary-solver-and-units``.
"""

import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from shapely import wkt
from shapely.geometry import LineString, Point

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from validate_e3_geometry import Checks, read_mesh, triangle_union  # noqa: E402
from validate_glass_geometry import audit as glass_audit  # noqa: E402

E9S_CONFIG = ROOT / "configs/e9_spacing_study.json"
PREFLIGHT = ROOT / "docs/experiments/E9S_2026-11-10_spacing-preflight/preflight.json"
GF_SOLVER = ROOT / "docs/experiments/GF_2026-11-07_h2-p3-rs02/config.json"
TERMINALS = ["X0", "D4", "X1", "D5"]


def load(path):
    return json.loads(path.read_text())


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024**2), b""):
            h.update(block)
    return h.hexdigest()


def h1_p3(inventory):
    """GF formula for p3 H1 DOF of the layered prism-split mesh (Euler relation, connected disk)."""
    v, t, n = inventory["planar_nodes"], inventory["planar_triangles"], inventory["z_layers"]
    e = v + t - 1
    b = 2 * e - 3 * t
    return v*(n+1) + 2*(e*(2*n+1) + v*n) + t*(6*n+1) + b*n


def tip_overlap(left, right):
    edges = []
    for shape, x in ((left, left.bounds[2]), (right, right.bounds[0])):
        edges.append(shape.intersection(LineString([(x, shape.bounds[1]), (x, shape.bounds[3])])).bounds)
    return (min(e[3] for e in edges) - max(e[1] for e in edges)) * 1000


def e9s_checks(run, spacing, checks):
    export = run / "export"
    config = load(E9S_CONFIG)["geometry"]
    tol = config["coordinate_tolerance_um"]
    candidate = next(row for row in load(PREFLIGHT)["candidates"] if row["spacing_um"] == spacing)
    tags, coords, _, _, surfaces, _ = read_mesh(export / "layered.msh")
    meshed = {name: triangle_union(surfaces[index], tags, coords)[0] for index, name in enumerate(TERMINALS, 1)}
    ground = triangle_union(surfaces[101], tags, coords)[0]
    sealed = {name: wkt.loads(candidate["signal_wkt"][name]) for name in TERMINALS}
    shape_error = max(meshed[n].symmetric_difference(sealed[n]).area for n in TERMINALS)
    ground_error = ground.symmetric_difference(wkt.loads(candidate["ground_wkt"])).area
    intended = [meshed[a].distance(meshed[b]) * 1000 for a, b in (("X0", "D4"), ("X1", "D5"))]
    rows = [meshed["X0"].distance(meshed["X1"]) * 1000, meshed["D4"].distance(meshed["D5"]) * 1000]
    overlaps = [tip_overlap(meshed["X0"], meshed["D4"]), tip_overlap(meshed["X1"], meshed["D5"])]
    markers = load(export / "geometry.json")["junction_markers"]
    jj_ok = True
    for name in TERMINALS:
        line = wkt.loads(markers[name])
        jj_ok &= line.hausdorff_distance(wkt.loads(candidate["junction_wkt"][name])) <= 1e-12
        jj_ok &= min(Point(p).distance(meshed[name].exterior) for p in line.coords) * 1000 <= tol
        jj_ok &= min(Point(p).distance(ground.boundary) for p in line.coords) * 1000 <= tol
    chip_bounds = [float(v) for v in triangle_union(surfaces[102], tags, coords)[0].bounds]
    observed = dict(spacing_um=spacing, max_signal_symmetric_difference_mm2=shape_error,
                    ground_symmetric_difference_mm2=ground_error, intended_gaps_um=intended,
                    row_edge_gaps_um=rows, intended_tip_overlaps_um=overlaps,
                    interrow_ground_strip_um=spacing - 60, junction_markers_join_signal_and_ground=bool(jj_ok),
                    chip_bounds_mm=chip_bounds)
    ok = (shape_error <= 1e-9 and ground_error <= 1e-9 and bool(jj_ok)
          and max(abs(v - config["intended_tip_gap_um"]) for v in intended) <= tol
          and max(abs(v - spacing) for v in rows) <= tol
          and max(abs(v - config["intended_tip_overlap_um"]) for v in overlaps) <= tol
          and np.allclose(chip_bounds, candidate["chip_bounds_mm"], rtol=0, atol=1e-12))
    checks.require("fixed-chip-e9s-polygons-and-gaps", ok, observed)


def solver_checks(run, checks):
    solver = load(run / "solver_config.json")
    reference = load(GF_SOLVER)
    strip = lambda c: {**c, "Problem": {k: v for k, v in c["Problem"].items() if k != "Output"},
                       "Model": {k: v for k, v in c["Model"].items() if k != "Mesh"}}
    mesh_path = Path(solver["Model"]["Mesh"])
    observed = dict(order=solver["Solver"]["Order"], linear=solver["Solver"]["Linear"], L0=solver["Model"]["L0"],
                    refinement=solver["Model"]["Refinement"], mesh=str(mesh_path),
                    equal_to_GF_except_paths=strip(solver) == strip(reference))
    ok = (observed["equal_to_GF_except_paths"] and solver["Solver"]["Order"] == 3
          and solver["Solver"]["Linear"]["Tol"] == 1e-10 and solver["Model"]["L0"] == 0.001
          and solver["Model"]["Refinement"]["MaxIts"] == 0
          and mesh_path.resolve() == (run / "export/layered.msh").resolve())
    checks.require("primary-solver-and-units", ok, observed)


def audit(run, spacing, plan):
    checks, result = Checks(), {}
    try:
        result.update(glass_audit(run / "export", plan, checks, spacing_um=spacing))
        e9s_checks(run, spacing, checks)
        inventory = load(run / "export/inventory.json")
        if not inventory["primary_plan"]:
            # Coarse smoke meshes carry no primary solver configuration and are never handoff inputs.
            result.update(status="PASS_SMOKE_ONLY", spacing_um=spacing)
            return {**result, "checks": checks.rows, "scope": "Non-primary smoke mesh; not a handoff artifact"}
        solver_checks(run, checks)
        template = load(ROOT / f"docs/experiments/BB8_2026-11-24_pre-em-campaign/spacing/examples/dan_{spacing}.template.json") \
            if spacing != 100 else None
        result.update(status="PASS", spacing_um=spacing, H1_p3=h1_p3(inventory),
                      geometry=template["geometry"] if template else None,
                      solver_configuration_sha256=sha(run / "solver_config.json"),
                      expected_terminal_order=TERMINALS)
    except Exception as error:
        result.update(status="FAIL", error=str(error))
    result.update(checks=checks.rows,
                  scope="Serialized E9S spacing mesh/material/boundary/solver-configuration audit; not EM accuracy or hardware validation")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path, help="Directory produced by spacing_geometry.py")
    parser.add_argument("--spacing", type=int, required=True, choices=[80, 100, 120, 160])
    parser.add_argument("--plan", type=Path, default=ROOT / "docs/experiments/GF_2026-11-07_h2-p3-rs02/geometry_plan.json")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.run, args.spacing, args.plan)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("checks", "geometry")}, indent=2))
    if result["status"] not in ("PASS", "PASS_SMOKE_ONLY"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
