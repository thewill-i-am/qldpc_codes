"""Preserve compact geometry evidence and a labeled view, excluding large meshes."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def view(geometry, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    from shapely import wkt
    from shapely.geometry import LineString

    shapes = {int(role): wkt.loads(text) for role, text in geometry["regions"].items()}
    xmin, ymin, xmax, ymax = geometry["chip_bounds"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))
    ax = axes[0]
    ax.add_patch(Rectangle((xmin, ymin), xmax-xmin, ymax-ymin, facecolor="lightgray", edgecolor="black"))
    cuts = shapes[0]
    for polygon in ([cuts] if cuts.geom_type == "Polygon" else cuts.geoms):
        x, y = polygon.exterior.xy
        ax.fill(x, y, color="white")
    for role in range(1, 5):
        x, y = shapes[role].exterior.xy
        ax.fill(x, y, color="tab:blue")
        center = shapes[role].centroid
        ax.text(center.x, center.y, geometry["terminal_order"][role-1], ha="center", va="center", fontsize=8,
                bbox=dict(facecolor="white", alpha=.85, edgecolor="none"))
    ax.set(xlim=(xmin-.1, xmax+.1), ylim=(ymin-.1, ymax+.1), xlabel="x (mm)", ylabel="y (mm)",
           title="Patterned plane at z=0\nTop ground hidden; same chip footprint")
    ax.set_aspect("equal")
    ax = axes[1]
    ax.add_patch(Rectangle((xmin, -10), xmax-xmin, 10, facecolor="#c5dbb5", label="Silicon (continues to -280 um)"))
    ax.add_patch(Rectangle((xmin, 0), xmax-xmin, 2.2, facecolor="#f6d493", label="Glass, epsilon_r=4.0"))
    ax.plot([xmin, xmax], [2.2, 2.2], color="black", lw=2, label="Physical top ground")
    section = LineString([(xmin, -.26), (xmax, -.26)])
    for role in (5, 1, 2):
        segments = shapes[role].intersection(section)
        segments = [segments] if segments.geom_type == "LineString" else list(segments.geoms)
        for segment in segments:
            x, _ = segment.xy
            ax.plot(x, [0]*len(x), color="black" if role == 5 else "tab:blue", lw=2)
    ax.annotate("2.2 um", xy=(.8, 1.1), xytext=(.8, 6), ha="center", arrowprops=dict(arrowstyle="->"))
    ax.text(0, 8, "Vacuum above the finite top ground", ha="center", fontsize=9)
    ax.set(xlim=(xmin-.1, xmax+.1), ylim=(-10, 10), xlabel="x (mm)", ylabel="z (um)",
           title="Vertical cut at y=-260 um\nStrongly expanded vertical scale")
    ax.legend(loc="lower right", fontsize=7)
    fig.suptitle("BB8 glass/top-ground geometry: 2.92 x 3.00 mm chip; not a field solution")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", nargs="+", required=True)
    parser.add_argument("--record-id", required=True)
    args = parser.parse_args()
    destination = ROOT / "docs/experiments" / args.record_id
    destination.mkdir(exist_ok=False)
    cases, mesh_hashes = [], []
    for name in args.runs:
        run = ROOT / "results/glass_geometry" / name
        inventory = load(run / "raw_inventory.json")
        for relative, digest in inventory.items():
            if sha(run / relative) != digest:
                raise ValueError(f"Raw artifact changed: {name}/{relative}")
        for source in sorted(run.rglob("*")):
            if not source.is_file() or source.suffix == ".msh":
                continue
            target = destination / "cases" / name / source.relative_to(run)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(source.read_bytes())
        summary, mesh = load(run / "summary.json"), load(run / "export/inventory.json")
        mesh_hashes.append(mesh["mesh_sha256"])
        cases.append(dict(run_id=name, status=summary["status"], nodes=mesh["nodes"], tetrahedra=mesh["tetrahedra"],
            active_seconds=summary["active_wall_seconds"], EM_solve=summary["EM_solve"]))
    accepted = ROOT / "results/glass_geometry" / args.runs[-1]
    summary = load(accepted / "summary.json")
    if summary["status"] != "PASS":
        raise ValueError("Final selected attempt did not pass geometry/configuration checks")
    for relative, digest in load(accepted / "registration.json")["input_source_hashes"].items():
        if sha(ROOT / relative) != digest:
            raise ValueError(f"Accepted implementation source changed: {relative}")
    view(load(accepted / "export/geometry.json"), destination / "geometry.png")
    with (destination / "cases.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(cases[0]))
        writer.writeheader()
        writer.writerows(cases)
    with (destination / "exporter.py").open("xb") as stream:
        stream.write(Path(__file__).read_bytes())
    closure = dict(status="GEOMETRY_AUDITED_CONFIG_ACCEPTED", accepted_attempt=args.runs[-1],
        geometry_checks=len(summary["audit"]["checks"]), retained_attempts=len(cases),
        meshes_byte_identical=len(set(mesh_hashes)) == 1, active_geometry_seconds=sum(row["active_seconds"] for row in cases),
        EM_solve="NOT RUN", G4="NOT EVALUATED FOR NEW STACK", earlier_G4="NOT PASSED",
        dryrun_scope=summary["dryrun_scope"], next_step="One bounded EM pilot on the accepted geometry; runtime/algebraic behavior and numerical stability still untested")
    with (destination / "closure.json").open("x") as stream:
        json.dump(closure, stream, indent=2)
        stream.write("\n")
    manifest = {str(path.relative_to(destination)): sha(path) for path in sorted(destination.rglob("*")) if path.is_file()}
    with (destination / "EXPORT_MANIFEST.json").open("x") as stream:
        json.dump(dict(files=manifest, note="Compact immutable evidence; raw meshes remain under results/glass_geometry; later note.md is outside this manifest"), stream, indent=2)
        stream.write("\n")
    print(json.dumps(closure, indent=2))


if __name__ == "__main__":
    main()
