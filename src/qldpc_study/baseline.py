"""Registered reproduction of the frozen BB8 software baseline only."""

import csv
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import shlex
import subprocess
import sys
import time

import numpy as np
import stim


ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "configs/bb8_baseline.json"
REFERENCE = ROOT / "reference/bb8-baseline"
CHECKS = {
    "P1-01": "Preserved reference snapshot integrity",
    "P1-02": "All 17 first-build artifacts match the historical reference",
    "P1-03": "All 17 independent-build artifacts match the first build",
    "P1-04": "Independent exact BB8 code and logical certificate",
    "P1-05": "All 24 direct Pauli syndromes and four-layer coverage",
    "P1-06": "All 2272 mechanisms per basis and no undetected single-fault logical",
    "P1-07": "Ideal X/Z circuits have zero detector and logical flips",
    "P1-08": "Frozen effective BP+OSD/BP+LSD settings and observable map retained",
    "P1-09": "Six fixed 20000-shot repeats complete",
    "P1-10": "Within-arm seeded differences at most 0.01",
    "P1-11": "Same-arm same-seed historical differences at most 0.01",
    "P1-12": "Registered sources/configuration remain unchanged",
    "P1-13": "Local record, Wilson intervals and generated-output hashes validate",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def now():
    return datetime.now(timezone.utc).isoformat()


def source_hashes():
    paths = [CONFIG, ROOT / "docs/STUDY_CONTRACT.md"]
    paths += sorted((ROOT / "src").rglob("*.py"))
    paths += sorted((ROOT / "scripts").glob("*.py"))
    paths += sorted(path for path in REFERENCE.rglob("*") if path.is_file() and "__pycache__" not in path.parts)
    return {str(path.relative_to(ROOT)): digest(path) for path in paths}


def log(run, message):
    with (run / "commands.log").open("a", encoding="utf-8") as stream:
        stream.write(f"{now()} {message}\n")


def set_check(run, check_id, condition, observed, artifact):
    rows = load(run / "checks.json")
    rows[check_id] = dict(expected=CHECKS[check_id], observed=observed,
                          status="PASS" if condition else "FAIL", artifact=artifact)
    save(run / "checks.json", rows)
    with (run / "checks.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["check_id", "expected", "observed", "status", "artifact"])
        writer.writeheader()
        writer.writerows(dict(check_id=key, **row) for key, row in rows.items())
    if not condition:
        raise ValueError(f"{check_id} failed: {observed}")


def check_sources(run):
    expected = load(run / "metadata.json")["input_source_hashes"]
    actual = source_hashes()
    set_check(run, "P1-12", actual == expected, "Registered source and input hashes compared", "metadata.json")


def register(run):
    config = load(CONFIG)
    if config["parameters"] != [8, 2, 2] or config["shots_per_seed"] != 20000:
        raise ValueError("Unexpected BB8 reproduction contract")
    run.mkdir(parents=True, exist_ok=False)
    save(run / "analysis_plan.json", config)
    versions = {name: importlib.metadata.version(name) for name in
                ("qldpc", "numpy", "scipy", "sympy", "stim", "sinter", "ldpc")}
    env = dict(python=sys.version, executable=sys.executable, versions=versions)
    save(run / "environment.json", env)
    (run / "environment.txt").write_text(json.dumps(env, indent=2) + "\n", encoding="utf-8")
    metadata = dict(run_id=run.name, scope="BB8 software baseline only", status="REGISTERED",
                    registered_at=now(), registered_before_sampling=True,
                    source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                    worktree_status=subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True),
                    input_source_hashes=source_hashes(), environment=env,
                    validator="Local explicit P1 checks; historical validator not imported or rerun")
    save(run / "metadata.json", metadata)
    save(run / "checks.json", {key: dict(expected=value, observed="Not executed", status="NOT RUN", artifact="")
                               for key, value in CHECKS.items()})
    log(run, shlex.join([sys.executable, "-m", "qldpc_study", "baseline", "register", str(run)]))
    provenance = load(REFERENCE / "PROVENANCE.json")
    matches = {name: digest(REFERENCE / name) == expected for name, expected in provenance["files"].items()}
    save(run / "reference-integrity.json", matches)
    set_check(run, "P1-01", bool(matches) and all(matches.values()),
              f"{sum(matches.values())}/{len(matches)} preserved file hashes match", "reference-integrity.json")
    print(f"Registered {run}; no sampling performed")


def execute(run, label, command):
    log(run, shlex.join(command))
    start = time.monotonic()
    with (run / f"{label}.stdout.log").open("x", encoding="utf-8") as out:
        with (run / f"{label}.stderr.log").open("x", encoding="utf-8") as err:
            result = subprocess.run(command, cwd=ROOT, stdout=out, stderr=err)
    save(run / f"{label}.execution.json", dict(command=command, returncode=result.returncode,
                                               elapsed_seconds=time.monotonic() - start))
    if result.returncode:
        raise RuntimeError(f"{label} failed; see {run / (label + '.stderr.log')}")


def compare_tree(directory, expected):
    return {name: digest(directory / name) == checksum for name, checksum in expected.items()}


def build(run):
    check_sources(run)
    expected = load(REFERENCE / "qualification/manifest.json")["artifacts"]
    builder = REFERENCE / "source/qualify_bb8_toric_schedule.py"
    execute(run, "build", [sys.executable, str(builder), str(run)])
    primary = run / "qualification"
    comparison = compare_tree(primary, expected)
    save(run / "build-comparison.json", comparison)
    set_check(run, "P1-02", len(comparison) == 17 and all(comparison.values()),
              f"{sum(comparison.values())}/{len(comparison)} historical artifact hashes match", "build-comparison.json")
    execute(run, "independent-build", [sys.executable, str(builder), str(run / "independent-rebuild")])
    comparison = compare_tree(run / "independent-rebuild/qualification", expected)
    save(run / "independent-build-comparison.json", comparison)
    set_check(run, "P1-03", len(comparison) == 17 and all(comparison.values()),
              "Independent local build matches historical and first-build artifact hashes", "independent-build-comparison.json")
    validation = load(primary / "validation.json")
    cert = validation["toric_certificate"]
    set_check(run, "P1-04", validation["code_parameters"] == [8, 2, 2]
              and cert["stabilizer_rank"] == 6 and cert["exact_pauli_distance"] == 2
              and cert["logical_symplectic_rank"] == 4,
              "Independent GF(2), logical quotient and exhaustive Pauli distance checks pass", "qualification/toric-certificate.json")
    set_check(run, "P1-05", validation["syndromes"]["single_data_pauli_cases"] == 24
              and validation["layers"] == dict(interaction_count=32, layer_count=4, pairs_per_layer=[8]*4),
              "24 syndromes; 32 interactions in four disjoint eight-pair layers", "qualification/validation.json")
    faults = load(primary / "fault-analysis.json")
    set_check(run, "P1-06", all(faults[basis]["mechanism_count"] == 2272
              and not faults[basis]["undetected_logical_mechanism_ids"]
              and validation["shortest_graphlike_error_length"][basis] == 2
              and not validation["dem_has_undetected_logical_mechanism"][basis] for basis in ("x", "z")),
              "2272 per basis in all registered categories; no undetected single-fault logical", "qualification/fault-analysis.json")
    ideal = {}
    observables = {}
    for name in ("primary_circuit.stim", "z_basis_circuit.stim"):
        circuit = stim.Circuit.from_file(str(primary / name))
        detectors, logicals = circuit.without_noise().compile_detector_sampler(seed=0).sample(
            100, separate_observables=True)
        ideal[name] = bool(not np.any(detectors) and not np.any(logicals))
        observables[name] = [dict(instruction_index=i, observable=int(op.gate_args_copy()[0]),
                                  record_targets=[str(target) for target in op.targets_copy()])
                             for i, op in enumerate(circuit.flattened()) if op.name == "OBSERVABLE_INCLUDE"]
    save(run / "ideal-checks.json", ideal)
    save(run / "observable-map.json", dict(convention="Record targets refer to the position of each include instruction",
                                            logical_basis="qualification/code.json rows X0,X1,Z0,Z1 in [X|Z] order",
                                            memory_observables=observables))
    set_check(run, "P1-07", all(ideal.values()), "100 ideal shots per memory basis: zero detector/logical flips", "ideal-checks.json")
    set_check(run, "P1-08", digest(primary / "decoders.json") == expected["decoders.json"]
              and all(observables.values()), "Effective settings match reference; memory include positions retained", "observable-map.json")
    metadata = load(run / "metadata.json")
    metadata.update(status="BUILT", built_at=now())
    save(run / "metadata.json", metadata)
    print(f"Two independent BB8 builds validated: {run}")


def sample(run):
    check_sources(run)
    if load(run / "metadata.json")["status"] != "BUILT":
        raise ValueError("Sampling requires a successfully completed local build")
    config = load(run / "analysis_plan.json")
    metadata = load(run / "metadata.json")
    metadata.update(status="SAMPLING", sampling_started_at=now())
    save(run / "metadata.json", metadata)
    command = [sys.executable, str(REFERENCE / "source/run_phase0_confirmation.py"), str(run),
               "--artifact-directory", "qualification", "--shots", str(config["shots_per_seed"]),
               "--primary-seeds", *map(str, config["primary_seeds"]),
               "--secondary-seeds", *map(str, config["secondary_seeds"]),
               "--control-seeds", *map(str, config["control_seeds"]),
               "--output", str(run / "confirmation.json"), "--metrics-output", str(run / "metrics.csv")]
    execute(run, "sampling", command)
    validate(run)


def validate(run):
    from .experiment import wilson

    check_sources(run)
    result = load(run / "confirmation.json")
    config = load(run / "analysis_plan.json")
    historical = load(REFERENCE / "record/confirmation.json")["arms"]
    arms = result["arms"]
    wanted = dict(primary_si1000_bp_osd=config["primary_seeds"], primary_si1000_bp_lsd=config["secondary_seeds"],
                  generic_depolarizing_bp_osd=config["control_seeds"])
    complete = set(arms) == set(wanted) and all(
        [row["seed"] for row in arms[arm]] == seeds and all(row["shots"] == 20000 for row in arms[arm])
        for arm, seeds in wanted.items())
    set_check(run, "P1-09", complete, "Six fixed repeats; 120000 total shots", "confirmation.json")
    within = {arm: abs(rows[0]["estimate"] - rows[1]["estimate"]) for arm, rows in arms.items()}
    set_check(run, "P1-10", all(delta <= config["acceptance"]["within_arm_seeded_estimate_difference_max"] for delta in within.values()),
              json.dumps(within, sort_keys=True), "confirmation.json")
    historical_deltas = {f"{arm}:{row['seed']}": abs(row["estimate"] - ref["estimate"])
                         for arm, rows in arms.items() for row, ref in zip(rows, historical[arm], strict=True)}
    save(run / "historical-comparison.json", historical_deltas)
    set_check(run, "P1-11", all(delta <= config["acceptance"]["same_arm_same_seed_estimate_difference_from_historical_max"]
                                for delta in historical_deltas.values()),
              json.dumps(historical_deltas, sort_keys=True), "historical-comparison.json")
    intervals_valid = all(0 <= row["failures"] <= row["shots"] and row["estimate"] == row["failures"] / row["shots"]
                          and np.allclose(wilson(row["failures"], row["shots"]), [row["ci95_low"], row["ci95_high"]], atol=1e-14)
                          for rows in arms.values() for row in rows)
    prior = load(run / "checks.json")
    record_ok = all(row["status"] == "PASS" for key, row in prior.items() if key != "P1-13")
    checksums = {str(path.relative_to(run)): digest(path) for path in sorted(run.rglob("*"))
                 if path.is_file() and path.name not in {"metadata.json", "checks.json", "checks.csv", "outputs.sha256.json", "commands.log"}}
    save(run / "outputs.sha256.json", checksums)
    set_check(run, "P1-13", record_ok and intervals_valid and bool(checksums),
              "All local gates pass; counts/intervals validated; output hashes retained", "outputs.sha256.json")
    metadata = load(run / "metadata.json")
    metadata.update(status="COMPLETE", completed_at=now(), checks={"PASS": len(CHECKS), "FAIL": 0, "NOT RUN": 0})
    save(run / "metadata.json", metadata)
    print(json.dumps(dict(run_id=run.name, status="COMPLETE", checks=metadata["checks"],
                          historical_differences=historical_deltas), indent=2))


def main(action, run_directory):
    run = Path(run_directory).resolve()
    if action != "register":
        log(run, shlex.join([sys.executable, "-m", "qldpc_study", "baseline", action, str(run)]))
    try:
        {"register": register, "build": build, "sample": sample, "validate": validate}[action](run)
    except Exception as error:
        if (run / "metadata.json").exists():
            metadata = load(run / "metadata.json")
            metadata.update(status="FAILED", failure=str(error), failed_at=now())
            save(run / "metadata.json", metadata)
        raise
