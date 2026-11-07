"""Conforming layered tetrahedral mesh for the glass/top-ground BB8 variant."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from shapely import wkt
from shapely.geometry import Point, box
from shapely.ops import unary_union
import yaml

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "configs/glass_top_ground_geometry.json"
MATERIALS = {1: "vacuum", 2: "silicon", 3: "glass"}
SURFACES = {1: "X0", 2: "D4", 3: "X1", 4: "D5", 101: "coplanar_ground", 102: "top_ground",
            111: "outer_x_neg", 112: "outer_x_pos", 113: "outer_y_neg", 114: "outer_y_pos",
            115: "outer_z_neg", 116: "outer_z_pos", 201: "silicon_glass_gaps",
            202: "bare_substrate_bottom", 203: "bare_substrate_sides", 204: "glass_vacuum_sides"}


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_once(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def inputs(plan_path=PLAN):
    plan = load(plan_path)
    spec_path = ROOT / plan["stack_specification"]
    if sha(spec_path) != plan["stack_specification_sha256"]:
        raise ValueError("Stack specification changed")
    spec = yaml.safe_load(spec_path.read_text())
    for path, digest in ((ROOT / spec["base_contract"], spec["base_contract_sha256"]),
                         (ROOT / spec["geometry"]["source_geometry"], spec["geometry"]["source_geometry_sha256"])):
        if sha(path) != digest:
            raise ValueError(f"Frozen input changed: {path}")
    return plan, spec


def layers_um(plan, spec):
    mesh, stack = plan["mesh"], spec["stack"]
    bottom = -stack["substrate"]["thickness"]["value"]
    top = stack["cover"]["thickness"]["value"]
    parts = [mesh["lower_vacuum_z_um"], mesh["silicon_z_um"], mesh["glass_z_um"],
             [top + offset for offset in mesh["upper_vacuum_offsets_um"]]]
    expected = [(bottom - plan["exterior"]["below_substrate_um"], bottom), (bottom, 0),
                (0, top), (top, top + plan["exterior"]["above_top_ground_um"])]
    for part, (low, high) in zip(parts, expected):
        if len(part) < 2 or not np.all(np.diff(part) > 0) or not np.allclose([part[0], part[-1]], [low, high], rtol=0, atol=1e-10):
            raise ValueError("Layer coordinates do not match the declared stack/exterior")
    return np.array(parts[0] + [z for part in parts[1:] for z in part[1:]], dtype=float)


def planar_regions(spec, plan):
    geometry = load(ROOT / spec["geometry"]["source_geometry"])
    parent = yaml.safe_load((ROOT / spec["base_contract"]).read_text())
    from validate_e3_geometry import expected_shapes
    expected, _, _, centers, _ = expected_shapes(parent, spec["geometry"]["nominal_pair_spacing"]["value"])
    metals = {}
    for index, name in enumerate(spec["geometry"]["terminal_order"], 1):
        candidates = [wkt.loads(row["wkt"]) for row in geometry["polygons"]
                      if not row["subtract"] and wkt.loads(row["wkt"]).contains(Point(centers[name]))]
        if len(candidates) != 1 or candidates[0].symmetric_difference(expected[name]).area > 1e-12:
            raise ValueError(f"Signal ownership/shape mismatch: {name}")
        metals[index] = candidates[0]
    openings = unary_union([wkt.loads(row["wkt"]) for row in geometry["polygons"] if row["subtract"]])
    sx, sy = np.array(spec["geometry"]["chip_size"]["value"]) / 1000
    padding = plan["exterior"]["lateral_padding_um"] / 1000
    chip = box(-sx/2, -sy/2, sx/2, sy/2)
    outer = box(-sx/2-padding, -sy/2-padding, sx/2+padding, sy/2+padding)
    regions = {**metals, 0: openings.difference(unary_union(list(metals.values()))),
               5: chip.difference(openings), 6: outer.difference(chip)}
    if abs(sum(p.area for p in regions.values()) - outer.area) > 1e-10:
        raise ValueError("Planar regions do not partition the domain")
    return regions, chip, outer


def mesh_plane(regions, plan, output):
    import gmsh
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.NumThreads", 1)
        gmsh.option.setNumber("Mesh.MaxNumThreads2D", 1)
        gmsh.option.setNumber("Mesh.RandomSeed", 1)
        gmsh.option.setNumber("Mesh.Algorithm", 6)
        gmsh.option.setNumber("Mesh.MeshSizeFromPoints", 0)
        gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 0)
        gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
        gmsh.option.setNumber("Mesh.MshFileVersion", 2.2)
        gmsh.model.add("glass_planar_partition")
        points, lines, entities, signal_edges = {}, {}, {}, set()

        def loop(ring):
            coords = [tuple(round(float(x), 12) for x in xy[:2]) for xy in ring.coords[:-1]]
            tags = []
            for xy in coords:
                if xy not in points:
                    points[xy] = gmsh.model.geo.addPoint(*xy, 0)
                tags.append(points[xy])
            curves = []
            for a, b in zip(tags, tags[1:] + tags[:1]):
                key = tuple(sorted((a, b)))
                if key not in lines:
                    lines[key] = gmsh.model.geo.addLine(*key)
                curves.append(lines[key] if a < b else -lines[key])
            return gmsh.model.geo.addCurveLoop(curves), curves

        for role, region in regions.items():
            polygons = [region] if region.geom_type == "Polygon" else list(region.geoms)
            entities[role] = []
            for polygon in polygons:
                outer, curves = loop(polygon.exterior)
                holes = [loop(ring)[0] for ring in polygon.interiors]
                entities[role].append(gmsh.model.geo.addPlaneSurface([outer, *holes]))
                if 1 <= role <= 4:
                    signal_edges.update(map(abs, curves))
        gmsh.model.geo.synchronize()
        for role, surfaces in entities.items():
            gmsh.model.addPhysicalGroup(2, surfaces, role + 1, name=f"planar_role_{role}")
        distance = gmsh.model.mesh.field.add("Distance")
        gmsh.model.mesh.field.setNumbers(distance, "CurvesList", sorted(signal_edges))
        gmsh.model.mesh.field.setNumber(distance, "Sampling", 100)
        threshold = gmsh.model.mesh.field.add("Threshold")
        gmsh.model.mesh.field.setNumber(threshold, "InField", distance)
        for key, name in (("SizeMin", "in_plane_near_um"), ("SizeMax", "in_plane_far_um"),
                          ("DistMin", "distance_min_um"), ("DistMax", "distance_max_um")):
            gmsh.model.mesh.field.setNumber(threshold, key, plan["mesh"][name] / 1000)
        gmsh.model.mesh.field.setAsBackgroundMesh(threshold)
        gmsh.model.mesh.generate(2)
        gmsh.write(str(output / "planar.msh"))
        node_tags, xyz, _ = gmsh.model.mesh.getNodes()
        order = np.argsort(node_tags)
        node_tags, xy = node_tags[order], xyz.reshape(-1, 3)[order, :2]
        triangles, roles = [], []
        for role, surfaces in entities.items():
            for entity in surfaces:
                kinds, _, nodes = gmsh.model.mesh.getElements(2, entity)
                if list(kinds) != [2]:
                    raise ValueError("Only linear triangular planar elements are supported")
                tri = np.searchsorted(node_tags, nodes[0].reshape(-1, 3))
                triangles.append(tri)
                roles.extend([role] * len(tri))
        return xy, np.concatenate(triangles), np.array(roles, dtype=np.int32)
    finally:
        gmsh.finalize()


def column_tetrahedra(triangles, nodes_per_plane, layer):
    """Global vertex ordering makes adjacent prism side diagonals identical."""
    lower = np.sort(triangles, axis=1) + layer * nodes_per_plane
    upper = lower + nodes_per_plane
    a, b, c = lower.T
    aa, bb, cc = upper.T
    return np.stack([np.column_stack([a, b, c, cc]), np.column_stack([a, b, bb, cc]),
                     np.column_stack([a, aa, bb, cc])], axis=1).reshape(-1, 4)


def vertical_faces(edges, nodes_per_plane, layer):
    lower = np.sort(edges, axis=1) + layer * nodes_per_plane
    upper = lower + nodes_per_plane
    return np.stack([np.column_stack([lower[:, 0], lower[:, 1], upper[:, 1]]),
                     np.column_stack([lower[:, 0], upper[:, 1], upper[:, 0]])], axis=1).reshape(-1, 3)


def extrude(xy, triangles, roles, plan, spec):
    z = layers_um(plan, spec) / 1000
    n = len(xy)
    nt = 3 * len(triangles) * (len(z) - 1)
    if n * len(z) > plan["limits"]["mesh_max_nodes"] or nt > plan["limits"]["mesh_max_tetrahedra"]:
        raise MemoryError(f"Layered mesh forecast exceeds admission: nodes={n * len(z)}, tets={nt}")
    coords = np.vstack([np.column_stack([xy, np.full(n, height)]) for height in z])
    inside = roles != 6
    substrate_bottom = -spec["stack"]["substrate"]["thickness"]["value"] / 1000
    top = spec["stack"]["cover"]["thickness"]["value"] / 1000
    tets, material = [], []
    for layer, middle in enumerate((z[:-1] + z[1:]) / 2):
        tets.append(column_tetrahedra(triangles, n, layer))
        attr = np.ones(len(triangles), dtype=np.int32)
        if substrate_bottom < middle < 0:
            attr[inside] = 2
        elif 0 < middle < top:
            attr[inside] = 3
        material.append(np.repeat(attr, 3))
    tets, material = np.concatenate(tets), np.concatenate(material)
    p = coords[tets]
    det = np.linalg.det(p[:, 1:] - p[:, :1])
    negative = det < 0
    tets[negative, 1], tets[negative, 2] = tets[negative, 2].copy(), tets[negative, 1].copy()
    if np.any(abs(det) < 1e-20):
        raise ValueError("Degenerate tetrahedron in layered mesh")
    surfaces = {attr: [] for attr in SURFACES}
    plane_index = lambda height: int(np.flatnonzero(np.isclose(z, height, rtol=0, atol=1e-12))[0])
    zero = plane_index(0)
    for role in range(6):
        attr = 201 if role == 0 else 101 if role == 5 else role
        surfaces[attr].append(triangles[roles == role] + zero * n)
    surfaces[102].append(triangles[inside] + plane_index(top) * n)
    surfaces[202].append(triangles[inside] + plane_index(substrate_bottom) * n)
    surfaces[115].append(triangles.copy())
    surfaces[116].append(triangles + (len(z)-1) * n)
    all_edges = np.sort(np.concatenate([triangles[:, [0, 1]], triangles[:, [1, 2]], triangles[:, [0, 2]]]), axis=1)
    edges, inverse, counts = np.unique(all_edges, axis=0, return_inverse=True, return_counts=True)
    if np.max(counts) != 2:
        raise ValueError("Nonmanifold planar triangulation")
    edge_inside = np.zeros(len(edges), dtype=np.int32)
    np.add.at(edge_inside, inverse, np.tile(inside, 3))
    chip_edges = edges[(counts == 2) & (edge_inside == 1)]
    perimeter = edges[counts == 1]
    for axis in (0, 1):
        for side, coordinate in enumerate((xy[:, axis].min(), xy[:, axis].max())):
            chosen = perimeter[np.all(np.isclose(xy[perimeter, axis], coordinate, rtol=0, atol=1e-10), axis=1)]
            attr = 111 + 2*axis + side
            for layer in range(len(z)-1):
                surfaces[attr].append(vertical_faces(chosen, n, layer))
    for layer, middle in enumerate((z[:-1] + z[1:]) / 2):
        if substrate_bottom < middle < 0:
            surfaces[203].append(vertical_faces(chip_edges, n, layer))
        elif 0 < middle < top:
            surfaces[204].append(vertical_faces(chip_edges, n, layer))
    return coords, tets, material, {attr: np.concatenate(faces) for attr, faces in surfaces.items()}, z


def write_mesh(path, coords, tets, materials, surfaces):
    """Gmsh 2.2 ASCII, linear tetrahedra, explicit volume/surface physical tags."""
    with path.open("x") as stream:
        stream.write("$MeshFormat\n2.2 0 8\n$EndMeshFormat\n$PhysicalNames\n")
        stream.write(f"{len(MATERIALS) + len(SURFACES)}\n")
        for attr, name in MATERIALS.items():
            stream.write(f'3 {attr} "{name}"\n')
        for attr, name in SURFACES.items():
            stream.write(f'2 {attr} "{name}"\n')
        stream.write(f"$EndPhysicalNames\n$Nodes\n{len(coords)}\n")
        for index, xyz in enumerate(coords, 1):
            stream.write(f"{index} " + " ".join(f"{v:.17g}" for v in xyz) + "\n")
        count = len(tets) + sum(len(faces) for faces in surfaces.values())
        stream.write(f"$EndNodes\n$Elements\n{count}\n")
        index = 1
        for attr, faces in surfaces.items():
            for face in faces:
                stream.write(f"{index} 2 2 {attr} {attr} " + " ".join(str(int(v)+1) for v in face) + "\n")
                index += 1
        for tet, attr in zip(tets, materials):
            stream.write(f"{index} 4 2 {attr} {attr} " + " ".join(str(int(v)+1) for v in tet) + "\n")
            index += 1
        stream.write("$EndElements\n")


def palace_config(output, plan, spec):
    terminals = [dict(Index=i, Attributes=[i]) for i in range(1, 5)]
    epsilon = [1.0, spec["stack"]["substrate"]["relative_permittivity"]["value"],
               spec["stack"]["cover"]["relative_permittivity"]["value"]]
    return dict(Problem=dict(Type="Electrostatic", Verbose=2, Output=str((output / "postpro").resolve())),
        Model=dict(Mesh=str((output / "layered.msh").resolve()), L0=.001,
            Refinement=dict(UniformLevels=0, MaxIts=0, CrackInternalBoundaryElements=False,
                            RefineCrackElements=False, AddInterfaceBoundaryElements=False)),
        Domains=dict(Materials=[dict(Attributes=[attr], Permittivity=eps, Permeability=1.0, LossTan=0.0)
                                for attr, eps in zip(MATERIALS, epsilon)]),
        Boundaries=dict(Ground=dict(Attributes=[101, 102, *range(111, 117)]), Terminal=terminals,
            Postprocessing=dict(SurfaceFlux=[dict(**terminal, Type="Electric", TwoSided=True) for terminal in terminals])),
        Solver=dict(Order=plan["solver"]["field_order"], Electrostatic=dict(Save=0),
            Linear=dict(Type="BoomerAMG", KSPType="CG", Tol=plan["solver"]["linear_tolerance"],
                        MaxIts=plan["solver"]["linear_max_iterations"])))


def build(output, plan_path=PLAN):
    plan, spec = inputs(plan_path)
    output.mkdir(exist_ok=False)
    regions, chip, outer = planar_regions(spec, plan)
    xy, triangles, roles = mesh_plane(regions, plan, output)
    coords, tets, material, surfaces, z = extrude(xy, triangles, roles, plan, spec)
    write_mesh(output / "layered.msh", coords, tets, material, surfaces)
    write_once(output / "palace.json", palace_config(output, plan, spec))
    write_once(output / "geometry.json", dict(units="mm", chip_bounds=list(chip.bounds),
        outer_bounds=list(outer.bounds), regions={str(role): polygon.wkt for role, polygon in regions.items()},
        planes_z_mm=z.tolist(), terminal_order=spec["geometry"]["terminal_order"],
        source_geometry=spec["geometry"]["source_geometry"],
        material_attributes=MATERIALS, surface_attributes=SURFACES))
    write_once(output / "inventory.json", dict(planar_nodes=len(xy), planar_triangles=len(triangles),
        nodes=len(coords), tetrahedra=len(tets), z_layers=len(z)-1,
        material_tetrahedra={name: int(np.sum(material == attr)) for attr, name in MATERIALS.items()},
        mesh_sha256=sha(output / "layered.msh"), scope="Generated geometry; independent mesh audit required"))
    print(json.dumps(load(output / "inventory.json"), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--plan", type=Path, default=PLAN)
    args = parser.parse_args()
    build(args.output, args.plan)
