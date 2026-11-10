import numpy as np
from qldpc_study.window_interface import port_states,channels,physical_blocks,apply_channels,density,pair_channels,tensor


def test_codec_and_pair_channels_preserve_coherence_trace_and_operational_marginals():
    rng=np.random.default_rng(719)
    Q=np.linalg.qr(rng.normal(size=(81,40))+1j*rng.normal(size=(81,40)))[0]
    V=Q[:,:16]
    W=np.sqrt(.97)*V+np.sqrt(.03)*Q[:,16:32]
    M=V.conj().T@W
    port,checks=port_states(W,V,M,3)
    assert max(checks.values())<1e-12
    blocks,checks=channels(port,3)
    sigma1=np.diag([.1,.2,.3,.4]); sigma2=np.diag([.4,.1,.2,.3])
    rho=np.kron(sigma1,sigma2)
    source,lower=physical_blocks(port,3,rho)
    output=apply_channels(blocks,rho)
    assert max(np.max(abs(a-b)) for a,b in zip(source,output))<1e-13
    assert lower>0
    pair,checks=pair_channels(blocks,sigma1,sigma2)
    actual=density(output).reshape(9,9,9,9)
    marginals=[np.trace(actual,axis1=1,axis2=3),np.trace(actual,axis1=0,axis2=2)]
    for J,sigma,expected in zip(pair,(sigma1,sigma2),marginals):
        assert np.max(abs(np.einsum('oipj,ij->op',J,sigma)-expected))<1e-13
    assert all(c['trace_preservation_defect']<1e-12 for c in checks)
