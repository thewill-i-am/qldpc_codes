"""Audit the physical endpoint columns, including coherent worst-input loss."""
from itertools import product

import numpy as np

from qldpc_study.dynamics import map_metrics
from qldpc_study.geometry_risk_physics import TARGET
from qldpc_study.geometry_risk_pipeline import EXACT, GUARD, gate_screen, require

BITS = np.array(list(product((0, 1), repeat=4)))


def audit(V, W, raw, M, f01, duration, offsets, levels):
    require(all(a.shape == (levels**4, 16) and np.isfinite(a).all() for a in (V, W)),
            'Invalid full-space endpoint')
    I = np.eye(16)
    # The propagated object is a 16-column isometry, not an L^4 x L^4 unitary.
    defects = [float(np.linalg.norm(X.conj().T @ X-I, 2)) for X in (V, W)]
    require(max(defects) < GUARD, 'Embedding or propagated-column isometry failed')
    require(np.array_equal(TARGET, I[:, [8*a + 4*(a^b) + 2*c + (c^d) for a,b,c,d in BITS]]),
            'Target is not X0->D4 and X1->D5 in binary order')
    B = V.conj().T @ W
    phase = np.exp(2j*np.pi*duration*(BITS @ f01) - 1j*(BITS @ offsets))
    require(np.linalg.norm(B-raw, 2) < EXACT and np.linalg.norm(phase[:, None]*B-M, 2) < EXACT,
            'Incorrect projection or nominal-frame demodulation')
    _, s, vh = np.linalg.svd(M, full_matrices=False)
    v = vh[-1].conj()
    leak = 1-s*s
    require(leak.min() >= -GUARD and leak.max() <= 1+GUARD, 'Projected map is not a contraction')
    # Physical complement independent of the subtraction 1 - s^2.
    outside = W-V@B
    by_input = np.sum(abs(outside)**2, axis=0)
    leak_gram = outside.conj().T @ outside
    coherent = float(np.linalg.norm(outside @ v)**2)
    avg, worst = float(leak.mean()), float(leak[-1])
    metrics = map_metrics(M, TARGET)
    gram_error = float(np.linalg.norm(leak_gram - (I-M.conj().T@M), 2))
    require(gram_error < GUARD and abs(by_input.mean()-avg) < GUARD and abs(coherent-worst) < GUARD and
            abs(avg-metrics['average_final_leakage']) < GUARD and abs(worst-metrics['worst_final_leakage']) < GUARD,
            'SVD, Q2 metrics and full-space leakage disagree')
    overlap = metrics['average_target_overlap']
    require(-GUARD <= overlap <= 1-avg+GUARD and max(by_input) <= worst+GUARD, 'Target overlap or leakage out of bounds')
    report = dict(gate=gate_screen(metrics), embedding_isometry_defect=defects[0], states_isometry_defect=defects[1],
                  leakage_gram_error=gram_error, mean_leakage_from_singulars=avg, worst_leakage_from_singulars=worst,
                  mean_outside_population=float(by_input.mean()), witness_outside_population=coherent,
                  singular_values=s.tolist(), outside_population_by_basis_input=by_input.tolist())
    arrays = dict(singular_values=s, worst_input=v, leaked_witness=outside@v, leakage_gram=leak_gram, bits=BITS)
    return report, arrays
