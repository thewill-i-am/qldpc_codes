"""Code-capacity development experiment, not a syndrome-circuit benchmark."""

import math

import numpy as np
import stim
from ldpc import BpOsdDecoder

from .codes import bb8, css_distance, nullspace, rref


def wilson(failures, shots):
    if shots <= 0 or not 0 <= failures <= shots:
        raise ValueError("Require shots > 0 and 0 <= failures <= shots")
    z = 1.959963984540054
    p = failures / shots
    denom = 1 + z * z / shots
    center = (p + z * z / (2 * shots)) / denom
    half = z * math.sqrt(p * (1 - p) / shots + z * z / (4 * shots**2)) / denom
    return [max(0.0, center - half), min(1.0, center + half)]


def zz_probability(omega_rad_s, duration_s):
    """Pauli twirl of U=exp(-i omega*t ZZ/2); not a validated reduction."""
    if not math.isfinite(omega_rad_s) or not math.isfinite(duration_s) or duration_s < 0:
        raise ValueError("Require finite omega and nonnegative finite duration")
    return math.sin(omega_rad_s * duration_s / 2)**2


def sample_errors(n, p, q, arm, shots, seed):
    circuit = stim.Circuit()
    circuit.append("RX", range(n))
    circuit.append("Z_ERROR", range(n), p)
    if arm == "correlated":
        for i in range(0, n, 2):
            circuit.append("E", [stim.target_z(i), stim.target_z(i + 1)], q)
    elif arm == "matched_independent":
        circuit.append("Z_ERROR", range(n), q)
    elif arm != "baseline":
        raise ValueError(f"Unknown arm: {arm}")
    circuit.append("MX", range(n))
    return circuit.compile_sampler(seed=seed).sample(shots).astype(np.uint8)


def run(shots=1000, p=0.01, probabilities=(0.0, 0.001, 0.005, 0.01), seed=2026):
    if shots <= 0 or not 0 < p < 0.5:
        raise ValueError("Require shots > 0 and 0 < p < 0.5")
    if not probabilities or any(not math.isfinite(q) or not 0 <= q <= 0.5 for q in probabilities):
        raise ValueError("Provide probabilities between 0 and 0.5")
    if not 0 <= seed < 2**64:
        raise ValueError("Seed must be a nonnegative 64-bit integer")
    hx, hz = bb8()
    # v belongs to rowspace(Hz) iff v is orthogonal to kernel(Hz).
    # This tests stabilizer equivalence, not merely successful syndrome matching.
    stabilizer_witnesses = nullspace(hz)
    decoder = BpOsdDecoder(hx, error_rate=p, max_iter=30,
                          bp_method="minimum_sum", osd_method="OSD_0", osd_order=0)
    rows = []
    arms = [("baseline", 0.0)] + [(arm, q) for q in probabilities
            for arm in ("correlated", "matched_independent")]
    seeds = np.random.SeedSequence(seed).generate_state(len(arms), dtype=np.uint64)
    for (arm, q), arm_seed in zip(arms, seeds):
        errors = sample_errors(hx.shape[1], p, q, arm, shots, int(arm_seed))
        syndromes = (errors @ hx.T) % 2
        failures = 0
        for error, syndrome in zip(errors, syndromes):
            residual = error ^ np.asarray(decoder.decode(syndrome), dtype=np.uint8)
            failures += int(np.any((stabilizer_witnesses @ residual) % 2))
        rows.append(dict(arm=arm, q=q, shots=shots, failures=failures,
                         logical_failure_rate=failures / shots,
                         wilson_95=wilson(failures, shots), seed=int(arm_seed),
                         single_qubit_marginal=p + q - 2 * p * q))
    baseline = rows[0]["logical_failure_rate"]
    for row in rows:
        row["ratio_to_baseline"] = row["logical_failure_rate"] / baseline if baseline else None
    return dict(
        experiment="BB8_code_capacity_Z_only_development", n=hx.shape[1],
        k=hx.shape[1] - len(rref(hx)[1]) - len(rref(hz)[1]),
        d=css_distance(hx, hz),
        p=p, seed=seed, pairing="(0,1), (2,3), ...; synthetic, not geometry-derived",
        decoder="BP+OSD_0; minimum_sum; 30 iterations; fixed error_rate=p for all arms",
        failure_definition="residual Z is outside the Z stabilizer rowspace (any logical failure)",
        noise="perfect syndrome; independent Z(p), plus disjoint-pair ZZ(q) or independent Z(q)",
        intervals="pointwise 95% Wilson intervals; no ratio interval or crossover inference",
        physical_channel_validated=False, published_circuit_reproduced=False, results=rows)
