import numpy as np

from qldpc_study.composition_analysis import common_frame_fit,apply_common_frame
from qldpc_study.dynamics import logical_cnot,map_metrics,map_difference


def test_frame_fit_recovers_known_local_reference_error_without_removing_loss():
    U=logical_cnot(2,0,1)
    M=apply_common_frame(np.sqrt(.98)*U,[.4,-.3])
    fit=common_frame_fit(M,U)
    corrected=apply_common_frame(M,fit['angles_rad'])
    assert map_metrics(corrected,U)['average_target_overlap']>.97999999
    assert abs(map_metrics(corrected,U)['average_final_leakage']-.02)<1e-14
    assert abs(map_metrics(corrected,U)['worst_final_leakage']-.02)<1e-14


def test_shared_output_frame_preserves_arm_contrast():
    U=logical_cnot(2,0,1)
    M=apply_common_frame(.99*U,[.1,.2])
    before=map_difference(U,M)['global_phase_aligned_operator_norm']
    after=map_difference(apply_common_frame(U,[.3,-.2]),apply_common_frame(M,[.3,-.2]))['global_phase_aligned_operator_norm']
    assert abs(before-after)<1e-14
