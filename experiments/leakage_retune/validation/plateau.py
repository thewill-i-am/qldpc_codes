"""Raised-cosine offsets on the hold only; all times are absolute ns."""
from bisect import bisect_right
import math

from qldpc_study.geometry_risk_pipeline import number, require


class CorrectedFlux:
    # Deliberately not a PlateauFlux: a modulated hold is not constant flux.
    def __init__(self, edge, offsets):
        require(isinstance(offsets, list) and 3 <= len(offsets) <= 97,
                'plateau_correction_Phi0 must be a JSON list of 3..97 offsets')
        require(edge.hold_ns > 0, 'Plateau corrections require positive hold_ns')
        require(all(number(c) and abs(c) <= .015 and 0 <= edge.amplitude+c <= .3 for c in offsets),
                'Invalid plateau correction or out-of-range corrected flux')
        require(offsets[0] == offsets[-1] == 0, 'Plateau corrections must start and end at zero')
        self.edge = edge
        self.offsets = tuple(offsets)
        self.node, self.start_ns, self.duration_ns = edge.node, edge.start_ns, edge.duration_ns
        self.amplitude = edge.amplitude
        _, lo, hi, _ = edge.knots()
        n = len(offsets)-1
        self.anchors_ns = (lo, *(lo + edge.hold_ns*(j/n) for j in range(1, n)), hi)
        require(all(l < r for l, r in zip(self.anchors_ns, self.anchors_ns[1:])),
                'Plateau anchors are not distinct on the absolute clock')

    def knots(self):
        return [self.start_ns, *self.anchors_ns, self.start_ns+self.duration_ns]

    def value(self, t):
        times = self.anchors_ns
        if t < times[0] or t > times[-1]:
            return self.edge.value(t)
        if t == times[-1]:
            return self.amplitude
        j = bisect_right(times, t)-1
        v = (t-times[j])/(times[j+1]-times[j])
        a, b = self.offsets[j], self.offsets[j+1]
        return self.amplitude + a + (b-a)*(.5-.5*math.cos(math.pi*v))
