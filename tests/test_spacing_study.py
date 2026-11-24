"""Independent geometric and derivative checks for the prospective spacing family."""

from copy import deepcopy
from pathlib import Path
import sys

import numpy as np
import pytest
from shapely import wkt
import yaml

from qldpc_study.spacing_study import geometry_candidate, inverse_jacobian, load, preflight

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from validate_e3_geometry import expected_shapes


@pytest.fixture(scope='module')
def inputs():
    config=load(ROOT/'configs/e9_spacing_study.json')
    base=yaml.safe_load((ROOT/config['sources']['base_contract']).read_text())
    geometry=load(ROOT/config['sources']['nominal_geometry'])
    return config,base,geometry


def test_candidates_against_independent_rectangular_construction(inputs):
    config,base,geometry=inputs
    independent=deepcopy(base); independent['geometry']['chip_size']['value']=config['geometry']['chip_size_um']
    for d in config['geometry']['spacings_um']:
        result=geometry_candidate(geometry,base,config,d)
        metal,clearance,jj,_,ground=expected_shapes(independent,d)
        for name in metal:
            assert wkt.loads(result['signal_wkt'][name]).symmetric_difference(metal[name]).area<1e-12
            assert wkt.loads(result['clearance_wkt'][name]).symmetric_difference(clearance[name]).area<1e-12
            assert wkt.loads(result['junction_wkt'][name]).hausdorff_distance(jj[name])<1e-12
        assert wkt.loads(result['ground_wkt']).symmetric_difference(ground).area<1e-12
        np.testing.assert_allclose(result['intended_tip_overlaps_um'],[30,30],atol=1e-9)
        assert result['chip_bounds_mm']==[-1.46,-1.5,1.46,1.5]


def test_insufficient_ground_strip_rejected(inputs):
    config,base,geometry=inputs; config=deepcopy(config)
    config['geometry']['spacings_um'].append(50)
    with pytest.raises(ValueError,match='ground strip'): geometry_candidate(geometry,base,config,50)


def test_inverse_derivative_matches_finite_differences(inputs):
    config,_,_=inputs; C=np.array(load(ROOT/config['sources']['accepted_em'])['C_F'])
    response=inverse_jacobian(C); scaled=C/1e-13; step=1e-5
    for row in response['directions']:
        i,j=row['indices']; direction=np.zeros((4,4)); direction[i,j]=direction[j,i]=1
        numerical=(np.linalg.inv(scaled+step*direction)-np.linalg.inv(scaled-step*direction))/(2*step)
        np.testing.assert_allclose(numerical,np.array(row['derivative_per_F2'])*1e-26,rtol=1e-5,atol=1e-10)
    assert not response['decoded_risk_sensitivity_established']
    assert response['capacitance_entry_tolerance_F'] is None


def test_preflight_does_not_promote_failed_nominal_gate_or_spacing(inputs):
    result=preflight(ROOT,inputs[0])
    assert result['nominal_gate_screen']['status']=='FAIL_EXISTING_ASPIRATIONS'
    assert not result['readiness']['PDE_admitted']
    assert not result['readiness']['matched_stack_distance_series']
    assert result['safe_spacing_um'] is None
    assert result['new_PDE_jobs']==result['new_dynamics_jobs']==result['new_sampling_shots']==0
