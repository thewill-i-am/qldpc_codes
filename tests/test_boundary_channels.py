import numpy as np
from qldpc_study.boundary_channels import (level_pattern_effects,effect_probabilities,reduced_product_effects,
    reset_data_density_for_states,partial_reset_columns,low_rank_trace_distance,reset_closure,trace_distances,lift_levels,lift_data_density)


def test_unconditional_readout_keeps_leaked_population():
    W=np.zeros((3**4,1),complex)
    W[np.ravel_multi_index((2,0,1,0),(3,)*4),0]=1
    zero=level_pattern_effects(W,3,'Z',0)
    one=level_pattern_effects(W,3,'Z',1)
    assert abs(zero.sum()-1)<1e-12 and abs(one.sum()-1)<1e-12
    assert abs(zero[2,0,0]-1)<1e-12
    assert abs(one[10,0,0]-1)<1e-12


def test_product_povm_is_CP_TP_and_matches_local_measurement():
    effects=[]
    for j in range(16):
        effect=np.zeros((16,16))
        effect[j,j]=1
        effects.append(effect)
    independent,diagnosis=reduced_product_effects(np.array(effects))
    assert np.max(abs(independent-np.array(effects)))<1e-12
    assert diagnosis['maximum_spectator_dependent_marginal_operator_norm']<1e-12
    # A correlated bit flip may depend on spectators. The context-conditioned
    # product is linear and matches marginals at the declared fixed preparation.
    permutation=np.array([i^(4 if i&8 else 0) for i in range(16)])
    correlated=.9*np.array(effects)+.1*np.array(effects)[permutation]
    states=[np.diag([.8,.2]),np.diag([.3,.7]),np.eye(2)/2,np.diag([.6,.4])]
    independent,_=reduced_product_effects(correlated,states)
    rho=states[0]
    for state in states[1:]:
        rho=np.kron(rho,state)
    actual=np.einsum('oij,ji->o',correlated,rho).real
    predicted=np.einsum('oij,ji->o',independent,rho).real
    bits=np.array([[(i>>j)&1 for j in (3,2,1,0)] for i in range(16)])
    assert np.max(abs(actual@bits-predicted@bits))<1e-12


def test_full_reset_discards_ancilla_entanglement_and_keeps_data_density():
    W=np.zeros((3**4,1),complex)
    W[np.ravel_multi_index((0,0,0,0),(3,)*4),0]=1/np.sqrt(2)
    W[np.ravel_multi_index((1,1,0,0),(3,)*4),0]=1/np.sqrt(2)
    rho=reset_data_density_for_states(W,3,np.ones((1,1)))
    assert np.allclose(np.diag(rho[0])[:4],[.5,0,0,.5])
    assert abs(np.trace(rho[0])-1)<1e-12
    assert trace_distances(rho,rho)[0]<1e-12
    lifted=lift_data_density(rho,3,4)
    padded=lift_levels(W,3,4)
    assert np.linalg.norm(lifted-reset_data_density_for_states(padded,4,np.ones((1,1))))<1e-12
    _,closure=reset_closure(W,np.eye(81),3,'all_levels_to_ground')
    assert abs(closure['worst_escape_probability'])<1e-12


def test_partial_reset_retains_leaked_block_coherence():
    W=np.zeros((4**4,1),complex)
    W[np.ravel_multi_index((2,0,0,0),(4,)*4),0]=1/np.sqrt(2)
    W[np.ravel_multi_index((3,0,0,0),(4,)*4),0]=1/np.sqrt(2)
    images=partial_reset_columns(W,4)
    assert np.allclose(images[6],W)
    assert abs(sum(np.linalg.norm(a)**2 for a in images)-1)<1e-12
    assert abs(low_rank_trace_distance(images[:,:,0].T,images[:,:,0].T))<1e-12
    L=np.eye(4)[:,:2]/np.sqrt(2)
    R=np.eye(4)[:,2:]/np.sqrt(2)
    assert abs(low_rank_trace_distance(L,R)-1)<1e-12
    rng=np.random.default_rng(8)
    L=rng.normal(size=(12,3))+1j*rng.normal(size=(12,3))
    R=L+1e-5*(rng.normal(size=(12,3))+1j*rng.normal(size=(12,3)))
    exact=.5*np.sum(abs(np.linalg.eigvalsh(L@L.conj().T-R@R.conj().T)))
    assert abs(low_rank_trace_distance(L,R)-exact)<1e-12
