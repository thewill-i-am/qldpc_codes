import argparse
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import sys


def versions():
    result = {}
    for name in ("numpy", "scipy", "quantum-metal", "stim", "ldpc", "qutip", "gmsh", "qiskit-dynamics"):
        try:
            result[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            result[name] = None
    return result


def main():
    parser = argparse.ArgumentParser(description="BB [[8,2,2]] correlated-noise research starter")
    subs = parser.add_subparsers(dest="command", required=True)
    subs.add_parser("doctor", help="Report interpreter, dependencies and Palace location")
    baseline = subs.add_parser("baseline", help="Register, rebuild and reproduce the frozen BB8 circuit baseline")
    baseline.add_argument("action", choices=["register", "build", "sample", "validate"])
    baseline.add_argument("run_directory", type=Path)
    code = subs.add_parser("code", help="Export BB8 CSS matrices and verify [[8,2,2]]")
    code.add_argument("--output", type=Path, default=Path("results/bb8/code"))
    geo = subs.add_parser("geometry", help="Build a Quantum Metal two-transmon motif")
    geo.add_argument("--spacing-um", type=float, default=150)
    geo.add_argument("--output", type=Path, default=Path("results/geometry"))
    sweep = subs.add_parser("sweep", help="Run a Z-only code-capacity development experiment")
    sweep.add_argument("--shots", type=int, default=1000)
    sweep.add_argument("--p", type=float, default=0.01)
    sweep.add_argument("--q", type=float, nargs="+", default=[0, 0.001, 0.005, 0.01])
    sweep.add_argument("--seed", type=int, default=2026)
    sweep.add_argument("--output", type=Path, default=Path("results/bb8/sweep"))
    args = parser.parse_args()
    if args.command == "baseline":
        from .baseline import main as baseline_main
        baseline_main(args.action, args.run_directory)
    elif args.command == "doctor":
        print(json.dumps(dict(python=sys.executable, versions=versions(),
                              palace=shutil.which(os.environ.get("PALACE_BIN", "palace"))), indent=2))
    elif args.command == "geometry":
        from .geometry import build_pair
        print(build_pair(args.output, args.spacing_um))
    elif args.command == "code":
        import numpy as np
        from .codes import bb8, css_distance, rref
        hx, hz = bb8()
        args.output.mkdir(parents=True, exist_ok=True)
        np.savez(args.output / "bb8.npz", hx=hx, hz=hz)
        summary = dict(n=8, k=8-len(rref(hx)[1])-len(rref(hz)[1]),
                       css_commutes=not bool(np.any((hx @ hz.T) % 2)),
                       d=css_distance(hx, hz), distance_method="exhaustive CSS logical-operator search",
                       published_circuit_reproduced=False)
        (args.output / "code.json").write_text(json.dumps(summary, indent=2) + "\n")
        print(json.dumps(summary, indent=2))
    elif args.command == "sweep":
        from .experiment import run
        result = run(args.shots, args.p, args.q, args.seed)
        result["environment"] = dict(python=sys.version, executable=sys.executable, versions=versions())
        args.output.mkdir(parents=True, exist_ok=True)
        path = args.output / "sweep.json"
        path.write_text(json.dumps(result, indent=2) + "\n")
        print(path)
        for row in result["results"]:
            print(f'{row["arm"]:20} q={row["q"]:.5f} failures={row["failures"]}/{row["shots"]}'
                  f' pL={row["logical_failure_rate"]:.5f} CI95={row["wilson_95"]}')


if __name__ == "__main__":
    main()
