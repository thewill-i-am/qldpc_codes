"""Identical quantum-record contractions with an explicit intermediate allowance."""

import numpy as np


def quantum_output(instrument,rho):
    # The default einsum path caps intermediates at the largest input, causing
    # the four-factor contraction to fall back to an O(7)-index scalar loop.
    # A 10M-element allowance permits BLAS contractions (<=160 MiB complex).
    A=instrument['A']
    path=('greedy',10_000_000)
    intermediate=np.einsum('ca,ari,ij,asj->crs',instrument['w1'],A,rho,A.conj(),optimize=path)
    K=instrument['K2']
    density=np.einsum('eb,bdr,crs,bfs->cedf',instrument['w2'],K,intermediate,K.conj(),optimize=path)
    first=np.einsum('cij,ji->c',instrument['first_lost'],rho).real
    second=np.einsum('ceij,ji->ce',instrument['second_lost'],rho).real
    return density,first,second
