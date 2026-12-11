"""Recheck archived aggregates and BB8 matrices; print evidence, without new sampling or PDE solves."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import platform
import sys

import numpy as np
import scipy
import shapely
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from analyze_bravyi_benchmark import summarize_counts, compare_graph
from bb8_archived_em_sensitivity import load_cases, classify
from glass_geometry import inputs, planar_regions, layers_um
from qldpc_study.hamiltonian import TransmonSystem


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit():
    bb = ROOT / "docs/experiments/BB8_2026-11-24_bravyi_benchmark_reproduction"
    analysis = json.loads((bb / "statistics/production/analysis.json").read_text())
    reference = json.loads((bb / "paper/nature_fig3a_bb72_raw_reference.json").read_text())
    points = []
    for point in analysis["points"]:
        rebuilt = summarize_counts(point["failures"], point["shots"], point["cycles"])
        assert point["shots"] == point["planned_shots"]
        assert point["code"] == reference["code_n_k_d"] == [72, 12, 6]
        assert point["cycles"] == reference["noisy_cycles"] == 6
        assert point["endpoint"] == "any_logical_pauli"
        for key in ("raw_rate", "raw_interval", "per_cycle_rate", "per_cycle_interval"):
            np.testing.assert_allclose(getattr(rebuilt, key), point["local"][key], rtol=1e-12)
        marker, = [r for r in reference["points"] if r["p"] == point["p"]]
        comparison = compare_graph(rebuilt, marker["p_L_graph_interval"], p_l_center=marker["p_L"])
        np.testing.assert_allclose(comparison["ratio_interval"], point["comparison"]["ratio_interval"], rtol=1e-12)
        assert comparison["status"] == point["comparison"]["status"]
        points.append(dict(p=point["p"], failures=rebuilt.failures, shots=rebuilt.shots,
                           q=rebuilt.raw_rate, per_cycle=rebuilt.per_cycle_rate,
                           ci95=list(rebuilt.per_cycle_interval),
                           approximate_published=marker["p_L"],
                           conditional_ratio_bounds=list(comparison["ratio_interval"]),
                           status=comparison["status"]))

    cases, contract, sources = load_cases()
    selected = {}
    hashes = {}
    ej = [contract["electrical"]["EJmax_over_h"]["value"][n] for n in ("X0", "D4", "X1", "D5")]
    for name in ("h2_p3", "h12_p3", "h16_p3"):
        case = cases[name]
        provenance = case["provenance"]
        result = ROOT / provenance["result_path"]
        csvpath = result.parent / "postpro/terminal-C.csv"
        if name == "h2_p3":
            manifest = json.loads((ROOT / provenance["manifest_path"]).read_text())["files"]
            assert sha(csvpath) == manifest[str(csvpath.relative_to((ROOT / provenance["manifest_path"]).parent))]
            raw = np.loadtxt(csvpath, delimiter=",", skiprows=1)
            np.testing.assert_array_equal(raw[:, 0], [1, 2, 3, 4])
            np.testing.assert_array_equal(raw[:, 1:], case["C_F"])
            hashes[str(csvpath.relative_to(ROOT))] = sha(csvpath)
        model = TransmonSystem(case["C_F"], ej, levels=2, charge_cutoff=18)
        selected[name] = dict(near_edge_um=provenance["mesh_parameters"]["in_plane_near_um"],
                             mutual_aF=-float(case["C_F"][1][3])*1e18,
                             charge_coefficient_MHz=float(model.couplings_GHz[1, 3])*1e3,
                             provenance=provenance, algebra=case["algebra"])
        for key in ("result_path", "config_path", "manifest_path", "registration_path", "geometry_plan_path"):
            path = ROOT / provenance[key]
            hashes[str(path.relative_to(ROOT))] = sha(path)

    comparisons = []
    for a, b in (("h2_p3", "h12_p3"), ("h16_p3", "h12_p3")):
        c = dict(from_case=a, to_case=b, **classify(cases[a], cases[b]))
        for key in ("mutual_aF", "charge_coefficient_MHz"):
            c[key + "_change_percent"] = 100*(selected[b][key]/selected[a][key]-1)
        comparisons.append(c)
    assert comparisons[0]["build_changed"] and not comparisons[0]["config_changes"]
    assert comparisons[1]["kind"] == "in_plane_mesh_only"
    assert f'{selected["h2_p3"]["mutual_aF"]:.2f}' == "241.45"
    assert f'{selected["h2_p3"]["charge_coefficient_MHz"]:.6f}' == "0.109982"

    plan_path = ROOT / cases["h2_p3"]["provenance"]["geometry_plan_path"]
    plan, spec = inputs(plan_path)
    regions, chip, outer = planar_regions(spec, plan)
    # Test the independent exterior coordinate, without generating a mesh or claiming a solve.
    larger = deepcopy(plan)
    larger["exterior"]["lateral_padding_um"] = 1500
    regions2, chip2, outer2 = planar_regions(spec, larger)
    assert chip.equals(chip2)
    assert all(regions[k].equals(regions2[k]) for k in range(6))
    np.testing.assert_array_equal(layers_um(plan, spec), layers_um(larger, spec))
    assert outer2.contains(outer) and not outer2.equals(outer)
    assert spec["stack"]["conductors"]["top_ground_extent"] == "chip_size"
    assert spec["stack"]["conductors"]["top_ground_z"]["value"] == 2.2
    for path in (HERE / "audit_revision.py", ROOT / "scripts/bb8_archived_em_sensitivity.py",
                 ROOT / "scripts/analyze_bravyi_benchmark.py", ROOT / "scripts/glass_geometry.py",
                 ROOT / "src/qldpc_study/hamiltonian.py", ROOT / plan["stack_specification"],
                 ROOT / spec["geometry"]["source_geometry"],
                 bb / "statistics/production/analysis.json",
                 bb / "statistics/production/summary.csv",
                 bb / "paper/nature_fig3a_bb72_raw_reference.json"):
        hashes[str(path.relative_to(ROOT))] = sha(path)
    return dict(
        scope="Local arithmetic/provenance readback of historical outputs; no new physics or shots",
        environment=dict(python=platform.python_version(), platform=platform.platform(),
                         numpy=np.__version__, scipy=scipy.__version__,
                         shapely=shapely.__version__, pyyaml=yaml.__version__),
        bb72=dict(points=points, raw_shards_and_seeds_recovered=False,
                  qualification="Intervals verified from archived aggregate counts, not a raw-shot recount"),
        em=dict(terminal_order=["X0", "D4", "X1", "D5"], index_zero_based=[1, 3],
                convention="4 e^2 (C^-1)[1,3]/h in MHz, full 4x4 inverse; mutual=-C[1,3] in aF",
                cases=selected, comparisons=comparisons, historical_sources=sources,
                domain=dict(status="GEOMETRY_ONLY_NOT_SOLVED", factor="lateral_padding_um",
                            baseline=1000, proposed=1500, chip_bounds_mm=list(chip.bounds),
                            baseline_outer_bounds_mm=list(outer.bounds),
                            proposed_outer_bounds_mm=list(outer2.bounds),
                            physical_conductors_unchanged=True),
                finer_than_2_um="NOT_RUN: no local Palace/Gmsh/MPI or prescribed Linux environment"),
        input_sha256=hashes)


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2, allow_nan=False))
