import numpy as np
from qldpc_study.reset_instruments import data_kraus,record_weights,compressed_instrument,apply_instrument


def test_instrument_keeps_readout_data_correlations_and_trace():
    W=np.zeros((3**4,1),complex)
    W[np.ravel_multi_index((0,0,0,0),(3,)*4),0]=1/np.sqrt(2)
    W[np.ravel_multi_index((1,1,0,0),(3,)*4),0]=1/np.sqrt(2)
    K=data_kraus(W,3,'Z')
    weights=record_weights(3,.5)
    small,lost,checks=compressed_instrument(K,weights,3,2)
    output=apply_instrument(small,weights,lost,np.ones((1,1)))
    assert abs(sum(np.trace(rho).real+flag for rho,flag in output)-1)<1e-12
    assert abs(output[0][0][0,0]-.5)<1e-12
    assert abs(output[2][0][2,2]-.5)<1e-12
    assert checks['uniform_trace_distance_bound']<1e-7


def test_omitted_data_is_flagged_without_postselection():
    W=np.zeros((3**4,1),complex)
    W[np.ravel_multi_index((0,2,0,0),(3,)*4),0]=1
    K=data_kraus(W,3,'Z')
    weights=record_weights(3,0)
    small,lost,checks=compressed_instrument(K,weights,3,2)
    output=apply_instrument(small,weights,lost,np.ones((1,1)))
    assert sum(np.trace(rho).real for rho,flag in output)<1e-12
    assert abs(sum(flag for rho,flag in output)-1)<1e-12
    assert abs(checks['worst_omitted_probability']-1)<1e-12
