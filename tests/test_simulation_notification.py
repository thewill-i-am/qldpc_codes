from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from notify_simulation_completion import outcome


def test_completion_waits_for_simulations_and_export(tmp_path):
    run, record = tmp_path / "run", tmp_path / "record"
    run.mkdir()
    record.mkdir()
    assert outcome(run, record, True) is None
    (run / "closure.json").write_text('{}')
    assert outcome(run, record, True) is None
    (record / "EXPORT_MANIFEST.json").write_text('{}')
    assert outcome(run, record, True) == "complete"
    assert outcome(run, record, False) == "complete"


def test_unfinished_campaign_and_failed_export_get_distinct_alerts(tmp_path):
    run, record = tmp_path / "run", tmp_path / "record"
    run.mkdir()
    record.mkdir()
    assert outcome(run, record, False) == "stopped"
    (run / "closure.json").write_text('{}')
    assert outcome(run, record, False) == "export_failed"
