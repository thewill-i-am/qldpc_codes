"""E2/Part 3 local motif entry point. Physical imports stay in the isolated venv."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "external/SQDMetal"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("MPLBACKEND", "Agg")


def read_contract():
    import yaml
    return yaml.safe_load((ROOT / "configs/hardware.yaml").read_text())


def value(group, key):
    return group[key]["value"]


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def make_motif(contract, spacing=None):
    from qiskit_metal import designs
    from qiskit_metal.qlibrary.qubits.transmon_cross import TransmonCross
    g, stack = contract["geometry"], contract["stack"]
    s = value(g, "pair_spacing") if spacing is None else spacing
    if not 80 <= s <= 160:
        raise ValueError("Spacing outside the declared 80–160 um geometry range")
    design = designs.DesignPlanar({}, overwrite_enabled=True)
    for axis, size in zip("xy", value(g, "chip_size")):
        design.chips.main.size[f"size_{axis}"] = f"{size}um"
        design.chips.main.size[f"center_{axis}"] = "0um"
    design.chips.main.size.size_z = f"{-value(stack, 'substrate_thickness')}um"
    design.chips.main.size.center_z = "0um"
    px = 2*value(g, "cross_length") + value(g, "intended_tip_gap")
    py = 2*value(g, "cross_length") + s
    centers = {}
    for node in g["nodes"]:
        x = (-1 if node["column"] == "left" else 1)*px/2
        y = (-1 if node["row"] == "lower" else 1)*py/2
        centers[node["id"]] = [x/1000, y/1000]
        TransmonCross(design, node["id"], options=dict(
            pos_x=f"{x}um", pos_y=f"{y}um", orientation=str(node["orientation_deg"]),
            layer=str(value(g, "metal_layer")), connection_pads={},
            cross_length=f"{value(g, 'cross_length')}um", cross_width=f"{value(g, 'cross_width')}um",
            cross_gap=f"{value(g, 'cross_gap')}um"))
    design.rebuild()
    return design, centers, s


def make_record():
    from qiskit_metal import designs
    from qiskit_metal.qlibrary.qubits.transmon_cross import TransmonCross
    record = json.loads((ROOT / "data/reference_devices.json").read_text())["candidates"][2]
    options = record["original_record"]["design"]["design_options"]
    design = designs.DesignPlanar({}, overwrite_enabled=True)
    # Explicit 2 mm crop centered on the original-position device; original shape/options unchanged.
    design.chips.main.size.update(size_x="2mm", size_y="2mm", size_z="-280um",
                                  center_x=options["pos_x"], center_y=options["pos_y"], center_z="0um")
    TransmonCross(design, "database_row_2", options=options)
    design.rebuild()
    return design


def shape_manifest(design, out):
    from shapely.geometry import box
    from shapely.ops import unary_union
    table = design.qgeometry.tables["poly"]
    # Series.subtract is a pandas method; the boolean column must use key access.
    solids = [row.geometry for _, row in table.iterrows() if not bool(row["subtract"])]
    etches = [row.geometry for _, row in table.iterrows() if bool(row["subtract"])]
    if not solids or not etches:
        raise ValueError("Geometry must contain both signal metals and clearance polygons")
    sx = float(design.parse_value(design.chips.main.size.size_x))
    sy = float(design.parse_value(design.chips.main.size.size_y))
    cx = float(design.parse_value(design.chips.main.size.center_x))
    cy = float(design.parse_value(design.chips.main.size.center_y))
    ground = box(cx-sx/2, cy-sy/2, cx+sx/2, cy+sy/2).difference(unary_union(etches))
    checks = dict(valid_polygons=all(p.is_valid for p in solids+etches),
                  nonintersecting_islands=all(solids[i].intersection(solids[j]).area < 1e-14
                    for i in range(len(solids)) for j in range(i)),
                  one_connected_ground=ground.geom_type == "Polygon", no_ground_short=all(
                      p.intersection(ground).area < 1e-14 for p in solids))
    if not all(checks.values()):
        raise ValueError(f"Invalid planar ownership: {checks}")
    manifest = dict(units="mm", checks=checks,
                    polygons=[dict(component=int(row.component), name=row["name"], subtract=bool(row["subtract"]),
                                   wkt=row.geometry.wkt) for _, row in table.iterrows()], ground_wkt=ground.wkt,
                    jj_rows=[dict(component=int(row.component), wkt=row.geometry.wkt,
                                   meaning="symbolic open JJ gap, not metal or EJ measurement")
                             for _, row in design.qgeometry.tables["junction"].iterrows()])
    write_json(out / "geometry.json", manifest)
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7, 6))
    for _, row in table.iterrows():
        x, y = row.geometry.exterior.xy
        ax.plot(x, y, "--" if bool(row["subtract"]) else "-")
    ax.set(xlabel="x (mm)", ylabel="y (mm)", title="E2 planar motif: solid metal / dashed clearance")
    ax.set_aspect("equal")
    fig.tight_layout(); fig.savefig(out / "geometry.png", dpi=140); plt.close(fig)
    return manifest


def prepare(design, out, name, contract, centers=None):
    import gmsh
    from SQDMetal.PALACE.Capacitance_Simulation import PALACE_Capacitance_Simulation
    from SQDMetal.Utilities.Materials import Material
    g, s, v = contract["geometry"], contract["stack"], contract["validation"]
    gmsh.initialize()
    sim = PALACE_Capacitance_Simulation(name=name, metal_design=design,
        sim_parent_directory=str(out)+"/", mode="PC", meshing="GMSH", create_files=True,
        user_options=dict(dielectric_material=Material(permittivity=value(s,"relative_permittivity"), loss_tangent=0),
                          topping_material="vacuum", solver_order=value(v,"fem_order"),
                          solver_tol=value(v,"solver_tolerance"), solver_maxits=value(v,"solver_max_iterations"),
                          solns_to_save=0, num_cpus=1, num_threads=1, gmsh_verbosity=2,
                          fillet_resolution=value(g,"fillet_resolution"), gmsh_dist_func_discretisation=value(g,"distance_sampling")))
    sim.add_metallic(1); sim.add_ground_plane()
    pad = value(s,"outer_xy_padding")*1e-6
    sim.set_xBoundary_as_absolute(pad,pad); sim.set_yBoundary_as_absolute(pad,pad)
    sim.set_zBoundary_as_absolute(value(s,"vacuum_below_substrate")*1e-6,value(s,"vacuum_above")*1e-6)
    sim.fine_mesh_components(list(design.components.keys()), min_size=value(g,"fine_mesh_min")*1e-6,
                            max_size=value(g,"fine_mesh_max")*1e-6,
                            taper_dist_min=value(g,"taper_distance_min")*1e-6,
                            taper_dist_max=value(g,"taper_distance_max")*1e-6, metals_only=False)
    sim.prepare_simulation()
    path = out / name / f"{name}.json"
    config = json.loads(path.read_text())
    nodes = len(gmsh.model.mesh.getNodes()[0])
    types, tags, _ = gmsh.model.mesh.getElements(3)
    tets = sum(len(t) for t in tags)
    sizes = dict(nodes=nodes, tetrahedra=tets, element_types=types.tolist(),
                 physical_groups=[dict(dimension=d, tag=t, name=gmsh.model.getPhysicalName(d,t)) for d,t in gmsh.model.getPhysicalGroups()])
    write_json(out / "mesh_inventory.json", sizes)
    gmsh.finalize()
    if nodes > value(contract["resources"],"mesh_max_nodes") or tets > value(contract["resources"],"mesh_max_tetrahedra"):
        raise MemoryError(f"Registered mesh admission exceeded; no PDE launched: {sizes}")
    # Preserve the library export, then make the primary grounded-node convention explicit.
    terminals = config["Boundaries"]["Terminal"]
    write_json(out / "sqd_export_config.json", config)
    polys = sim._cur_cap_terminals
    ground_index = max(range(len(polys)), key=lambda i: polys[i].area)
    mapping = {}
    if centers is not None:
        from shapely.geometry import Point
        for node_id in contract["geometry"]["terminal_order"]:
            matches = [i for i,p in enumerate(polys) if p.contains(Point(centers[node_id]))]
            if len(matches) != 1 or matches[0] == ground_index:
                raise ValueError(f"Ambiguous conductor ownership for {node_id}: {matches}")
            mapping[node_id] = terminals[matches[0]]["Attributes"]
        if len({tuple(attrs) for attrs in mapping.values()}) != len(centers):
            raise ValueError("Signal terminals merged")
        config["Boundaries"]["Ground"]["Attributes"] += terminals[ground_index]["Attributes"]
        config["Boundaries"]["Terminal"] = [dict(Index=i+1,Attributes=attrs) for i,attrs in enumerate(mapping.values())]
        # v0.16.0: sheet conductors are internal boundaries; net charge needs
        # the opposite-normal sum, not the default one-sided average.
        config["Boundaries"]["Postprocessing"]["SurfaceFlux"] = [dict(Index=i+1,Attributes=attrs,Type="Electric",TwoSided=True) for i,attrs in enumerate(mapping.values())]
    config["Model"]["Mesh"] = str((out/name/f"{name}.msh").resolve())
    config["Problem"]["Output"] = str((out/name/"postpro").resolve())
    write_json(path, config)
    write_json(out/"terminals.json", dict(signals=mapping, ground_attributes=config["Boundaries"]["Ground"]["Attributes"],
        original_ground_terminal_index=ground_index+1, convention="Grounded physical plane plus outer enclosure; signal Maxwell matrix"))
    return path


def upstream_example(out):
    """Execute only the reviewed geometry and export cells; no solver/UI calls."""
    import gmsh
    path = ROOT / "external/SQDMetal/doc-sphinx/source/examples/Palace_Capacitance_Xmon_Gmsh.ipynb"
    cells = json.loads(path.read_text())["cells"]
    geometry = "".join(cells[2]["source"])
    geometry = "\n".join(line for line in geometry.splitlines()
                          if not line.startswith("%") and "gui = MetalGUI" not in line and "gui.rebuild()" not in line)
    geometry = geometry.replace("MetalGUI, ", "")
    export = "".join(cells[5]["source"])
    # Only paths and process counts are changed; geometry/materials/FEM/mesh settings unchanged.
    export = export.replace('sim_parent_directory = ""', f'sim_parent_directory = {str(out)+"/"!r}')
    namespace = {}
    gmsh.initialize()
    exec(compile(geometry, str(path)+":cell2-headless", "exec"), namespace)
    shape_manifest(namespace["design"], out)
    exec(compile(export, str(path)+":cell5-export", "exec"), namespace)
    gmsh.finalize()
    config_path = out/"xmon_cap_sim/xmon_cap_sim.json"
    config = json.loads(config_path.read_text())
    config["Model"]["Mesh"] = str((out/"xmon_cap_sim/xmon_cap_sim.msh").resolve())
    config["Problem"]["Output"] = str((out/"xmon_cap_sim/postpro").resolve())
    write_json(config_path, config)
    return config_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--spacing-um", type=float)
    parser.add_argument("--case", choices=["motif","record","upstream"], default="motif")
    parser.add_argument("--mesh", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    contract = read_contract()
    if args.case == "upstream":
        config_path = upstream_example(args.output)
    else:
        centers = None
        if args.case == "motif":
            design, centers, spacing = make_motif(contract, args.spacing_um)
            write_json(args.output/"placement.json", dict(centers_mm=centers, spacing_um=spacing))
        else:
            design = make_record()
        shape_manifest(design, args.output)
        config_path = prepare(design,args.output,"motif" if centers else "record",contract,centers) if args.mesh else None
    write_json(args.output/"export.json", dict(config=str(config_path.resolve()) if config_path else None,
        contract_sha256=hashlib.sha256((ROOT/"configs/hardware.yaml").read_bytes()).hexdigest(),
        status="EXPORTED", evidence="geometry/mesh export only; not EM convergence or gate validation"))
    print(config_path or args.output/"geometry.json")


if __name__ == "__main__":
    main()
