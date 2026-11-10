"""Full capacitance-derived multilevel transmon Hamiltonian, in GHz (H/h)."""

from dataclasses import dataclass
import itertools

import numpy as np
from scipy.constants import e, h
from scipy.linalg import eigh_tridiagonal, eigh
from scipy.optimize import linear_sum_assignment
from scipy.sparse import csr_matrix, diags, eye, kron
from scipy.sparse.linalg import eigsh


def tensor_operator(operators):
    result = np.ones((1, 1))
    for operator in operators:
        result = np.kron(result, operator)
    return result


def apply_local(states, operator, axis, dimensions):
    """Apply an operator to one mode of a D-by-K state/isometry array."""
    shaped = states.reshape((*dimensions, states.shape[1]))
    moved = np.moveaxis(shaped, axis, 0)
    transformed = (operator @ moved.reshape(dimensions[axis], -1)).reshape(moved.shape)
    return np.moveaxis(transformed, 0, axis).reshape(states.shape)


@dataclass
class LocalMode:
    EJ_GHz: float
    EC_GHz: float
    energies: np.ndarray
    charge: np.ndarray
    cosine: np.ndarray
    charge_vectors: np.ndarray

    def matrix(self, flux=0.0, drive_GHz=0.0):
        if abs(flux) > .3 + 1e-12:
            raise ValueError("Flux outside the declared symmetric-SQUID control range")
        return (np.diag(self.energies) + self.EJ_GHz*(1-np.cos(np.pi*flux))*self.cosine +
                drive_GHz*self.charge)

    def spectrum(self, flux=0.0):
        return eigh(self.matrix(flux), check_finite=False)


class TransmonSystem:
    """No Duffing, rotating-wave, effective-ZZ, or floating-node reduction."""

    def __init__(self, capacitance_F, EJ_GHz, levels=5, charge_cutoff=18, pair_mask=None):
        C = np.asarray(capacitance_F, dtype=float)
        if C.shape != (len(EJ_GHz), len(EJ_GHz)) or not np.allclose(C, C.T, rtol=1e-12, atol=1e-25):
            raise ValueError("Expected symmetric node-ordered capacitance matrix")
        if not np.isfinite(C).all() or np.linalg.eigvalsh(C).min() <= 0:
            raise ValueError("Capacitance must be finite and positive definite")
        if not 2 <= levels <= 2*charge_cutoff+1:
            raise ValueError("Retained levels exceed the isolated charge basis")
        self.C = C.copy()
        self.inverse = np.linalg.inv(C)
        self.nodes = len(EJ_GHz)
        self.levels = levels
        self.dimensions = (levels,)*self.nodes
        self.dimension = levels**self.nodes
        self.charge_cutoff = charge_cutoff
        charges = np.arange(-charge_cutoff, charge_cutoff+1, dtype=float)
        cosine = (np.diag(np.ones(2*charge_cutoff), 1)+np.diag(np.ones(2*charge_cutoff), -1))/2
        self.modes = []
        for i, ej in enumerate(EJ_GHz):
            ec = e*e*self.inverse[i, i]/(2*h)*1e-9
            energies, vectors = eigh_tridiagonal(4*ec*charges**2, np.full(2*charge_cutoff, -ej/2))
            vectors = vectors[:, :levels]
            # Deterministic local gauge; make n01 positive for drive-axis conventions.
            for j in range(levels):
                pivot = np.argmax(abs(vectors[:, j]))
                if vectors[pivot, j] < 0:
                    vectors[:, j] *= -1
            if vectors[:, 0] @ (charges*vectors[:, 1]) < 0:
                vectors[:, 1] *= -1
            self.modes.append(LocalMode(float(ej), ec, energies[:levels]-energies[0],
                vectors.T @ (charges[:, None]*vectors), vectors.T @ cosine @ vectors, vectors))
        self.couplings_GHz = 4*e*e/h*self.inverse*1e-9
        np.fill_diagonal(self.couplings_GHz, 0)
        if pair_mask is not None:
            allowed = {tuple(sorted(pair)) for pair in pair_mask}
            for i in range(self.nodes):
                for j in range(i):
                    if (j, i) not in allowed:
                        self.couplings_GHz[i, j] = self.couplings_GHz[j, i] = 0
        self.charge_diagonalization = [eigh(mode.charge, check_finite=False) for mode in self.modes]
        self.interaction_eigenvalues = np.zeros(self.dimensions)
        for i in range(self.nodes):
            for j in range(i):
                a = self.charge_diagonalization[i][0].reshape(tuple(levels if k == i else 1 for k in range(self.nodes)))
                b = self.charge_diagonalization[j][0].reshape(tuple(levels if k == j else 1 for k in range(self.nodes)))
                self.interaction_eigenvalues += self.couplings_GHz[i, j]*a*b
        self._sparse_interaction = None
        self._logical = None

    def sparse_hamiltonian(self, flux=None):
        flux = np.zeros(self.nodes) if flux is None else np.asarray(flux)
        identity = eye(self.levels, format='csr')
        def embed(ops):
            result = csr_matrix([[1.]])
            for op in ops:
                result = kron(result, op, format='csr')
            return result
        if self._sparse_interaction is None:
            total = csr_matrix((self.dimension, self.dimension))
            for i in range(self.nodes):
                for j in range(i):
                    if self.couplings_GHz[i, j]:
                        total += self.couplings_GHz[i, j]*embed([
                            csr_matrix(mode.charge) if k in (i, j) else identity for k, mode in enumerate(self.modes)])
            self._sparse_interaction = total
        total = self._sparse_interaction.copy()
        for i, mode in enumerate(self.modes):
            total += embed([csr_matrix(mode.matrix(flux[i])) if k == i else identity for k in range(self.nodes)])
        return total

    def computational_embedding(self):
        """Idle dressed eigenstates labeled by maximum overlap with bare binary states."""
        if self._logical is not None:
            return self._logical
        H = self.sparse_hamiltonian()
        if self.dimension <= 256:
            energies, vectors = eigh(H.toarray(), check_finite=False)
        else:
            count = min(128, self.dimension-2)
            energies, vectors = eigsh(H, k=count, which='SA', tol=1e-12,
                v0=np.random.default_rng(51).normal(size=self.dimension))
            order = np.argsort(energies)
            energies, vectors = energies[order], vectors[:, order]
        bits = list(itertools.product(range(2), repeat=self.nodes))
        locations = [np.ravel_multi_index(bit, self.dimensions) for bit in bits]
        rows, columns = linear_sum_assignment(-abs(vectors[locations, :])**2)
        columns = columns[np.argsort(rows)]
        weights = abs(vectors[locations, columns])**2
        if weights.min() < .5 or (len(energies) < self.dimension and energies[columns].max() >= energies[-1]):
            raise ValueError("Idle computational-state assignment unresolved")
        logical = vectors[:, columns].astype(complex)
        for j, location in enumerate(locations):
            logical[:, j] *= np.exp(-1j*np.angle(logical[location, j]))
        self._logical = dict(embedding=logical, energies_GHz=energies[columns], bits=np.asarray(bits),
            minimum_assignment_weight=float(weights.min()))
        return self._logical

    def static_report(self):
        logical = self.computational_embedding()
        bits = [tuple(row) for row in logical['bits']]
        E = dict(zip(bits, logical['energies_GHz']))
        values = {}
        for i in range(self.nodes):
            for j in range(i):
                a = tuple(int(k == i) for k in range(self.nodes))
                b = tuple(int(k == j) for k in range(self.nodes))
                both = tuple(int(k in (i, j)) for k in range(self.nodes))
                values[f'{j}-{i}'] = float((E[both]-E[a]-E[b]+E[(0,)*self.nodes])/2*1e9)
        return dict(isolated=[dict(f01_Hz=mode.energies[1]*1e9,
            alpha_Hz=(mode.energies[2]-2*mode.energies[1])*1e9 if self.levels > 2 else None,
            EC_over_h_Hz=mode.EC_GHz*1e9, n01=float(mode.charge[0, 1])) for mode in self.modes],
            lambda_over_2pi_Hz=values, minimum_assignment_weight=logical['minimum_assignment_weight'],
            leading_exchange_over_2pi_Hz={f'{j}-{i}': float(self.couplings_GHz[i,j]*self.modes[i].charge[0,1]*self.modes[j].charge[0,1]*1e9)
                for i in range(self.nodes) for j in range(i)})
