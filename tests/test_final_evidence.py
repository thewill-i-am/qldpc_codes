"""Protect report authority, count conservation and the missing spacing map."""

import copy
from pathlib import Path
import sys

import pytest

from qldpc_study.final_evidence import ROOT, load, source_paths, summary, tokens

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from verify_final_report import audit_counts


@pytest.fixture(scope='module')
def evidence():
    config=load(ROOT/'configs/e9_final_report.json')
    return summary(config,source_paths(config))


def test_evidence_domains_and_spacing(evidence):
    s=evidence['spacing']
    assert s['audited_geometry_spacings_um']==[80,100,120,160]
    assert s['nominal_near_edge_mesh_um']==2 and s['nominal_spacing_um']==100
    assert not s['geometry_coupling_map_validated']
    assert s['safe_spacing_um'] is None and s['distance_factor_two_threshold_um'] is None
    assert evidence['historical_G4']=='NOT PASSED'
    assert not evidence['original_gate_aspirations_met']
    assert evidence['MC_correlation_differences_unresolved']
    assert tokens(evidence)['nominal_x_envelope_pct']=='8.1749–8.2514'


def test_cross_stage_count_conservation_and_intervals(evidence):
    assert audit_counts(evidence)==dict(primary_count_rows=52,paired_count_rows=52,records=2600000)


def test_count_audit_detects_decoder_count_swap(evidence):
    corrupted=copy.deepcopy(evidence)
    r=next(r for r in corrupted['paired_rows'] if r['counts'][1]!=r['counts'][2])
    r['counts'][1],r['counts'][2]=r['counts'][2],r['counts'][1]
    with pytest.raises(AssertionError): audit_counts(corrupted)
