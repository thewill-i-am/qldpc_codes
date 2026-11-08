"""Render the actual h12/p2 mesh and saved cell indicator, without an EM solve."""

import argparse
import hashlib
import json
from pathlib import Path
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.colors import LogNorm
from matplotlib.patches import Patch, Rectangle, Circle
import numpy as np
from shapely.geometry import LineString
from shapely import wkt

from analyze_e4_adaptive import read_native_mesh, read_indicator

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT / "results/glass_convergence/GC_2026-11-06_glass-convergence/cases/h12_p2"
SIGNAL_COLORS = {1: "#2878b5", 2: "#e1812c", 3: "#469b62", 4: "#9471bc"}
FACE_COLORS = {**SIGNAL_COLORS, 101: "#cbd0d5", 201: "#fff8e8"}
MATERIAL_COLORS = {1: "#eaf4fb", 2: "#c3dbab", 3: "#f3ca7e"}


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def top_view(ax, xyz_um, boundary, bounds, edges=True):
    xmin, xmax, ymin, ymax = bounds
    for attr in (101, 201, 1, 2, 3, 4):
        triangles = xyz_um[boundary[boundary[:, 0] == attr, 2:]]
        if not len(triangles) or abs(triangles[:, :, 2]).max() > 1e-4:
            raise ValueError(f"Expected a complete z=0 surface: {attr}")
        xy = triangles[:, :, :2]
        selected = ((xy[:, :, 0].max(axis=1) >= xmin) & (xy[:, :, 0].min(axis=1) <= xmax) &
                    (xy[:, :, 1].max(axis=1) >= ymin) & (xy[:, :, 1].min(axis=1) <= ymax))
        ax.add_collection(PolyCollection(xy[selected], facecolors=FACE_COLORS[attr],
            edgecolors="#364049" if edges else "none", linewidths=.28 if edges else 0,
            alpha=1, antialiased=True))
    ax.set(xlim=(xmin, xmax), ylim=(ymin, ymax), xlabel="x (µm)", ylabel="y (µm)")
    ax.set_aspect("equal")


def slice_tetrahedra(xyz_um, tets, material, indicator, y, bounds):
    """Intersect actual tetrahedra with a y-constant plane; retain parent-cell data."""
    points = xyz_um[tets]
    low, high = points.min(axis=1), points.max(axis=1)
    xmin, xmax, zmin, zmax = bounds
    selected = np.flatnonzero((low[:, 1] < y) & (high[:, 1] > y) &
        (low[:, 0] <= xmax) & (high[:, 0] >= xmin) & (low[:, 2] <= zmax) & (high[:, 2] >= zmin))
    polygons, attributes, values = [], [], []
    edges = [(i, j) for i in range(4) for j in range(i)]
    for index in selected:
        tet = points[index]
        crossings = []
        for i, j in edges:
            if (tet[i, 1]-y)*(tet[j, 1]-y) < 0:
                fraction = (y-tet[i, 1])/(tet[j, 1]-tet[i, 1])
                point = tet[i]+fraction*(tet[j]-tet[i])
                if not np.isclose(point[1], y, rtol=0, atol=1e-8):
                    raise ValueError("Section point missed the declared plane")
                crossings.append(point[[0, 2]])
        polygon = np.unique(np.round(crossings, 9), axis=0)
        if len(polygon) < 3:
            continue
        center = polygon.mean(axis=0)
        angles = np.arctan2(polygon[:, 1]-center[1], polygon[:, 0]-center[0])
        polygon = polygon[np.argsort(angles)]
        area = abs(np.dot(polygon[:, 0], np.roll(polygon[:, 1], 1)) -
                   np.dot(polygon[:, 1], np.roll(polygon[:, 0], 1)))/2
        if area < 1e-12:
            continue
        polygons.append(polygon)
        attributes.append(int(material[index]))
        values.append(float(indicator[index]))
    if not polygons or set(attributes) != {1, 2, 3}:
        raise ValueError("Section must contain vacuum, silicon and glass")
    return polygons, attributes, np.array(values)


def conductors_in_section(ax, geometry, y, bounds, colored=True):
    xmin, xmax, _, _ = bounds
    cut = LineString([(xmin/1000, y/1000), (xmax/1000, y/1000)])
    for role in (5, 1, 2, 3, 4):
        intersection = wkt.loads(geometry["regions"][str(role)]).intersection(cut)
        segments = [intersection] if intersection.geom_type == "LineString" else getattr(intersection, "geoms", [])
        for segment in segments:
            if segment.is_empty or segment.geom_type != "LineString":
                continue
            x, _ = segment.xy
            ax.plot(np.array(x)*1000, np.zeros(len(x)), color=SIGNAL_COLORS.get(role, "#111111") if colored else "white", lw=2.7)
    ax.plot([xmin, xmax], [2.2, 2.2], color="#111111" if colored else "white", lw=2.0)


def section_view(ax, polygons, material, values, geometry, y, bounds, heatmap=False, norm=None):
    collection = PolyCollection(polygons, edgecolors="#344049" if not heatmap else "#b5b7b9", linewidths=.3,
        facecolors=[MATERIAL_COLORS[attr] for attr in material] if not heatmap else None,
        cmap="magma" if heatmap else None, norm=norm)
    if heatmap:
        collection.set_array(values)
    ax.add_collection(collection)
    conductors_in_section(ax, geometry, y, bounds, colored=not heatmap)
    ax.set(xlim=bounds[:2], ylim=bounds[2:], xlabel="x (µm)", ylabel="z (µm)")
    return collection


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "docs/visualizations/glass_h12_p2")
    args = parser.parse_args()
    started = time.monotonic()
    outputs = [args.output / name for name in ("structure_and_mesh.png", "gap_indicator.png", "provenance.json")]
    if any(path.exists() for path in outputs):
        raise FileExistsError("Use a new output directory to preserve prior visualizations")
    args.output.mkdir(parents=True, exist_ok=True)
    result = load(CASE / "result.json")
    if result["status"] != "PASS":
        raise ValueError("Selected extraction is not complete")
    native = CASE / "postpro/gridfunction/electrostatic"
    paths = [native / "mesh.000000", native / "indicator.gf.000000", CASE / "export/geometry.json",
             CASE / "postpro/error-indicators.csv", CASE / "config.json", CASE / "result.json"]
    for path in paths[:-1]:
        if sha(path) != result["files"][str(path.relative_to(CASE))]:
            raise ValueError(f"Saved source changed: {path}")
    xyz, tets, material, boundary = read_native_mesh(native / "mesh.000000")
    indicator = read_indicator(native / "indicator.gf.000000", len(tets))
    geometry = load(CASE / "export/geometry.json")
    if not np.allclose(xyz.min(axis=0), [-2.46, -2.5, -1.28], rtol=0, atol=1e-7) or not np.allclose(xyz.max(axis=0), [2.46, 2.5, 1.0022], rtol=0, atol=1e-7):
        raise ValueError("Native coordinates do not have the expected millimetre units/bounds")
    reference_norm = np.loadtxt(CASE / "postpro/error-indicators.csv", delimiter=",", skiprows=1)[0]
    if not np.isclose(np.linalg.norm(indicator), reference_norm, rtol=1e-5, atol=0):
        raise ValueError("Saved cell indicator does not reproduce the reported aggregate norm")
    xyz_um = xyz*1000
    y = -260.001  # One nm off the row center avoids slicing directly along coplanar faces.
    if np.min(abs(xyz_um[:, 1]-y)) < 1e-7:
        raise ValueError("Choose a section offset that avoids mesh vertices")
    bounds = (-60, 60, -8, 8)
    polygons, attributes, values = slice_tetrahedra(xyz_um, tets, material, indicator, y, bounds)
    plt.rcParams.update({"font.size": 10, "axes.titlesize": 12, "axes.labelsize": 10})
    fig, axes = plt.subplots(2, 2, figsize=(14, 11), layout="constrained")
    ax = axes[0, 0]
    top_view(ax, xyz_um, boundary, (-530, 530, -550, 550), edges=False)
    for index, name in enumerate(geometry["terminal_order"], 1):
        centroid = wkt.loads(geometry["regions"][str(index)]).centroid
        ax.text(centroid.x*1000, centroid.y*1000, name, ha="center", va="center", weight="bold",
            bbox=dict(facecolor="white", alpha=.85, edgecolor="none", pad=2))
    for box_bounds, label, color in (((-60, -310, 120, 100), "B", "#c83f49"),
                                     ((-245, -285, 80, 80), "C", "#7b3f92")):
        x, yy, width, height = box_bounds
        ax.add_patch(Rectangle((x, yy), width, height, fill=False, edgecolor=color, linestyle="--", lw=1.5))
        ax.text(x+width+6, yy+height, label, color=color, weight="bold")
    ax.set_title("A  Four-island pattern at z = 0 (device-area crop)\nTop ground/glass hidden to reveal the buried conductors")
    ax.legend(handles=[Patch(facecolor="#cbd0d5", label="Coplanar ground"),
        Patch(facecolor="#fff8e8", edgecolor="#aaa", label="Clearance: glass/silicon interface")], loc="upper right", fontsize=8)
    ax = axes[0, 1]
    top_view(ax, xyz_um, boundary, (-60, 60, -310, -210))
    ax.set_title("B  Facing tips: actual z = 0 triangular mesh")
    ax.annotate("", xy=(-10, -235), xytext=(10, -235), arrowprops=dict(arrowstyle="<->", color="black"))
    ax.text(0, -231, "20 µm gap", ha="center")
    ax.axhline(y, color="#c83f49", ls="--", lw=1.2)
    ax.text(-56, -258, "D section", color="#a62e39", fontsize=9)
    ax.text(-42, -270, "X0", color="white", weight="bold")
    ax.text(32, -270, "D4", color="white", weight="bold")
    ax = axes[1, 0]
    top_view(ax, xyz_um, boundary, (-245, -165, -285, -205))
    ax.set_title("C  Sharp inner corner of X0: actual surface mesh")
    ax.add_patch(Circle((-205, -245), 3, fill=False, color="#c83f49", lw=1.6))
    ax.annotate("No corner rounding", xy=(-205, -245), xytext=(-198, -213), fontsize=9,
                arrowprops=dict(arrowstyle="->", color="#c83f49"), ha="center")
    ax = axes[1, 1]
    section_view(ax, polygons, attributes, values, geometry, y, bounds)
    ax.set_title(f"D  Actual tetrahedral cut at y = {y:.3f} µm\nVertical scale expanded; conductors are zero-thickness sheets")
    ax.text(-56, 3, "Top ground, V=0", fontsize=9)
    ax.annotate("", xy=(44, 0), xytext=(44, 2.2), arrowprops=dict(arrowstyle="<->"))
    ax.text(47, 1.1, "2.2 µm", va="center", fontsize=9)
    ax.legend(handles=[Patch(facecolor=MATERIAL_COLORS[2], label="Silicon"), Patch(facecolor=MATERIAL_COLORS[3], label="Glass: two z intervals"),
        Patch(facecolor=MATERIAL_COLORS[1], label="Vacuum")], loc="lower left", fontsize=8, ncol=3)
    fig.suptitle("Glass convergence structure: h12 / p2 — actual saved geometry and mesh\n2.92 × 3.00 mm chip; 2.2 µm glass (εr=4), silicon (εr=11.45)", fontsize=15)
    fig.savefig(outputs[0], dpi=240)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(14, 5.6), layout="constrained")
    section_view(axes[0], polygons, attributes, values, geometry, y, bounds)
    axes[0].set_title("Material/mesh section through the 20 µm tip gap")
    axes[0].text(-55, 3, "Physical top ground", fontsize=9)
    axes[0].text(-55, -6.5, "Silicon", fontsize=10)
    axes[0].text(-5, 1.1, "Glass", ha="center", va="center", fontsize=8)
    axes[0].text(-55, 6.5, "Vacuum", fontsize=10)
    norm = LogNorm(vmin=float(indicator.max())*1e-4, vmax=float(indicator.max()))
    collection = section_view(axes[1], polygons, attributes, values, geometry, y, bounds, heatmap=True, norm=norm)
    axes[1].set_title("Saved per-cell recovery indicator η (all four excitations)")
    fig.colorbar(collection, ax=axes[1], label="η per tetrahedron (log scale)", extend="min", shrink=.9)
    fig.suptitle(f"Gap close-up at y = {y:.3f} µm; actual mesh intersections, expanded vertical scale", fontsize=14)
    fig.supxlabel("Indicator highlights candidate resolution issues; it is not electric-field magnitude or a certified C/frequency error bound.", fontsize=10)
    fig.savefig(outputs[1], dpi=240)
    plt.close(fig)
    # Verify source immutability again before sealing visualization provenance.
    for path in paths[:-1]:
        if sha(path) != result["files"][str(path.relative_to(CASE))]:
            raise ValueError(f"Source changed while plotting: {path}")
    provenance = dict(case=str(CASE.relative_to(ROOT)), source_files={str(path.relative_to(ROOT)): sha(path) for path in paths},
        plotting_source_sha256=sha(Path(__file__)), native_reader_source_sha256=sha(ROOT / "scripts/analyze_e4_adaptive.py"),
        mesh_nodes=len(xyz), tetrahedra=len(tets), field_order=load(CASE / "config.json")["Solver"]["Order"],
        geometry_units="mm converted to µm for display", slice_y_um=y, slice_window_x_z_um=bounds,
        intersected_tetrahedra=len(polygons), indicator_norm_from_saved_cells=float(np.linalg.norm(indicator)),
        indicator_norm_reported=float(reference_norm), indicator_color_range=[norm.vmin, norm.vmax],
        indicator_meaning="Saved all-terminal, energy-normalized recovery indicator per tetrahedron; not a goal-oriented C error estimate or an electric-field plot",
        displayed_top_surfaces="Top ground/glass hidden only in rendering, not removed from the simulated model",
        images={path.name: sha(path) for path in outputs[:2]}, new_EM_executions=0,
        elapsed_seconds=time.monotonic()-started)
    with outputs[2].open("x") as stream:
        json.dump(provenance, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(dict(images=[str(path) for path in outputs[:2]], nodes=len(xyz), tetrahedra=len(tets),
        section_cells=len(polygons), seconds=provenance["elapsed_seconds"]), indent=2))


if __name__ == "__main__":
    main()
