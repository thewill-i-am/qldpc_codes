"""Serialization-only repair, retaining the sealed spectral numerical sources."""

from pathlib import Path
from pulse_calibration_worker import ROOT,load,sha


def run_fixed(payload):
    phase=load(Path(payload['run'])/'implementation_fix_registration.json')
    assert sha(Path(__file__))==phase['corrected_dispatch_sha256']
    import memory_model_worker as worker
    import qldpc_study.coherent_memory_model as implementation
    from spectral_closure_worker import run_spectral
    original_runner=worker.run_projected
    def corrected_runner(inner):
        original_training=implementation.training_basis
        def corrected_training(*args,**kwargs):
            basis,statistics=original_training(*args,**kwargs)
            # The legacy runner appends this exact source-snapshot field itself.
            # Keep numerical arrays/statistics unchanged, avoiding duplicate kwargs.
            return basis,{key:value for key,value in statistics.items() if key!='source_snapshots'}
        implementation.training_basis=corrected_training
        try:
            return original_runner(inner)
        finally:
            implementation.training_basis=original_training
    worker.run_projected=corrected_runner
    try:
        return run_spectral(payload)
    finally:
        worker.run_projected=original_runner
