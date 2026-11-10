"""Headless Quantum Metal two-transmon geometry for later EM studies."""

import json
import math
import os
from pathlib import Path


def build_pair(output, spacing_um=150.0):
    if not math.isfinite(spacing_um) or spacing_um <= 0:
        raise ValueError("spacing_um must be positive and finite")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from qiskit_metal import designs
    from qiskit_metal.qlibrary.qubits.transmon_pocket import TransmonPocket

    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    design = designs.DesignPlanar()
    pitch_um = 650 + spacing_um
    if pitch_um + 650 > 8000:
        raise ValueError("Pair exceeds the declared 8 mm chip width")
    design.chips.main.size.size_x = "8mm"
    design.chips.main.size.size_y = "6mm"
    for i, sign in enumerate((-1, 1)):
        TransmonPocket(design, f"q{i}", options={
            "pos_x": f"{sign * pitch_um / 2}um", "pos_y": "0um",
            "pad_width": "455um", "pad_height": "90um", "pad_gap": "30um",
            "pocket_width": "650um", "pocket_height": "650um"})
    design.rebuild()
    # Export exact planar shapes as WKT; junctions are symbolic line elements.
    objects = []
    for kind, table in design.qgeometry.tables.items():
        for _, row in table.iterrows():
            objects.append(dict(kind=kind, component=int(row.component), name=str(row["name"]),
                                layer=int(row.layer), subtract=bool(row.get("subtract", False)),
                                geometry_wkt=row.geometry.wkt))
    manifest = dict(
        schema_version=1, status="development_geometry_not_EM_validated", units="mm",
        generator="Quantum Metal TransmonPocket", spacing_definition="pocket-edge to pocket-edge",
        spacing_um=spacing_um, center_pitch_um=pitch_um,
        chip_size_mm=[8, 6], components={"q0": int(design.components.q0.id),
                                      "q1": int(design.components.q1.id)},
        objects=objects,
        pending=["physical stack and terminals", "junction realization", "3D mesh and Palace config",
                 "mesh/domain convergence", "capacitance-to-Hamiltonian mapping"])
    path = output / "geometry.json"
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8, 4))
    for obj in objects:
        from shapely import wkt
        shape = wkt.loads(obj["geometry_wkt"])
        if shape.geom_type == "Polygon":
            xx, yy = shape.exterior.xy
        elif shape.geom_type == "LineString":
            xx, yy = shape.xy
        else:
            continue
        ax.plot(xx, yy, linestyle="--" if obj["subtract"] else "-")
    ax.set(xlabel="x (mm)", ylabel="y (mm)", title=f"Two-transmon development motif: gap {spacing_um:g} um")
    ax.set_aspect("equal")
    fig.tight_layout()
    fig.savefig(output / "geometry.png", dpi=160)
    plt.close(fig)
    return path
