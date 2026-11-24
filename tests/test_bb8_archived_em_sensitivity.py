from copy import deepcopy
import csv
import json
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import bb8_archived_em_sensitivity as em

OUTPUT = ROOT / "docs/experiments/BB8_2026-11-24_pre-em-campaign/em_sensitivity"


@pytest.fixture(scope="module")
def report():
    return em.analyze(ROOT)


def test_admits_actual_p3_runs_and_distinguishes_controls(report):
    cases = report["cases"]
    assert len(cases) == 16
    assert report["terminal_order"] == ("X0", "D4", "X1", "D5")
    assert cases["h12_p3"]["provenance"]["result_sha256"] == "9c08a573445f2355bbf7d79bcb682a2694f4db8595b7b83b5d16863972e30792"
    assert cases["h2_p3"]["C_F"] == em.read_json(ROOT / em.FINAL)["C_F"]
    assert cases["h12_p2"]["provenance"]["recovered_after_completion"]
    contrasts = {(d["from_case"], d["to_case"]): d for d in report["comparisons"]}
    cross = contrasts[("h12_p3", "h2_p3")]
    assert cross["kind"] == "mesh_plus_build_and_or_MPI"
    assert cross["build_changed"] and not cross["mpi_or_thread_layout_changed"]
    assert cross["config_changes"] == [] and cross["mesh_parameter_changes"] == ["in_plane_near_um"]
    order = contrasts[("h12_p2", "h12_p3")]
    assert order["kind"] == "exact_mesh_order"
    assert order["same_mesh_hash"] and not order["build_changed"]
    assert contrasts[("serial_h12_p2", "h12_p2")]["kind"] == "same_mesh_build_and_or_MPI_bridge"
    assert contrasts[("h16_p3", "vertical_h16_p3")]["kind"] == "vertical_mesh_only"


def test_full_static_lifting_recovers_archive_reference_and_signed_contrast(report):
    d = report["comparisons"][0]
    assert d["delta_f01_Hz"]["D4"] == pytest.approx(14.25248e6, abs=10)
    assert d["delta_C_F"][0][1] > 0  # signed mutual becomes less negative
    assert d["delta_C_inverse_per_F"][0][1] < 0
    assert d["delta_lambda_over_2pi_Hz"]["0-2"] == pytest.approx(81.9592, abs=.001)
    nominal = report["cases"]["h2_p3"]
    np.testing.assert_allclose(np.array(nominal["C_F"]) @ nominal["C_inverse_per_F"], np.eye(4), atol=1e-14)
    static = nominal["static"]
    assert len(static["lambda_over_2pi_Hz"]) == len(static["charge_charge_over_h_Hz"]) == 6
    assert static["leading_exchange_over_2pi_Hz"]["0-1"] == pytest.approx(2.045071e6, abs=1)
    assert static["isolated"][1]["alpha_Hz"] == pytest.approx(-34.412169e6, abs=1)


@pytest.mark.parametrize("field,update,message", [
    ("C_F", lambda m: m[0].__setitem__(1, 0), "not symmetric"),
    ("C_F", lambda m: (m[0].__setitem__(1, 1e-15), m[1].__setitem__(0, 1e-15)), "Maxwell signs"),
    ("C_inverse_per_F", lambda m: m[0].__setitem__(0, m[0][0]*.9), "archived inverse"),
    ("voltage_V", lambda m: m.__setitem__(0, 1.0), "energy/actual-voltage"),
])
def test_rejects_nonphysical_or_inconsistent_archive_data(field, update, message):
    raw = em.read_json(ROOT / em.RS / "raw_result.json")["matrix"]
    mutated = deepcopy(raw)
    update(mutated[field])
    with pytest.raises(ValueError, match=message):
        em.matrix_checks(mutated)


def test_archive_hash_is_checked_before_admission(tmp_path):
    folder = tmp_path / em.WORK
    folder.mkdir(parents=True)
    for path in ("EXPORT_MANIFEST.json", "registration.json"):
        (folder / path).write_bytes((ROOT / em.WORK / path).read_bytes())
    assert em.archived_json(tmp_path, em.WORK, "registration.json")["plan"]["mpi_ranks"] == 6
    with (folder / "registration.json").open("ab") as f:
        f.write(b"\n")
    with pytest.raises(ValueError, match="archive digest mismatch"):
        em.archived_json(tmp_path, em.WORK, "registration.json")


def test_publication_is_write_once_and_has_all_entries(report, tmp_path):
    em.write_report(report, tmp_path)
    with (tmp_path / "matrix_entries.csv").open() as stream:
        assert len(list(csv.DictReader(stream))) == 16 * 16
    saved = (tmp_path / "static_sensitivity.json").read_bytes()
    with pytest.raises(ValueError, match="report already exists"):
        em.write_report(report, tmp_path)
    assert (tmp_path / "static_sensitivity.json").read_bytes() == saved
    published = json.loads((OUTPUT / "static_sensitivity.json").read_bytes())
    assert published["cases"]["h12_p3"]["C_F"] == report["cases"]["h12_p3"]["C_F"]
    assert len(published["comparisons"]) == len(report["comparisons"])


def test_saved_preflight_uses_matching_inputs_and_is_not_full_gate_claim(report):
    record = em.read_json(OUTPUT / "driven_preflight.json")
    for case in ("h12_p3", "h2_p3"):
        src = report["cases"][case]["provenance"]
        assert record["input_sha256"][src["result_path"]] == src["result_sha256"]
    assert record["status"] == "COMPLETED_DRIVEN_SEGMENT_PREFLIGHT_ONLY"
    assert record["duration_ns"] == 80 and 0 < record["process_seconds"] <= 120
    assert record["peak_RSS_KiB"] <= 4 * 1024**2
    assert min(row["delta_h2_minus_h12"]["average_target_overlap"]
               for row in record["observed_matrix_contrast"].values()) > .9
