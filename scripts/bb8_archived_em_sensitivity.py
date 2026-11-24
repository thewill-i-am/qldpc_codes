"""Admit saved BB8 glass matrices and compare their full static Hamiltonians.

Only the curated compact archive is read. No mesh, solver or job launch.
With no --output, print the audit/analysis JSON without writing files.
"""

import argparse
from copy import deepcopy
import csv
from dataclasses import asdict, replace
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time

import numpy as np
import scipy
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from qldpc_study.hamiltonian import TransmonSystem

EXPERIMENTS = Path("docs/experiments")
WORK = EXPERIMENTS / "GC_2026-11-07_workstation-02"
OLD = EXPERIMENTS / "GC_2026-11-06_glass-convergence"
BASE = EXPERIMENTS / "GEM_2026-11-06_glass-1h"
RS = EXPERIMENTS / "GF_2026-11-07_h2-p3-rs02"
FINAL = Path("data/em/bb8_glass_h2_p3_final.json")
CIRCUIT = Path("configs/hardware.yaml")
STACK = Path("configs/hardware_glass_top_ground_v1.yaml")
CONVERGENCE = Path("configs/e4_convergence.json")
FROZEN = EXPERIMENTS / "VC_2026-11-08_frozen-controls"
NODES = ("X0", "D4", "X1", "D5")
INTENDED = ("0-1", "2-3")
PARASITIC = ("0-2", "0-3", "1-2", "1-3")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def archived_json(root, record, name):
    manifest = read_json(root / record / "EXPORT_MANIFEST.json")["files"]
    path = root / record / name
    require(sha(path) == manifest.get(str(name)), f"archive digest mismatch: {record / name}")
    return read_json(path)


def matrix_checks(matrix):
    """Check energy-derived Q=CV plus stored Palace inverse; never repair C."""
    C = np.asarray(matrix["C_F"], dtype=float)
    saved = np.asarray(matrix["C_inverse_per_F"], dtype=float)
    require(C.shape == saved.shape == (4, 4) and np.isfinite(C).all() and np.isfinite(saved).all(),
            "expected a complete finite 4-terminal C and inverse")
    require(np.array_equal(C, C.T), "energy Maxwell C is not symmetric")
    require((C[~np.eye(4, dtype=bool)] <= 0).all() and (C.sum(axis=1) > 0).all(),
            "wrong Maxwell signs or nonpositive grounded row sum")
    minimum = float(np.linalg.eigvalsh(C)[0])
    require(minimum > 0, "C is not positive definite")
    inv = np.linalg.inv(C)
    defect = float(np.max(abs(C @ saved - np.eye(4))))
    require(defect <= 1e-9 and np.allclose(inv, saved, rtol=1e-9, atol=0),
            "archived inverse disagrees with full matrix inversion")
    voltage, energy = (np.asarray(matrix[key], dtype=float) for key in ("voltage_V", "energies_J"))
    require(voltage.shape == energy.shape == (4,) and (voltage > 0).all() and (energy > 0).all(),
            "missing terminal energies/voltages")
    closure = float(np.max(abs(2 * energy / voltage**2 - C.diagonal())) / np.max(abs(C)))
    require(closure <= 1e-10, "energy/actual-voltage Maxwell closure failed")
    return C, inv, dict(minimum_eigenvalue_F=minimum, row_sums_F=C.sum(axis=1).tolist(),
                        inverse_max_entry_identity_defect=defect, energy_closure_relative=closure)


def normalized_config(config):
    """Strip only recorded filesystem paths; all settings remain comparable."""
    normalized = deepcopy(config)
    del normalized["Problem"]["Output"], normalized["Model"]["Mesh"]
    return normalized


def changed_paths(a, b, prefix=""):
    if isinstance(a, dict) and isinstance(b, dict):
        result = []
        for key in sorted(a.keys() | b.keys()):
            path = f"{prefix}.{key}" if prefix else key
            result.extend(changed_paths(a[key], b[key], path) if key in a and key in b else [path])
        return result
    return [] if a == b else [prefix]


def classify(first, second):
    """Compare *admitted* cases; a changed build is never a pure mesh step."""
    a, b = first["provenance"], second["provenance"]
    conf = changed_paths(a["configuration"], b["configuration"])
    geom = changed_paths(a["mesh_parameters"], b["mesh_parameters"])
    same_mesh = a["mesh_sha256"] == b["mesh_sha256"]
    build = a["palace_binary_sha256"] != b["palace_binary_sha256"]
    layout = (a["mpi_ranks"], a["threads"]) != (b["mpi_ranks"], b["threads"])
    if same_mesh and not conf and (build or layout):
        kind = "same_mesh_build_and_or_MPI_bridge"
    elif not same_mesh and (build or layout):
        kind = "mesh_plus_build_and_or_MPI"
    elif same_mesh and not build and not layout and conf == ["Solver.Order"]:
        kind = "exact_mesh_order"
    elif same_mesh and not build and not layout and conf == ["Solver.Linear.Tol"]:
        kind = "exact_mesh_linear_tolerance"
    elif same_mesh and not build and not layout and conf == ["Solver.Linear.EstimatorMG"]:
        kind = "exact_mesh_estimator_preconditioner"
    elif not same_mesh and not conf and not build and not layout and geom == ["in_plane_near_um"]:
        kind = "in_plane_mesh_only"
    elif not same_mesh and not conf and not build and not layout and geom and set(geom) <= {
            "silicon_z_um", "glass_z_um", "upper_vacuum_offsets_um"}:
        kind = "vertical_mesh_only"
    else:
        kind = "mixed_or_duplicate"
    return dict(kind=kind, config_changes=conf, mesh_parameter_changes=geom, same_mesh_hash=same_mesh,
                build_changed=build, mpi_or_thread_layout_changed=layout)


def load_cases(root=ROOT):
    """Read admitted matrix inputs, verify archive digests and refuse mismatches."""
    groups = {record: archived_json(root, record, "registration.json")
              for record in (WORK, OLD, BASE, RS)}
    work, old, base, rs = (groups[record] for record in (WORK, OLD, BASE, RS))
    canonical = read_json(root / FINAL)
    acceptance = archived_json(root, RS, "owner_acceptance.json")
    closure = archived_json(root, RS, "closure.json")
    raw_path = RS / "raw_result.json"
    require(canonical["run_id"] == acceptance["run_id"] == RS.name and
            canonical["status"] == "OWNER_ACCEPTED_FINAL" and
            acceptance["decision"] == "ACCEPTED_FINAL_NOMINAL_EM_SOLUTION" and
            canonical["terminal_order"] == list(NODES) and canonical["units"]["C_F"] == "F" and
            canonical["source_result"] == str(raw_path) and canonical["acceptance_record"] == str(RS / "owner_acceptance.json") and
            canonical["mesh_sha256"] == rs["mesh_inventory"]["mesh_sha256"] and
            canonical["palace_binary_sha256"] == rs["binary_sha256"] and
            sha(root / raw_path) == canonical["source_result_sha256"] == closure["result_sha256"] ==
            acceptance["raw_result_sha256"] and
            sha(root / RS / "owner_acceptance.json") == canonical["acceptance_record_sha256"],
            "owner-selected input provenance mismatch")
    for path, field in ((CIRCUIT, "static_circuit_contract_sha256"), (STACK, "physics_contract_sha256")):
        key = str(path)
        require(sha(root / path) == canonical[field] == work["input_hashes"][key] ==
                old["frozen_input_hashes"][key] == rs["remote_source_sha256"][key],
                f"physical/circuit contract digest mismatch: {key}")
    contract = yaml.safe_load((root / CIRCUIT).read_bytes())
    stack = yaml.safe_load((root / STACK).read_bytes())
    require(contract["geometry"]["terminal_order"] == list(NODES) and
            contract["electrical"]["junction_capacitance_total"]["value"] == 0 and
            contract["electrical"]["idle_flux"]["value"] == 0, "unexpected static-model contract")
    ref = normalized_config(archived_json(root, WORK, "cases/h12_p3/config.json"))
    ref_geom = archived_json(root, WORK, "meshes/h12/geometry_plan.json")
    geometry = {label: (WORK / "meshes" / label,
                        archived_json(root, WORK, f"meshes/{label}/geometry_plan.json"),
                        archived_json(root, WORK, f"meshes/{label}/inventory.json")["mesh_sha256"])
                for label in ("h20", "h16", "h12", "vertical_h16")}
    geometry["h2"] = (RS, archived_json(root, RS, "geometry_plan.json"), rs["mesh_inventory"]["mesh_sha256"])
    cases = {}

    def admit(name, record, prefix, mesh_name, build_key, mpi, threads, result_file="result.json"):
        run = groups[record]
        row = archived_json(root, record, prefix / result_file)
        config = archived_json(root, record, prefix / "config.json")
        result_path = record / prefix / result_file
        config_path = record / prefix / "config.json"
        path, plan, expected_mesh = geometry[mesh_name]
        require(all(plan[k] == ref_geom[k] for k in ("variant", "stack_specification", "stack_specification_sha256",
                    "owner_boundary_decision", "exterior", "tolerances")), f"incompatible physical geometry: {name}")
        normal = normalized_config(config)
        require(set(changed_paths(ref, normal)) <= {"Solver.Order", "Solver.Linear.Tol", "Solver.Linear.EstimatorMG"},
                f"material, terminal, boundary or solver mismatch: {name}")
        matrix = row["matrix"]
        checks = row["algebraic_checks"]
        rc = row["execution"]["returncode"]
        recovered = record == WORK and name == "h12_p2" and rc is None
        if recovered:
            archived_json(root, record, prefix / "recovery.json")
        require(row["status"] == "PASS" and (rc == 0 or recovered) and checks and all(checks.values()) and
                matrix["all_terminal_solves_converged"] and len(matrix["solver_iterations"]) == len(NODES),
                f"not a completed four-terminal result: {name}")
        if prefix != Path():
            case_reg = archived_json(root, record, prefix / "registration.json")
            require(case_reg["mesh_sha256"] == expected_mesh and case_reg["config_sha256"] == sha(root / config_path) and
                    case_reg["expected_H1_dof"] == matrix["H1_unknowns"][0], f"case/mesh registration mismatch: {name}")
        elif record == BASE:
            require(run["mesh_sha256"] == expected_mesh and run["config_sha256"] == sha(root / config_path) and
                    row["node_order"] == run["node_order"] == list(NODES), "original archival extraction mismatch")
        elif record == RS:
            require(all(canonical[k] == matrix[k] for k in ("C_F", "C_inverse_per_F")) and
                    canonical["H1_degrees_of_freedom"] == matrix["H1_unknowns"][0] and
                    canonical["field_order"] == normal["Solver"]["Order"] and
                    canonical["near_edge_mesh_length_um"] == plan["mesh"]["in_plane_near_um"], "h2 canonical array mismatch")
        logpath = prefix / "solve.stdout.log"
        log = root / record / logpath
        manifest = read_json(root / record / "EXPORT_MANIFEST.json")["files"]
        require(sha(log) == manifest.get(str(logpath)) and re.search(r"\b869ee5c\b", log.read_text()),
                f"cannot attest Palace source revision: {name}")
        C, inv, algebra = matrix_checks(matrix)
        provenance = dict(run_id=record.name, result_path=str(result_path), result_sha256=sha(root / result_path),
                          matrix_key="matrix.C_F", config_path=str(config_path), config_sha256=sha(root / config_path),
                          manifest_path=str(record / "EXPORT_MANIFEST.json"),
                          registration_path=str(record / "registration.json"),
                          geometry_plan_path=str(path / "geometry_plan.json"), mesh_sha256=expected_mesh,
                          mesh_parameters=plan["mesh"], configuration=normal, palace_changeset="869ee5c",
                          palace_binary_sha256=run[build_key], mpi_ranks=mpi, threads=threads,
                          H1_dof=matrix["H1_unknowns"][0], recovered_after_completion=recovered)
        cases[name] = dict(admission="PASS_STATIC_COMPARABILITY", provenance=provenance,
                           C_F=C.tolist(), C_inverse_per_F=inv.tolist(),
                           C_inverse_archived_per_F=matrix["C_inverse_per_F"],
                           direct_flux_self_deficit_fraction=(1 - np.diag(matrix["C_charge_F"]) / C.diagonal()).tolist(),
                           algebra=algebra)

    for mesh in ("h20", "h16", "h12", "vertical_h16"):
        for order in (2, 3):
            name = f"{mesh}_p{order}"
            admit(name, WORK, Path("cases") / name, mesh, "palace_binary_sha256",
                  work["plan"]["mpi_ranks"], work["plan"]["threads_per_rank"])
    for case, mesh in (("linear_tight", "h20"), ("estimator_bridge", "h20"), ("h16_p2", "h16"),
                       ("h12_p1", "h12"), ("h12_p2", "h12"), ("vertical_h16", "vertical_h16")):
        admit("serial_" + case, OLD, Path("cases") / case, mesh, "Palace_binary_sha256", 1, 1)
    admit("serial_h20_p2_original", BASE, Path(), "h20", "Palace_binary_sha256", 1, 1)
    admit("h2_p3", RS, Path(), "h2", "binary_sha256", rs["plan"]["mpi_ranks"], rs["plan"]["threads_per_rank"], "raw_result.json")
    # Match the historical h20 baseline copy to its completed original, without counting it twice.
    baseline_copy = archived_json(root, OLD, "baseline.json")
    require(baseline_copy["matrix"]["C_F"] == cases["serial_h20_p2_original"]["C_F"], "h20 baseline alias mismatch")
    cases["h2_p3"]["provenance"].update(canonical_artifact=str(FINAL), canonical_sha256=sha(root / FINAL),
                                         remote_raw_directory=canonical["remote_raw_directory"])
    provenance = {record.name: {k: reg[k] for k in ("source_repository", "source_commit", "source_modifications", "worktree",
                  "remote_commit", "remote_modifications", "environment", "python_environment", "spack_version") if k in reg}
                  for record, reg in groups.items()}
    require(stack["variant_id"] == ref_geom["variant"] and stack["geometry"]["terminal_order"] == list(NODES) and
            stack["base_contract_sha256"] == sha(root / CIRCUIT) and
            base["input_source_hashes"][str(STACK)] == sha(root / STACK) and
            sha(root / stack["geometry"]["source_geometry"]) == stack["geometry"]["source_geometry_sha256"],
            "stack/terminal/polygon provenance mismatch")
    return cases, contract, provenance


def static_metrics(system):
    report = system.static_report()
    embedding = system.computational_embedding()
    state_energy = dict(zip(map(tuple, embedding["bits"]), embedding["energies_GHz"]))
    for i, (mode, record) in enumerate(zip(system.modes, report["isolated"])):
        single = tuple(int(i == j) for j in range(system.nodes))
        record.update(node=NODES[i], isolated_levels_relative_to_ground_Hz=(mode.energies * 1e9).tolist(),
                      dressed_f01_other_labels_zero_Hz=float((state_energy[single]-state_energy[(0,)*4])*1e9))
    report["charge_charge_over_h_Hz"] = {f"{i}-{j}": float(system.couplings_GHz[i, j]*1e9)
                                        for i in range(4) for j in range(i+1, 4)}
    return report


def finite_difference(name_a, name_b, cases, window_ns=60):
    a, b = cases[name_a], cases[name_b]
    result = dict(from_case=name_a, to_case=name_b, **classify(a, b))
    for key in ("C_F", "C_inverse_per_F"):
        first, second = np.array(a[key]), np.array(b[key])
        delta = second - first
        result[f"delta_{key}"] = delta.tolist()
        result[f"relative_delta_{key}"] = [[float(d/x) if x else None for d, x in zip(ds, xs)]
                                            for ds, xs in zip(delta, first)]
    sa, sb = a["static"], b["static"]
    for key in ("f01_Hz", "alpha_Hz", "dressed_f01_other_labels_zero_Hz"):
        result[f"delta_{key}"] = {i["node"]: j[key]-i[key] for i, j in zip(sa["isolated"], sb["isolated"])}
    for key in ("charge_charge_over_h_Hz", "leading_exchange_over_2pi_Hz", "lambda_over_2pi_Hz"):
        result[f"delta_{key}"] = {k: sb[key][k]-v for k, v in sa[key].items()}
    result["max_abs_parasitic_lambda_60ns_phase_diagnostic_rad"] = float(
        2*np.pi*window_ns*1e-9*max(abs(result["delta_lambda_over_2pi_Hz"][k]) for k in PARASITIC))
    return result


def analyze(root=ROOT):
    cases, contract, provenance = load_cases(root)
    plan = read_json(root / CONVERGENCE)
    require(sha(root / CONVERGENCE) == read_json(root / WORK / "registration.json")["input_hashes"][str(CONVERGENCE)],
            "static-basis plan digest mismatch")
    EJ = [contract["electrical"]["EJmax_over_h"]["value"][node] for node in NODES]
    window = plan["numerical_acceptance"]["declared_window_ns"]
    for row in cases.values():
        models = {f"L{l}_N{n}": static_metrics(TransmonSystem(row["C_F"], EJ, l, n))
                  for l, n in ((4, 18), (5, 18), (5, 22))}
        row["static"] = models["L5_N18"]
        def movement(a, b):
            x, y = (models[k]["lambda_over_2pi_Hz"] for k in (a, b))
            return float(2*np.pi*window*1e-9 * max(abs(y[k]-x[k]) for k in PARASITIC))
        row["static_basis_check"] = dict(L4_to_L5_N18_rad=movement("L4_N18", "L5_N18"),
                                          N18_to_N22_L5_rad=movement("L5_N18", "L5_N22"),
                                          minimum_assignment_weight=min(m["minimum_assignment_weight"] for m in models.values()))
    pairs = [("h12_p3", "h2_p3"), ("h16_p3", "h2_p3"), ("h20_p3", "h2_p3")]
    pairs += [(f"{mesh}_p2", f"{mesh}_p3") for mesh in ("h12", "h16", "h20", "vertical_h16")]
    pairs += [(f"{a}_p{p}", f"{b}_p{p}") for p in (2, 3) for a, b in
              (("h20", "h16"), ("h16", "h12"), ("h16", "vertical_h16"))]
    pairs += [("serial_h12_p1", "serial_h12_p2"), ("serial_h20_p2_original", "serial_estimator_bridge"),
              ("serial_h20_p2_original", "serial_linear_tight"), ("serial_linear_tight", "h20_p2"),
              ("serial_linear_tight", "serial_h16_p2"), ("serial_h16_p2", "serial_h12_p2"),
              ("serial_h16_p2", "serial_vertical_h16"), ("serial_h12_p2", "h12_p2")]
    return dict(schema_version=1, scope="Finite-configuration static sensitivity only; no continuum, gate, or logical inference",
                terminal_order=NODES, intended_pairs=INTENDED, parasitic_pairs=PARASITIC, EJ_over_h_GHz=EJ,
                idle_flux_Phi0=0, CJ_F=0, primary_static_basis={"retained_levels_per_node": 5, "charge_cutoff": 18},
                static_phase_window_ns=window, conventions={"C": "Energy-derived grounded signed Maxwell Q=C V; no correction",
                    "charge_charge": "4 e^2 (C^-1)_ij / h multiplies n_i n_j for i<j",
                    "lambda": "(E11-E10-E01+E00)/(2h) in Hz; the other two dressed labels are zero; not global ZZ or gate phase",
                    "relative": "(second-first)/first entrywise; null for zero denominator"},
                exclusions={"GP3_2026-11-06_exact-h12-admission": "p3 dry run only; actual h12/p3 is the later workstation case",
                    "GF_2026-11-07_h4-p3 / h5-p3 / h5-p3-02 / h0p5-preflight": "no completed extraction",
                    "GEM_2026-11-06_glass-pilot": "incomplete; no four-terminal C",
                    "E2/E3/E4/E4A/E4P3": "different physical stack/crop/boundaries; not a glass numerical comparator"},
                historical_gates={"mesh_order": "FAIL", "domain": "NOT RUN", "G4": "NOT ESTABLISHED"},
                archive_campaign_sources=provenance,
                environment=dict(python=sys.version.split()[0], numpy=np.__version__, scipy=scipy.__version__, pyyaml=yaml.__version__),
                analysis_input_sha256={str(path): sha(root / path) for path in
                    (CIRCUIT, STACK, CONVERGENCE, Path("src/qldpc_study/hamiltonian.py"),
                     Path("scripts/bb8_archived_em_sensitivity.py"))}, cases=cases,
                comparisons=[finite_difference(a, b, cases, window) for a, b in pairs])


def max_abs(values):
    return max(abs(v) for v in values)


def write_report(report, output):
    """Publish only new files, never overwrite an archive or previous report."""
    paths = [output / name for name in ("static_sensitivity.json", "comparisons.csv", "matrix_entries.csv")]
    require(not any(path.exists() for path in paths), "report already exists; choose a fresh output directory")
    output.mkdir(parents=True, exist_ok=True)
    with paths[0].open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    with paths[1].open("x", newline="") as stream:
        out = csv.writer(stream, lineterminator="\n")
        out.writerow(("from_case", "to_case", "kind", "max_abs_delta_C_fF", "max_abs_self_percent",
                      "max_abs_mutual_percent", "max_abs_delta_f01_MHz", "max_abs_delta_alpha_MHz",
                      "max_abs_delta_intended_exchange_Hz", "max_abs_delta_parasitic_exchange_Hz",
                      "max_abs_delta_parasitic_lambda_Hz", "max_abs_parasitic_lambda_60ns_phase_diagnostic_rad"))
        for d in report["comparisons"]:
            rel = d["relative_delta_C_F"]
            ex, lam = (d[k] for k in ("delta_leading_exchange_over_2pi_Hz", "delta_lambda_over_2pi_Hz"))
            out.writerow((d["from_case"], d["to_case"], d["kind"], max_abs(np.ravel(d["delta_C_F"]))*1e15,
                          max_abs(rel[i][i] for i in range(4))*100,
                          max_abs(rel[i][j] for i in range(4) for j in range(i+1, 4) if rel[i][j] is not None)*100,
                          max_abs(d["delta_f01_Hz"].values())*1e-6, max_abs(d["delta_alpha_Hz"].values())*1e-6,
                          max_abs(ex[k] for k in INTENDED), max_abs(ex[k] for k in PARASITIC),
                          max_abs(lam[k] for k in PARASITIC), d["max_abs_parasitic_lambda_60ns_phase_diagnostic_rad"]))
    with paths[2].open("x", newline="") as stream:
        out = csv.writer(stream, lineterminator="\n")
        out.writerow(("case", "row", "column", "C_F", "computed_C_inverse_per_F", "archived_C_inverse_per_F"))
        for name, row in report["cases"].items():
            for i, a in enumerate(NODES):
                for j, b in enumerate(NODES):
                    out.writerow((name, a, b, *(row[k][i][j] for k in
                        ("C_F", "C_inverse_per_F", "C_inverse_archived_per_F"))))


def driven_preflight(root=ROOT):
    """First archived D4 Ry(pi/2) only, with a common fixed drive and frame."""
    import resource
    from qldpc_study.dynamics import logical_rotation, map_difference, map_metrics
    from qldpc_study.fused_charge_propagation import FusedChargeSplit
    from qldpc_study.pulse_calibration import CalibrationContext, IQPulse

    require(0 < resource.getrlimit(resource.RLIMIT_AS)[0] <= 4 * 1024**3 and
            all(os.environ.get(k) == "1" for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")),
            "use a 4 GiB AS cap, one BLAS thread and an external <=120 s timeout")
    start = time.monotonic()
    cases, contract, _ = load_cases(root)
    source = "finalist_confirmation_review.json"
    review = archived_json(root, FROZEN, source)
    pulse = IQPulse(**next(row["best"]["microwave"][0] for row in review["selected"] if row["job"]["arm"] == "full"))
    require(pulse.node == 1 and pulse.duration_ns == 80 and pulse.angle == np.pi/2 and
            pulse.start_ns == pulse.origin_ns, "unexpected frozen first-pulse definition")
    EJ = [contract["electrical"]["EJmax_over_h"]["value"][node] for node in NODES]
    nominal = TransmonSystem(cases["h2_p3"]["C_F"], EJ, 7, 22)
    nominal_n01 = float(nominal.modes[1].charge[0, 1])
    frame_GHz = [float(mode.energies[1]) for mode in nominal.modes]
    frame_GHz[1] = pulse.carrier_GHz
    target = logical_rotation(4, 1, pulse.angle, "y")
    summaries = {}
    maps = {}
    for levels, dt in ((5, .025), (5, .0125), (7, .025)):
        for case in ("h2_p3", "h12_p3"):
            tick = time.monotonic()
            system = TransmonSystem(cases[case]["C_F"], EJ, levels, 22)
            dressing = system.computational_embedding()
            V, bits = dressing["embedding"], dressing["bits"]
            # IQPulse encodes rotation units. Cancel the propagator's arm-specific
            # 1/n01 normalization so the coefficient of n_D4(t) really is frozen.
            applied = replace(pulse, scale=pulse.scale*system.modes[1].charge[0, 1]/nominal_n01)
            context = CalibrationContext(pulse.start_ns, pulse.start_ns + pulse.duration_ns, microwave=[applied])
            result = FusedChargeSplit(system).evolve(context, dt, embedding=V)
            raw = V.conj().T @ result["final_states"]
            M = np.exp(2j*np.pi*(bits @ frame_GHz)*pulse.duration_ns)[:, None] * raw
            key = f"{case}_L{levels}_dt{dt}"
            maps[key] = M
            summaries[key] = dict(case=case, levels=levels, charge_cutoff=22, dt_ns=dt, steps=result["steps"],
                                  seconds=time.monotonic()-tick, minimum_idle_assignment=dressing["minimum_assignment_weight"],
                                  isometry_defect=result["propagated_isometry_defect"], metrics=map_metrics(M, target))
    observed = {}
    for levels, dt in ((5, .025), (5, .0125), (7, .025)):
        a, b = (f"{case}_L{levels}_dt{dt}" for case in ("h12_p3", "h2_p3"))
        observed[f"L{levels}_dt{dt}"] = dict(**map_difference(maps[a], maps[b]),
            delta_h2_minus_h12={k: summaries[b]["metrics"][k]-v for k, v in summaries[a]["metrics"].items()
                                if isinstance(v, float)})
    checks = {case: {name: map_difference(maps[f"{case}_L5_dt0.025"], maps[f"{case}_{fine}"])
                     for name, fine in (("time_step", "L5_dt0.0125"), ("retained_levels", "L7_dt0.025"))}
              for case in ("h2_p3", "h12_p3")}
    return dict(status="COMPLETED_DRIVEN_SEGMENT_PREFLIGHT_ONLY", duration_ns=pulse.duration_ns,
                archive_scope="First microwave rotation of VC finalist; full four-mode retained H for each saved C; no CZ/CNOT/window/decoder",
                control_source=str(FROZEN / source), control_source_sha256=sha(root / FROZEN / source),
                pulse=asdict(pulse), physical_charge_drive_normalizer_n01=nominal_n01,
                common_output_frame_frequency_GHz=frame_GHz, embedding="Each arm's native idle dressed basis, phased and ordered by the same bare-bit labels",
                input_sha256={**{cases[c]["provenance"]["result_path"]: cases[c]["provenance"]["result_sha256"]
                                 for c in ("h12_p3", "h2_p3")},
                              **{p: sha(root / p) for p in ("scripts/bb8_archived_em_sensitivity.py",
                                         "src/qldpc_study/hamiltonian.py", "src/qldpc_study/dynamics.py",
                                         "src/qldpc_study/pulse_calibration.py", "src/qldpc_study/validated_propagation.py",
                                         "src/qldpc_study/fused_charge_propagation.py")}},
                arms=summaries, observed_matrix_contrast=observed, numerical_spot_checks=checks,
                process_seconds=time.monotonic()-start, peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                interpretation="Screening estimate for this one local rotation only. No joint finest L/time check, complete gate schedule, channel or decoded sensitivity.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    exclusive = parser.add_mutually_exclusive_group()
    exclusive.add_argument("--output", type=Path, help="Directory for new compact reports (no overwrite)")
    exclusive.add_argument("--drive-preflight", type=Path, help="New JSON for one optional bounded driven preflight")
    args = parser.parse_args()
    if args.drive_preflight is not None:
        require(args.drive_preflight.parent.is_dir() and not args.drive_preflight.exists(), "need a fresh preflight path")
        payload = json.dumps(driven_preflight(), indent=2, allow_nan=False)
        with args.drive_preflight.open("x") as stream:
            stream.write(payload + "\n")
    elif args.output is None:
        print(json.dumps(analyze(), allow_nan=False))
    else:
        write_report(analyze(), args.output)
