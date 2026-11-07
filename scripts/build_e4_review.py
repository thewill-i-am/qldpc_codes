"""Build a small review packet from saved matrices/Jacobians; no solver imports."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import time


ROOT = Path(__file__).resolve().parents[1]
RECORDS = ROOT / "docs/experiments"
E3 = RECORDS / "E3_2026-11-06_deterministic-motif"
E4 = RECORDS / "E4_2026-11-06_bounded-convergence"
P3 = RECORDS / "E4P3_2026-11-06_fixed-mesh-pilot"
ADAPTIVE = RECORDS / "E4A_2026-11-06_adaptive-investigation"
NODES = ["X0", "D4", "X1", "D5"]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text())


def require_close(actual, expected, label):
    if not math.isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-6):
        raise ValueError(f"Saved-data consistency failure: {label}: {actual} != {expected}")


def pair_label(pair):
    i, j = map(int, pair.split("-"))
    return f"{NODES[i]}--{NODES[j]}"


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def write_csv(path, rows):
    with path.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def build(output):
    started = time.monotonic()
    sources = {}

    def tracked(path, expected=None):
        digest = sha(path)
        if expected is not None and digest != expected:
            raise ValueError(f"Frozen source changed: {path}")
        sources[str(path.relative_to(ROOT))] = digest
        return path

    def verified(record, name):
        manifest = load(tracked(record / "EXPORT_MANIFEST.json"))
        return tracked(record / name, manifest["files"][name])

    cases = load(verified(E4, "cases.json"))
    sensitivity = load(verified(ADAPTIVE, "analysis-01-v2.json"))["sensitivity"]
    evaluation = load(verified(E4, "evaluation.json"))
    closure = load(verified(ADAPTIVE, "closure.json"))
    if evaluation["g4"] != "NOT PASSED" or closure["G4"] != "NOT PASSED":
        raise ValueError("Unexpected historical G4 status")
    if sha(E4 / "evaluation.json") != closure["old_evaluation_sha256"]:
        raise ValueError("Historical evaluation differs from adaptive closure")
    registration = load(verified(ADAPTIVE, "registration.json"))
    for name, digest in registration["input_source_hashes"].items():
        tracked(ROOT / name, digest)
    plan_path = ROOT / "configs/e4_convergence.json"
    plan = load(plan_path)
    window_s = plan["numerical_acceptance"]["declared_window_ns"] * 1e-9
    reference = cases[sensitivity["reference"]]
    entries = sensitivity["perturbed_symmetric_entries"]
    if entries != [[i, j] for i in range(4) for j in range(i, 4)]:
        raise ValueError("Unexpected symmetric-entry convention")
    jacobian = sensitivity["jacobian"]
    pairs = sensitivity["pairs"]
    if len(jacobian) != len(pairs) or any(len(row) != 10 for row in jacobian):
        raise ValueError("Unexpected Jacobian shape")
    rows, summaries = [], []
    reference_C = reference["matrix"]["C_F"]
    reference_f = reference["static_models"]["5"]["lambda_over_2pi_Hz"]
    for name, saved in sensitivity["comparisons"].items():
        case = cases[name]
        matrix = case["matrix"]["C_F"]
        frequencies = case["static_models"]["5"]["lambda_over_2pi_Hz"]
        delta = [matrix[i][j] - reference_C[i][j] for i, j in entries]
        residuals = []
        for k, pair in enumerate(pairs):
            contributions = [a * b for a, b in zip(jacobian[k], delta)]
            predicted = math.fsum(contributions)
            observed = frequencies[pair] - reference_f[pair]
            gross = math.fsum(abs(value) for value in contributions)
            require_close(predicted, saved["linearized_full_matrix_delta_Hz"][k], f"{name}/{pair}/sum")
            require_close(observed, saved["actual_delta_lambda_over_2pi_Hz"][k], f"{name}/{pair}/observed")
            require_close(gross, saved["sum_absolute_contributions_Hz"][k], f"{name}/{pair}/absolute sum")
            residual = observed - predicted
            residuals.append(abs(residual))
            for m, (i, j) in enumerate(entries):
                rows.append(dict(comparison=f"{name} minus h8_p2", pair=pair_label(pair),
                    entry=f"C[{NODES[i]},{NODES[j]}]", i=i, j=j,
                    delta_C_fF=delta[m] * 1e15, derivative_kHz_per_fF=jacobian[k][m] * 1e-18,
                    contribution_kHz=contributions[m] / 1e3,
                    absolute_contribution_share_percent=100 * abs(contributions[m]) / gross if gross else 0))
            summaries.append(dict(case=name, pair=pair_label(pair),
                observed_delta_kHz=observed / 1e3, linearized_delta_kHz=predicted / 1e3,
                observed_minus_linearized_kHz=residual / 1e3,
                sum_absolute_contributions_kHz=gross / 1e3,
                cancellation_ratio=gross / abs(predicted) if predicted else None,
                observed_delta_phase_rad=2 * math.pi * window_s * observed))
        require_close(max(residuals), saved["max_linearization_residual_Hz"], f"{name}/residual")

    selected = {name: cases[name] for name in [sensitivity["reference"], *sensitivity["comparisons"]]}
    selected["fixed_mesh_p3"] = load(verified(P3, "result.json"))
    for name in ("02-local-amr", "03-cross-order-confirmation"):
        selected[name] = load(verified(ADAPTIVE, f"cases/{name}/result.json"))
    matrices = {}
    for name, record in selected.items():
        matrix = record["matrix"]["C_F"]
        if len(matrix) != 4 or any(len(row) != 4 for row in matrix):
            raise ValueError(f"Unexpected matrix shape: {name}")
        if any(not math.isfinite(x) for row in matrix for x in row):
            raise ValueError(f"Nonfinite matrix: {name}")
        if any(matrix[i][j] != matrix[j][i] for i in range(4) for j in range(4)):
            raise ValueError(f"Asymmetric saved matrix: {name}")
        matrices[name] = dict(C_F=matrix, C_fF=[[x * 1e15 for x in row] for row in matrix],
            lambda_over_2pi_Hz=record["static_models"]["5"]["lambda_over_2pi_Hz"],
            minimum_assignment_weight=record["static_models"]["5"]["minimum_assignment_weight"])

    copies = {
        "geometry.json": verified(E3, "s100/geometry.json"),
        "placement.json": verified(E3, "s100/placement.json"),
        "terminals.json": verified(E3, "s100/terminals.json"),
        "nominal_palace_config.json": verified(P3, "config.json"),
        "hardware.yaml": ROOT / "configs/hardware.yaml",
        "original_g4_config.json": plan_path,
    }
    tracked(Path(__file__))
    for name in ("docs/HARDWARE_CONTRACT.md", "docs/PART_4_EM_CONVERGENCE.md", "docs/E2_RESEARCH_NOTES.md"):
        tracked(ROOT / name)
    budget = plan["numerical_acceptance"]["phase_error_budget_rad"]
    illustrative_phase = 0.2
    q = lambda phi: math.sin(phi / 2) ** 2
    audit = dict(
        status="SAVED_DATA_REVIEW_ONLY", G4="NOT PASSED", new_PDE_executions=0,
        new_spectrum_evaluations=0, reference="h8_p2", terminal_order=NODES,
        contribution_convention="J at h8_p2 times signed C_case-C_h8_p2; off-diagonal symmetric perturbation counted once, without an extra factor of two",
        percentage_convention="abs(contribution)/sum(abs(contributions)); not a share of net movement or a probability",
        residual_convention="observed minus linearized; not assigned to an individual entry",
        derivative_scope="Existing local diagnostic derivatives at h8_p2; no sensitivity attribution for the p3/AMR context matrices",
        saved_sensitivity=sensitivity, declared_window_s=window_s,
        phase_allocations_rad=budget,
        frequency_allocations_Hz={name: value / (2 * math.pi * window_s) for name, value in budget.items()},
        reference_static_phases_rad={pair_label(pair): 2 * math.pi * window_s * reference_f[pair] for pair in pairs},
        illustrative_isolated_twirl=dict(phase_rad=illustrative_phase, q=q(illustrative_phase),
            mesh_budget_positive_delta_q=q(illustrative_phase + budget["mesh_and_order"]) - q(illustrative_phase),
            scope="Algebra only for an isolated ZZ rotation; not a scheduled-channel, event, or logical-error sensitivity"),
        consistency_checks=dict(comparisons=len(summaries), entry_contributions=len(rows),
            reproduced_saved_sums_observations_absolute_sums_and_max_residuals=True,
            preserved_historical_evaluation=True),
        limitations="Observed differences and first-order coordinate attributions, not certified errors, independent error sources, or confidence intervals")

    text = ["# Saved-matrix contribution tables", "",
        "Reference: h8/p2; target: h5/p2, fixed geometry and enclosure. Units: fF and kHz.",
        "Each off-diagonal coordinate changes both symmetric entries and is counted once.",
        "Shares use absolute contributions, not the strongly cancelling net movement.", "",
        "| Maxwell entry | Delta C (fF) | X0--X1 contribution (kHz) | Absolute share (%) | D4--D5 contribution (kHz) | Absolute share (%) |",
        "|---|---:|---:|---:|---:|---:|"]
    h5 = [row for row in rows if row["comparison"] == "h5_p2 minus h8_p2"]
    for i, j in entries:
        a = next(row for row in h5 if (row["i"], row["j"], row["pair"]) == (i, j, "X0--X1"))
        b = next(row for row in h5 if (row["i"], row["j"], row["pair"]) == (i, j, "D4--D5"))
        text.append(f'| {a["entry"]} | {a["delta_C_fF"]:+.6f} | {a["contribution_kHz"]:+.3f} | {a["absolute_contribution_share_percent"]:.2f} | {b["contribution_kHz"]:+.3f} | {b["absolute_contribution_share_percent"]:.2f} |')
    text += ["", "| Diagnostic pair | Observed delta (kHz) | Linearized sum (kHz) | Unassigned residual (kHz) | Sum of absolute contributions (kHz) |",
             "|---|---:|---:|---:|---:|"]
    for row in summaries:
        if row["case"] == "h5_p2":
            text.append(f'| {row["pair"]} | {row["observed_delta_kHz"]:+.3f} | {row["linearized_delta_kHz"]:+.3f} | {row["observed_minus_linearized_kHz"]:+.3f} | {row["sum_absolute_contributions_kHz"]:.3f} |')
    text += ["", "## Largest saved padding movement", "",
        "Bottom padding x1.5 versus h8/p2, X0--X1. This comparison also remeshes.",
        "The three largest absolute contributions are shown; the remaining seven are summed with signs.", "",
        "| Entry/group | Contribution (kHz) | Absolute share (%) |", "|---|---:|---:|"]
    domain = sorted((row for row in rows if row["comparison"] == "domain_bottom_1p5 minus h8_p2" and row["pair"] == "X0--X1"),
                    key=lambda row: abs(row["contribution_kHz"]), reverse=True)
    for row in domain[:3]:
        text.append(f'| {row["entry"]} | {row["contribution_kHz"]:+.3f} | {row["absolute_contribution_share_percent"]:.2f} |')
    text.append(f'| Remaining seven (signed sum) | {math.fsum(row["contribution_kHz"] for row in domain[3:]):+.3f} | {math.fsum(row["absolute_contribution_share_percent"] for row in domain[3:]):.2f} |')
    domain_summary = next(row for row in summaries if row["case"] == "domain_bottom_1p5" and row["pair"] == "X0--X1")
    text += ["", f'Observed: {domain_summary["observed_delta_kHz"]:+.3f} kHz; linearized: {domain_summary["linearized_delta_kHz"]:+.3f} kHz; residual: {domain_summary["observed_minus_linearized_kHz"]:+.3f} kHz.',
        "", "The full CSVs retain all ten entries, four diagnostic pairs and seven comparisons.",
        "These are local coordinate attributions of observed differences, not certified errors or a spatial refinement prescription."]

    # Exclusive directory creation keeps every previously generated packet immutable.
    output.mkdir()
    write_csv(output / "entry_contributions.csv", rows)
    write_csv(output / "comparison_summary.csv", summaries)
    write_json(output / "analysis.json", audit)
    write_json(output / "matrices.json", dict(terminal_order=NODES, convention="Grounded Maxwell C; Cii includes mutual loading; branch c_ij=-Cij", cases=matrices))
    (output / "attribution.md").write_text("\n".join(text) + "\n")
    for name, path in copies.items():
        with (output / name).open("xb") as stream:
            stream.write(path.read_bytes())
    for name, digest in sources.items():
        if sha(ROOT / name) != digest:
            raise ValueError(f"Source changed during review: {name}")
    write_json(output / "MANIFEST.json", dict(sources=sources,
        files={path.name: sha(path) for path in sorted(output.iterdir())},
        scope="Derived saved-data review; original G4 preserved; no new simulation"))
    print(json.dumps(dict(output=str(output), comparisons=len(summaries), contribution_rows=len(rows),
        checks="PASS", new_PDE_executions=0, new_spectrum_evaluations=0,
        elapsed_seconds=time.monotonic() - started), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New directory under an existing parent; never overwritten")
    build(parser.parse_args().output)
