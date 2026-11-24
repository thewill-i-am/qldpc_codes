"""Independent adversarial checks on BB8 transport and occupation instruments."""

from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import audit_bb8_transport_stress as stress


@pytest.fixture(scope="module")
def transport():
    return pytest.importorskip("qldpc_study.leakage_transport")


@pytest.fixture(scope="module")
def observables():
    return pytest.importorskip("qldpc_study.leakage_observables")


@pytest.fixture
def forbid_ambient_hamiltonian(monkeypatch):
    from qldpc_study.hamiltonian import TransmonSystem

    def reject(*args, **kwargs):
        pytest.fail("matrix-free stress fixtures must not assemble an ambient Hamiltonian")

    monkeypatch.setattr(TransmonSystem, "sparse_hamiltonian", reject)


def test_independent_polar_and_series_match_analytic_holonomy():
    report = stress.tiny_checks()
    assert report["exact_cut"] == "REJECTED_AS_REQUIRED"
    assert set(report["gauge_errors"]) == {"phase", "permutation", "degenerate_U2"}
    assert report["steps"][8]["continuum_error"] > 50 * report["steps"][64]["continuum_error"]
    frames, _, _ = stress.tiny_loop(8)
    assert np.array_equal(frames[0], frames[-1])


def test_direct_rotation_projector_gauges_cut_and_bridge(transport):
    report = stress.direct_integration(transport)
    assert report["bridge_error"] < stress.TOL
    assert "0 <=" in report["exact_cut"]
    assert "below floor" in report["stricter_floor"]


def test_same_projector_basis_change_is_not_a_physical_rotation(transport):
    frame, _, _ = stress.tiny_loop(8)
    v = frame[0]
    u = np.array([[1, 1j], [1j, 1]]) / np.sqrt(2)
    r = transport.DirectRotation(v, (v @ u)[:, ::-1])
    x = np.eye(len(v), dtype=complex)
    np.testing.assert_allclose(r.apply(x), x, rtol=0, atol=stress.TOL)
    # Column order and phases must come back through a label adapter.
    np.testing.assert_allclose(transport.LabeledFrame(v).relabel(u).in_labels, v, rtol=0, atol=stress.TOL)


def test_archived_nominal_codec_replays_without_phase_fit(transport):
    report = stress.archive_anchor_integration(transport)
    if report.get("status") == "NOT RUN":
        pytest.skip(report["reason"])
    assert report["archive_operator_error"] <= stress.TOL


def test_static_h2_h12_matrix_free_production_comparison(transport, observables, forbid_ambient_hamiltonian):
    report = stress.integrated_static(transport, observables)
    survival = report["bare"]["survival_comparison"]
    assert 0 < survival["survival_effect_gap"] <= survival["ambient_projector_gap"]
    assert survival["max_sector_effect_convention_gap"] > survival["survival_effect_gap"]
    assert survival["bare_minus_dressed_survival_range"][0] < 0 < survival["bare_minus_dressed_survival_range"][1]
    anchored = report["anchored"]["interface"]
    assert anchored["survival_operator_error"] <= stress.PROB_TOL
    assert anchored["both_pair_leakage_excess"] > .02  # Complete matched marginals did not erase dependence.
    if anchored["effects"]["status"] != "NOT RUN":
        bare = report["bare"]["effects"]["decoders"]
        for name, row in anchored["effects"]["decoders"].items():
            assert abs(row["correlated"] - bare[name]["correlated"]) > 1e-5


def test_changed_capacitance_diagonals_and_mutuals_miss_holonomy_when_coarse(transport, forbid_ambient_hamiltonian):
    report = stress.integrated_loop(transport)
    assert report["scope"] == "NONPHYSICAL_SYNTHETIC"
    coarse, middle, fine = (report["steps"][n] for n in (2, 4, 8))
    assert coarse["port_change_at_same_endpoint"] < stress.TOL
    assert 1e-6 < middle["port_change_at_same_endpoint"] < fine["port_change_at_same_endpoint"]
    assert fine["computational_holonomy"] > 1e-6


def test_bare_environment_basis_is_invisible_but_live_phases_change_coherences(observables):
    report = stress.bare_environment_integration(observables)
    assert report["phase_flag_error"] <= stress.PROB_TOL
    assert report["environment_choi_error"] <= stress.PROB_TOL
    assert report["phase_choi_change"] > .1
    assert abs(report["synthetic_X_effect_shift"]) > 1e-5
    if report["phase_exact_effect_status"] != "NOT RUN":
        assert set(report["phase_exact_correlated_shifts"]) == {"BP_OSD", "BP_LSD"}
        assert all(x <= stress.PROB_TOL for x in report["exact_maximum_sector_off_diagonal_norm"].values())
        assert all(abs(x) <= stress.PROB_TOL for x in report["phase_exact_correlated_shifts"].values())


def test_local_mode_overlap_tracks_rephasing_but_rejects_ambiguous_labels(observables):
    ref = np.eye(5, dtype=complex)[:, :3]
    angles = np.array([-.42, 1.2, -.27])
    rec = observables.track_local_modes([ref]*4, [ref * np.exp(1j*angles)]*4)
    for row in rec:
        np.testing.assert_allclose(row["live_gauge_offsets_rad"], angles[:2], rtol=0, atol=stress.TOL)
        assert row["binary_projector_gap"] <= stress.TOL
    with pytest.raises(ValueError, match="Ambiguous"):
        observables.track_local_modes([ref]*4, [ref[:, [1, 0, 2]], ref, ref, ref])
