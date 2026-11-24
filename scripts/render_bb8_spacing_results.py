#!/usr/bin/env python3
"""Offline BB8 handoff: normalize archived evidence, validate returns, render points."""

import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys

from jsonschema import Draft202012Validator
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
FOLDER = Path("docs/experiments/BB8_2026-11-24_pre-em-campaign/spacing")
E9S = Path("docs/experiments/E9S_2026-11-10_spacing-preflight/preflight.json")
E9S_HASH = "fe155fde6cada375de9c92c7dcc6faaa98b348baf249af8d4502af10ba958bb2"
EM = Path("data/em/bb8_glass_h2_p3_final.json")
REGISTRATION = Path("configs/e9_spacing_study.json")
GF = Path("docs/experiments/GF_2026-11-07_h2-p3-rs02")
GF_EXTRAS = {
    "registration.json": "ade4a40469451fb69f538bf213842ea8d0929bf0a324804353de0f6ad28a41e3",
    "audit.json": "7cf2a14ad5f9df5a396a054198f1ce31f8677632fe70d11a173485eb33f5c897",
}
ML_NO = Path("docs/experiments/ML_2026-11-09_coherent-memory-loop/jobs/e0d453b6b6c33a56b82cf3a41fcb5c270368f84756a02103a922ebcdaeaee564/result.json")
ML_NO_HASH = "ac8fae0a7db4de5da04d8235589be15055754f60f8c07cde14deba44a87d0ca9"
GRID = (80, 100, 120, 160)
TERMINALS = ["X0", "D4", "X1", "D5"]
ARMS = ("full", "independent_full", "no_parasitic", "independent_no_parasitic")
CONTEXTS = tuple("/".join(c) for c in itertools.product("xz", ("dark", "randomize"), ("0", "0.5", "1")))
ENERGY_CHECKS = ("finite", "four_terminals", "H1_dimension", "positive_energy", "positive_rows", "signs", "symmetry", "energy", "inverse")
AUDIT_CHECKS = {
    "positive-volume", "shape-guard", "outer-domain-bounds", "material-spatial-ownership",
    "material-volume-1", "material-volume-2", "material-volume-3", "configuration-permittivities",
    "complete-outer-boundary", "complete-material-interfaces", "exclusive-boundary-tags",
    "physical-versus-truncation-ground", "bare-substrate-not-grounded", "ordered-four-terminals", "two-sided-flux",
} | {f"conforming-surface-{i}" for i in range(1, 5)} | {
    f"signal-{check}-{terminal}" for terminal in TERMINALS for check in ("shape", "isolated")
}


def require(condition, explanation):
    if not condition:
        raise ValueError(explanation)


def load(path):
    def object_pairs(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), f"{path}: duplicate JSON key")
        return result

    def number(text):
        value = float(text)
        require(math.isfinite(value), f"{path}: nonfinite JSON number")
        return value

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=object_pairs,
                      parse_float=number, parse_constant=number)


def artifact(path, digest):
    return {"path": str(path), "sha256": digest}


def verify(ref, root=ROOT):
    relative = Path(ref["path"])
    path = (root / relative).resolve()
    require(not relative.is_absolute() and ".." not in relative.parts and path.is_relative_to(root.resolve()),
            f"Artifact must be repository-relative: {relative}")
    with path.open("rb") as f:
        actual = hashlib.file_digest(f, "sha256").hexdigest()
    require(actual == ref["sha256"], f"SHA-256 mismatch: {relative}")
    return path


def verify_bulk(ref, root):
    if ref["availability"] == "LOCAL":
        verify(artifact(ref["locator"], ref["sha256"]), root)
        return "LOCAL_BYTES_VERIFIED"
    return "ARCHIVAL_DIGEST_RECORDED_BYTES_NOT_CHECKED"


def archive(root=ROOT):
    """Read bytes pinned in sealed E9S plus the archived GF audit and controls."""
    s0 = load(verify(artifact(E9S, E9S_HASH), root))
    hashes = s0["source_sha256"]

    def archived(path):
        return load(verify(artifact(path, hashes[str(path)]), root))

    config = archived(REGISTRATION)
    accepted = archived(EM)
    raw = archived(accepted["source_result"])
    decision = archived(accepted["acceptance_record"])
    plan = archived(accepted["geometry_plan"])
    solver = archived(accepted["solver_configuration"])
    reg = load(verify(artifact(GF / "registration.json", GF_EXTRAS["registration.json"]), root))
    audit = load(verify(artifact(GF / "audit.json", GF_EXTRAS["audit.json"]), root))
    for name, digest in (("physics_contract", "physics_contract_sha256"),
                         ("static_circuit_contract", "static_circuit_contract_sha256"),
                         ("source_result", "source_result_sha256"), ("acceptance_record", "acceptance_record_sha256")):
        require(accepted[digest] == hashes[accepted[name]], f"Archived lineage disagreement: {name}")
    require(accepted["status"] == "OWNER_ACCEPTED_FINAL" and accepted["terminal_order"] == TERMINALS
            and decision["decision"] == "ACCEPTED_FINAL_NOMINAL_EM_SOLUTION"
            and decision["canonical_artifact"] == str(EM)
            and decision["raw_result_sha256"] == accepted["source_result_sha256"]
            and decision["run_id"] == reg["plan"]["run_id"] == accepted["run_id"], "Wrong nominal anchor")
    require(tuple(config["geometry"]["spacings_um"]) == GRID and config["geometry"]["reference_spacing_um"] == 100,
            "Unexpected archived E9S grid")
    require(solver["Solver"]["Order"] == accepted["field_order"]
            and plan["mesh"]["in_plane_near_um"] == accepted["near_edge_mesh_length_um"]
            and reg["mesh_inventory"]["mesh_sha256"] == audit["mesh_sha256"] == accepted["mesh_sha256"]
            and reg["binary_sha256"] == accepted["palace_binary_sha256"], "Nominal numerical metadata mismatch")

    schema = load(root / "configs/bb8_spacing_handoff.schema.json")
    Draft202012Validator.check_schema(schema)
    geometry = config["geometry"]
    shapes = {}
    for index, (d, candidate) in enumerate(zip(GRID, s0["candidates"], strict=True)):
        require(candidate["spacing_um"] == d, "Wrong S0 polygon pointer")
        shapes[d] = dict(family="E9S_FIXED_CHIP_GLASS_TOP_GROUND_V1", chip_size_um=geometry["chip_size_um"],
                         chip_center_um=geometry["chip_center_um"], row_y_offsets_um=[(100-d)//2, (d-100)//2],
                         intended_tip_gap_um=geometry["intended_tip_gap_um"], intended_tip_overlap_um=geometry["intended_tip_overlap_um"],
                         signal_ground_clearance_um=30, interrow_ground_strip_um=candidate["interrow_ground_strip_um"],
                         clearance_to_chip_edge_um=candidate["clearance_to_chip_edge_um"], stim_order=geometry["stim_order"],
                         polygons={**artifact(E9S, E9S_HASH), "json_pointer": f"/candidates/{index}", "units": "mm"},
                         physics_contract=artifact(accepted["physics_contract"], accepted["physics_contract_sha256"]),
                         static_circuit_contract=artifact(accepted["static_circuit_contract"], accepted["static_circuit_contract_sha256"]))
    for key in ("physics_contract", "static_circuit_contract"):
        verify(shapes[100][key], root)
    records = {d: dict(schema_version=1, status="NOT_RUN", spacing_um=d, terminal_order=TERMINALS,
                       units=schema["properties"]["units"]["const"], C_F=None, C_inverse_per_F=None,
                       geometry=shapes[d], boundaries=schema["properties"]["boundaries"]["const"],
                       mesh=None, solver=None, provenance=None, risk=None) for d in GRID}

    def archived_bulk(path, digest):
        return dict(locator=f"{reg['hostname']}:{path}", sha256=digest, availability="ARCHIVAL_DIGEST_ONLY")

    linear = solver["Solver"]["Linear"]
    records[100].update(
        status=accepted["status"], C_F=accepted["C_F"], C_inverse_per_F=accepted["C_inverse_per_F"],
        mesh=dict(method=plan["mesh"]["method"], near_edge_mesh_length_um=accepted["near_edge_mesh_length_um"],
                  far_mesh_length_um=plan["mesh"]["in_plane_far_um"], geometry_order=plan["mesh"]["geometry_order"],
                  nodes=audit["nodes"], tetrahedra=audit["tetrahedra"], H1_degrees_of_freedom=accepted["H1_degrees_of_freedom"],
                  artifact=archived_bulk(solver["Model"]["Mesh"], accepted["mesh_sha256"]),
                  geometry_plan=artifact(accepted["geometry_plan"], hashes[accepted["geometry_plan"]]),
                  geometry_audit=artifact(GF / "audit.json", GF_EXTRAS["audit.json"])),
        solver=dict(name="Palace", version="0.16.0", changeset=accepted["palace_changeset"],
                    binary=archived_bulk(reg["plan"]["palace"], accepted["palace_binary_sha256"]),
                    configuration=artifact(accepted["solver_configuration"], hashes[accepted["solver_configuration"]]),
                    field_order=accepted["field_order"], linear_method=f"{linear['KSPType']} + {linear['Type']}",
                    linear_relative_tolerance=linear["Tol"], linear_max_iterations=linear["MaxIts"],
                    mesh_length_scale_m=solver["Model"]["L0"], adaptivity=bool(solver["Model"]["Refinement"]["MaxIts"]),
                    mpi_ranks=reg["plan"]["mpi_ranks"], threads_per_rank=reg["plan"]["threads_per_rank"]),
        provenance=dict(run_id=accepted["run_id"], hostname=reg["hostname"],
                        source_repository=f"{reg['hostname']}:{Path(accepted['remote_raw_directory']).parents[2]}",
                        source_commit=reg["remote_commit"], source_modifications=reg["remote_modifications"],
                        registration=artifact(GF / "registration.json", GF_EXTRAS["registration.json"]),
                        raw_result=artifact(accepted["source_result"], accepted["source_result_sha256"]),
                        acceptance_record=artifact(accepted["acceptance_record"], accepted["acceptance_record_sha256"])))
    require(raw["matrix"]["C_F"] == accepted["C_F"] and raw["matrix"]["C_inverse_per_F"] == accepted["C_inverse_per_F"],
            "Accepted matrices differ from the archived raw result")

    sources = config["sources"]
    review = archived(sources["primary_results"])
    require(review["status"] == "PASS_SCOPED_E7_INTEGRATION_AND_FIXED_SAMPLING" and review["reference_correction"],
            "Only the corrected E7R nominal cohort is a risk anchor")
    contexts = {c: dict(rates={}, rate_margins=None, delta_margins=None) for c in CONTEXTS}
    ideal = {}
    for row in review["summary"]:
        basis, bridge, arm = row["basis"], row["bridge"], row["arm"]
        rate = row["exact_finite_model_rate"]
        require(0 <= rate <= 1, "Invalid archived rate")
        if bridge == "baseline":
            if arm == "ideal_window":
                require(basis not in ideal, "Duplicate archived ideal rate")
                ideal[basis] = rate
            continue
        key = f"{basis}/{bridge}/{row['leaked_one']:g}"
        require(arm in ARMS and arm not in contexts[key]["rates"], "Invalid/duplicate archived arm")
        contexts[key]["rates"][arm] = rate
    require(set(ideal) == {"x", "z"} and all(set(c["rates"]) == set(ARMS) for c in contexts.values()),
            "Archived E7R coverage incomplete")
    full = archived(sources["nominal_physical_reference"])["best"]
    no = load(verify(artifact(ML_NO, ML_NO_HASH), root))["best"]

    def gate(best):
        metrics = best["cycles"][0]["metrics"]
        return {k: metrics[k] for k in ("average_target_overlap", "average_final_leakage", "worst_final_leakage")} | {
            "duration_ns": best["physical_duration_ns"]}

    nominal_risk = dict(contexts=contexts, gates={"full": gate(full), "no_parasitic": gate(no)},
                        checks={"reuse_corrected_E7R": True, "E9S_downstream_EM_precision_established": False},
                        evidence=[artifact(sources[k], hashes[sources[k]]) for k in
                                  ("primary_results", "nominal_physical_reference")] + [artifact(ML_NO, ML_NO_HASH)])
    return records, config, Draft202012Validator(schema), nominal_risk, ideal


def validate_record(record, expected, validator, root=ROOT):
    error = next(validator.iter_errors(record), None)
    if error is not None:
        raise ValueError(f"Schema at {error.json_path}: {error.message}")
    d = record["spacing_um"]
    require(record["geometry"] == expected[d]["geometry"], f"{d} um: geometry declaration differs from the fixed-chip E9S template")
    if d == 100:
        require(record == expected[100], "100 um is archive-only; do not replace or modify the accepted anchor")
    if record["status"] == "NOT_RUN":
        return None

    c = np.array(record["C_F"], dtype=float)
    cinv = np.array(record["C_inverse_per_F"], dtype=float)
    offdiag = ~np.eye(4, dtype=bool)
    require(np.isfinite(c).all() and np.isfinite(cinv).all() and np.all(c[offdiag] <= 0)
            and np.all(c.sum(axis=1) > 0) and np.max(abs(c-c.T)) <= 1e-25,
            f"{d} um: not a finite signed symmetric Maxwell C in F")
    mineig = np.linalg.eigvalsh(c).min()
    inverse_error = np.linalg.norm(c @ cinv - np.eye(4), ord=np.inf)
    require(mineig > 0 and np.allclose(cinv, cinv.T, rtol=1e-10, atol=0) and inverse_error <= 1e-8,
            f"{d} um: C must be positive definite with consistent inverse in 1/F")
    p, m, s = (record[k] for k in ("provenance", "mesh", "solver"))
    if d != 100:
        anchor = expected[100]
        require(p["acceptance_record"] is None and p["run_id"] != anchor["provenance"]["run_id"]
                and m["artifact"]["sha256"] != anchor["mesh"]["artifact"]["sha256"]
                and record["C_F"] != anchor["C_F"], f"{d} um: archived 100 um data cannot be relabeled")

    for ref in (p["registration"], s["configuration"], m["geometry_plan"]):
        verify(ref, root)
    if p["acceptance_record"] is not None:
        verify(p["acceptance_record"], root)
    raw = load(verify(p["raw_result"], root))
    audit = load(verify(m["geometry_audit"], root))
    matrix = raw["matrix"]
    require(raw["status"] == "PASS" and raw["execution"]["returncode"] == 0
            and matrix["all_terminal_solves_converged"] is True
            and all(raw["algebraic_checks"].get(k) is True for k in ENERGY_CHECKS)
            and all(matrix[key] == record[key] for key in ("C_F", "C_inverse_per_F")),
            f"{d} um: missing a successful raw four-terminal extraction matching the reported matrix")
    for key in ("voltage_V", "energies_J", "solver_iterations"):
        require(len(matrix[key]) == 4 and all(math.isfinite(v) and (v != 0 if key == "voltage_V" else v > 0) for v in matrix[key]),
                f"{d} um: invalid {key}")
    energy_diagonal = 2*np.asarray(matrix["energies_J"])/np.square(matrix["voltage_V"])
    require(np.allclose(energy_diagonal, np.diag(c), rtol=1e-8, atol=0),
            f"{d} um: Maxwell diagonal disagrees with actual-voltage energy normalization")
    flux_matrix = np.asarray(matrix["C_charge_F"], dtype=float)
    require(flux_matrix.shape == (4, 4) and np.isfinite(flux_matrix).all(), f"{d} um: missing direct-flux diagnostic")
    checks = {r["check_id"]: r["status"] for r in audit["checks"]}
    require(audit["status"] == "PASS" and audit["mesh_sha256"] == m["artifact"]["sha256"]
            and audit["nodes"] == m["nodes"] and audit["tetrahedra"] == m["tetrahedra"]
            and audit["H1_p3"] == m["H1_degrees_of_freedom"] and matrix["H1_unknowns"] == [m["H1_degrees_of_freedom"]]
            and len(checks) == len(audit["checks"]) and all(checks.get(k) == "PASS" for k in AUDIT_CHECKS)
            and all(v == "PASS" for v in checks.values()),
            f"{d} um: mesh/audit provenance or geometry audit checks failed")
    if d != 100:
        require(raw.get("spacing_um") == d and raw.get("run_id") == p["run_id"]
                and raw.get("terminal_order") == TERMINALS and raw.get("mesh_sha256") == m["artifact"]["sha256"]
                and raw.get("solver_configuration_sha256") == s["configuration"]["sha256"],
                f"{d} um: raw result does not bind to the intended run, mesh, solver and terminal order")
        require(audit.get("spacing_um") == d and audit.get("geometry") == expected[d]["geometry"]
                and audit.get("solver_configuration_sha256") == s["configuration"]["sha256"]
                and audit.get("expected_terminal_order") == TERMINALS
                and checks.get("fixed-chip-e9s-polygons-and-gaps") == "PASS"
                and checks.get("primary-solver-and-units") == "PASS",
                f"{d} um: audit does not bind the mesh and configuration to the E9S geometry/order/units")
    if record["risk"] is not None:
        sys.path.insert(0, str(ROOT / "src"))
        from qldpc_study.geometry_risk_handoff import risk_from_evaluation

        projected = risk_from_evaluation(root.resolve(), record, record["risk"]["evidence"][0])
        require(projected == record["risk"], "Risk block differs from the verified pipeline projection")
    return dict(minimum_eigenvalue_F=float(mineig), inverse_residual_inf=float(inverse_error),
                max_abs_flux_energy_difference_F=float(np.max(abs(flux_matrix-c))),
                mesh_bytes=verify_bulk(m["artifact"], root), solver_binary_bytes=verify_bulk(s["binary"], root))


def gate_pass(metrics, targets, duration):
    return (metrics["average_target_overlap"] >= targets["minimum_average_target_overlap"]
            and metrics["average_final_leakage"] <= targets["maximum_average_final_leakage"]
            and metrics["worst_final_leakage"] <= targets["maximum_worst_final_leakage"]
            and math.isclose(metrics["duration_ns"], duration, rel_tol=0, abs_tol=1e-9))


def factor_two(p, ref, p_margin, ref_margin):
    """Resolve a >=2x risk penalty with an explicit positive reference and margin."""
    result = dict(numerator_rate=p, reference_rate=ref, ratio=None, excess_over_twice_reference=None, margin=None)
    if ref <= 0:
        return dict(result, factor_two="UNDEFINED_REFERENCE")
    ratio = p/ref
    excess = p - 2*ref
    result.update(ratio=ratio if math.isfinite(ratio) else None, excess_over_twice_reference=excess)
    if p_margin is None or ref_margin is None or ref-ref_margin <= 0:
        return dict(result, factor_two="UNRESOLVED_MARGIN")
    margin = p_margin + 2*ref_margin
    status = "AT_LEAST_FACTOR_TWO" if excess-margin >= 0 else (
        "BELOW_FACTOR_TWO" if excess+margin < 0 else "UNRESOLVED_MARGIN")
    return dict(result, margin=margin, factor_two=status)


def summarize(records, validation, config, nominal_risk, ideal):
    budgets = config["numerical"]["contrast_variation_budget"]
    floor = config["numerical"]["resolved_contrast_floor"]
    fraction = config["numerical"]["relative_contrast_fraction"]
    ceiling = config["decision"]["maximum_additional_correlation_risk"]
    duration = nominal_risk["gates"]["full"]["duration_ns"]
    points = {}
    finite_factor_two = []
    for d, record in records.items():
        checks = validation[d]
        point = dict(EM=record["status"], EM_checks=checks, risk_status="MISSING", gates=None,
                     contexts={}, admitted=False)
        points[d] = point
        if checks is not None:
            c = np.array(record["C_F"])
            point["mutual_aF"] = {f"{TERMINALS[i]}-{TERMINALS[j]}": float(-c[i, j]*1e18)
                                  for i, j in itertools.combinations(range(4), 2)}
        risk = nominal_risk if d == 100 else record["risk"]
        if risk is None:
            continue
        point.update(risk_status="UNRESOLVED", gates=risk["gates"], risk_checks=risk["checks"],
                     risk_evidence=risk["evidence"])
        point["gate_pass"] = {k: gate_pass(g, config["functionality"], duration) for k, g in risk["gates"].items()}
        study_checks = d != 100 and checks is not None and all(risk["checks"].values())
        point["risk_comparisons_qualified"] = study_checks and all(point["gate_pass"].values())
        for ctx, row in risk["contexts"].items():
            rates = row["rates"]
            margins = row["rate_margins"] or {}
            nominal_row = nominal_risk["contexts"][ctx]
            delta = rates["full"] - rates["independent_full"]
            delta_no = rates["no_parasitic"] - rates["independent_no_parasitic"]
            components = row["delta_margins"]
            margin = (math.fsum(components.values()) if components is not None
                      and all(value is not None for value in components.values()) else None)
            budget_pass = (margin is not None and margin <= budgets["total"]
                           and all(value <= budgets[name] for name, value in components.items()))
            resolved = budget_pass and abs(delta) >= floor and margin <= fraction*abs(delta)
            delta_upper = None if margin is None else delta + margin
            acceptance_pass = budget_pass and delta_upper <= ceiling
            rates_numerically_comparable = study_checks and budget_pass and all(
                arm in margins and margins[arm] <= config["numerical"]["absolute_decoded_rate_variation"] for arm in ARMS)
            same_d = factor_two(rates["full"], rates["no_parasitic"], margins.get("full"), margins.get("no_parasitic"))
            # The ideal arm is exact in the frozen software model, with no EM or dynamics variation.
            ideal_result = factor_two(rates["full"], ideal[ctx[0]], margins.get("full"), 0.0)
            ratios = {"full_vs_same_d_no_parasitic": same_d, "full_vs_ideal_SI1000": ideal_result}
            for arm in ARMS:
                ratios[f"{arm}_vs_own_100um"] = factor_two(rates[arm], nominal_row["rates"][arm], margins.get(arm), None)
            point["contexts"][ctx] = dict(rates=rates, delta_full_minus_matched=delta,
                                          delta_no_parasitic_minus_matched=delta_no,
                                          difference_of_differences=delta-delta_no,
                                          delta_margin_components=components, delta_margin=margin, delta_upper=delta_upper,
                                          delta_resolved=bool(resolved and study_checks), delta_budget_pass=budget_pass,
                                          within_risk_ceiling=acceptance_pass, rates_numerically_comparable=rates_numerically_comparable,
                                          ratios=ratios)
        point["admitted"] = point["risk_comparisons_qualified"] and all(
            c["rates_numerically_comparable"] and c["within_risk_ceiling"] for c in point["contexts"].values())
        if point["admitted"]:
            point["risk_status"] = "CONDITIONALLY_ADMITTED"
            for ctx, row in point["contexts"].items():
                for comparison, comparison_result in row["ratios"].items():
                    if comparison_result["factor_two"] == "AT_LEAST_FACTOR_TWO":
                        finite_factor_two.append(dict(spacing_um=d, context=ctx, comparison=comparison))
    admitted = sorted(d for d, p in points.items() if p["admitted"])
    return dict(points=points, ideal_SI1000_by_basis=ideal, admitted_tested_spacings_um=admitted,
                smallest_admissible_tested_spacing_um=min(admitted, default=None), registered_factor_two_points=finite_factor_two,
                distance_factor_two_threshold_um=None, safe_spacing_um=None, capacitance_entry_tolerance_F=None,
                interpolation="NONE", evidence_anchor=artifact(EM, "40a152806b611634137862c09c4e21d9e0204ccfd174432eb530edb8ed5c7235"))


def render(summary, output):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    with plt.rc_context({"svg.hashsalt": "bb8-spacing-v1", "svg.fonttype": "none"}):
        fig, (em, delta, ratio, status) = plt.subplots(4, 1, sharex=True, figsize=(8.4, 8.2),
                                                       height_ratios=[1, 1.25, 1, 0.64], layout="constrained")
        fig.suptitle("BB8 spacing evidence — fixed chip, fixed controls", fontsize=14)
        colors = {"x": "#1459a7", "z": "#a43c19"}
        delta.axhline(0, color="#777777", lw=0.8, zorder=0)
        for d, point in summary["points"].items():
            if "mutual_aF" in point:
                values = point["mutual_aF"]
                cross = [values[k] for k in ("X0-X1", "D4-D5", "X0-D5", "D4-X1")]
                em.scatter(d, max(cross), color="#145850", zorder=2)
            for ctx, row in point["contexts"].items():
                color = colors[ctx[0]]
                qualified = point["admitted"] and row["delta_resolved"]
                delta.scatter(d, row["delta_full_minus_matched"], facecolors=color if qualified else "none",
                              edgecolors=color, s=22, zorder=2)
                comparison = row["ratios"]["full_vs_same_d_no_parasitic"]
                ratio_value = comparison["ratio"]
                if ratio_value is not None:
                    resolved_ratio = point["admitted"] and comparison["factor_two"] in ("AT_LEAST_FACTOR_TWO", "BELOW_FACTOR_TWO")
                    ratio.scatter(d, ratio_value, facecolors=color if resolved_ratio else "none",
                                  edgecolors=color, s=22, zorder=2)
            status.text(d, 1, {"NOT_RUN": "Missing", "EXTRACTED": "Extracted", "OWNER_ACCEPTED_FINAL": "Anchor"}[point["EM"]],
                        ha="center", va="center", fontsize=9)
            status.text(d, 0, {"MISSING": "Missing", "UNRESOLVED": "Unresolved", "CONDITIONALLY_ADMITTED": "Admitted"}[point["risk_status"]],
                        ha="center", va="center", fontsize=9)
        em.set(ylabel="Max cross-pair\nmutual (aF)")
        delta.set(ylabel="Full − matched\nlogical risk")
        delta.ticklabel_format(axis="y", style="sci", scilimits=(-3, -3))
        ratio.set(ylabel="Full / no parasitic\nat same spacing")
        delta.set_title("Exact finite-model values by context: X (blue), Z (rust); open = diagnostic/unresolved", fontsize=9)
        status.set(yticks=[0, 1], yticklabels=["Risk", "EM"], ylim=(-0.45, 1.45), xticks=GRID,
                   xlim=(72, 171), xlabel="Minimum inter-row signal-metal edge gap (µm)")
        status.tick_params(axis="y", length=0)
        for ax in (em, delta, ratio, status):
            ax.grid(axis="x", alpha=0.2, zorder=0)
        fig.savefig(output, metadata={"Date": None} if output.suffix == ".svg" else None)
        plt.close(fig)


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def check_output(path):
    path = path.resolve()
    if path.is_relative_to(ROOT):
        require(path.is_relative_to(ROOT / FOLDER) or path.is_relative_to(ROOT / "results"),
                "Output must be in the spacing handoff, ignored results/, or an external scratch directory")
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", nargs="*", type=Path, help="Optional JSON records; defaults to accepted 100 um only")
    parser.add_argument("--templates", type=Path, help="Write Dan's three NOT_RUN records and the normalized nominal example")
    parser.add_argument("--summary", type=Path, help="Write full machine-readable results")
    parser.add_argument("--plot", type=Path, help="Render spacing plot (.svg or .png)")
    args = parser.parse_args(argv)
    try:
        records, config, validator, nominal_risk, ideal = archive()
        expected = records.copy()
        seen = set()
        for path in args.records:
            rec = load(path)
            error = next(validator.iter_errors(rec), None)
            require(error is None, f"{path}: {error.json_path}: {error.message}" if error else "")
            d = rec["spacing_um"]
            require(d not in seen, f"Duplicate spacing: {d} um")
            records[d] = rec
            seen.add(d)
        validations = {d: validate_record(rec, expected, validator) for d, rec in records.items()}
        filled = [r for r in records.values() if r["status"] != "NOT_RUN"]
        for key, getter in (("run ID", lambda r: r["provenance"]["run_id"]),
                            ("mesh digest", lambda r: r["mesh"]["artifact"]["sha256"]),
                            ("raw extraction digest", lambda r: r["provenance"]["raw_result"]["sha256"])):
            require(len({getter(r) for r in filled}) == len(filled), f"Duplicate {key} across different distances")
        summary = summarize(records, validations, config, nominal_risk, ideal)
        if args.templates:
            folder = check_output(args.templates)
            folder.mkdir(parents=True, exist_ok=True)
            for d, rec in expected.items():
                path = folder / ("nominal_100.json" if d == 100 else f"dan_{d}.template.json")
                if path.exists():
                    require(load(path) == rec, f"Refusing to overwrite changed template: {path}")
                else:
                    write_json(path, rec)
        if args.summary:
            write_json(check_output(args.summary), summary)
        if args.plot:
            require(args.plot.suffix in (".svg", ".png"), "Use an .svg or .png plot suffix")
            render(summary, check_output(args.plot))
        for d, p in summary["points"].items():
            print(f"{d:3} um  EM={p['EM']}  risk={p['risk_status']}")
        print(f"Conditional admitted tested spacings: {summary['admitted_tested_spacings_um']}; spacing threshold: null")
    except (ValueError, OSError, KeyError, TypeError) as error:
        print(f"BB8 spacing handoff: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
