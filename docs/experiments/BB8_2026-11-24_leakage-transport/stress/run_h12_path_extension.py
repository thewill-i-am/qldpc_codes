#!/usr/bin/env python3
"""Score the registered path/identification perturbations of one saved h12 endpoint."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
REGISTRATION = HERE / "h12_path_registration.json"
REG = json.loads(REGISTRATION.read_text())
START = time.monotonic()
THREADS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS",
           "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "OMP_THREAD_LIMIT")
for key in THREADS:
    os.environ[key] = "1"
soft, hard = resource.getrlimit(resource.RLIMIT_AS)
MEMORY = min(x for x in (REG["limits"]["address_space_bytes"], soft, hard) if x != resource.RLIM_INFINITY)
resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
sys.path[:0] = [str(ROOT / p) for p in ("scripts", "src")]
sys.dont_write_bytecode = True

from audit_bb8_transport_stress import (BITS, adj, capacitances, limited, local_factors, max_bundle_difference,
                                       need, norm, sealed_path, static_frame)
import numpy as np
import scipy
from qldpc_study.geometry_risk_archive import History
from qldpc_study.geometry_risk_pipeline import CONTEXTS, DECODERS
from qldpc_study.hamiltonian import TransmonSystem
from qldpc_study.leakage_risk_integration import (exact_effect_value, frozen_contexts, prepared_matched_states,
                                                  sector_input_effects)
from qldpc_study.leakage_transport import AnchoredTransport, LocalBasisAlignment
from qldpc_study.window_interface import apply_channels, channels

TOL = REG["guards"]["embedding_and_common_gram_operator_error"]
SLACK = REG["guards"]["bound_absolute_slack"]
N = 9
PATHS = [row["label"] for row in REG["paths_in_order"]]
ALIGN = REG["alignment_in_order"]
EVENTS = (*DECODERS, "any_detector", "any_raw_logical")
ARMS = ("full", "matched", "full_minus_matched")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def endpoint(trace, report):
    p = {name: sealed_path(row) for name, row in REG["inputs"].items() if isinstance(row, dict)}
    h12ref = REG["inputs"]["h12_endpoint"]
    receipt = json.loads(p["h12_receipt"].read_text())
    cert = json.loads(p["agent8_certificate"].read_text())["payload"]
    outcome = receipt["outcome"]
    need(receipt["status"] == cert["findings"]["status"] == "FULL_MOTIF_DIAGNOSTIC_COMPLETE", "not a verified complete run")
    need(cert["findings"]["tail_endpoint"] == outcome["endpoint"] and
         all(outcome["endpoint"][k] == h12ref[k] for k in ("path", "sha256")), "endpoint chain mismatch")
    with np.load(p["h12_endpoint"], allow_pickle=False) as blob:
        w, v, M, raw = (blob[k] for k in ("states", "embedding", "computational_map", "raw_map"))
        need(np.array_equal(blob["bits"], BITS) and float(blob["endpoint_ns"]) == h12ref["absolute_end_ns"],
             "archived endpoint bits or time changed")
    with np.load(p["h2_anchor"], allow_pickle=False) as blob:
        h2 = blob["embedding"]
    for a in (w, v, h2):
        need(a.shape == (N**4, 16) and np.isfinite(a).all(), "bad endpoint array")
        limited(norm(adj(a) @ a - np.eye(16)), REG["guards"]["flagged_and_CP_error"], "archived isometry")
    gram = adj(M) @ M
    report["endpoint_readback"] = {
        "raw_map_error": limited(norm(adj(v) @ w - raw), TOL, "archived raw map"),
        "framed_gram_error": limited(norm(gram - adj(raw) @ raw), TOL, "fixed M Gram"),
        "average_computational_survival": float(np.trace(gram).real/16),
        "worst_computational_survival": float(np.linalg.eigvalsh(gram)[0]),
    }
    trace("verified_endpoints", **report["endpoint_readback"])
    return w, v, M, h2, gram


def build_ports(trace, report, w, v, M, h2, gram):
    c0, c1 = capacitances()
    models = [TransmonSystem(c, (24, 18, 25, 19), N, 22) for c in (c0, c1)]
    matrices = ((c0+c1)/2, c0 + np.diag(np.diag(c1-c0)))
    report["midpoints"] = {}
    points = {}
    for name, c in zip(PATHS[1:], matrices):
        model, vectors, stats = static_frame(c, N)
        points[name] = model, vectors
        report["midpoints"][name] = dict(C_F=c.tolist(), **stats)
        trace("matrix_free_midpoint", path=name, **stats)

    instruments, states, effects, alignment_report = {}, {}, {}, {}
    report["alignments"] = alignment_report
    for alignment in ALIGN:
        def lift(model, native):
            if alignment == "bare_levels":
                align = LocalBasisAlignment(N)
                loss = None
            else:
                factors, loss = local_factors(models[0], model)
                align = LocalBasisAlignment(N, factors)
            return align, align.apply(native), loss

        align, q, loss = lift(models[1], v)
        info = dict(endpoint_local_norm_loss=loss, ports={})
        alignment_report[alignment] = info
        for path in PATHS:
            frames = [q]
            midloss = None
            if path in points:
                _, midpoint, midloss = lift(*points[path])
                frames.insert(0, midpoint)
            codec = AnchoredTransport(h2, N, frames, endpoint_alignment=align)
            lab_error = limited(norm(codec.embedding-v), TOL, "endpoint label readback")
            port, port_checks = codec.port_states(w, M)
            instrument, cp = channels(port, N)
            key = f"{alignment}/{path}"
            effects[key] = sector_input_effects(instrument)
            survival_error = limited(norm(effects[key][0] - gram), TOL, "fixed survival")
            states[key], instruments[key] = port, instrument
            info["ports"][path] = dict(label_error=lab_error, survival_error=survival_error, port_checks=port_checks,
                                       cp_checks=cp, midpoint_local_norm_loss=midloss, steps=codec.diagnostics["steps"],
                                       computational_holonomy_from_identity=norm(codec.holonomy-np.eye(16)))
            trace("guarded_port", key=key, label_error=lab_error, survival_error=survival_error)

    comparisons = [(f"{a}/{x}", f"{a}/{y}") for a in ALIGN
                   for x, y in ((PATHS[1], PATHS[0]), (PATHS[2], PATHS[0]), (PATHS[2], PATHS[1]))]
    comparisons += [(f"{ALIGN[1]}/{p}", f"{ALIGN[0]}/{p}") for p in PATHS]
    report["pairs"] = [dict(left=x, right=y, port_operator_difference=norm(states[x]-states[y]),
                            max_flag_effect_operator_difference=max_bundle_difference(effects[x], effects[y]))
                       for x, y in comparisons]
    return instruments, comparisons


def flagged_distances(left, right):
    delta = [a-b for a, b in zip(left, right, strict=True)]
    per_sector = [.5*float(np.sum(abs(np.linalg.eigvalsh(d)))) for d in delta]
    return [sum(per_sector), .5*sum(abs(float(np.trace(d).real)) for d in delta), max(per_sector)]


def run(trace, report):
    # Make it an error even if a future fixture accidentally assembles a sparse ambient H.
    def refuse_ambient(*args, **kwargs):
        raise AssertionError("ambient Hamiltonian forbidden by matrix-free registration")

    TransmonSystem.sparse_hamiltonian = refuse_ambient
    instruments, pairs = build_ports(trace, report, *endpoint(trace, report))
    history = History(ROOT)
    report["columns"] = dict(probabilities=list(ARMS), events=list(EVENTS),
                             flagged_distances=["trace_distance", "flag_TV", "max_sector_half_trace_norm"],
                             distance_arms=["full", "matched"], comparisons="left minus right, indexed by pairs")
    report["contexts"] = []
    report["context_source_hashes"] = history.inputs
    for key, sigma, _, ops in frozen_contexts(history):
        rho = np.kron(*sigma)
        states, values, marginals = {}, {}, {}
        for label, J in instruments.items():
            cor = apply_channels(J, rho)
            matched, marginals[label] = prepared_matched_states(cor)
            states[label] = cor, matched
            values[label] = np.array([[exact_effect_value(x, ops[event]) for x in (cor, matched)] for event in EVENTS])
            values[label] = np.column_stack((values[label], values[label][:, 0]-values[label][:, 1]))
        row = dict(context=key, scores={label: a.tolist() for label, a in values.items()},
                   complete_matched_marginal_errors=marginals,
                   flag_masses={label: [[float(np.trace(block).real) for block in arm] for arm in bundle]
                                for label, bundle in states.items()}, differences=[])
        for left, right in pairs:
            dist = [flagged_distances(a, b) for a, b in zip(states[left], states[right], strict=True)]
            delta = values[left] - values[right]
            bounds = [dist[0][0], dist[1][0], dist[0][0]+dist[1][0]]
            need(np.all(np.abs(delta) <= np.array(bounds) + SLACK), "exact change exceeds trace-distance bound")
            sign = [event for j, event in enumerate(EVENTS) if values[left][j, 2]*values[right][j, 2] < 0]
            row["differences"].append(dict(flagged_distances=dist, probability_deltas=delta.tolist(), sign_straddles=sign,
                                           straddles_both_sides_4e_4=[event for j, event in enumerate(EVENTS) if event in sign
                                                                      and min(abs(values[left][j, 2]), abs(values[right][j, 2])) > 4e-4]))
        report["contexts"].append(row)
        trace("scored_context", context=key, rows=len(row["differences"]),
              max_absolute_probability_delta=max(float(np.max(abs(np.asarray(x["probability_deltas"])))) for x in row["differences"]))
    need([tuple(r["context"]) for r in report["contexts"]] == list(CONTEXTS), "incomplete or misordered contexts")
    for i, pair in enumerate(report["pairs"]):
        rows = [row["differences"][i] for row in report["contexts"]]
        d = np.array([row["probability_deltas"] for row in rows])
        pair["maximum_absolute_event_deltas"] = {k: dict(zip(ARMS, map(float, ds)))
            for k, ds in zip(EVENTS, np.max(abs(d), axis=0), strict=True)}
        pair["max_flagged_distances"] = np.max([row["flagged_distances"] for row in rows], axis=0).tolist()
        pair["sign_straddle_contexts"] = [r["context"] for r, a in zip(report["contexts"], rows) if a["sign_straddles"]]
        pair["straddles_both_sides_4e_4_contexts"] = [r["context"] for r, a in zip(report["contexts"], rows)
                                                    if a["straddles_both_sides_4e_4"]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--trace", required=True, type=Path)
    args = parser.parse_args()

    def deadline(signum, _frame):
        raise TimeoutError(f"registered deadline signal {signum}")

    signal.signal(signal.SIGALRM, deadline)
    signal.signal(signal.SIGTERM, deadline)
    signal.alarm(max(1, int(REG["limits"]["internal_deadline_seconds"]-time.monotonic()+START)))
    sources = [Path(__file__), ROOT / "scripts/audit_bb8_transport_stress.py"] + [ROOT / "src/qldpc_study" / f"{p}.py"
               for p in ("hamiltonian", "geometry_risk_archive", "geometry_risk_exact", "leakage_transport",
                         "leakage_risk_integration", "window_interface", "window_codec_stable")]
    hashes = {str(p.relative_to(ROOT)): sha(p) for p in sources}
    result = dict(status="RUNNING", scope=REG["scope"], registration_sha256=sha(REGISTRATION), source_hashes=hashes,
                  resources=dict(address_space_bytes=MEMORY, threads=1, python=sys.version.split()[0],
                                 numpy=np.__version__, scipy=scipy.__version__))
    with args.trace.open("x", encoding="utf-8", buffering=1) as log:
        def trace(stage, **fields):
            log.write(json.dumps(dict(stage=stage, elapsed_seconds=time.monotonic()-START, **fields), allow_nan=False)+"\n")

        trace("start", registration_sha256=result["registration_sha256"])
        try:
            run(trace, result)
            need(all(sha(ROOT / p) == h for p, h in hashes.items()), "source changed during run")
            result["status"] = "COMPLETE_DIAGNOSTIC_ONLY"
        except Exception as exc:
            result.update(status="TIME_LIMIT_PARTIAL" if isinstance(exc, TimeoutError) else "FAILED_PARTIAL",
                          error=repr(exc), traceback=traceback.format_exc())
        finally:
            signal.alarm(0)
        result["resources"].update(elapsed_seconds=time.monotonic()-START,
                                   peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        with args.output.open("x", encoding="utf-8") as out:
            json.dump(result, out, indent=2, allow_nan=False)
            out.write("\n")
        trace("finish", status=result["status"], context_count=len(result.get("contexts", [])), resources=result["resources"])
    print(result["status"], len(result.get("contexts", [])), result["resources"])
    return 0 if result["status"] == "COMPLETE_DIAGNOSTIC_ONLY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
