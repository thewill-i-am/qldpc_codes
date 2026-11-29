import sys
from pathlib import Path

import pytest
from shapely import wkt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import glass_geometry as gg
from spacing_geometry import PRIMARY_PLAN, solver_configuration, spacing_regions


@pytest.fixture(scope="module")
def plan_spec():
    return gg.inputs(PRIMARY_PLAN)


def test_nominal_spacing_reproduces_archived_partition_exactly(plan_spec):
    plan, spec = plan_spec
    regions, *_ = spacing_regions(spec, plan, 100)
    nominal, _, _ = gg.planar_regions(spec, plan)
    assert set(regions) == set(nominal)
    assert all(regions[k].wkt == nominal[k].wkt for k in nominal)


@pytest.mark.parametrize("spacing", [80, 120, 160])
def test_translated_rows_keep_chip_partition_and_measured_gaps(plan_spec, spacing):
    plan, spec = plan_spec
    regions, chip, outer, record, _ = spacing_regions(spec, plan, spacing)
    assert abs(sum(p.area for p in regions.values()) - outer.area) < 1e-10
    assert list(chip.bounds) == [-1.46, -1.5, 1.46, 1.5]
    assert abs(regions[1].distance(regions[3]) * 1000 - spacing) < 1e-6
    assert abs(regions[1].distance(regions[2]) * 1000 - 20) < 1e-6
    assert wkt.loads(record["ground_wkt"]).symmetric_difference(regions[5]).area < 1e-12


def test_unregistered_spacing_is_refused(plan_spec):
    plan, spec = plan_spec
    with pytest.raises(ValueError):
        spacing_regions(spec, plan, 90)


def test_primary_solver_configuration_matches_accepted_run(tmp_path, plan_spec):
    plan, spec = plan_spec
    config = solver_configuration(gg.palace_config(tmp_path, plan, spec), tmp_path)
    assert config["Solver"]["Order"] == 3 and config["Solver"]["Linear"]["Tol"] == 1e-10
