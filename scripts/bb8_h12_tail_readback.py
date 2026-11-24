"""Read-only, independently framed readback of the completed h12 tail."""

import argparse
from itertools import product
import json
import os
import resource
import signal
import time

import bb8_h12_tail as t


def review():
    started = time.monotonic()
    t.activate()
    import numpy as np

    reg, admit, report = (t.load(p) for p in (t.REG, t.ADMISSION, t.RESULT))
    outcome = report["outcome"]
    t.need(report["status"] == "FULL_MOTIF_DIAGNOSTIC_COMPLETE" and outcome["endpoint_ns"] == reg["end_ns"],
           "no complete tail for scored readback")
    t.need(report["execution"]["registration_sha256"] == t.sha(t.REG) and
           report["execution"]["admission_sha256"] == t.sha(t.ADMISSION) and admit["admitted"],
           "invalid pre-admission linkage")
    t.check_hashes(reg["hashes"])
    controls = t.load(t.legacy.REG)["controls"]
    frames = controls["frames"] + [[reg["end_ns"], controls["output_calibration_angles_rad"]]]
    freq = np.asarray(admit["benchmark"]["compatibility"]["h2_f01_GHz"])
    labels = list(product(range(2), repeat=4))
    target_indices = [labels.index((a, a ^ b, c, c ^ d)) for a, b, c, d in labels]
    U = np.eye(16)[:, target_indices]
    with np.load(t.PREFIX, allow_pickle=False) as prefix:
        V = prefix["embedding"]
    real = [row["end_ns"] for row in report["checkpoints"]]
    t.need(real == admit["benchmark"]["compatibility"]["tail_boundaries_ns"][1:], "wrong tail checkpoint schedule")

    def phase(high):
        offsets = np.sum([np.asarray(a) for ts, a in frames if ts <= high], axis=0)
        # Build per-mode phases before adding/multiplying them rather than using
        # the runner's contracted energy and virtual-Z expressions.
        local = np.exp(1j*(2*np.pi*(high-reg["carrier_origin_ns"])*freq-offsets))
        return np.prod(np.where(labels, local, 1), axis=1), offsets

    rows = []
    for row, segment in zip(report["checkpoints"], report["started_segments"], strict=True):
        hi = row["end_ns"]
        ref = row["state_checkpoint"]
        path = t.ROOT / ref["path"]
        t.need(t.sha(path) == ref["sha256"], "checkpoint digest mismatch")
        t.need(segment["start_ns"] == row["start_ns"] and segment["end_ns"] == hi, "segment time mismatch")
        _, input_offsets = phase(row["start_ns"])
        t.need(np.max(abs(input_offsets-segment["input_drive_frame_offsets_rad"])) < t.COMPAT_TOL,
               "input drive offsets differ from the archived ledger")
        with np.load(path, allow_pickle=False) as data:
            t.need(set(data.files) == t.FIELDS and all(np.isfinite(data[k]).all() for k in t.FIELDS),
                   "invalid NPZ fields")
            W = data["states"]
            t.need(W.shape == (6561, 16) and np.array_equal(V, data["embedding"]) and
                   np.array_equal(labels, data["bits"]) and float(data["endpoint_ns"]) == hi, "invalid state labels/clock")
            t.need(np.array_equal(data["target"], U if hi == reg["end_ns"] else np.eye(16)), "wrong target")
            raw = V.conj().T@W
            phases, offsets = phase(hi)
            M = phases[:, None]*raw
            errors = dict(raw=float(np.linalg.norm(raw-data["raw_map"], 2)),
                          framed=float(np.linalg.norm(M-data["computational_map"], 2)),
                          offsets=float(np.max(abs(offsets-data["frame_offsets_rad"]))))
        iso = float(np.linalg.norm(W.conj().T@W-np.eye(16), 2))
        t.need(max(errors.values()) < t.COMPAT_TOL and row["guard_passed"] and
               iso <= reg["gates"]["working_isometry_defect_max"] and abs(iso-row["isometry_defect"]) < 1e-12,
               "checkpoint phase or isometry drift")
        rows.append(dict(interval=row["interval"], endpoint_ns=hi, isometry_defect=iso, max_readback_errors=errors))

    endpoint = outcome["endpoint"]
    t.need(t.sha(t.ROOT / endpoint["path"]) == endpoint["sha256"] ==
           report["checkpoints"][-1]["state_checkpoint"]["sha256"], "endpoint differs from final checked boundary")
    sig = np.linalg.svd(M, compute_uv=False)
    scores = dict(average_target_overlap=float((sum(sig**2)+abs(np.trace(U.T@M))**2)/(16*17)),
                  average_final_leakage=float(1-np.mean(sig**2)), worst_final_leakage=float(1-min(sig)**2),
                  average_unpostselected_target_basis_probability=float(np.mean(abs(np.diag(U.T@M))**2)))
    t.need(max(abs(v-outcome["metrics"][k]) for k, v in scores.items()) < t.COMPAT_TOL, "endpoint score mismatch")
    return dict(status="PASS_COMPLETE_TAIL_READBACK", endpoint=endpoint, endpoint_scores=scores, rows=rows,
                result_sha256=t.sha(t.RESULT), readback_source_sha256=t.sha(t.ROOT / "scripts/bb8_h12_tail_readback.py"),
                actual_thread_count=t.runtime_threads(), elapsed_seconds=time.monotonic()-started,
                peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    for key in t.THREAD_KEYS:
        os.environ[key] = "1"
    resource.setrlimit(resource.RLIMIT_AS, (t.MEMORY, t.MEMORY))
    signal.alarm(60)
    result = review()
    if args.publish:
        t.save(t.RECORD / "h12_tail_readback.json", result)
    else:
        print(json.dumps(result, indent=2, allow_nan=False))
