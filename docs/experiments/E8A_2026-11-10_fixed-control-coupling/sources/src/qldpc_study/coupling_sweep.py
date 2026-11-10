"""Fixed-control counterfactual cross-pair Hamiltonian coefficients."""

import copy
import numpy as np

CROSS_PAIRS=((0,2),(0,3),(1,2),(1,3))


def scaled_system(nominal,scale):
    assert nominal.nodes==4 and 0<=scale<=1
    result=copy.copy(nominal)
    result.inverse=nominal.inverse.copy(); result.couplings_GHz=nominal.couplings_GHz.copy()
    for i,j in CROSS_PAIRS:
        result.inverse[i,j]*=scale; result.inverse[j,i]*=scale
        result.couplings_GHz[i,j]*=scale; result.couplings_GHz[j,i]*=scale
    assert np.linalg.eigvalsh(result.inverse).min()>0
    result.C=np.linalg.inv(result.inverse)
    result.interaction_eigenvalues=np.zeros(result.dimensions)
    for i in range(4):
        for j in range(i):
            a=result.charge_diagonalization[i][0].reshape(tuple(result.levels if k==i else 1 for k in range(4)))
            b=result.charge_diagonalization[j][0].reshape(tuple(result.levels if k==j else 1 for k in range(4)))
            result.interaction_eigenvalues+=result.couplings_GHz[i,j]*a*b
    result._sparse_interaction=None; result._logical=None
    return result


def coefficient_report(system,scale):
    off=system.C.copy(); np.fill_diagonal(off,0)
    return dict(scale=scale,minimum_inverse_eigenvalue=float(np.linalg.eigvalsh(system.inverse).min()),
        inverse_F_inverse=system.inverse.tolist(),couplings_GHz=system.couplings_GHz.tolist(),derived_capacitance_F=system.C.tolist(),
        maximum_derived_offdiagonal_F=float(off.max()),minimum_derived_ground_row_sum_F=float(system.C.sum(axis=1).min()),
        geometry_interpretation='Hamiltonian/inverse-capacitance counterfactual only, not new EM extraction or a spacing map')
