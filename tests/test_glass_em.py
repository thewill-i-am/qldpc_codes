from copy import deepcopy
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from export_glass_em_record import terminal_progress
from run_glass_em import pilot_config
from run_glass_em_hour import retry_budget


def test_pilot_output_changes_preserve_physics_and_original_config(tmp_path):
    source = {"Problem": {"Type": "Electrostatic", "Output": "old"},
              "Model": {"Mesh": "accepted.msh", "L0": .001},
              "Domains": {"Materials": [{"Attributes": [3], "Permittivity": 4.0}]},
              "Boundaries": {"Ground": {"Attributes": [101, 102]}},
              "Solver": {"Order": 2, "Electrostatic": {"Save": 0}, "Linear": {"Tol": 1e-8}}}
    original = deepcopy(source)
    result = pilot_config(source, tmp_path / "postpro", dict(GridFunction=True, Paraview=False, Save=1))
    assert source == original
    result["Problem"]["Output"] = "old"
    del result["Problem"]["OutputFormats"]
    result["Solver"]["Electrostatic"]["Save"] = 0
    assert result == original


def test_timeout_after_primary_solve_is_not_a_completed_terminal_cycle():
    log = ("It 1/4: Index = 1 (elapsed time = 0.00e+00 s)\n"
           "PCG solver converged in 31 iterations\n Updating solution error estimates\n"
           "It 2/4: Index = 2 (elapsed time = 2.49e+02 s)\n"
           "PCG solver converged in 31 iterations\n Updating solution error estimates\n")
    rows = terminal_progress(log, ["X0", "D4", "X1", "D5"])
    assert rows[0]["error_estimation_returned"]
    assert rows[1]["primary_converged"] and not rows[1]["error_estimation_returned"]
    assert not rows[2]["started"] and not rows[3]["started"]


def test_incomplete_primary_iteration_is_not_reported_as_convergence():
    log = "It 1/4: Index = 1 (elapsed time = 0.00e+00 s)\n 31 KSP residual norm ||r||_B = 1e-7\n"
    row = terminal_progress(log, ["X0", "D4", "X1", "D5"])[0]
    assert row["started"] and not row["primary_converged"]
    assert row["PCG_iterations"] is None and not row["error_estimation_reached"]


def test_authorized_hour_is_not_clipped_by_old_cumulative_allowance():
    extension = dict(seconds_per_configuration=3600, preflight_allowance_seconds=60,
                     finalization_reserve_seconds=30, authorization="Owner requested one hour")
    previous = dict(whole_case_wall_seconds=600.34, remaining_conservative_allowance_seconds=202.22)
    registration = dict(budget={"remaining_before_this_pilot_seconds": 802.56})
    budget = retry_budget(extension, previous, registration)
    assert budget["previous_remaining_conservative_allowance_seconds"] == 202.22
    assert budget["previous_attempt_wall_seconds"] == 600.34
    available_after_full_preflight = budget["remaining_before_this_pilot_seconds"] - 60 - 30
    assert available_after_full_preflight == 3600
    assert registration["budget"] == {"remaining_before_this_pilot_seconds": 802.56}
