"""Independent E3 readback: analytic rectangles, saved mesh and solver interfaces."""

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import numpy as np
from shapely import normalize, set_precision, union_all, wkt
from shapely.geometry import LineString, Point, Polygon, box
import yaml

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def canonical_hash(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def normalized_config(config):
    result = deepcopy(config)
    result["Model"]["Mesh"] = "<mesh-file>"
    result["Problem"]["Output"] = "<output-directory>"
    return result


class Checks:
    def __init__(self):
        self.rows = []

    def require(self, name, condition, observed):
        self.rows.append(dict(check_id=name, status="PASS" if condition else "FAIL", observed=observed))
        if not condition:
            raise ValueError(f"{name}: {observed}")


def expected_shapes(contract, spacing):
    """Independent rectangular construction; does not call the geometry generator."""
    g = contract["geometry"]
    length, width, gap = [g[key]["value"] / 1000 for key in ("cross_length", "cross_width", "cross_gap")]
    px = 2 * length + g["intended_tip_gap"]["value"] / 1000
    py = 2 * length + spacing / 1000
    shapes, clearances, junctions, centers = {}, {}, {}, {}
    for node in g["nodes"]:
        x = (-1 if node["column"] == "left" else 1) * px / 2
        y = (-1 if node["row"] == "lower" else 1) * py / 2
        name = node["id"]
        shapes[name] = union_all([box(x-length, y-width/2, x+length, y+width/2),
                                  box(x-width/2, y-length, x+width/2, y+length)])
        clearances[name] = union_all([box(x-length-gap, y-width/2-gap, x+length+gap, y+width/2+gap),
                                      box(x-width/2-gap, y-length-gap, x+width/2+gap, y+length+gap)])
        if node["orientation_deg"] not in (0, 180):
            raise ValueError("Independent E3 reference supports only the contracted 0/180 degree orientations")
        direction = -1 if node["orientation_deg"] == 0 else 1
        junctions[name] = LineString([(x, y+direction*length), (x, y+direction*(length+gap))])
        centers[name] = [x, y]
    sx, sy = np.asarray(g["chip_size"]["value"]) / 1000
    cx, cy, _ = np.asarray(g["chip_center"]["value"]) / 1000
    chip = box(cx-sx/2, cy-sy/2, cx+sx/2, cy+sy/2)
    ground = chip.difference(union_all(list(clearances.values())))
    return shapes, clearances, junctions, centers, ground


def verify_planar(export, contract, plan, spacing, checks):
    geometry = load(export / "geometry.json")
    placement = load(export / "placement.json")
    tol = plan["tolerances"]["coordinate_abs_mm"]
    area_tol = plan["tolerances"]["area_abs_mm2"]
    expected, clearance, jjs, centers, ground = expected_shapes(contract, spacing)
    checks.require("G3-P01-units-and-spacing", geometry["units"] == "mm" and placement["spacing_um"] == spacing,
                   dict(units=geometry["units"], spacing_um=placement["spacing_um"]))
    metals = [row for row in geometry["polygons"] if row["subtract"] is False]
    cuts = [row for row in geometry["polygons"] if row["subtract"] is True]
    checks.require("G3-P02-four-islands-and-clearances", len(metals) == len(cuts) == len(geometry["jj_rows"]) == 4,
                   dict(metals=len(metals), clearances=len(cuts), junctions=len(geometry["jj_rows"])))
    ids, actual, canonical, metrics = {}, {}, {}, {}
    for name, reference in expected.items():
        candidates = [row for row in metals if wkt.loads(row["wkt"]).contains(Point(centers[name]))]
        checks.require(f"G3-P03-owner-{name}", len(candidates) == 1, dict(matching_islands=len(candidates)))
        row = candidates[0]
        component = row["component"]
        cut = [r for r in cuts if r["component"] == component]
        jj = [r for r in geometry["jj_rows"] if r["component"] == component]
        checks.require(f"G3-P04-component-{name}", len(cut) == len(jj) == 1, dict(component=component))
        shape, etch, junction = wkt.loads(row["wkt"]), wkt.loads(cut[0]["wkt"]), wkt.loads(jj[0]["wkt"])
        errors = dict(metal_area_difference_mm2=shape.symmetric_difference(reference).area,
                      etch_area_difference_mm2=etch.symmetric_difference(clearance[name]).area,
                      metal_boundary_error_mm=shape.hausdorff_distance(reference),
                      jj_endpoint_error_mm=junction.hausdorff_distance(jjs[name]))
        checks.require(f"G3-P05-shape-and-JJ-{name}", shape.is_valid and etch.is_valid and
            errors["metal_area_difference_mm2"] <= area_tol and errors["etch_area_difference_mm2"] <= area_tol and
            errors["metal_boundary_error_mm"] <= tol and errors["jj_endpoint_error_mm"] <= tol, errors)
        checks.require(f"G3-P06-position-{name}", np.max(np.abs(np.asarray(placement["centers_mm"][name])-centers[name])) <= tol,
                       dict(center_mm=placement["centers_mm"][name]))
        endpoints = [Point(xy) for xy in junction.coords]
        gap = contract["geometry"]["cross_gap"]["value"] / 1000
        checks.require(f"G3-P07-open-junction-{name}", len(endpoints) == 2 and
            endpoints[0].distance(shape) <= tol and endpoints[1].distance(ground) <= tol and
            abs(junction.length-gap) <= tol and junction.intersection(shape).length <= tol and
            junction.intersection(ground).length <= tol, dict(length_mm=junction.length))
        actual[name], ids[name], metrics[name] = shape, component, dict(area_mm2=shape.area, **errors)
        grid = plan["tolerances"]["canonical_coordinate_grid_mm"]
        canonical[name] = dict(component=component, metal=normalize(set_precision(shape, grid)).wkb_hex,
                               clearance=normalize(set_precision(etch, grid)).wkb_hex,
                               junction=normalize(set_precision(junction, grid)).wkb_hex)
    actual_ground = wkt.loads(geometry["ground_wkt"])
    checks.require("G3-P08-connected-ground", actual_ground.is_valid and actual_ground.geom_type == "Polygon" and
        actual_ground.symmetric_difference(ground).area <= area_tol, dict(ground_area_mm2=actual_ground.area))
    names = list(actual)
    checks.require("G3-P09-no-shorts", len(set(ids.values())) == 4 and all(
        actual[name].distance(actual_ground) > tol for name in names) and all(
        actual[a].distance(actual[b]) > tol for i, a in enumerate(names) for b in names[i+1:]), ids)
    intended = [actual[a].distance(actual[b]) * 1000 for a, b in contract["geometry"]["intended_edges"]]
    rows = [actual["X0"].distance(actual["X1"])*1000, actual["D4"].distance(actual["D5"])*1000]
    checks.require("G3-P10-gaps", all(abs(x-contract["geometry"]["intended_tip_gap"]["value"]) <= tol*1000 for x in intended)
        and all(abs(x-spacing) <= tol*1000 for x in rows), dict(intended_gap_um=intended, row_gap_um=rows))
    canonical["ground"] = normalize(set_precision(actual_ground, plan["tolerances"]["canonical_coordinate_grid_mm"])).wkb_hex
    return dict(canonical_geometry_sha256=canonical_hash(canonical), component_ids=ids, shape_metrics=metrics,
                intended_gaps_um=intended, row_gaps_um=rows, placement=placement), actual, actual_ground


def verify_config(config, terminals, contract, checks):
    checks.require("G3-C01-explicit-units-and-method", config["Model"]["L0"] == 0.001 and
        config["Problem"]["Type"] == "Electrostatic" and config["Solver"]["Order"] == contract["validation"]["fem_order"]["value"],
        dict(L0=config["Model"]["L0"], order=config["Solver"]["Order"]))
    order = contract["geometry"]["terminal_order"]
    wanted = [dict(Index=i+1, Attributes=terminals["signals"][name]) for i, name in enumerate(order)]
    checks.require("G3-C02-terminal-order", config["Boundaries"]["Terminal"] == wanted and list(terminals["signals"]) == order, wanted)
    ground = set(config["Boundaries"]["Ground"]["Attributes"])
    signal = [tag for row in wanted for tag in row["Attributes"]]
    checks.require("G3-C03-exclusive-terminal-attributes", len(signal) == len(set(signal)) and not ground.intersection(signal),
                   dict(signal_attributes=signal, ground_attributes=sorted(ground)))
    wanted_flux = [dict(**row, Type="Electric", TwoSided=True) for row in wanted]
    checks.require("G3-C04-charge-convention", config["Boundaries"]["Postprocessing"]["SurfaceFlux"] == wanted_flux,
                   "Two-sided electric flux over exactly the signal terminals")


def read_mesh(path):
    import gmsh
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    try:
        gmsh.open(str(path))
        tags, coords, _ = gmsh.model.mesh.getNodes()
        order = np.argsort(tags)
        tags, coords = tags[order].astype(np.int64), coords.reshape(-1, 3)[order]
        types, element_ids, element_nodes = gmsh.model.mesh.getElements(3)
        if list(types) != [4]:
            raise ValueError(f"Expected P1 tetrahedra only, received {types}")
        tet_ids = element_ids[0].astype(np.int64)
        tets = element_nodes[0].reshape(-1, 4).astype(np.int64)
        surfaces, volumes = {}, {}
        for dim, tag in gmsh.model.getPhysicalGroups():
            group = dict(name=gmsh.model.getPhysicalName(dim, tag), elements=[], nodes=[])
            for entity in gmsh.model.getEntitiesForPhysicalGroup(dim, tag):
                kinds, ids, nodes = gmsh.model.mesh.getElements(dim, int(entity))
                for kind, eid, nid in zip(kinds, ids, nodes):
                    if kind != (2 if dim == 2 else 4):
                        raise ValueError(f"Unsupported serialized element type: {kind}")
                    group["elements"].extend(map(int, eid))
                    group["nodes"].extend(nid.reshape(-1, 3 if dim == 2 else 4).tolist())
            group["nodes"] = np.asarray(group["nodes"], dtype=np.int64)
            (surfaces if dim == 2 else volumes)[int(tag)] = group
        return tags, coords, tet_ids, tets, surfaces, volumes
    finally:
        gmsh.finalize()


def triangle_union(group, tags, coords):
    points = coords[np.searchsorted(tags, group["nodes"])]
    return union_all([Polygon(triangle[:, :2]) for triangle in points]), points


def verify_mesh(path, config, terminals, actual, ground, contract, plan, checks):
    tags, coords, tet_ids, tets, surfaces, volumes = read_mesh(path)
    lim, tol = plan["resource_limits"], plan["tolerances"]
    checks.require("G3-M01-serialized-mesh-budget", 0 < len(tags) <= lim["mesh_max_nodes"] and 0 < len(tets) <= lim["mesh_max_tetrahedra"],
                   dict(nodes=len(tags), tetrahedra=len(tets)))
    checks.require("G3-M02-node-identities", len(np.unique(tags)) == len(tags) and bool(np.isin(tets, tags).all()),
                   "Unique serialized nodes; all volume nodes resolved")
    points = coords[np.searchsorted(tags, tets)]
    det = np.linalg.det(points[:, 1:] - points[:, 0:1])
    checks.require("G3-M03-positive-elements", bool(np.isfinite(det).all() and (det > 0).all()),
                   dict(minimum_signed_six_volume_mm3=float(det.min())))
    faces = np.concatenate([tets[:, list(face)] for face in ((0,1,2),(0,1,3),(0,2,3),(1,2,3))])
    faces = np.sort(faces, axis=1)
    unique_faces, counts = np.unique(faces, axis=0, return_counts=True)
    checks.require("G3-M04-manifold-volume-faces", bool(np.all(counts <= 2)),
                   dict(exterior_faces=int(np.sum(counts == 1)), interior_faces=int(np.sum(counts == 2)), max_incidence=int(counts.max())))
    face_set = set(map(tuple, unique_faces))
    exterior = set(map(tuple, unique_faces[counts == 1]))
    all_surface_faces = [tuple(sorted(face)) for group in surfaces.values() for face in group["nodes"]]
    checks.require("G3-M05-surface-volume-conformity", bool(all_surface_faces) and all(face in face_set for face in all_surface_faces),
                   dict(physical_surface_triangles=len(all_surface_faces)))
    recorded_ids = [tag for group in volumes.values() for tag in group["elements"]]
    checks.require("G3-M06-material-partition", len(recorded_ids) == len(tet_ids) and len(set(recorded_ids)) == len(tet_ids)
                   and set(recorded_ids) == set(map(int, tet_ids)), "Every tetrahedron belongs to exactly one material")
    material_lookup = {item["Attributes"][0]: item for item in config["Domains"]["Materials"] if len(item["Attributes"]) == 1}
    checks.require("G3-M07-no-implicit-material", set(material_lookup) == set(volumes) and len(volumes) == 2,
                   dict(volume_attributes=sorted(volumes), material_attributes=sorted(material_lookup)))
    g, s = contract["geometry"], contract["stack"]
    sx, sy = np.asarray(g["chip_size"]["value"], dtype=float)/1000
    thickness = s["substrate_thickness"]["value"]/1000
    padding = s["outer_xy_padding"]["value"]/1000
    ztop, zbottom = s["vacuum_above"]["value"]/1000, -thickness-s["vacuum_below_substrate"]["value"]/1000
    minimum, maximum = np.array([-sx/2-padding, -sy/2-padding, zbottom]), np.array([sx/2+padding, sy/2+padding, ztop])
    checks.require("G3-M08-enclosure-bounds", bool(np.max(abs(coords.min(axis=0)-minimum)) <= tol["coordinate_abs_mm"] and
                   np.max(abs(coords.max(axis=0)-maximum)) <= tol["coordinate_abs_mm"]), dict(min_mm=coords.min(axis=0).tolist(), max_mm=coords.max(axis=0).tolist()))
    material_metrics = {}
    for attribute, group in volumes.items():
        p = coords[np.searchsorted(tags, group["nodes"])]
        volume = np.linalg.det(p[:, 1:]-p[:, 0:1]).sum()/6
        silicon = group["name"] == "dielectric_substrate"
        expected_volume = sx*sy*thickness if silicon else float(np.prod(maximum-minimum)-sx*sy*thickness)
        epsilon = s["relative_permittivity"]["value"] if silicon else s["superstrate_permittivity"]["value"]
        centroids = p.mean(axis=1)
        inside_si = (np.abs(centroids[:,0]) < sx/2) & (np.abs(centroids[:,1]) < sy/2) & (centroids[:,2] < 0) & (centroids[:,2] > -thickness)
        material_ok = group["name"] in {"dielectric_substrate", "air_box"} and material_lookup[attribute]["Permittivity"] == epsilon
        material_ok &= abs(volume-expected_volume) <= tol["volume_abs_mm3"]
        material_ok &= bool(inside_si.all() if silicon else not inside_si.any())
        checks.require(f"G3-M09-material-{group['name']}", material_ok,
                       dict(volume_mm3=float(volume), expected_mm3=expected_volume, permittivity=material_lookup[attribute]["Permittivity"]))
        material_metrics[group["name"]] = dict(volume_mm3=float(volume), tetrahedra=len(group["elements"]), permittivity=epsilon)
    # Check actual conductor surfaces against the independent planar polygons.
    conductor_metrics = {}
    for name, polygon in actual.items():
        attributes = terminals["signals"][name]
        checks.require(f"G3-M10-terminal-present-{name}", all(attr in surfaces for attr in attributes), dict(attributes=attributes))
        groups = [triangle_union(surfaces[attr], tags, coords) for attr in attributes]
        union = union_all([group[0] for group in groups])
        zerror = max(float(np.abs(group[1][:,:,2]).max()) for group in groups)
        difference = polygon.symmetric_difference(union).area
        checks.require(f"G3-M11-terminal-coverage-{name}", difference <= tol["area_abs_mm2"] and zerror <= tol["coordinate_abs_mm"],
                       dict(symmetric_difference_mm2=float(difference), z_error_mm=zerror, covered_area_mm2=float(union.area)))
        conductor_metrics[name] = dict(attributes=attributes, area_mm2=float(union.area), coverage_difference_mm2=float(difference))
    outer_faces, outer_attributes = set(), set()
    for dimension, axis in enumerate("xyz"):
        for side, boundary in (("neg", minimum[dimension]), ("pos", maximum[dimension])):
            matches = [(tag, group) for tag, group in surfaces.items() if group["name"] == f"{axis}_{side}"]
            checks.require(f"G3-M12-boundary-label-{axis}-{side}", len(matches) == 1, dict(matches=len(matches)))
            attr, group = matches[0]
            p = coords[np.searchsorted(tags, group["nodes"])]
            area = np.linalg.norm(np.cross(p[:,1]-p[:,0], p[:,2]-p[:,0]), axis=1).sum()/2
            expected_area = np.prod(np.delete(maximum-minimum, dimension))
            checks.require(f"G3-M13-boundary-geometry-{axis}-{side}", float(np.abs(p[:,:,dimension]-boundary).max()) <= tol["coordinate_abs_mm"]
                           and abs(area-expected_area) <= tol["area_abs_mm2"], dict(area_mm2=float(area), expected_mm2=float(expected_area)))
            outer_attributes.add(attr); outer_faces.update(tuple(sorted(face)) for face in group["nodes"])
    checks.require("G3-M14-complete-exterior", outer_faces == exterior, dict(named_faces=len(outer_faces), exterior_faces=len(exterior)))
    ground_attributes = set(config["Boundaries"]["Ground"]["Attributes"])
    sheet_attributes = ground_attributes - outer_attributes
    checks.require("G3-M15-ground-boundary-partition", outer_attributes <= ground_attributes and len(sheet_attributes) == 1,
                   dict(outer=sorted(outer_attributes), sheet=sorted(sheet_attributes)))
    sheet, points = triangle_union(surfaces[next(iter(sheet_attributes))], tags, coords)
    checks.require("G3-M16-ground-sheet-coverage", ground.symmetric_difference(sheet).area <= tol["area_abs_mm2"]
                   and float(np.abs(points[:,:,2]).max()) <= tol["coordinate_abs_mm"],
                   dict(ground_coverage_difference_mm2=float(ground.symmetric_difference(sheet).area)))
    return dict(nodes=len(tags), tetrahedra=len(tets), minimum_signed_six_volume_mm3=float(det.min()),
                material_metrics=material_metrics, conductor_metrics=conductor_metrics,
                mesh_sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def audit(export, spacing, output):
    contract = yaml.safe_load((ROOT/"configs/hardware.yaml").read_text())
    plan = load(ROOT/"configs/e3_geometry.json")
    checks, result = Checks(), dict(spacing_um=spacing)
    try:
        planar, actual, ground = verify_planar(export, contract, plan, spacing, checks)
        config, terminals = load(export/"motif/motif.json"), load(export/"terminals.json")
        verify_config(config, terminals, contract, checks)
        mesh = verify_mesh(export/"motif/motif.msh", config, terminals, actual, ground, contract, plan, checks)
        schedule = load(ROOT/contract["baseline_schedule"])
        for a,b in contract["geometry"]["intended_edges"]:
            checks.require(f"G3-I01-frozen-edge-{a}-{b}", any(item["basis"] == a[0] and item["check_row"] == int(a[1:])
                           and item["data_q"] == int(b[1:]) for item in schedule["layers"][contract["geometry"]["reference_layer"]-1]),
                           dict(edge=f"{a}-{b}", layer=contract["geometry"]["reference_layer"]))
        id_map = [dict(qubit_id=node["id"], stim_id=node["stim_id"] , component_id=planar["component_ids"][node["id"]],
                       terminal_index=i+1, boundary_attributes=terminals["signals"][node["id"]],
                       junction_id=f"JJ_EFFECTIVE_{node['id']}_GND")
                  for i,node in enumerate(contract["geometry"]["nodes"])]
        result.update(status="PASS", planar=planar, mesh=mesh, id_map=id_map,
                      canonical_config_sha256=canonical_hash(normalized_config(config)),
                      terminal_map_sha256=canonical_hash(terminals),
                      physical_scope="Four-island local motif only; ideal electrical interfaces, not gate quality or EM accuracy")
    except Exception as error:
        result.update(status="FAIL", error=str(error))
    result["checks"] = checks.rows
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False); stream.write("\n")
    print(json.dumps(dict(status=result["status"], spacing_um=spacing, checks=len(checks.rows), error=result.get("error")), indent=2))
    if result["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("--spacing-um", type=float, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    audit(args.export, args.spacing_um, args.output)
