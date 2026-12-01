"""Two-plateau BB8 flux controls and full-space hold contractions.

Flux is in Phi0, time is in ns, and Hamiltonian eigenvalues are in GHz.
Contractions are raw laboratory-frame amplitudes; apply endpoint phases at
the actual candidate clock in the caller.
"""

from dataclasses import dataclass
from functools import cached_property
from math import isfinite
from numbers import Integral, Real

import numpy as np


def _finite_real(value):
    return isinstance(value, Real) and not isinstance(value, bool) and isfinite(value)


@dataclass(frozen=True)
class CompositePulseSpec:
    """Idle (zero) → P1 → P2 → idle, with three independently timed C² edges.

    Plateaus are signed absolute fluxes, and can be visited in either order.
    A zero hold removes its constant segment but keeps the smooth landing.
    """

    plateau1_phi0: float
    plateau2_phi0: float
    rise_ns: float
    hold1_ns: float
    transition_ns: float
    hold2_ns: float
    fall_ns: float

    def __post_init__(self):
        if not all(_finite_real(x) for x in (self.plateau1_phi0, self.plateau2_phi0,
                                             *self._durations)):
            raise ValueError("plateau fluxes and segment durations must be finite real numbers")
        if not self.plateau1_phi0 or not self.plateau2_phi0 or self.plateau1_phi0 == self.plateau2_phi0:
            raise ValueError("require two distinct non-idle plateau fluxes")
        if min(self.rise_ns, self.transition_ns, self.fall_ns) <= 0 or min(self.hold1_ns, self.hold2_ns) < 0:
            raise ValueError("edge durations must be positive and holds nonnegative")
        if not isfinite(self.duration_ns):
            raise ValueError("total duration must be finite")

    @property
    def _durations(self):
        return self.rise_ns, self.hold1_ns, self.transition_ns, self.hold2_ns, self.fall_ns

    @property
    def duration_ns(self):
        return sum(map(float, self._durations))

    def pulse(self, node, start_ns=0.):
        """Bind this local waveform to a driven node and absolute clock."""
        return CompositeFluxPulse(self, node, start_ns)


@dataclass(frozen=True)
class CompositeFluxPulse:
    """Flux pulse duck type for CalibrationContext and FusedChargeSplit."""

    spec: CompositePulseSpec
    node: int
    start_ns: float = 0.

    def __post_init__(self):
        if not isinstance(self.spec, CompositePulseSpec):
            raise ValueError("spec must be a CompositePulseSpec")
        if not isinstance(self.node, Integral) or isinstance(self.node, bool) or self.node < 0:
            raise ValueError("node must be a nonnegative integer")
        if not _finite_real(self.start_ns):
            raise ValueError("start_ns must be finite and real")
        if not isfinite(self._times[-1]) or any(a >= b for a, b in zip(self._times, self._times[1:])):
            raise ValueError("nonzero segments must have increasing, finite time boundaries")
        if not isfinite(self.peak_slew_Phi0_per_ns):
            raise ValueError("peak slew must be finite")

    @property
    def duration_ns(self):
        return self.spec.duration_ns

    @property
    def end_ns(self):
        return self.start_ns + self.duration_ns

    @property
    def amplitude(self):
        # Legacy StationaryPropagator treats a missing amplitude as *zero*.
        # A signed peak here makes it fall back to split on this pulse, rather
        # than silently evolving at idle. It is not a stationary flux setting.
        return max((self.spec.plateau1_phi0, self.spec.plateau2_phi0), key=abs)

    @cached_property
    def _pieces(self):
        a, b = self.spec.plateau1_phi0, self.spec.plateau2_phi0
        local = 0.
        pieces = []
        for dt, x, y in zip(self.spec._durations, (0., a, a, b, b), (a, a, b, b, 0.), strict=True):
            if dt:
                lo = self.start_ns + local
                local += float(dt)
                pieces.append((lo, self.start_ns + local, float(x), float(y)))
        return tuple(pieces)

    @cached_property
    def _times(self):
        return (self.start_ns, *(hi for _, hi, _, _ in self._pieces))

    def knots(self):
        """Absolute-time joins, each appearing once even for zero holds."""
        return list(self._times)

    def as_piecewise(self):
        """Export to the independent validator's piecewise flux schema."""
        return dict(node=int(self.node), times_ns=[float(t) for t in self._times],
                    values_Phi0=[0., *(y for _, _, _, y in self._pieces)],
                    shapes=["linear" if x == y else "quintic_smoothstep" for _, _, x, y in self._pieces])

    def value(self, t):
        """Scalar flux; the quintic has zero slew and curvature at each join."""
        if t <= self.start_ns or t >= self._times[-1]:
            return 0.
        for lo, hi, x, y in self._pieces:
            if t <= hi:
                if x == y or t == hi:
                    return y
                u = (t-lo)/(hi-lo)
                if u <= .5:
                    return x + (y-x)*u**3*(10-15*u+6*u*u)
                v = (hi-t)/(hi-lo)
                return y + (x-y)*v**3*(10-15*v+6*v*v)
        raise ValueError("time must be ordered on the pulse clock")

    def slew(self, t):
        """Signed derivative in Phi0/ns."""
        for lo, hi, x, y in self._pieces:
            if lo < t < hi:
                width = hi-lo
                return 30*(((t-lo)/width)*((hi-t)/width))**2*((y-x)/width)
        return 0.

    @cached_property
    def peak_slew_Phi0_per_ns(self):
        """Exact maximum absolute slew, independent of the sampling grid."""
        return (15/8)*max(abs(y-x)/(hi-lo) for lo, hi, x, y in self._pieces)

    def check_limits(self, *, max_abs_peak_Phi0, max_abs_slew_Phi0_per_ns, max_duration_ns):
        """Enforce caller-supplied inclusive caps on absolute flux, slew and duration."""
        for label, actual, cap in (("peak flux", abs(self.amplitude), max_abs_peak_Phi0),
                                   ("peak slew", self.peak_slew_Phi0_per_ns, max_abs_slew_Phi0_per_ns),
                                   ("duration", self.duration_ns, max_duration_ns)):
            if not _finite_real(cap) or cap <= 0:
                raise ValueError(f"{label} limit must be finite and positive")
            if actual > cap:
                raise ValueError(f"{label} {actual:.8g} exceeds limit {cap:.8g}")

    def constant_flux_on(self, low, high):
        """Return constant flux on an interval, or None if it contains an edge.

        This describes only this pulse; the caller must check other controls.
        """
        if not (_finite_real(low) and _finite_real(high) and low < high):
            raise ValueError("require a finite interval with low < high")
        if high <= self.start_ns or low >= self._times[-1]:
            return 0.
        for lo, hi, x, y in self._pieces:
            if lo <= low and high <= hi and x == y:
                return x
        return None


def _matrix(value, name, shape=None):
    a = np.asarray(value, dtype=complex)
    if a.ndim != 2 or min(a.shape) == 0 or (shape is not None and a.shape != shape) or not np.isfinite(a).all():
        raise ValueError(f"invalid {name} matrix" + ("" if shape is None else f"; expected shape {shape}"))
    return a


def _basis(value, name, shape=None):
    q = _matrix(value, name, shape)
    if q.shape[1] > q.shape[0] or np.linalg.norm(q.conj().T @ q - np.eye(q.shape[1]), 2) > 1e-9:
        raise ValueError(f"{name} must have isometric columns")
    return q


def _real_array(value, name):
    a = np.asarray(value)
    if a.dtype.kind not in "fiu":
        raise ValueError(f"{name} must be finite and real")
    with np.errstate(over="ignore"):
        a = a.astype(float, copy=False)
    if not np.isfinite(a).all():
        raise ValueError(f"{name} must be finite and real")
    return a


def _energies(value, name):
    e = _real_array(value, name)
    if e.ndim != 1 or not e.size:
        raise ValueError(f"{name} must be a nonempty vector")
    return e


def _hold(value, *, scalar=False):
    t = _real_array(value, "hold duration")
    if (scalar and t.ndim) or np.any(t < 0):
        raise ValueError("hold duration must be nonnegative" + (" and scalar" if scalar else ""))
    return t


def _phasors(hold, energies):
    with np.errstate(over="raise", invalid="raise"):
        return np.exp(-2j*np.pi*(hold[..., None]*energies))


def compose_projected(rise, hold1, transition, hold2, fall, basis):
    """V† Uf Uh2 Ut Uh1 Ur V, for supplied full-space maps in chronological order."""
    v = _basis(basis, "computational basis")
    shape = (v.shape[0],)*2
    w = v
    for name, u in zip(("rise", "hold1", "transition", "hold2", "fall"),
                       (rise, hold1, transition, hold2, fall), strict=True):
        w = _matrix(u, name, shape) @ w
    return v.conj().T @ w


class ProjectedHold2:
    """Exact final projection for many hold-2 durations at fixed hold 1.

    Inputs: E2; C = Q2† Ut Uh1 Ur V; B = V† Uf Q2. Keep the complete
    plateau eigenbasis, or use separate objects for all invariant sectors
    and sum their maps. An eigenvector prefix alone is not exact.
    """

    def __init__(self, energies2_GHz, after_transition_in_Q2, fall_from_Q2):
        e2 = _energies(energies2_GHz, "plateau-2 energies")
        c = _matrix(after_transition_in_Q2, "post-transition columns")
        if c.shape[0] != e2.size:
            raise ValueError("post-transition columns must cover the plateau-2 spectrum")
        b = _matrix(fall_from_Q2, "fall rows", (c.shape[1], e2.size))
        self._energies2 = e2.copy()
        self._d = c.shape[1]
        self._weights = (b.T[:, :, None]*c[:, None, :]).reshape(e2.size, self._d**2)

    def maps(self, hold2_ns, *, batch_size=64):
        """Return unnormalized maps of shape hold2_ns.shape + (d, d).

        Batching bounds the temporary phase table, independently of grid size.
        """
        t = _hold(hold2_ns)
        if not isinstance(batch_size, Integral) or isinstance(batch_size, bool) or batch_size <= 0:
            raise ValueError("batch_size must be a positive integer")
        flat = t.ravel()
        out = np.empty((flat.size, self._d**2), dtype=complex)
        for start in range(0, flat.size, batch_size):
            stop = start + batch_size
            out[start:stop] = _phasors(flat[start:stop], self._energies2) @ self._weights
        return out.reshape(t.shape + (self._d, self._d))


class ProjectedComposite:
    """Reusable exact factor B diag(p2) T diag(p1) A at fixed driven edges.

    Supply A = Q1† Ur V, T = Q2† Ut Q1, B = V† Uf Q2. These must span the
    complete retained space; for validated invariant blocks the corresponding
    projected maps are summed. Holding T is quadratic in the sector dimension.
    If that is impractical, use ProjectedHold2 with a matrix-free Ut instead.
    """

    def __init__(self, energies1_GHz, energies2_GHz, rise_in_Q1, transition_Q2_from_Q1, fall_from_Q2):
        e1 = _energies(energies1_GHz, "plateau-1 energies")
        e2 = _energies(energies2_GHz, "plateau-2 energies")
        a = _matrix(rise_in_Q1, "rise columns")
        if a.shape[0] != e1.size:
            raise ValueError("rise columns must cover the plateau-1 spectrum")
        t = _matrix(transition_Q2_from_Q1, "transition", (e2.size, e1.size))
        b = _matrix(fall_from_Q2, "fall rows", (a.shape[1], e2.size))
        self._e1, self._e2, self._a, self._t, self._b = (x.copy() for x in (e1, e2, a, t, b))

    @classmethod
    def from_propagators(cls, energies1_GHz, Q1, energies2_GHz, Q2, rise, transition, fall, basis):
        """Dense convenience constructor; Q1 and Q2 must be complete square bases."""
        v = _basis(basis, "computational basis")
        shape = (v.shape[0],)*2
        q1, q2 = _basis(Q1, "Q1", shape), _basis(Q2, "Q2", shape)
        ur = _matrix(rise, "rise", shape)
        ut = _matrix(transition, "transition", shape)
        uf = _matrix(fall, "fall", shape)
        return cls(energies1_GHz, energies2_GHz, q1.conj().T @ (ur @ v),
                   q2.conj().T @ (ut @ q1), (v.conj().T @ uf) @ q2)

    def _after_transition(self, hold1_ns):
        return self._t @ (_phasors(_hold(hold1_ns, scalar=True), self._e1)[:, None]*self._a)

    def map(self, hold1_ns, hold2_ns):
        """Return one raw endpoint map without building a scan panel."""
        p2 = _phasors(_hold(hold2_ns, scalar=True), self._e2)
        return self._b @ (p2[:, None]*self._after_transition(hold1_ns))

    def hold2_panel(self, hold1_ns):
        """Cache the transition action at this hold 1 for a batched hold-2 scan."""
        return ProjectedHold2(self._e2, self._after_transition(hold1_ns), self._b)
