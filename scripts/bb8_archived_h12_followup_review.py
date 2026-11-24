"""Read-only verification of saved h12/h2 isometries; optionally publish compact reports."""

import argparse
import csv
from itertools import product
import json
import sys
import time

from bb8_archived_h12_followup import (ACTIVE, FIRST_CNOT_END, ML, RAW, RECORD, REG,
                                      ROOT, need, load, relative, save, sha)


def review():
    tick = time.monotonic()
    reg = load(REG)
    attempt = load(RAW / "attempt.json")
    execution = load(RAW / "execution.json")
    need(sha(REG) == attempt["registration_sha256"], "registration changed")
    need(execution.get("active_wall_seconds", 0) <= ACTIVE, "wall guard exceeded")
    for name, digest in reg["hashes"].items():
        if name in reg["snapshot_modules"]:
            path = RAW / "frozen_sources/qldpc_study" / name.rsplit("/", 1)[-1]
        else:
            path = ROOT / name
        need(sha(path) == digest, f"registration chain changed: {name}")
    sys.path.insert(0, str(RAW / "frozen_sources"))
    import numpy as np
    from qldpc_study.dynamics import logical_cnot, map_difference, map_metrics

    bench = load(RAW / "admission.json") if (RAW / "admission.json").exists() else None
    physical = load(RAW / "physical_input.json") if (RAW / "physical_input.json").exists() else None
    outcome = load(RAW / "outcome.json") if (RAW / "outcome.json").exists() else None
    rows = [load(p) for p in sorted(RAW.glob("boundary-*.json"))]
    if outcome is not None:
        need(outcome["progress"] == rows, "inconsistent checkpoint ledger")
    base = load(ROOT / reg["h2_endpoint_paths"]["same_dt"])
    fine = load(ROOT / reg["h2_endpoint_paths"]["fine_dt"])
    nominal_control = reg["controls"]
    first = nominal_control["start_ns"]
    end = nominal_control["end_ns"]
    arg_frames = nominal_control["frames"] + [[end, nominal_control["output_calibration_angles_rad"]]]
    bits = np.array(list(product(range(2), repeat=4)))
    ideal_first = logical_cnot(4, 0, 1)
    ideal_full = logical_cnot(4, 2, 3) @ ideal_first

    # Prefix archives are consumed only in this post-execution readback. Their
    # digests are independently linked to the historical compact export.
    manifest = load(ML / "EXPORT_MANIFEST.json")["files"]
    inv = ML / "raw_inventory.json"
    need(sha(inv) == manifest["raw_inventory.json"], "archived ML raw inventory mismatch")
    inventory = load(inv)
    h2_dir = ROOT / "results/pulse_calibration" / ML.name
    base_relative = (ROOT / reg["h2_endpoint_paths"]["same_dt"]).relative_to(ML).parent
    archive_path = base_relative / base["best"]["archives"][0]["file"]
    h2_sources = {}

    def h2_array(name):
        source, digest = h2_dir / name, inventory[str(name)]
        need(sha(source) == digest, f"archived h2 state mismatch: {name}")
        h2_sources[relative(source)] = digest
        return np.load(source, allow_pickle=False)

    def phase(high, f01):
        angles = sum((np.array(a) for t, a in arg_frames if t <= high), start=np.zeros(4))
        return np.exp(2j*np.pi*(bits@f01)*(high-first) - 1j*(bits@angles))[:, None]

    def merit(m, target):
        metrics = {k: v for k, v in map_metrics(m, target).items() if isinstance(v, float)}
        # For the permutation targets used here: no phase or output-frame
        # sensitivity, and lost dressed probability remains lost.
        metrics["average_unpostselected_target_basis_probability"] = float(np.mean(abs(np.diag(target.conj().T @ m))**2))
        return metrics

    matched = []
    prefix = None
    nominal_map_frame_delta = None
    if rows:
        f01 = np.array(physical["h2_isolated_f01_GHz"])
        with h2_array(archive_path) as data:
            V2, W2final, raw2 = (data[k] for k in ("embedding", "states", "raw_map"))
            check = phase(end, f01)*(V2.conj().T @ W2final)
            nominal_map_frame_delta = float(np.linalg.norm(check-data["computational_map"], 2))
            archive_map = base["best"]["cycles"][0]["map"]
            need(nominal_map_frame_delta < 1e-10 and np.allclose(check, np.array(archive_map["real"])+1j*np.array(archive_map["imag"]),
                 rtol=0, atol=1e-10) and np.allclose(raw2, V2.conj().T @ W2final, rtol=0, atol=1e-12),
                 "common frame does not reconstruct the saved h2 endpoint")
        for row in rows:
            i, high = row["interval"], row["end_ns"]
            chk = row["state_checkpoint"]
            source = ROOT / chk["path"]
            need(sha(source) == chk["sha256"], f"new h12 checkpoint hash mismatch: {i}")
            with np.load(source, allow_pickle=False) as data12:
                W12, V12 = data12["states"], data12["embedding"]
                need(W12.shape == V12.shape == (9**4, 16) and float(data12["endpoint_ns"]) == high,
                     "h12 checkpoint dimensions or time mismatch")
                M12 = phase(high, f01) * (V12.conj().T @ W12)
                defect = float(np.linalg.norm(W12.conj().T @ W12 - np.eye(16), 2))
                need(np.max(abs(M12-data12["computational_map"])) < 1e-10 and
                     abs(defect-row["isometry_defect"]) < 1e-12, "h12 frame/isometry readback mismatch")
            with h2_array(archive_path.parent / f"checkpoint_{i:03d}.npz") as data2:
                M2 = phase(high, f01) * (V2.conj().T @ data2["states"])
            metric_target = ideal_first if high == FIRST_CNOT_END else ideal_full if high == end else np.eye(16)
            a, b = merit(M12, metric_target), merit(M2, metric_target)
            archived = base["best"]["diagnostics"][i-1]
            need(abs(high-archived["time_ns"]) < 1e-10 and
                 abs(b["average_final_leakage"]-archived["average_leakage"]) < 1e-10 and
                 abs(b["worst_final_leakage"]-archived["worst_leakage"]) < 1e-10,
                 f"h2 checkpoint {i} is not the matching boundary")
            compare = dict(interval=i, endpoint_ns=high, h12_average_leakage=a["average_final_leakage"],
                h2_average_leakage=b["average_final_leakage"], h12_worst_leakage=a["worst_final_leakage"],
                h2_worst_leakage=b["worst_final_leakage"], h12_isometry_defect=defect,
                map_delta_aligned_norm=map_difference(M2, M12)["global_phase_aligned_operator_norm"],
                stationary_or_split=row["method"], h12_state=chk)
            if high == FIRST_CNOT_END:
                prefix = dict(start_ns=first, stop_ns=high, duration_ns=high-first, h12=a, archived_h2=b,
                              h12_minus_h2={k: v-b[k] for k, v in a.items()},
                              map_difference=map_difference(M2, M12), endpoint=chk, target="CNOT(X0,D4)")
            matched.append(compare)

    stationarity = {p.name: load(p) for p in sorted(RAW.glob("segment-*-stationary.json"))}
    return dict(schema_version=1, status=outcome["status"] if outcome else execution["status"],
                registration_sha256=sha(REG), isolated_source_snapshot=True, execution=execution,
                host_admission=bench, physical_input=physical, gate_guards=reg["gates"],
                original_nominal_full_motif={"same_dt": base["best"]["cycles"][0]["metrics"],
                                             "fine_dt": fine["best"]["cycles"][0]["metrics"]},
                nominal_frame_reconstruction_error=nominal_map_frame_delta, matched_boundaries=matched,
                full_motif_comparison=outcome.get("archived_h2") if outcome else None,
                first_CNOT_prefix=prefix, constant_segment_audit=stationarity, raw_outcome=outcome,
                raw_archive_inventory={"path": relative(inv), "sha256": sha(inv)}, raw_h2_inputs_sha256=h2_sources,
                review_source_sha256=sha(ROOT / "scripts/bb8_archived_h12_followup_review.py"),
                scope="Deterministic single h12 L9/N22/dt0.0125 run, fixed waveform and nominal frame, no refitting, no time/basis/EM margin and no logical rate.",
                readback_seconds=time.monotonic()-tick)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    result = review()
    if args.publish:
        js, table = (RECORD / name for name in ("review.json", "matched_boundaries.csv"))
        need(not js.exists() and not table.exists(), "publication is write-once")
        save(js, result)
        with table.open("x", newline="") as f:
            keys = ["interval", "endpoint_ns", "h12_average_leakage", "h2_average_leakage", "h12_worst_leakage",
                    "h2_worst_leakage", "h12_isometry_defect", "map_delta_aligned_norm", "stationary_or_split"]
            out = csv.DictWriter(f, keys, extrasaction="ignore", lineterminator="\n")
            out.writeheader()
            out.writerows(result["matched_boundaries"])
    else:
        print(json.dumps(result, indent=2, allow_nan=False))
