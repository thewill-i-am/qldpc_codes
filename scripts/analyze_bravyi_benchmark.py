#!/usr/bin/env python3
"""Analyze fixed-N block-failure counts without running any benchmark shots."""

from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import math
import platform
import re
from dataclasses import asdict, dataclass
from importlib.metadata import version
from numbers import Integral, Real
from pathlib import Path

from scipy.stats import beta, binom, norm


CONFIDENCE = 0.95
PRECISION_LIMIT = 0.15
RATIO_BAND = (0.80, 1.25)
ENDPOINT = "any_logical_pauli"
READBACK_SCHEMA = "bravyi-production-counts-v1"
PRODUCER_SCHEMA = "bravyi-bb72-fixed-n-v1"
Interval = tuple[float, float]


def _integer(value: int, name: str, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, Integral) or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return int(value)


def _prob(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real) or not 0 <= value <= 1:
        raise ValueError(f"{name} must be a probability in [0, 1]")
    return float(value)


def _counts(failures: int, shots: int, *, allow_empty: bool = False) -> tuple[int, int]:
    n = _integer(shots, "shots", 0 if allow_empty else 1)
    k = _integer(failures, "failures", 0)
    if k > n:
        raise ValueError("failures cannot exceed shots")
    return k, n


def _text(value: str, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a nonempty string")
    return value


def per_cycle_rate(raw_rate: float, cycles: int) -> float:
    """Paper's p_L from P_L(N_c), with stable rare-event arithmetic."""
    q = _prob(raw_rate, "raw_rate")
    m = _integer(cycles, "cycles", 1)
    return q if m == 1 or q in (0, 1) else -math.expm1(math.log1p(-q) / m)


def raw_rate(per_cycle: float, cycles: int) -> float:
    """Inverse paper normalization, P_L(N_c) from p_L."""
    p = _prob(per_cycle, "per_cycle")
    m = _integer(cycles, "cycles", 1)
    return p if m == 1 or p in (0, 1) else -math.expm1(m * math.log1p(-p))


def clopper_pearson(failures: int, shots: int, confidence: float = CONFIDENCE) -> Interval:
    """Equal-tailed exact binomial interval for one fixed-N sample."""
    k, n = _counts(failures, shots)
    alpha = 1 - _prob(confidence, "confidence")
    if not 0 < confidence < 1:
        raise ValueError("confidence must be strictly between 0 and 1")
    tail = alpha / 2
    lower = 0.0 if k == 0 else float(beta.ppf(tail, k, n - k + 1))
    upper = 1.0 if k == n else float(beta.isf(tail, k + 1, n - k))
    return lower, upper


def one_sided_lower(failures: int, shots: int, confidence: float = CONFIDENCE) -> float:
    """Design bound for a separate fixed-N pilot, on the raw scale."""
    k, n = _counts(failures, shots)
    confidence = _prob(confidence, "confidence")
    if not 0 < confidence < 1:
        raise ValueError("confidence must be strictly between 0 and 1")
    return 0.0 if k == 0 else float(beta.ppf(1 - confidence, k, n - k + 1))


def zero_failure_upper(shots: int, cycles: int, confidence: float = CONFIDENCE) -> float:
    """Optional one-sided bound on the paper scale, conditional on k=0."""
    n = _integer(shots, "shots", 1)
    m = _integer(cycles, "cycles", 1)
    confidence = _prob(confidence, "confidence")
    if not 0 < confidence < 1:
        raise ValueError("confidence must be strictly between 0 and 1")
    return -math.expm1(math.log1p(-confidence) / (n * m))


def _relative_widths(estimate: float, interval: Interval) -> tuple[float | None, float | None]:
    lo, hi = interval
    if estimate == 0:
        return None, None
    return (hi - lo) / (2 * estimate), max(estimate - lo, hi - estimate) / estimate


@dataclass(frozen=True)
class BinomialRate:
    failures: int
    shots: int
    cycles: int
    confidence: float
    raw_rate: float
    raw_interval: Interval
    per_cycle_rate: float
    per_cycle_interval: Interval
    raw_relative_half_width: float | None
    raw_relative_max_half_width: float | None
    relative_half_width: float | None
    relative_max_half_width: float | None


def summarize_counts(failures: int, shots: int, cycles: int,
                     confidence: float = CONFIDENCE) -> BinomialRate:
    k, n = _counts(failures, shots)
    q = k / n
    qlo, qhi = clopper_pearson(k, n, confidence)
    interval = per_cycle_rate(qlo, cycles), per_cycle_rate(qhi, cycles)
    rate = per_cycle_rate(q, cycles)
    return BinomialRate(k, n, int(cycles), float(confidence), q, (qlo, qhi), rate, interval,
                        *_relative_widths(q, (qlo, qhi)), *_relative_widths(rate, interval))


def plan_fixed_n(q_design: float, cycles: int, shard_size: int = 1000) -> dict:
    """Prospective starting budget and two exact CP checks (no sampling)."""
    q = _prob(q_design, "q_design")
    if not 0 < q < 1:
        raise ValueError("q_design must be strictly between 0 and 1")
    m = _integer(cycles, "cycles", 1)
    shard = _integer(shard_size, "shard_size", 1)
    target = 0.10
    p = per_cycle_rate(q, m)
    derivative = math.exp((1 / m - 1) * math.log1p(-q)) / m
    # This algebra avoids squaring a 1/q term before multiplying by q.
    n_delta = ((norm.ppf(.975) * derivative * (q / p) / target) ** 2) * (1 - q) / q
    n = max(shard, math.ceil(n_delta / shard) * shard)
    return dict(assess_fixed_n(q, n, m), shard_size=shard, candidate_shots=n)


def assess_fixed_n(q: float, shots: int, cycles: int) -> dict:
    """Exact interval widths at two hypothetical counts, with N held fixed."""
    q = _prob(q, "planning probability")
    n = _integer(shots, "shots", 1)
    m = _integer(cycles, "cycles", 1)
    expected = summarize_counts(math.floor(n * q), n, m)
    low = summarize_counts(int(binom.ppf(.10, n, q)), n, m)
    return {
        "q_design": q, "cycles": m, "shots": n, "expected_failures": n * q,
        "at_floor_expected_count": asdict(expected), "at_tenth_percentile_count": asdict(low),
        "checks_pass": _precise(expected, .11) and _precise(low),
    }


def _pair(values, name: str) -> Interval:
    a, b = values
    if any(isinstance(x, bool) or not isinstance(x, Real) for x in (a, b)):
        raise ValueError(f"{name} must be numerical")
    a, b = float(a), float(b)
    if not math.isfinite(a) or not math.isfinite(b) or b < a:
        raise ValueError(f"{name} must be a finite ordered pair")
    return a, b


def log_coordinate_interval(marker_pixels: Interval, tick1_pixels: Interval, tick1_value: float,
                            tick2_pixels: Interval, tick2_value: float) -> Interval:
    """Conservative coordinate interval from a marker box and two log ticks.

    Pixel intervals incorporate rounding/calibration uncertainty; axis direction
    can be either sign. Extremes of the log calibration over the box occur at
    corners because each coordinate enters linearly or linear-fractionally.
    """
    marker = _pair(marker_pixels, "marker pixels")
    u = _pair(tick1_pixels, "first tick pixels")
    v = _pair(tick2_pixels, "second tick pixels")
    a, b = float(tick1_value), float(tick2_value)
    if not (0 < a < math.inf and 0 < b < math.inf and a != b):
        raise ValueError("tick values must be distinct positive finite coordinates")
    if not (u[1] < v[0] or v[1] < u[0]):
        raise ValueError("tick pixel intervals must be disjoint")
    start = math.log(a)
    slope = math.log(b) - start
    corners = [start + slope * (x - t1) / (t2 - t1)
               for x, t1, t2 in itertools.product(marker, u, v)]
    return math.exp(min(corners)), math.exp(max(corners))


def _precise(rate: BinomialRate, limit: float = PRECISION_LIMIT) -> bool:
    width = rate.relative_max_half_width
    return width is not None and width <= limit


def _verdict(bounds: Interval) -> str:
    lo, hi = bounds
    if RATIO_BAND[0] <= lo and hi <= RATIO_BAND[1]:
        return "equivalent"
    if hi < RATIO_BAND[0] or lo > RATIO_BAND[1]:
        return "discrepant"
    return "inconclusive"


def _projection(local: Interval, reference: Interval) -> dict:
    u, v = local
    a, b = reference
    return {
        "ratio_interval": None if b == 0 else (u / b, v / a if a > 0 else None),
        "difference_interval": (u - b, v - a),
        "intervals_overlap": max(u, a) <= min(v, b),
    }


def compare_counts(local: BinomialRate, reference: BinomialRate, *, independent_fixed_n: bool) -> dict:
    """Caller must establish same endpoint/protocol/physical p and valid designs."""
    if local.cycles != reference.cycles:
        raise ValueError("noisy cycle counts differ")
    a, b = local.per_cycle_rate, reference.per_cycle_rate
    result = {"kind": "counts", "ratio": a / b if b else None, "difference": a - b}
    if independent_fixed_n is not True:
        result["reference"] = {"failures": reference.failures, "shots": reference.shots,
                               "per_cycle_rate": b, "raw_rate": reference.raw_rate}
        return dict(result, status="reference_counts_descriptive_only")
    result["reference"] = asdict(summarize_counts(reference.failures, reference.shots, reference.cycles))
    local_joint = summarize_counts(local.failures, local.shots, local.cycles, .975)
    ref_joint = summarize_counts(reference.failures, reference.shots, reference.cycles, .975)
    projection = _projection(local_joint.per_cycle_interval, ref_joint.per_cycle_interval)
    ratio = projection["ratio_interval"]
    if b == 0:
        status = "zero_reference"
    elif not _precise(summarize_counts(local.failures, local.shots, local.cycles)):
        status = "underpowered"
    else:
        status = _verdict(ratio)
    return dict(result, **projection, status=status, basis="joint_cp_at_least_95pct")


def compare_graph(local: BinomialRate, p_l_interval: Interval, *, p_l_center: float | None = None) -> dict:
    """Compare to a matched graph-coordinate box, never an author sampling CI."""
    lo, hi = _pair(p_l_interval, "graph per-cycle interval")
    if not 0 < lo <= hi <= 1:
        raise ValueError("graph y coordinates must be in (0, 1]")
    rate = summarize_counts(local.failures, local.shots, local.cycles)
    # Use the actual digitized ordinate if available; the center is descriptive only.
    center = math.sqrt(lo) * math.sqrt(hi) if p_l_center is None else _prob(p_l_center, "graph center")
    if p_l_center is not None and not lo <= center <= hi:
        raise ValueError("graph center outside the y coordinate interval")
    projection = _projection(rate.per_cycle_interval, (lo, hi))
    verdict = {
        "equivalent": "graph_coordinate_consistent",
        "discrepant": "graph_coordinate_discrepancy",
        "inconclusive": "graph_coordinate_inconclusive",
    }
    status = verdict[_verdict(projection["ratio_interval"])] if _precise(rate) else "underpowered"
    return dict(projection, kind="graph", status=status, ratio=rate.per_cycle_rate / center,
                difference=rate.per_cycle_rate - center, basis="local_95pct_cp_vs_graph_coordinates",
                reference={"per_cycle_rate": center, "per_cycle_coordinates": (lo, hi),
                           "raw_rate": raw_rate(center, local.cycles),
                           "raw_coordinates": (raw_rate(lo, local.cycles), raw_rate(hi, local.cycles)),
                           "published_sampling_interval": None})


def _identity(row: dict) -> tuple:
    code = tuple(_integer(v, "code parameter", 1) for v in row["code"])
    if len(code) != 3:
        raise ValueError("code must be [n, k, d]")
    return (code, _integer(row["cycles"], "cycles", 1),
            _text(row["protocol_id"], "protocol_id"), _text(row["endpoint"], "endpoint"))


def _selected_reference(references: list[dict], identity: tuple, p: float) -> tuple[dict | None, str]:
    levels = {"verified_counts": [], "graph": [], "unverified_counts": []}
    for ref in references:
        kind = ref["kind"]
        if kind not in {"counts", "graph"}:
            raise ValueError(f"unknown reference kind: {kind}")
        if _identity(ref) != identity:
            continue
        _text(ref["source"], "reference source")
        if kind == "counts":
            if _prob(ref["p"], "reference p") == p:
                level = "verified_counts" if ref.get("independent_fixed_n") is True else "unverified_counts"
                levels[level].append(ref)
        else:
            xlo, xhi = _pair(ref["p_interval"], "graph p interval")
            if not 0 < xlo <= xhi <= 1:
                raise ValueError("graph x coordinates must be in (0, 1]")
            nominal_matches = "p" not in ref or _prob(ref["p"], "reference p") == p
            if ref.get("simulation_marker") is True and xlo <= p <= xhi and nominal_matches:
                levels["graph"].append(ref)
    for matches in levels.values():
        if matches:
            return (matches[0], "matched") if len(matches) == 1 else (None, "ambiguous_reference")
    return None, "no_comparable_reference"


def analyze(local_points: list[dict], references: list[dict]) -> dict:
    """Analyze registered production cells, rejecting duplicate local cells."""
    points = []
    seen = set()
    for row in local_points:
        identity = _identity(row)
        code, m, protocol, endpoint = identity
        if endpoint != ENDPOINT:
            raise ValueError(f"production endpoint must be {ENDPOINT}")
        p = _prob(row["p"], "physical p")
        if (identity, p) in seen:
            raise ValueError("duplicate production point; reconcile shards upstream")
        seen.add((identity, p))
        k, n = _counts(row["failures"], row["shots"], allow_empty=True)
        planned = _integer(row["planned_shots"], "planned_shots", 1)
        if n > planned:
            raise ValueError("shots exceed the preregistered fixed N")
        timing = {}
        for field in ("wall_seconds", "worker_seconds"):
            timing[field] = {}
            for phase, seconds in row.get(field, {}).items():
                if (isinstance(seconds, bool) or not isinstance(seconds, Real)
                        or not math.isfinite(seconds) or seconds < 0):
                    raise ValueError("timings must be finite nonnegative seconds")
                timing[field][_text(phase, "timing phase")] = float(seconds)
        point = dict(code=code, cycles=m, protocol_id=protocol, endpoint=endpoint, p=p,
                     failures=k, shots=n, planned_shots=planned, **timing,
                     local=None, precision_met=None,
                     comparison={"status": "incomplete_fixed_n"})
        points.append(point)
        if n != planned:
            continue
        local = summarize_counts(k, n, m)
        point.update(local=asdict(local), precision_met=_precise(local))
        ref, status = _selected_reference(references, identity, p)
        if ref is None:
            point["comparison"] = {"status": status}
            continue
        if ref["kind"] == "counts":
            reference = summarize_counts(ref["failures"], ref["shots"], m)
            result = compare_counts(local, reference, independent_fixed_n=ref.get("independent_fixed_n"))
        else:
            result = compare_graph(local, ref["p_l_interval"], p_l_center=ref.get("p_l"))
            result["reference"]["p_coordinates"] = tuple(ref["p_interval"])
            if "p_digitized" in ref:
                result["reference"]["p_digitized"] = ref["p_digitized"]
        point["comparison"] = dict(result, source=ref["source"])
    points.sort(key=lambda pt: (pt["code"], pt["cycles"], pt["protocol_id"], pt["p"]))
    return {"schema_version": 1, "local_confidence": CONFIDENCE,
            "precision_limit_relative_max_half_width": PRECISION_LIMIT,
            "agreement_ratio_band": RATIO_BAND, "points": points}


def _physical_rate(value) -> float:
    # The producer and coordinator use decimal strings for registered p keys.
    return _prob(float(value) if isinstance(value, str) else value, "physical p")


def _digest(value: str, name: str) -> str:
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError(f"{name} must be a lowercase SHA-256 digest")
    return value


def _frozen_cells(design: dict) -> tuple[dict, dict]:
    if design["kind"] != "coordinator_prospective_fixed_N_scope_before_production":
        raise ValueError("expected the coordinator's prospective fixed-N design")
    policy = design["statistics"]
    if (tuple(policy["practical_ratio_band"]) != RATIO_BAND
            or policy["maximum_observed_relative_wider_side"] != PRECISION_LIMIT):
        raise ValueError("design statistics do not match the preregistered rule")
    subject = design["subject"]
    commit = _text(design["upstream"]["commit"], "upstream commit")
    identity = {"code": [subject[x] for x in ("n", "k", "d")], "cycles": subject["noisy_cycles"],
                "protocol_id": f"Nature Fig. 3a · released source {commit[:12]}", "endpoint": ENDPOINT}
    _identity(identity)
    cells = {}
    for row in design["points"]:
        p = _physical_rate(row["p"])
        if p in cells:
            raise ValueError("duplicate point in the coordinator design")
        cells[p] = {**row, "p": p, "production_shots": _integer(row["production_shots"], "production_shots", 1)}
    if not cells:
        raise ValueError("no frozen points")
    return identity, cells


def prepare_production_plan(design: dict, extraction: dict) -> tuple[dict, list[dict]]:
    """Match frozen points to measured marker locations and calculate planning widths."""
    identity, cells = _frozen_cells(design)
    source = extraction["source"]
    paper_sha = _digest(design["paper"]["sha256"], "paper SHA-256")
    if (source["sha256"] != paper_sha or source["figure"] != "3a"
            or extraction["source_kind"] != "digitized_published_vector_not_numeric_source_data"
            or extraction["code_n_k_d"] != identity["code"] or extraction["noisy_cycles"] != identity["cycles"]):
        raise ValueError("paper extraction does not match the frozen design")
    rows, refs = [], []
    m = identity["cycles"]
    for p, spec in cells.items():
        candidates = [pt for pt in extraction["points"] if _physical_rate(pt["p"]) == p]
        if len(candidates) != 1:
            raise ValueError(f"p={p:g} must match exactly one extracted simulation marker")
        marker = candidates[0]
        xlo, xhi = _pair(marker["p_graph_interval"], "graph x coordinates")
        x = _prob(marker["p_digitized"], "graph x center")
        ylo, yhi = _pair(marker["p_L_graph_interval"], "graph y coordinates")
        y = _prob(marker["p_L"], "graph y center")
        if not (0 < xlo <= p <= xhi <= 1 and xlo <= x <= xhi and 0 < ylo <= y <= yhi <= 1):
            raise ValueError(f"invalid or unmatched coordinate box at p={p:g}")
        qlo, qhi, qmid = (raw_rate(value, m) for value in (ylo, yhi, y))
        q = _prob(spec.get("q_design", qlo), "registered design probability")
        if not 0 < q <= qlo:
            raise ValueError(f"p={p:g} design probability exceeds the conservative reference inverse")
        ref = dict(identity, p=p, kind="graph", simulation_marker=True,
                   source=f"Bravyi et al., doi:{source['doi']}, Nature Fig. 3a, PDF SHA-256 {paper_sha}",
                   p_digitized=x, p_interval=(xlo, xhi), p_l=y, p_l_interval=(ylo, yhi),
                   raw_rate=qmid, raw_coordinate_interval=(qlo, qhi), published_sampling_interval=None)
        refs.append(ref)
        n = spec["production_shots"]
        rows.append({
            "p": p, "priority": spec["priority"], "design_basis": spec["design_basis"], "planned_shots": n,
            "at_registered_design_probability": assess_fixed_n(q, n, m),
            "at_reference_center_inverse": assess_fixed_n(qmid, n, m),
        })
    return {"schema_version": 1, "kind": "prospective_only", "campaign": design["campaign"],
            "subject": identity, "confidence": CONFIDENCE, "points": rows}, refs


def adapt_completed_readback(readback: dict, design: dict, design_sha256: str) -> list[dict]:
    """Accept a producer-verified count summary, never raw or partial shard ledgers."""
    if readback.get("schema") != READBACK_SCHEMA or readback.get("scope") != "production":
        raise ValueError("expected a production count readback, not pilot or generic counts")
    if readback.get("complete") is not True or readback.get("replay_passed") is not True:
        raise ValueError("production readback and required replay must both be complete")
    if readback.get("design_sha256") != _digest(design_sha256, "design SHA-256"):
        raise ValueError("production count readback is bound to a different design")
    _digest(readback["registration_sha256"], "producer registration SHA-256")
    identity, cells = _frozen_cells(design)
    rows = []
    seen = set()
    for pt in readback["points"]:
        p = _physical_rate(pt["p"])
        if p not in cells or p in seen:
            raise ValueError(f"unregistered or duplicate production readback point: {p:g}")
        seen.add(p)
        k, n = _counts(pt["counts"]["failures"], pt["counts"]["shots"])
        planned = cells[p]["production_shots"]
        if n != planned:
            raise ValueError(f"p={p:g}: production readback must have exactly {planned} counted shots")
        rows.append(dict(identity, p=p, shots=n, failures=k, planned_shots=planned,
                         wall_seconds=pt.get("wall_seconds", {}), worker_seconds=pt.get("worker_seconds", {})))
    if seen != cells.keys():
        raise ValueError("production readback is missing one or more frozen points")
    return rows


def _receipt(envelope: dict, name: str) -> tuple[dict, str]:
    """Verify the producer's signed_write envelope, using its canonical encoding."""
    payload = envelope["payload"]
    declared = _digest(envelope["sha256"], name)
    raw = (json.dumps(payload, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if hashlib.sha256(raw).hexdigest() != declared:
        raise ValueError(f"{name} payload digest mismatch")
    return payload, declared


def _verify_setup_only_orphans(root: Path | None, status: dict, reg_id: str) -> None:
    missing = _integer(status["job_exit_reasons"].get("no_exit_receipt", 0), "missing exit receipts", 0)
    if not missing:
        return
    if root is None:
        raise ValueError("missing exit receipts require verification against the production ledger")
    seen = set()
    for launch_path in (root / "jobs").glob("*/launch.json"):
        if launch_path.with_name("exit.json").exists():
            continue
        grant, _ = _receipt(json.loads(launch_path.read_bytes()), "job launch")
        task = grant["task"]
        p = task["p"]
        if (task["kind"] != "setup" or p not in status["points"] or p in seen
                or grant["registration_sha256"] != reg_id or f"{grant['job']:04d}" != launch_path.parent.name):
            raise ValueError("missing exit receipt is not for a unique registered setup")
        setup_file = root / "points" / p / "setup.json"
        setup, _ = _receipt(json.loads(setup_file.read_bytes()), "published setup")
        if (setup["task"] != task or setup["job"] != grant["job"] or setup["registration_sha256"] != reg_id
                or setup["seconds"] != status["points"][p]["setup_seconds"]):
            raise ValueError("missing setup exit receipt has no matching completed setup record")
        seen.add(p)
    if len(seen) != missing:
        raise ValueError("job ledger does not reconcile the missing setup exit receipts")


def adapt_agent5_readback(readback_envelope: dict, registration_envelope: dict,
                         design: dict, design_sha256: str, paper_reference_sha256: str, *,
                         production_root: Path | None = None,
                         rule_sha256: str | None = None) -> tuple[list[dict], str]:
    """Convert the producer's completed, signed readback without opening any raw shard."""
    status, _ = _receipt(readback_envelope, "production readback")
    if status.get("complete") is not True:
        raise ValueError("Agent 5 production is not complete")
    registration, reg_id = _receipt(registration_envelope, "production registration")
    reference = design["statistics"]["reference"]
    if (registration["schema"] != PRODUCER_SCHEMA or registration["design"] != design
            or registration["design_sha256"] != design_sha256 or status["registration_sha256"] != reg_id
            or registration["reference_sha256"][reference] != paper_reference_sha256):
        raise ValueError("producer readback, registration, design or paper reference do not match")
    if rule_sha256 is not None and registration["reference_sha256"][design["statistics"]["rule"]] != rule_sha256:
        raise ValueError("registered statistical rule bytes changed")
    stops = status["controller_stops"]
    if not stops or stops[-1]["termination"] != "complete" or stops[-1]["registration_sha256"] != reg_id:
        raise ValueError("Agent 5 production does not have a complete terminal receipt")
    _verify_setup_only_orphans(production_root, status, reg_id)
    points = []
    for p, pt in status["points"].items():
        chunks = registration["chunks"][p]
        replay = pt.get("replay")
        if (pt["missing_chunks"] or pt["published_chunks"] != len(chunks)
                or pt["target"] != chunks[-1]["end"] or pt["target"] != pt["counts"]["shots"]
                or not replay or replay["outcomes_equal"] is not True
                or replay["shots"] != chunks[0]["end"] - chunks[0]["start"]):
            raise ValueError(f"Agent 5 point {p} has unverified shard coverage or replay")
        pts_counts = pt["counts"]
        if (pts_counts["passes"] + pts_counts["failures"] != pts_counts["shots"]
                or pts_counts["z_failures"] + pts_counts["x_failures_after_z_pass"] != pts_counts["failures"]):
            raise ValueError(f"Agent 5 point {p} has inconsistent failure totals")
        points.append({"p": p, "counts": pts_counts,
                       "wall_seconds": {"setup": pt["setup_seconds"], "replay": replay["seconds"]},
                       "worker_seconds": {"production chunks": pt["online_worker_seconds"]}})
    canonical = {"schema": READBACK_SCHEMA, "scope": "production", "complete": True, "replay_passed": True,
                 "design_sha256": design_sha256, "registration_sha256": reg_id, "points": points}
    return adapt_completed_readback(canonical, design, design_sha256), reg_id


def summarize_production(result: dict, design: dict, readback: dict) -> dict:
    """Compact, flat point records shared by the JSON and CSV publication."""
    identity, cells = _frozen_cells(design)
    rows = []
    for pt in result["points"]:
        p, local, comp = pt["p"], pt["local"], pt["comparison"]
        if comp.get("kind") != "graph" or local is None:
            raise ValueError(f"completed production point p={p:g} lacks an unambiguous graph comparison")
        ref = comp["reference"]
        p_lo, p_hi = ref["p_coordinates"]
        raw_lo, raw_hi = local["raw_interval"]
        local_lo, local_hi = local["per_cycle_interval"]
        ref_lo, ref_hi = ref["per_cycle_coordinates"]
        ratio_lo, ratio_hi = comp["ratio_interval"]
        rows.append({
            "p": p, "priority": cells[p]["priority"], "shots": pt["shots"], "failures": pt["failures"],
            "q": local["raw_rate"], "q_ci95_lo": raw_lo, "q_ci95_hi": raw_hi,
            "p_L": local["per_cycle_rate"], "p_L_ci95_lo": local_lo, "p_L_ci95_hi": local_hi,
            "relative_wider_side": local["relative_max_half_width"], "precision_met": pt["precision_met"],
            "graph_p_lo": p_lo, "graph_p_hi": p_hi, "p_inside_graph_interval": p_lo <= p <= p_hi,
            "graph_p_L": ref["per_cycle_rate"], "graph_p_L_lo": ref_lo, "graph_p_L_hi": ref_hi,
            "published_sampling_interval": None, "local_ci_overlaps_graph_y": comp["intervals_overlap"],
            "local_to_graph_center_ratio": comp["ratio"], "conditional_ratio_lo": ratio_lo,
            "conditional_ratio_hi": ratio_hi, "conditional_status": comp["status"],
            "setup_wall_seconds": pt["wall_seconds"]["setup"],
            "replay_wall_seconds": pt["wall_seconds"]["replay"],
            "online_worker_seconds": pt["worker_seconds"]["production chunks"],
        })
    return {"schema_version": 1, "subject": identity, "registration_sha256": result["registration_sha256"],
            "readback_sha256": readback["sha256"], "total_shots": sum(row["shots"] for row in rows),
            "total_failures": sum(row["failures"] for row in rows), "local_confidence": CONFIDENCE,
            "relative_wider_side_limit": PRECISION_LIMIT, "agreement_ratio_band": RATIO_BAND,
            "interpretation": "Pointwise and conditional on the digitized Fig. 3a marker. Author sampling uncertainty is unknown.",
            "campaign_elapsed_seconds": readback["payload"]["controller_stops"][-1].get("campaign_elapsed_seconds"),
            "allocated_worker_seconds": readback["payload"].get("allocated_worker_seconds"),
            "job_exit_reasons": readback["payload"]["job_exit_reasons"], "points": rows}


def _plot_rate(ax, x: float, estimate: float, interval: Interval | None, **style) -> None:
    if interval is None:
        if estimate > 0:
            ax.plot(x, estimate, linestyle="none", **style)
        return
    lo, hi = interval
    if estimate == 0:
        ax.plot(x, hi, marker="v", linestyle="none", color=style["color"],
                label=style.get("label"))
        ax.annotate("0 failures\n(upper endpoint)", (x, hi), xytext=(5, -5),
                    textcoords="offset points", va="top", fontsize=7)
    else:
        ax.errorbar(x, estimate, yerr=[[estimate - lo], [hi - estimate]],
                    linestyle="none", capsize=3, **style)


def _comparison_panel(ax, points: list[dict]) -> None:
    ax.set_yscale("log")
    ax.set_ylabel("Block logical error per noisy cycle")
    labels = set()
    for pt in points:
        local, comp = pt["local"], pt["comparison"]
        if local is None:
            continue
        label = "Local: 95% exact binomial CI"
        _plot_rate(ax, pt["p"], local["per_cycle_rate"], local["per_cycle_interval"],
                   marker="o", color="#176394", label=label if label not in labels else None)
        labels.add(label)
        if comp.get("kind") == "counts":
            ref = comp["reference"]
            label = ("Reference counts: 95% exact binomial CI" if "per_cycle_interval" in ref
                     else "Reference counts: descriptive")
            _plot_rate(ax, pt["p"], ref["per_cycle_rate"], ref.get("per_cycle_interval"),
                       marker="s", color="#007a5a", mfc="white",
                       label=label if label not in labels else None)
            labels.add(label)
        elif comp.get("kind") == "graph":
            ref = comp["reference"]
            xmin, xmax = ref["p_coordinates"]
            ymin, ymax = ref["per_cycle_coordinates"]
            xc = ref.get("p_digitized", math.sqrt(xmin) * math.sqrt(xmax))
            yc = ref["per_cycle_rate"]
            label = "Graph coordinates (no author CI)"
            ax.errorbar(xc, yc, xerr=[[max(0, xc - xmin)], [max(0, xmax - xc)]],
                        yerr=[[max(0, yc - ymin)], [max(0, ymax - yc)]],
                        linestyle="none", capsize=4, marker="D", mfc="white", color="#a34e22",
                        label=label if label not in labels else None)
            labels.add(label)
    n_complete = sum(pt["local"] is not None for pt in points)
    n_matched = sum("kind" in pt["comparison"] for pt in points)
    if n_complete == 0:
        ax.text(.5, .5, "No completed fixed-N cells", ha="center", transform=ax.transAxes)
    elif n_matched < n_complete:
        ax.text(.01, .01, f"No unique matching reference: {n_complete - n_matched}/{n_complete}",
                fontsize=8, transform=ax.transAxes)


def _discrepancy_panel(ax, points: list[dict]) -> None:
    ax.set_ylabel("Local / reference − 1 (%)")
    lo, hi = RATIO_BAND
    ax.axhspan(100 * (lo - 1), 100 * (hi - 1), color="#dcf0e2", zorder=0,
               label=f"Registered ratio band [{lo:.2f}, {hi:.2f}]")
    ax.axhline(0, color="#565656", linewidth=.8, linestyle="--")
    drawn = set()
    total = 0
    for pt in points:
        comp = pt["comparison"]
        bounds = comp.get("ratio_interval")
        ratio = comp.get("ratio")
        if ratio is None or bounds is None or bounds[1] is None:
            continue
        if comp["kind"] == "graph":
            label, marker, color = "Graph: local 95% CI + coordinate range", "D", "#a34e22"
        else:
            label, marker, color = "Counts: joint ≥95% interval", "s", "#007a5a"
        lo, hi = bounds
        ax.errorbar(pt["p"], 100 * (ratio - 1),
                    yerr=[[100 * max(0, ratio - lo)], [100 * max(0, hi - ratio)]],
                    color=color, marker=marker, capsize=3, linestyle="none",
                    mfc="white" if comp["status"] == "underpowered" else color,
                    label=label if label not in drawn else None)
        drawn.add(label)
        total += 1
    if len(points) > total:
        ax.text(.01, .01, f"No finite comparison interval: {len(points) - total}/{len(points)}",
                fontsize=8, transform=ax.transAxes)


def _runtime_panel(ax, points: list[dict]) -> None:
    ax.set_ylabel("Measured duration (s)")
    phases = [(field, label, phase) for field, label in
              (("wall_seconds", "wall"), ("worker_seconds", "worker sum"))
              for phase in sorted({phase for pt in points for phase in pt.get(field, {})})]
    if not phases:
        ax.text(.5, .5, "No timings supplied", ha="center", transform=ax.transAxes)
        return
    durations = [pt[field][phase] for field, _, phase in phases for pt in points if phase in pt.get(field, {})]
    use_log = min(durations) > 0 and max(durations) / min(durations) >= 50
    if use_log:
        ax.set_yscale("log")
    for index, (field, unit, phase) in enumerate(phases):
        for complete in (True, False):
            measured = [(pt["p"], pt[field][phase]) for pt in points
                        if phase in pt.get(field, {}) and (pt["local"] is not None) == complete]
            if measured:
                xs, ys = zip(*measured, strict=True)
                ax.plot(xs, ys, marker="o" if complete else "x", color=f"C{index % 10}",
                        linestyle="none", label=f"{phase} ({unit})" + (" · incomplete" if not complete else ""))
    if not use_log:
        ax.set_ylim(bottom=0)


def make_figures(analysis: dict, output_dir: Path, *, label: str = "Campaign VI") -> list[Path]:
    """Write PNG/PDF panels; available evidence determines the plotted layers."""
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from matplotlib.ticker import NullLocator

    groups = {}
    for pt in analysis["points"]:
        groups.setdefault((tuple(pt["code"]), pt["cycles"], pt["protocol_id"]), []).append(pt)
    panels = (
        ("comparison", "Normalized logical error", _comparison_panel),
        ("discrepancy", "Relative discrepancy", _discrepancy_panel),
        ("runtime", "Measured runtime", _runtime_panel),
    )
    paths = []
    for name, title, render in panels:
        columns = min(2, max(1, len(groups)))
        rows = max(1, math.ceil(len(groups) / columns))
        fig, axes = plt.subplots(rows, columns, figsize=(6.4 * columns, 4.4 * rows),
                                 squeeze=False, layout="constrained")
        fig.suptitle(f"{label} · {title}")
        try:
            for ax, ((code, cycles, protocol), points) in zip(axes.flat, groups.items()):
                ax.set_title(f"[[{', '.join(map(str, code))}]] · {cycles} noisy cycles\n{protocol}",
                             fontsize=10)
                ax.set_xlabel("Physical operation error probability, p")
                if all(pt["p"] > 0 for pt in points):
                    ax.set_xscale("log")
                ax.grid(alpha=.24)
                render(ax, points)
                physical_rates = sorted({pt["p"] for pt in points})
                if len(physical_rates) <= 5:
                    ax.set_xticks(physical_rates, [f"{p:.4g}" for p in physical_rates])
                    ax.xaxis.set_minor_locator(NullLocator())
                if ax.get_legend_handles_labels()[0]:
                    ax.legend(fontsize=8, loc="best")
            if not groups:
                axes[0, 0].text(.5, .5, "No registered production cells", ha="center", va="center")
            for ax in list(axes.flat)[len(groups):]:
                ax.set_axis_off()
            for suffix in ("png", "pdf"):
                path = output_dir / f"{name}.{suffix}"
                kwargs = {"dpi": 240} if suffix == "png" else {"metadata": {"CreationDate": None}}
                fig.savefig(path, **kwargs)
                paths.append(path)
        finally:
            plt.close(fig)
    return paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--counts", type=Path, help="JSON array of registered cells (generic mode)")
    modes.add_argument("--plan-only", action="store_true", help="compute frozen design widths without count inputs")
    modes.add_argument("--production-readback", type=Path, help="Agent 5's signed, completed production readback")
    parser.add_argument("--production-registration", type=Path, help="Agent 5's signed registration for the readback")
    parser.add_argument("--design", type=Path, help="coordinator production_design.json")
    parser.add_argument("--paper-reference", type=Path, help="campaign Fig. 3a vector extraction JSON")
    parser.add_argument("--references", type=Path, help="optional JSON array of matched-reference candidates")
    parser.add_argument("--output-dir", type=Path, required=True, help="new output directory")
    parser.add_argument("--label", default="Campaign VI", help="label shown on plots")
    parser.add_argument("--no-figures", action="store_true", help="write analysis JSON only")
    args = parser.parse_args(argv)
    inputs = {}

    def load(role: str, path: Path):
        raw = path.read_bytes()
        inputs[role] = {"file": str(path), "sha256": hashlib.sha256(raw).hexdigest()}
        return json.loads(raw)

    def load_rows(role: str, path: Path) -> list[dict]:
        payload = load(role, path)
        if not isinstance(payload, list) or any(not isinstance(row, dict) for row in payload):
            raise ValueError(f"{role} must be a JSON array of objects")
        return payload

    try:
        products = {}
        if args.counts:
            if args.design or args.paper_reference or args.production_registration:
                raise ValueError("use --production-readback to analyze results under --design")
            points = load_rows("counts", args.counts)
            references = load_rows("references", args.references) if args.references else []
            products["analysis.json"] = analyze(points, references)
        else:
            if not args.design or not args.paper_reference or args.references:
                raise ValueError("frozen modes require --design and --paper-reference, without --references")
            design = load("design", args.design)
            planning, references = prepare_production_plan(design, load("paper_reference", args.paper_reference))
            products["matched_references.json"] = references
            if args.production_readback:
                if not args.production_registration:
                    raise ValueError("production readback requires --production-registration")
                rule = args.design.parent / design["statistics"]["rule"]
                inputs["registered_rule"] = {"file": str(rule), "sha256": hashlib.sha256(rule.read_bytes()).hexdigest()}
                ledger = args.production_registration.parent / "ledger.sha256"
                if ledger.is_file():
                    inputs["producer_ledger_manifest"] = {"file": str(ledger),
                                                         "sha256": hashlib.sha256(ledger.read_bytes()).hexdigest()}
                readback = load("production_readback", args.production_readback)
                points, reg_id = adapt_agent5_readback(
                    readback,
                    load("production_registration", args.production_registration), design,
                    inputs["design"]["sha256"], inputs["paper_reference"]["sha256"],
                    production_root=args.production_registration.parent, rule_sha256=inputs["registered_rule"]["sha256"])
                result = dict(analyze(points, references), registration_sha256=reg_id)
                products["analysis.json"] = result
                products["summary.json"] = summarize_production(result, design, readback)
            elif args.production_registration:
                raise ValueError("--plan-only does not accept producer inputs")
            else:
                products["planning.json"] = planning
        args.output_dir.mkdir(parents=True, exist_ok=False)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))
    paths = []
    for name, payload in products.items():
        path = args.output_dir / name
        path.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        paths.append(path)
    if "summary.json" in products:
        path = args.output_dir / "summary.csv"
        rows = products["summary.json"]["points"]
        with path.open("x", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        paths.append(path)
    render_figures = not args.no_figures and "analysis.json" in products
    if render_figures:
        paths.extend(make_figures(products["analysis.json"], args.output_dir, label=args.label))
    manifest = {"inputs": inputs, "plot_label": args.label,
                "analysis_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "software": {"python": platform.python_version(), "scipy": version("scipy"),
                             **({"matplotlib": version("matplotlib")} if render_figures else {})},
                "outputs": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
    (args.output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
