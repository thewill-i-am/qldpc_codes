"""Planar-only exact column-topology forecast for the requested 0.5 um mesh."""

from copy import deepcopy
from pathlib import Path
import sys
import time

import numpy as np

from glass_geometry import inputs, layers_um, mesh_plane, planar_regions
from run_glass_workstation import ROOT, load, now, sha, write


def column_counts(vertices, edges, triangles, boundary_edges, layers):
    """Exact topology for the existing consistent three-tetrahedron prism split."""
    return dict(vertices=vertices*(layers+1), edges=edges*(2*layers+1)+vertices*layers,
                faces=triangles*(6*layers+1)+boundary_edges*layers, tetrahedra=3*triangles*layers)


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--near-um", type=float, default=.5)
    parser.add_argument("--run-id", default="GF_2026-11-07_h0p5-preflight")
    args = parser.parse_args()
    if args.near_um <= 0 or not __import__('re').fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*",args.run_id):
        parser.error("Positive mesh length and simple unique run ID required")
    run = ROOT / "results/glass_convergence" / args.run_id
    run.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    plan = load(ROOT / "docs/experiments/GC_2026-11-06_glass-convergence/cases/h12_p2/geometry_plan.json")
    plan["mesh"]["in_plane_near_um"] = args.near_um
    write(run / "geometry_plan.json", plan)
    (run / "forecast_source.py").write_bytes(Path(__file__).read_bytes())
    write(run / "registration.json", dict(at=now(), scope=f"Requested {args.near_um:g} um near-edge size; unchanged 20 um fine band, far mesh, physical geometry and vertical layering. Planar forecast only, not a PDE solve.",
        source_hashes={str(p.relative_to(ROOT)): sha(p) for p in [Path(__file__), ROOT / "scripts/glass_geometry.py", ROOT / "configs/hardware_glass_top_ground_v1.yaml"]},
        source_commit=__import__('subprocess').check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()))
    _, spec = inputs(run / "geometry_plan.json")
    regions, _, _ = planar_regions(spec, plan)
    xy, triangles, _ = mesh_plane(regions, plan, run)
    all_edges = np.sort(np.concatenate([triangles[:,[0,1]],triangles[:,[1,2]],triangles[:,[0,2]]]),axis=1)
    edges, incidence = np.unique(all_edges, axis=0, return_counts=True)
    if np.any(incidence > 2):
        raise ValueError("Nonmanifold plane")
    counts = column_counts(len(xy), len(edges), len(triangles), int(np.sum(incidence==1)), len(layers_um(plan,spec))-1)
    p3 = counts["vertices"]+2*counts["edges"]+counts["faces"]
    reference = load(ROOT / "results/glass_convergence/GC_2026-11-07_workstation-02/cases/h12_p3/result.json")
    ratio = p3/reference["matrix"]["H1_unknowns"][0]
    forecast = dict(planar_vertices=len(xy), planar_triangles=len(triangles), planar_edges=len(edges),
        column_topology=counts, H1_p3=p3, ND_p3=3*counts["edges"]+6*counts["faces"]+3*counts["tetrahedra"],
        RT_p3=6*counts["faces"]+12*counts["tetrahedra"],
        illustrative_H1_scaled_RSS_GiB=reference["execution"]["peak_process_group_RSS_bytes"]/1024**3*ratio,
        illustrative_H1_scaled_seconds=reference["execution"]["wall_seconds"]*ratio,
        caveat="Topology forecast is exact for this builder; RSS/time scaling is illustrative, not a certified requirement or bound.",
        elapsed_seconds=time.monotonic()-started, planar_mesh_sha256=sha(run/"planar.msh"))
    write(run / "forecast.json", forecast)
    print(__import__('json').dumps(forecast,indent=2),flush=True)


if __name__ == "__main__":
    main()
