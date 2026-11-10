"""Provenance adapter for the unchanged E6R scientific analysis in E6R2."""

from pathlib import Path
from pulse_calibration_worker import ROOT,load,save,sha
from analyze_e6_reset_transfer import analyze


def analyze_successor(run,registration,rows,label):
    registration_path=run/f'{label}_effective_analysis_registration.json'
    if not registration_path.exists():
        save(registration_path,dict(adapter_sha256=sha(Path(__file__)),analysis_sha256=sha(ROOT/'scripts/analyze_e6_reset_transfer.py'),
            effective_configuration_sha256=sha(ROOT/'configs/e6_reset_transfer_8h.json'),
            campaign_registration_sha256=sha(run/'registration.json'),
            qualification='The reused analyzer records the historical base-configuration hash. Effective resources and unchanged scientific criteria are sealed in this campaign registration; this adapter changes no computed scientific criteria.'))
    result=run/f'{label}_review.json'
    if result.exists():
        return load(result)
    return analyze(run,registration,rows,label)
