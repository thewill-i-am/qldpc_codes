"""Read serialized layered meshes and independently check their physical partition."""

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import numpy as np
from shapely.geometry import box
import yaml

from validate_e3_geometry import Checks, expected_shapes, read_mesh, triangle_union

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "configs/glass_top_ground_geometry.json"


def load(path):
    return json.loads(path.read_text())


def face_keys(array):
    data = np.ascontiguousarray(np.sort(array, axis=1), dtype=np.int64)
    return data.view(np.dtype([(f"n{i}", np.int64) for i in range(data.shape[1])])).reshape(-1)


def quality_metrics(points):
    vectors = points[:, 1:] - points[:, :1]
    determinant = np.linalg.det(vectors)
    edges = np.stack([np.linalg.norm(points[:, i] - points[:, j], axis=1)
                      for i in range(4) for j in range(i)], axis=1)
    areas = np.stack([np.linalg.norm(np.cross(points[:, b] - points[:, a], points[:, c] - points[:, a]), axis=1)/2
                      for a, b, c in ((0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3))], axis=1)
    volume = abs(determinant)/6
    with np.errstate(divide="ignore", invalid="ignore"):
        mean_ratio = 12 * (3 * volume)**(2/3) / np.sum(edges**2, axis=1)
        aspect = edges.max(axis=1) * areas.max(axis=1) / (3 * volume)
    return determinant, mean_ratio, aspect


def expected_material(points, chip_size, thickness, glass):
    centers = points.mean(axis=1)
    inside = (abs(centers[:, 0]) < chip_size[0]/2) & (abs(centers[:, 1]) < chip_size[1]/2)
    result = np.ones(len(points), dtype=np.int32)
    result[inside & (centers[:, 2] > -thickness) & (centers[:, 2] < 0)] = 2
    result[inside & (centers[:, 2] > 0) & (centers[:, 2] < glass)] = 3
    return result


def audit(directory, plan_path, checks, spacing_um=None):
    plan = load(plan_path)
    spec = yaml.safe_load((ROOT / plan["stack_specification"]).read_text())
    parent = yaml.safe_load((ROOT / spec["base_contract"]).read_text())
    contract = deepcopy(parent)
    contract["geometry"]["chip_size"]["value"] = spec["geometry"]["chip_size"]["value"]
    spacing = spec["geometry"]["nominal_pair_spacing"]["value"] if spacing_um is None else spacing_um
    signals, _, _, _, ground = expected_shapes(contract, spacing)
    config = load(directory / "palace.json")
    tags, coords, tet_ids, tets, surfaces, volumes = read_mesh(directory / "layered.msh")
    limit, tol = plan["limits"], plan["tolerances"]
    checks.require("unique-resolved-nodes", len(np.unique(tags)) == len(tags) and np.isin(tets, tags).all(), len(tags))
    checks.require("mesh-admission", len(tags) <= limit["mesh_max_nodes"] and len(tets) <= limit["mesh_max_tetrahedra"],
                   dict(nodes=len(tags), tetrahedra=len(tets)))
    points = coords[np.searchsorted(tags, tets)]
    determinant, quality, aspect = quality_metrics(points)
    checks.require("positive-volume", bool(np.isfinite(determinant).all() and np.all(determinant > 0)), float(determinant.min()))
    checks.require("shape-guard", bool(np.isfinite(quality).all() and np.isfinite(aspect).all() and
        quality.min() >= limit["minimum_mean_ratio"] and aspect.max() <= limit["maximum_edge_over_min_altitude"]),
        dict(minimum_mean_ratio=float(quality.min()), maximum_edge_over_min_altitude=float(aspect.max())))
    chip = np.array(spec["geometry"]["chip_size"]["value"])/1000
    thickness = spec["stack"]["substrate"]["thickness"]["value"]/1000
    glass = spec["stack"]["cover"]["thickness"]["value"]/1000
    padding = plan["exterior"]["lateral_padding_um"]/1000
    minimum = np.array([-chip[0]/2-padding, -chip[1]/2-padding, -thickness-plan["exterior"]["below_substrate_um"]/1000])
    maximum = np.array([chip[0]/2+padding, chip[1]/2+padding, glass+plan["exterior"]["above_top_ground_um"]/1000])
    checks.require("outer-domain-bounds", np.allclose(coords.min(axis=0), minimum, rtol=0, atol=tol["coordinate_abs_mm"]) and
        np.allclose(coords.max(axis=0), maximum, rtol=0, atol=tol["coordinate_abs_mm"]), dict(min_mm=minimum.tolist(), max_mm=maximum.tolist()))
    checks.require("three-explicit-materials", set(volumes) == {1, 2, 3}, sorted(volumes))
    material_by_element = {}
    for attr, group in volumes.items():
        for element in group["elements"]:
            if element in material_by_element:
                raise ValueError("Duplicated material assignment")
            material_by_element[element] = attr
    checks.require("complete-material-assignment", set(material_by_element) == set(tet_ids), len(material_by_element))
    material = np.array([material_by_element[tag] for tag in tet_ids])
    checks.require("material-spatial-ownership", np.array_equal(material, expected_material(points, chip, thickness, glass)),
                   "Silicon below z=0, glass above z=0, vacuum outside finite chip/stack")
    expected_volumes = {2: float(np.prod(chip)*thickness), 3: float(np.prod(chip)*glass)}
    expected_volumes[1] = float(np.prod(maximum-minimum)-sum(expected_volumes.values()))
    volume_metrics = {}
    for attr, expected in expected_volumes.items():
        observed = float(determinant[material == attr].sum()/6)
        checks.require(f"material-volume-{attr}", abs(observed-expected) <= tol["volume_abs_mm3"], dict(observed_mm3=observed, expected_mm3=expected))
        volume_metrics[str(attr)] = dict(name=volumes[attr]["name"], volume_mm3=observed, tetrahedra=int(np.sum(material == attr)))
    expected_epsilon = {1: 1.0, 2: spec["stack"]["substrate"]["relative_permittivity"]["value"],
                        3: spec["stack"]["cover"]["relative_permittivity"]["value"]}
    actual_epsilon = {attr: row["Permittivity"] for row in config["Domains"]["Materials"] for attr in row["Attributes"]}
    checks.require("configuration-permittivities", actual_epsilon == expected_epsilon, actual_epsilon)

    all_faces = np.sort(np.concatenate([tets[:, list(face)] for face in ((0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3))]), axis=1)
    faces, inverse, counts = np.unique(all_faces, axis=0, return_inverse=True, return_counts=True)
    checks.require("manifold-tetrahedral-faces", bool(np.all(counts <= 2)), dict(max_incidence=int(counts.max())))
    low, high = np.full(len(faces), 99, dtype=np.int32), np.zeros(len(faces), dtype=np.int32)
    np.minimum.at(low, inverse, np.tile(material, 4))
    np.maximum.at(high, inverse, np.tile(material, 4))
    face_lookup = face_keys(faces)
    referenced, outer_faces = [], []
    for attr, group in surfaces.items():
        requested = face_keys(group["nodes"])
        indices = np.searchsorted(face_lookup, requested)
        valid = bool(np.all(indices < len(faces)))
        if valid:
            valid = bool(np.array_equal(face_lookup[indices], requested))
        checks.require(f"conforming-surface-{attr}", valid, dict(triangles=len(indices)))
        referenced.extend(indices.tolist())
        exterior = 111 <= attr <= 116
        if exterior:
            outer_faces.extend(indices.tolist())
        expected_pair = (1, 1) if exterior else (1, 3) if attr in (102, 204) else (1, 2) if attr in (202, 203) else (2, 3)
        checks.require(f"surface-adjacency-{attr}", bool(np.all(counts[indices] == (1 if exterior else 2)) and
            np.all(low[indices] == expected_pair[0]) and np.all(high[indices] == expected_pair[1])),
            dict(material_pair=expected_pair, face_incidence=1 if exterior else 2))
    checks.require("exclusive-boundary-tags", len(referenced) == len(set(referenced)), len(referenced))
    checks.require("complete-outer-boundary", set(outer_faces) == set(np.flatnonzero(counts == 1)), len(outer_faces))
    checks.require("complete-material-interfaces", set(np.flatnonzero(low != high)) <= set(referenced), int(np.sum(low != high)))
    expected_surfaces = {1, 2, 3, 4, 101, 102, *range(111, 117), 201, 202, 203, 204}
    checks.require("explicit-surface-map", set(surfaces) == expected_surfaces, sorted(surfaces))
    ground_attrs = set(config["Boundaries"]["Ground"]["Attributes"])
    checks.require("physical-versus-truncation-ground", ground_attrs == {101, 102, *range(111, 117)}, sorted(ground_attrs))
    checks.require("bare-substrate-not-grounded", not ground_attrs.intersection({201, 202, 203, 204}), "Material interfaces omitted from voltage BCs")
    wanted_terminals = [dict(Index=i, Attributes=[i]) for i in range(1, 5)]
    checks.require("ordered-four-terminals", config["Boundaries"]["Terminal"] == wanted_terminals, wanted_terminals)
    checks.require("two-sided-flux", config["Boundaries"]["Postprocessing"]["SurfaceFlux"] ==
        [dict(**row, Type="Electric", TwoSided=True) for row in wanted_terminals], "Actual-voltage normalized flux expected in later solve")
    grounded_nodes = set(np.concatenate([surfaces[attr]["nodes"].ravel() for attr in ground_attrs]))
    terminal_nodes = []
    for index, name in enumerate(spec["geometry"]["terminal_order"], 1):
        polygon, xyz = triangle_union(surfaces[index], tags, coords)
        checks.require(f"signal-shape-{name}", polygon.symmetric_difference(signals[name]).area <= tol["area_abs_mm2"] and
                       abs(xyz[:, :, 2]).max() <= tol["coordinate_abs_mm"], dict(area_mm2=polygon.area))
        nodes = set(surfaces[index]["nodes"].ravel())
        checks.require(f"signal-isolated-{name}", not nodes.intersection(grounded_nodes) and
                       all(not nodes.intersection(other) for other in terminal_nodes), len(nodes))
        terminal_nodes.append(nodes)
    footprint = box(-chip[0]/2, -chip[1]/2, chip[0]/2, chip[1]/2)
    for attr, reference, height in ((101, ground, 0), (102, footprint, glass), (202, footprint, -thickness)):
        polygon, xyz = triangle_union(surfaces[attr], tags, coords)
        checks.require(f"plane-coverage-{attr}", polygon.symmetric_difference(reference).area <= tol["area_abs_mm2"] and
                       abs(xyz[:, :, 2]-height).max() <= tol["coordinate_abs_mm"], dict(area_mm2=polygon.area, z_mm=height))
    expected_z = np.array(plan["mesh"]["glass_z_um"])/1000
    actual_z = np.unique(points[material == 3, :, 2])
    checks.require("resolved-glass-layers", len(actual_z) == len(expected_z) and np.allclose(actual_z, expected_z, rtol=0, atol=tol["coordinate_abs_mm"]), actual_z.tolist())
    for axis in range(3):
        for side, coordinate in enumerate((minimum[axis], maximum[axis])):
            attr = 111+2*axis+side
            p = coords[np.searchsorted(tags, surfaces[attr]["nodes"])]
            area = np.linalg.norm(np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]), axis=1).sum()/2
            checks.require(f"outer-face-geometry-{attr}", abs(p[:, :, axis]-coordinate).max() <= tol["coordinate_abs_mm"] and
                abs(area-np.prod(np.delete(maximum-minimum, axis))) <= tol["area_abs_mm2"], float(area))
    edges = np.unique(np.sort(np.concatenate([tets[:, [i, j]] for i in range(4) for j in range(i)]), axis=1), axis=0)
    p2_dof = len(tags) + len(edges)
    checks.require("prospective-p2-size", p2_dof <= limit["prospective_H1_dof_ceiling"], p2_dof)
    checks.require("mesh-units-and-order", config["Model"]["L0"] == .001 and config["Solver"]["Order"] == 2, "mm geometry, H1 p2")
    checks.require("no-hidden-mesh-rewrite", all(config["Model"][key] is False for key in
        ("CrackInternalBoundaryElements", "RefineCrackElements", "AddInterfaceBoundaryElements")), "Explicit internal boundaries, conforming H1 potential")
    return dict(nodes=len(tags), tetrahedra=len(tets), material_metrics=volume_metrics,
        glass_planes_um=(actual_z*1000).tolist(), geometric_H1_p2_dof=p2_dof,
        shape_metrics=dict(minimum_mean_ratio=float(quality.min()), maximum_edge_over_min_altitude=float(aspect.max()),
            mean_ratio_percentiles=np.percentile(quality, [1, 50, 99]).tolist()),
        boundary_roles=dict(physical_ground=[101, 102], numerical_far_potential=list(range(111, 117)), bare_interfaces=[201, 202, 203, 204]),
        mesh_sha256=hashlib.sha256((directory / "layered.msh").read_bytes()).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--plan", type=Path, default=PLAN)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    checks, result = Checks(), {}
    try:
        result.update(audit(args.directory, args.plan, checks), status="PASS")
    except Exception as error:
        result.update(status="FAIL", error=str(error))
    result.update(checks=checks.rows, scope="Serialized mesh/material/boundary implementation only; not EM convergence or hardware validation")
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: value for key, value in result.items() if key != "checks"}, indent=2))
    if result["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
