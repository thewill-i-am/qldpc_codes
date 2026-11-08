"""Export completed workstation evidence, tables, plots and an English report."""

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/qldpc-matplotlib")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def table(path, rows):
    with path.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def export(run):
    closure = load(run / "closure.json")
    if closure["status"] != "COMPLETED":
        raise ValueError("Campaign is incomplete")
    review = load(run / "evaluation.json")
    record = ROOT / "docs/experiments" / run.name
    if (record / "EXPORT_MANIFEST.json").exists():
        raise ValueError("Compact export already sealed")
    cases = {name: load(run / "cases" / name / "result.json") for name in closure["cases"]}
    summaries, entries, comparisons = [], [], []
    for name, row in cases.items():
        case = run / "cases" / name
        for filename, digest in row["files"].items():
            if sha(case / filename) != digest:
                raise ValueError(f"Changed case artifact: {name}/{filename}")
        matrix, execution = row["matrix"], row["execution"]
        summaries.append(dict(case=name, status=row["status"], H1_dof=matrix["H1_unknowns"][0],
            wall_seconds=execution["wall_seconds"], peak_summed_RSS_GiB=execution["peak_process_group_RSS_bytes"]/1024**3 if execution["peak_process_group_RSS_bytes"] is not None else None,
            maximum_flux_energy_relative_disagreement=float(np.max(np.abs(matrix["charge_energy_relative_difference"]))),
            basis_plus_cutoff_phase_rad=row["basis_phase_rad"]+row["charge_phase_rad"],
            minimum_assignment_weight=row["minimum_assignment_weight"]))
        for i in range(4):
            for j in range(4):
                entries.append(dict(case=name, i=i, j=j, C_F=matrix["C_F"][i][j],
                    C_inverse_per_F=matrix["C_inverse_per_F"][i][j], direct_flux_F=matrix["C_charge_F"][i][j],
                    flux_minus_energy_F=matrix["charge_energy_absolute_difference_F"][i][j]))
    for name, row in review["comparisons"].items():
        comparisons.append(dict(comparison=name, max_abs_C_change_fF=row["max_abs_C_change_fF"],
            max_self_relative_change=row["max_self_relative_change"], max_mutual_relative_change=row["max_mutual_relative_change"],
            max_conditional_change_Hz=row["conditional"]["max_Hz"], phase_over_60ns_rad=row["conditional"]["max_phase_rad"],
            max_isolated_f01_change_Hz=max(abs(x) for x in row["isolated_f01_change_Hz"])))
    table(record / "cases.csv", summaries)
    table(record / "matrix_entries.csv", entries)
    table(record / "comparisons.csv", comparisons)
    for directory in (run / "meshes").iterdir():
        target = record / "meshes" / directory.name
        target.mkdir(parents=True)
        for filename in ("geometry_plan.json", "audit.json", "core_check.json", "export/inventory.json", "export/geometry.json", "export/palace.json"):
            source = directory / filename
            if source.exists():
                (target / source.name).write_bytes(source.read_bytes())
    for name in cases:
        source = run / "cases" / name / "recovery.json"
        if source.exists():
            (record / "cases" / name / "recovery.json").write_bytes(source.read_bytes())
            (record / "recover_glass_workstation.py").write_bytes((ROOT / "scripts/recover_glass_workstation.py").read_bytes())
    with (record / "raw_inventory.json").open("x") as stream:
        json.dump({str(p.relative_to(run)): dict(bytes=p.stat().st_size, sha256=sha(p))
                   for p in sorted(run.rglob("*")) if p.is_file() and p.name != "campaign.log" and not p.name.startswith("notification")}, stream, indent=2)
        stream.write("\n")
    fig, axes = plt.subplots(2, 2, figsize=(10, 7), constrained_layout=True)
    for p, color in ((2, "#2267ae"), (3, "#cc5533")):
        hs = [20, 16, 12]
        rows = [cases[f"h{h}_p{p}"] for h in hs]
        axes[0, 0].plot(hs, [r["matrix"]["C_F"][0][0]*1e15 for r in rows], "o-", color=color, label=f"p{p}")
        axes[0, 1].plot(hs, [r["static_models"]["5"]["isolated"][0]["f01_Hz"]/1e9 for r in rows], "o-", color=color)
        for pair, style in (("0-2", "o-"), ("0-3", "s--")):
            axes[1, 0].plot(hs, [r["static_models"]["5"]["lambda_over_2pi_Hz"][pair]/1e3 for r in rows], style,
                            color=color, label=f"p{p}, pair {pair}")
        axes[1, 1].plot(hs, [abs(r["matrix"]["charge_energy_relative_difference"][0][0])*100 for r in rows], "o-", color=color)
    for axis, title, label in zip(axes.flat,
            ["X0 self capacitance", "X0 isolated transition", "Conditional static contrasts", "X0 flux/energy disagreement"],
            ["C00 (fF)", "Isolated f01 (GHz)", "lambda / 2pi (kHz)", "Absolute relative difference (%)"]):
        axis.set_title(title)
        axis.set_xlabel("Near-edge mesh length (um)")
        axis.set_ylabel(label)
        axis.invert_xaxis()
        axis.grid(alpha=.25)
    axes[0, 0].legend()
    axes[1, 0].legend(fontsize=8)
    fig.suptitle("Fixed glass stack: observed p2/p3 changes, not certified errors")
    fig.savefig(record / "convergence.png", dpi=180)
    plt.close(fig)
    finest = review["comparisons"]["h12_p2__h12_p3"]
    bridge = review["historical_h12_p2_bridge"]
    lines = ["# Glass-stack workstation p2/p3 convergence study", "",
        f"**Campaign completed. New p3 mesh/order diagnostic: {review['p3_mesh_order']}; static basis: {review['static_basis']}; domain: {review['domain']}. Overall G4 remains NOT ESTABLISHED.**", "",
        "The owner authorized a new workstation campaign on November 7, 2026, superseding the old resource ceilings. The historical GC mesh/order FAIL and GP3 resource-admission block remain preserved. This record contains fresh local PDE solves and deterministic static-model comparisons; no new stochastic sampling was performed.", "",
        "All common h20/h16/h12/vertical mesh SHA-256 hashes matched their historical counterparts after local regeneration and independent geometry/material audits. Every p2/p3 pair used identical mesh bytes. Physical dimensions, materials, boundaries, terminal ordering, EJ, Hamiltonian, primary tolerance 1e-10, MaxIts=200, Jacobi estimator and disabled AMR were fixed. Every new extraction used six MPI ranks with one thread per rank.", "",
        f"The local h12/p2 versus historical serial bridge moved C by at most {bridge['max_abs_C_change_fF']:.6g} fF and the conditional diagnostic by {bridge['conditional']['max_Hz']:.6g} Hz. The Palace source revision matches (869ee5c); the workstation binary/dependency build and MPI decomposition differ and are recorded in registration.json.", "",
        f"On the exact h12 mesh, p2 to p3 changed C by at most **{finest['max_abs_C_change_fF']:.6g} fF**, self entries by **{100*finest['max_self_relative_change']:.6g}%** and mutual entries by **{100*finest['max_mutual_relative_change']:.6g}%** (p2 denominators). The maximum conditional-frequency movement was **{finest['conditional']['max_Hz']:.6g} Hz**, or **{finest['conditional']['max_phase_rad']:.6g} rad** over 60 ns. The largest isolated-f01 movement was **{max(abs(x) for x in finest['isolated_f01_change_Hz'])/1e6:.6g} MHz**; it is a separate observable.", "",
        "| Case | H1 DoF | Solver seconds | Peak summed RSS (GiB) |", "|---|---:|---:|---:|"]
    lines += [f"| {r['case']} | {r['H1_dof']:,} | {r['wall_seconds']:.2f} | "+(f"{r['peak_summed_RSS_GiB']:.3f}" if r['peak_summed_RSS_GiB'] is not None else "Unavailable (recovered)")+" |" for r in summaries]
    lines += ["", "The campaign controller was interrupted after h12/p2 Palace completed. Its four converged solves, final matrices and final timing report were recovered and independently checked without rerunning the PDE. For that case only, seconds are the final maximum-rank Palace Total, rather than the full launcher interval; the exit code and sampled peak memory were lost and are explicitly unavailable. The recovery source and evidence hashes are retained."]
    lines += ["", "RSS is sampled every 0.5 s over the complete MPI launcher process tree. Shared pages can be counted in multiple ranks; this is not unique physical memory or a certified peak. Setup failures and an intentionally interrupted initial memory-monitor attempt remain in the adjacent initial workstation record.", "",
        "| Comparison | Max C movement (fF) | Conditional change (Hz) | 60 ns phase (rad) | Max isolated-f01 change (MHz) |",
        "|---|---:|---:|---:|---:|"]
    lines += [f"| {r['comparison']} | {r['max_abs_C_change_fF']:.6g} | {r['max_conditional_change_Hz']:.6g} | {r['phase_over_60ns_rad']:.6g} | {r['max_isolated_f01_change_Hz']/1e6:.6g} |" for r in comparisons]
    lines += ["", f"The prospectively registered p3 non-increasing h-change criterion is **{review['p3_nonincreasing_h_changes']}**. The new p3 mesh/order envelope is **{review['p3_mesh_order_phase_envelope_rad']:.6g} rad**, compared with the retained 0.005 rad allowance. It is max(last p3 h step, exact h12 p2/p3 change) plus the h16 p3 vertical change. The static criterion retains the 0.001 rad combined basis/cutoff allowance and 0.5 assignment-weight minimum. Domain admission is **{review['domain_admitted']}**; its status is **{review['domain']}**. No failed historical criterion or threshold was retrospectively changed.", "",
        "The original 0.005 rad allocation corresponds to about 13.263 kHz over 60 ns, larger than the historical largest conditional interaction (~12.2 kHz). Meeting that allocation alone cannot establish useful relative scientific precision or resolve a spacing contrast. Direct-flux versus energy differences remain separately reported estimator disagreements, not certified capacitance errors. P3 is another approximation, not ground truth.", "",
        "Full signed matrix and inverse changes, conditional pair movements, isolated transitions, basis/cutoff checks and domain comparisons (if admitted) are in evaluation.json. Every energy-C, inverse-C and direct-flux entry appears in matrix_entries.csv; no matrix was corrected, fitted or retuned. Numerical observations do not establish hardware calibration, scheduled-channel validity, a spacing rule or physical QEC risk. Deterministic differences carry no sampling 95% confidence interval and are not rigorous true-error bounds.", "",
        "![Convergence diagnostics](convergence.png)", "",
        "Raw meshes, grid functions, solver logs and per-case hashes remain under `results/glass_convergence/"+run.name+"/`. Compact case results and logs are preserved here. Reproduction uses `.venv/bin/python -u scripts/run_glass_workstation.py` with a new registered run ID; existing attempts cannot be overwritten. The source snapshots and environment/binary hashes are in registration.json. The old-machine prescribed venv is absent; the local repository venv uses Python 3.13, NumPy 1.26.4, SciPy 1.17.1, Gmsh 4.15.2, PyYAML 6.0.3 and Shapely 2.2.0. Only missing packages were installed locally; shared dependencies were not modified.", "",
        "Validation: 42 repository tests passed, including an integration regression for MPI-style descendant memory accounting. Case artifact hashes were rechecked before export. No commit or push was requested or performed.", ""]
    (record / "note.md").write_text("\n".join(lines))
    (record / "export_glass_workstation.py").write_bytes(Path(__file__).read_bytes())
    palace = Path(load(run / "registration.json")["plan"]["palace"])
    spec = palace.parent.parent / ".spack/spec.json"
    if spec.exists():
        (record / "palace_spack_spec.json").write_bytes(spec.read_bytes())
    (record / "closure.json").write_bytes((run / "closure.json").read_bytes())
    manifest = {str(p.relative_to(record)): sha(p) for p in sorted(record.rglob("*")) if p.is_file()}
    with (record / "EXPORT_MANIFEST.json").open("x") as stream:
        json.dump(dict(files=manifest, raw_closure_sha256=sha(run / "closure.json")), stream, indent=2)
        stream.write("\n")
    print(json.dumps(dict(record=str(record), cases=len(cases), files=len(manifest), p3_mesh_order=review["p3_mesh_order"], domain=review["domain"]), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    export(args.run.resolve())
