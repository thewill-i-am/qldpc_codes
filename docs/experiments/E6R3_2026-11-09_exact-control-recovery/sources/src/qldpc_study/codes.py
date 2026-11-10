"""Binary CSS algebra and the [[8,2,2]] development code.

Polynomial convention: x = S_2 tensor I_2, y = I_2 tensor S_2,
A = I + x, B = I + y (addition in GF(2)). This is the 2x2 toric
realization in bicycle form. It constructs matrices only, not a gate schedule.
"""

import numpy as np


def rref(matrix):
    a = np.asarray(matrix, dtype=np.uint8).copy() % 2
    pivots = []
    for col in range(a.shape[1]):
        candidates = np.flatnonzero(a[len(pivots):, col])
        if not candidates.size:
            continue
        row = len(pivots)
        other = row + candidates[0]
        a[[row, other]] = a[[other, row]]
        for i in np.flatnonzero(a[:, col]):
            if i != row:
                a[i] ^= a[row]
        pivots.append(col)
        if len(pivots) == a.shape[0]:
            break
    return a, pivots


def nullspace(matrix):
    a, pivots = rref(matrix)
    free = [i for i in range(a.shape[1]) if i not in pivots]
    basis = np.zeros((len(free), a.shape[1]), dtype=np.uint8)
    for j, col in enumerate(free):
        basis[j, col] = 1
        basis[j, pivots] = a[:len(pivots), col]
    return basis


def bb8():
    shift = np.roll(np.eye(2, dtype=np.uint8), 1, axis=1)
    x = np.kron(shift, np.eye(2, dtype=np.uint8))
    y = np.kron(np.eye(2, dtype=np.uint8), shift)
    identity = np.eye(4, dtype=np.uint8)
    a = (identity + x) % 2
    b = (identity + y) % 2
    hx = np.concatenate([a, b], axis=1)
    hz = np.concatenate([b.T, a.T], axis=1)
    if np.any((hx @ hz.T) % 2):
        raise ValueError("CSS checks do not commute")
    return hx, hz


def css_distance(hx, hz):
    """Exact CSS distance by enumeration, intended only for small codes."""
    from itertools import combinations

    n = hx.shape[1]
    if n > 16:
        raise ValueError("Exhaustive distance verification is limited to 16 qubits")
    for weight in range(1, n + 1):
        for support in combinations(range(n), weight):
            error = np.zeros(n, dtype=np.uint8)
            error[list(support)] = 1
            for checks, stabilizers in ((hx, hz), (hz, hx)):
                if not np.any((checks @ error) % 2):
                    if np.any((nullspace(stabilizers) @ error) % 2):
                        return weight
    raise ValueError("Code has no logical operators")
