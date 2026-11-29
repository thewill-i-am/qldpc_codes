"""Spacing-aware layered mesh adapter for the E9S fixed-chip glass/top-ground family.

Rigidly translates the archived nominal rows (signals, clearances and symbolic
junction markers) by +/-(d-100)/2 um in y, keeps the fixed 2920x3000 um chip,
stack, exterior and terminal order, and then reuses the unchanged nominal
builder (``glass_geometry``: gmsh planar partition, graded layer extrusion,
explicit surface tags and Palace configuration). No solve is performed.
"""

import argparse
import json
from pathlib import Path
import sys

import numpy as np
from shapely import affinity, wkt
from shapely.geometry import Point, box
from shapely.ops import unary_union
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import glass_geometry as gg  # noqa: E402
from validate_e3_geometry import expected_shapes  # noqa: E402

E9S_CONFIG = ROOT / "configs/e9_spacing_study.json"
PREFLIGHT = ROOT / "docs/experiments/E9S_2026-11-10_spacing-preflight/preflight.json"
PREFLIGHT_SHA256 = "fe155fde6cada375de9c92c7dcc6faaa98b348baf249af8d4502af10ba958bb2"
GF = ROOT / "docs/experiments/GF_2026-11-07_h2-p3-rs02"
PRIMARY_PLAN = GF / "geometry_plan.json"
PRIMARY_SOLVER = GF / "config.json"
AREA_TOL_MM2 = 1e-12


def candidate_record(spacing):
    if gg.sha(PREFLIGHT) != PREFLIGHT_SHA256:
        raise ValueError("Sealed E9S preflight changed")
    rows = [row for row in gg.load(PREFLIGHT)["candidates"] if row["spacing_um"] == spacing]
    if len(rows) != 1:
        raise ValueError(f"Spacing {spacing} um is not a registered E9S candidate")
    return rows[0]


def spacing_regions(spec, plan, spacing):
    """Same partition as glass_geometry.planar_regions, with rows translated to spacing d."""
    config = gg.load(E9S_CONFIG)
    nominal = config["geometry"]["reference_spacing_um"]
    if nominal != spec["geometry"]["nominal_pair_spacing"]["value"]:
        raise ValueError("E9S reference spacing differs from the stack nominal")
    geometry = gg.load(ROOT / spec["geometry"]["source_geometry"])
    parent = yaml.safe_load((ROOT / spec["base_contract"]).read_text())
    _, _, _, nominal_centers, _ = expected_shapes(parent, nominal)
    expected, _, _, centers, _ = expected_shapes(parent, spacing)
    sign_by_component = {}
    for name in spec["geometry"]["terminal_order"]:
        owners = [row["component"] for row in geometry["polygons"]
                  if not row["subtract"] and wkt.loads(row["wkt"]).contains(Point(nominal_centers[name]))]
        if len(owners) != 1:
            raise ValueError(f"Ambiguous nominal ownership: {name}")
        sign_by_component[owners[0]] = 1 if nominal_centers[name][1] > 0 else -1
    if set(sign_by_component) != {row["component"] for row in geometry["polygons"]}:
        raise ValueError("Nominal polygon rows outside the four signal components")
    offset = lambda component: sign_by_component[component] * (spacing - nominal) / 2000
    moved = [dict(row, wkt=affinity.translate(wkt.loads(row["wkt"]), yoff=offset(row["component"])).wkt)
             for row in geometry["polygons"]]
    junctions = {row["component"]: affinity.translate(wkt.loads(row["wkt"]), yoff=offset(row["component"]))
                 for row in geometry["jj_rows"]}
    metals, components = {}, {}
    for index, name in enumerate(spec["geometry"]["terminal_order"], 1):
        candidates = [(row["component"], wkt.loads(row["wkt"])) for row in moved
                      if not row["subtract"] and wkt.loads(row["wkt"]).contains(Point(centers[name]))]
        if len(candidates) != 1 or candidates[0][1].symmetric_difference(expected[name]).area > AREA_TOL_MM2:
            raise ValueError(f"Signal ownership/shape mismatch against independent construction: {name}")
        components[name], metals[index] = candidates[0]
    openings = unary_union([wkt.loads(row["wkt"]) for row in moved if row["subtract"]])
    sx, sy = np.array(spec["geometry"]["chip_size"]["value"]) / 1000
    padding = plan["exterior"]["lateral_padding_um"] / 1000
    chip = box(-sx/2, -sy/2, sx/2, sy/2)
    outer = box(-sx/2-padding, -sy/2-padding, sx/2+padding, sy/2+padding)
    if not chip.contains(openings):
        raise ValueError("Clearance openings leave the fixed chip")
    regions = {**metals, 0: openings.difference(unary_union(list(metals.values()))),
               5: chip.difference(openings), 6: outer.difference(chip)}
    if abs(sum(p.area for p in regions.values()) - outer.area) > 1e-10:
        raise ValueError("Planar regions do not partition the domain")
    if regions[5].geom_type != "Polygon":
        raise ValueError("Coplanar ground is disconnected")

    # Cross-check against the sealed E9S S0 analytic candidate.
    record = candidate_record(spacing)
    for index, name in enumerate(spec["geometry"]["terminal_order"], 1):
        if wkt.loads(record["signal_wkt"][name]).symmetric_difference(metals[index]).area > AREA_TOL_MM2:
            raise ValueError(f"Signal differs from sealed E9S candidate: {name}")
        jj = wkt.loads(record["junction_wkt"][name])
        if jj.hausdorff_distance(junctions[components[name]]) > 1e-12:
            raise ValueError(f"Junction marker differs from sealed E9S candidate: {name}")
    if wkt.loads(record["ground_wkt"]).symmetric_difference(regions[5]).area > AREA_TOL_MM2:
        raise ValueError("Coplanar ground differs from sealed E9S candidate")
    if list(chip.bounds) != record["chip_bounds_mm"]:
        raise ValueError("Chip bounds differ from sealed E9S candidate")
    marker_wkt = {name: junctions[components[name]].wkt for name in spec["geometry"]["terminal_order"]}
    return regions, chip, outer, record, marker_wkt


def solver_configuration(export_config, output):
    """Primary GF solver settings, verified equal to the accepted run except for paths."""
    config = json.loads(json.dumps(export_config))
    config["Solver"]["Order"] = 3
    config["Solver"]["Linear"].update(Tol=1e-10, MaxIts=200, EstimatorMG=False)
    config["Solver"]["Electrostatic"]["Save"] = 1
    config["Problem"]["Output"] = str((output / "postpro").resolve())
    config["Problem"]["OutputFormats"] = dict(GridFunction=True, Paraview=False)
    reference = gg.load(PRIMARY_SOLVER)
    strip = lambda c: {**c, "Problem": {k: v for k, v in c["Problem"].items() if k != "Output"},
                       "Model": {k: v for k, v in c["Model"].items() if k != "Mesh"}}
    if strip(config) != strip(reference):
        raise ValueError("Solver configuration differs from the accepted GF h2/p3 run beyond paths")
    return config


def build(output, spacing, plan_path=PRIMARY_PLAN):
    plan, spec = gg.inputs(plan_path)
    primary = plan_path.resolve() == PRIMARY_PLAN.resolve()
    output.mkdir(parents=False, exist_ok=False)
    export = output / "export"
    export.mkdir()
    regions, chip, outer, record, markers = spacing_regions(spec, plan, spacing)
    if spacing == gg.load(E9S_CONFIG)["geometry"]["reference_spacing_um"]:
        nominal, _, _ = gg.planar_regions(spec, plan)
        if any(regions[k].wkt != nominal[k].wkt for k in nominal) or set(regions) != set(nominal):
            raise ValueError("Nominal-equivalence failure: d=100 regions differ from the archived builder")
    xy, triangles, roles = gg.mesh_plane(regions, plan, export)
    coords, tets, material, surfaces, z = gg.extrude(xy, triangles, roles, plan, spec)
    gg.write_mesh(export / "layered.msh", coords, tets, material, surfaces)
    export_config = gg.palace_config(export, plan, spec)
    gg.write_once(export / "palace.json", export_config)
    gg.write_once(export / "geometry.json", dict(units="mm", spacing_um=spacing, chip_bounds=list(chip.bounds),
        outer_bounds=list(outer.bounds), regions={str(role): polygon.wkt for role, polygon in regions.items()},
        junction_markers=markers, planes_z_mm=z.tolist(), terminal_order=spec["geometry"]["terminal_order"],
        source_geometry=spec["geometry"]["source_geometry"], transform=gg.load(E9S_CONFIG)["geometry"]["transform"],
        e9s_candidate=dict(path=str(PREFLIGHT.relative_to(ROOT)), sha256=PREFLIGHT_SHA256,
                           spacing_um=record["spacing_um"]),
        material_attributes=gg.MATERIALS, surface_attributes=gg.SURFACES))
    gg.write_once(export / "inventory.json", dict(spacing_um=spacing, planar_nodes=len(xy), planar_triangles=len(triangles),
        nodes=len(coords), tetrahedra=len(tets), z_layers=len(z)-1,
        material_tetrahedra={name: int(np.sum(material == attr)) for attr, name in gg.MATERIALS.items()},
        mesh_sha256=gg.sha(export / "layered.msh"), geometry_plan=str(plan_path.resolve().relative_to(ROOT)),
        geometry_plan_sha256=gg.sha(plan_path), primary_plan=primary,
        scope="Generated geometry; independent mesh audit required; no solve"))
    if primary:
        gg.write_once(output / "solver_config.json", solver_configuration(export_config, output))
    print(json.dumps(gg.load(export / "inventory.json"), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spacing", type=int, required=True, choices=[80, 100, 120, 160])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--plan", type=Path, default=PRIMARY_PLAN,
                        help="Default: accepted GF h2 plan. configs/glass_top_ground_geometry.json gives a coarse smoke mesh.")
    args = parser.parse_args()
    build(args.output, args.spacing, args.plan)
