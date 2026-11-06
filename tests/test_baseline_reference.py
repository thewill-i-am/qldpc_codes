import hashlib
import json
from pathlib import Path

from qldpc_study.baseline import CONFIG, REFERENCE


def test_imported_snapshot_integrity_and_scope():
    provenance = json.loads((REFERENCE / "PROVENANCE.json").read_text())
    actual = {str(path.relative_to(REFERENCE)) for path in REFERENCE.rglob("*")
              if path.is_file() and "__pycache__" not in path.parts}
    assert actual == set(provenance["files"]) | {"PROVENANCE.json"}
    assert len(provenance["files"]) == 33
    assert {Path(name).parts[0] for name in provenance["files"]} == {"qualification", "record", "source"}
    for name, expected in provenance["files"].items():
        assert hashlib.sha256((REFERENCE / name).read_bytes()).hexdigest() == expected
    historical = json.loads((REFERENCE / "record/metadata.json").read_text())
    for path in (REFERENCE / "source").glob("*.py"):
        assert hashlib.sha256(path.read_bytes()).hexdigest() == historical["source_hashes"][f"scripts/{path.name}"]


def test_fixed_sampling_protocol_preserves_historical_design():
    config = json.loads(CONFIG.read_text())
    historical = json.loads((REFERENCE / "record/analysis_plan.json").read_text())
    assert config["parameters"] == [8, 2, 2]
    for arm, key in (("primary_si1000_bp_osd", "primary_seeds"),
                     ("primary_si1000_bp_lsd", "secondary_seeds"),
                     ("generic_depolarizing_bp_osd", "control_seeds")):
        assert config[key] == historical["arms"][arm]["seeds"]
        assert config["shots_per_seed"] == historical["arms"][arm]["shots_per_seed"] == 20000
    assert config["acceptance"]["within_arm_seeded_estimate_difference_max"] == 0.01


def test_preserved_local_completion_record_and_sampling_counts():
    root = Path(__file__).resolve().parents[1]
    record = root / "docs/experiments/P1_2026-11-06_bb8-baseline-reproduction"
    exported = json.loads((record / "EXPORT_MANIFEST.json").read_text())
    for name, expected in exported["files"].items():
        assert hashlib.sha256((record / name).read_bytes()).hexdigest() == expected
    metadata = json.loads((record / "metadata.json").read_text())
    assert metadata["status"] == "COMPLETE"
    assert metadata["checks"] == {"PASS": 13, "FAIL": 0, "NOT RUN": 0}
    local = json.loads((record / "confirmation.json").read_text())
    historical = json.loads((REFERENCE / "record/confirmation.json").read_text())
    assert local == historical
    assert sum(row["shots"] for rows in local["arms"].values() for row in rows) == 120000
