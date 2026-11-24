"""Single-attempt h12/p3 tail of the archived two-CNOT block; no nominal replay."""

import argparse
from dataclasses import replace
from itertools import product
import math
import os
import platform
import resource
import subprocess
import sys
import time

import bb8_archived_h12_followup as legacy
from bb8_archived_h12_followup import ROOT, load, need, relative, save, sha, stamp

CAMPAIGN = ROOT / "docs/experiments/BB8_2026-11-24_leakage-transport"
RECORD = CAMPAIGN / "em_sensitivity"
REG = RECORD / "h12_tail_registration.json"
ADMISSION = RECORD / "h12_tail_admission.json"
RESULT = RECORD / "h12_tail_result.json"
SEAL = legacy.RECORD.parent.parent / "EXPORT_MANIFEST.json"
OLD_REVIEW = legacy.RECORD / "review.json"
PREFIX = legacy.RAW / "boundary-07.npz"
PREFIX_ROW = PREFIX.with_suffix(".json")
SNAPSHOT = legacy.RAW / "frozen_sources"
RAW = ROOT / "results/bb8_h12_tail/attempt-01"
SCRIPT = ROOT / "scripts/bb8_h12_tail.py"
TOTAL = 5400
PREFLIGHT_CAP = 90
MEMORY = 4 * 1024**3
THREAD_KEYS = (*legacy.THREAD_KEYS, "OMP_THREAD_LIMIT", "VECLIB_MAXIMUM_THREADS")
COMPAT_TOL = 1e-10
FIELDS = {"states", "embedding", "computational_map", "raw_map", "target", "bits",
          "frame_offsets_rad", "endpoint_ns"}


def check_hashes(hashes):
    for name, digest in hashes.items():
        need(sha(ROOT / name) == digest, f"byte mismatch: {name}")


def register():
    t0 = time.monotonic()
    seal = load(SEAL)
    campaign = load(CAMPAIGN / "registration.json")
    need(campaign["base_commit"] == seal["base_commit"] and
         campaign["authoritative_predecessor"] == relative(SEAL), "wrong predecessor")
    sealed = [legacy.REG, OLD_REVIEW, legacy.SCRIPT,
              legacy.SCRIPT.with_name("bb8_archived_h12_followup_review.py")]
    hashes = {relative(p): seal["files"][relative(p)] for p in sealed}
    check_hashes(hashes)
    old, review = load(legacy.REG), load(OLD_REVIEW)
    need(review["status"] == "PREFIX_ONLY" and review["isolated_source_snapshot"] and
         review["registration_sha256"] == hashes[relative(legacy.REG)], "wrong prefix review")
    need(review["gate_guards"] == old["gates"], "review gate contract mismatch")
    link = review["first_CNOT_prefix"]["endpoint"]
    row = load(PREFIX_ROW)
    need(link == row["state_checkpoint"] == review["matched_boundaries"][-1]["h12_state"] and
         link["path"] == relative(PREFIX) and row["interval"] == 7 and
         row["end_ns"] == review["first_CNOT_prefix"]["stop_ns"] == legacy.FIRST_CNOT_END,
         "broken prefix link")
    need(review["physical_input"] == load(legacy.RAW / "physical_input.json"), "physical input mismatch")
    for name, digest in old["hashes"].items():
        if name in old["snapshot_modules"]:
            frozen = relative(SNAPSHOT / "qldpc_study" / name.rsplit("/", 1)[-1])
            hashes[frozen] = digest
        else:
            need(name not in hashes or hashes[name] == digest, f"legacy seal mismatch: {name}")
            hashes[name] = digest
    hashes.update({relative(p): sha(p) for p in (SCRIPT, SEAL, PREFIX_ROW, CAMPAIGN / "registration.json",
                   legacy.RAW / "physical_input.json")})
    hashes[link["path"]] = link["sha256"]
    check_hashes(hashes)
    expect = old["numerics"]
    need((expect["levels"], expect["cutoff"], expect["dt_ns"]) == (9, 22, .0125), "wrong numerics")
    need(old["CJ_F"] == old["idle_flux_Phi0"] == 0, "wrong Hamiltonian convention")
    report = dict(status="REGISTERED_BEFORE_COMPATIBILITY_AND_DYNAMICS", registered_utc=stamp(),
        predecessor_base_commit=seal["base_commit"], hashes=dict(sorted(hashes.items())),
        kernel_source="Use byte-verified predecessor frozen_sources directly; no kernel edits.",
        raw_directory=relative(RAW), prefix=link, start_boundary=7, start_ns=row["end_ns"],
        end_ns=old["controls"]["end_ns"], carrier_origin_ns=old["controls"]["start_ns"],
        terminal_order=old["terminal_order"], stim_order=old["stim_order"], numerics=expect,
        target=old["target"], gates=old["gates"],
        controls="Inherited exactly from predecessor registration; full absolute schedule, archived h2 n01/f01, native archived h12 embedding and isometry, all interactions, no phase fitting or postselection.",
        caps=dict(total_wall_seconds=TOTAL, preflight_wall_seconds=PREFLIGHT_CAP, sole_attempt=True,
                  max_concurrent_workers=1, numerical_threads=1, hard_address_space_bytes=MEMORY),
        compatibility=dict(tolerance=COMPAT_TOL, checks="Sealed prefix date/time, target, bit order, finite contents, working isometry, idle embedding (direct comparison, no relabel/rephase), raw and corrected maps, reconstructed virtual-Z ledger, IQ scale and absolute carrier origin, archived h2 frame review and historical library versions."),
        benchmark=dict(method="Legacy single-thread synthetic L9 local-exponential/tensor benchmark, no physical-state evolution.",
                       forecast="1.35 * max(current, archived per-step-with-dispatch) * sum of all tail split-step counts + 300 s; assumes no acceleration savings, includes a reserve for spectral builds.",
                       admission="Run only after compatibility and timing pass, if forecast fits remaining watchdog; no opportunistic smaller-window substitute for an admission failure."),
        boundary_guard="At each completed segment preserve unprojected checkpoints; require finite W,V,M and ||W^H W-I||_2 <= 1e-9 before continuation. Ineligible constant-H segments use original split under the same watchdog, without changing dt or relaxing spectral admission.",
        reference_stage="No ref on partial/guard failure, or if complete fixed-control h12 fails any registered nominal overlap/leakage aspiration. Only if all pass, consider a separately measured and registered whole-block finer-time and independent enlarged-basis h12 run within the remaining shared 5400 s. No prefix reuse across changed numerics.",
        interpretive_scope="Finite fixed-control diagnostic only. G4 remains not established; independent time, basis, and EM margins absent. No h2 evolution, new Palace, new shots, or no-parasitic dynamics; matched_full is potentially derived from the full endpoint only, not a full-minus-no-parasitic geometry contrast. Exact decoder risk only as a separate validated-transport diagnostic.",
        host=dict(cpu_model=next(l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")),
                  kernel=platform.release(), machine=platform.machine(), python=sys.version.split()[0],
                  python_executable=sys.executable))
    report["registration_seconds"] = time.monotonic()-t0
    RECORD.mkdir(parents=True, exist_ok=True)
    save(REG, report)


def activate():
    need(resource.getrlimit(resource.RLIMIT_AS) == (MEMORY, MEMORY), "hard AS guard missing")
    need(all(os.environ.get(k) == "1" for k in THREAD_KEYS), "single-thread environment missing")
    sys.path.insert(0, str(SNAPSHOT))


def runtime_threads():
    with open("/proc/self/status") as f:
        threads = int(next(line.split()[1] for line in f if line.startswith("Threads:")))
    need(threads == 1, f"found {threads} worker threads")
    return threads


def frame_at(frames, high):
    """Readout uses boundary virtual Z; the physical state never jumps."""
    import numpy as np

    before = sum((a for t, a in frames if t < high), start=np.zeros(4))
    return before + sum((a for t, a in frames if t == high), start=np.zeros(4))


def maps(W, V, bits, f01, high, origin, offsets):
    import numpy as np

    raw = V.conj().T @ W
    phase = np.exp(2j*np.pi*(bits @ f01)*(high-origin) - 1j*(bits @ offsets))
    return phase[:, None]*raw, raw


def guard(W, limit):
    import numpy as np

    if not np.isfinite(W).all():
        return None, False
    defect = float(np.linalg.norm(W.conj().T @ W-np.eye(W.shape[1]), 2))
    return defect if math.isfinite(defect) else None, math.isfinite(defect) and defect <= limit


def prepare(reg):
    """Construct only the h12 model, with legacy h2 drive/frame coefficients."""
    import numpy as np
    from qldpc_study.dynamics import logical_cnot
    from qldpc_study.hamiltonian import TransmonSystem
    from qldpc_study.pulse_calibration import CalibrationContext, IQPulse, PlateauFlux

    old, review = load(legacy.REG), load(OLD_REVIEW)
    need(review["nominal_frame_reconstruction_error"] <= COMPAT_TOL, "unverified h2 frame")
    phys = review["physical_input"]
    start, end, origin = (reg[k] for k in ("start_ns", "end_ns", "carrier_origin_ns"))
    c, numerics = old["controls"], reg["numerics"]
    matrix = load(ROOT / old["h12_result"])["matrix"]["C_F"]
    need(np.isfinite(matrix).all(), "non-finite C")
    system = TransmonSystem(matrix, old["EJ_GHz"], numerics["levels"], numerics["cutoff"])
    with np.load(PREFIX, allow_pickle=False) as data:
        need(set(data.files) == FIELDS, "unexpected checkpoint fields")
        d = {k: data[k] for k in FIELDS}
    need(all(np.isfinite(v).all() for v in d.values()), "non-finite prefix field")
    need(d["endpoint_ns"].shape == () and float(d["endpoint_ns"]) == start, "prefix time mismatch")
    W, V, bits = (d[k] for k in ("states", "embedding", "bits"))
    need(W.shape == V.shape == (9**4, 16) and W.dtype == V.dtype == np.complex128, "prefix shape/dtype mismatch")
    need(np.array_equal(bits, np.array(list(product(range(2), repeat=4)))), "prefix bit labels mismatch")
    first = logical_cnot(4, 0, 1)
    need(np.array_equal(d["target"], first), "prefix target mismatch")
    defect, ok = guard(W, reg["gates"]["working_isometry_defect_max"])
    need(ok and abs(defect-load(PREFIX_ROW)["isometry_defect"]) < 1e-12, "prefix working isometry mismatch")
    embed_defect, ok = guard(V, reg["gates"]["working_isometry_defect_max"])
    need(ok, "prefix embedding isometry mismatch")
    dressed = system.computational_embedding()
    assign = float(dressed["minimum_assignment_weight"])
    need(assign >= reg["gates"]["idle_assignment_min"] and abs(assign-phys["idle_assignment_weight"]) < COMPAT_TOL
         and np.array_equal(dressed["bits"], bits), "native idle assignment mismatch")
    embed_delta = float(np.linalg.norm(V-dressed["embedding"], 2))
    need(embed_delta < COMPAT_TOL, "rebuilt embedding differs from saved archive convention")

    f01, n2, n12 = (np.array(phys[k]) for k in ("h2_isolated_f01_GHz", "h2_n01", "h12_n01"))
    need(all(a.shape == (4,) and np.isfinite(a).all() and (a > 0).all() for a in (f01, n2, n12)), "invalid frozen coefficients")
    current_n12 = np.array([float(mode.charge[0, 1]) for mode in system.modes])
    need(np.max(abs(current_n12-n12)) < COMPAT_TOL, "h12 local drive normalization mismatch")
    pulses = [IQPulse(**p) for p in c["microwave"]]
    need(all(p.origin_ns == origin and abs(p.carrier_GHz-f01[p.node]) < COMPAT_TOL for p in pulses), "carrier/origin mismatch")
    pulses = [replace(p, scale=p.scale*current_n12[p.node]/n2[p.node]) for p in pulses]
    applied_scales = [float(p.scale) for p in pulses]
    need(np.allclose(applied_scales, phys["h12_applied_rotation_unit_scales"], rtol=0, atol=COMPAT_TOL), "frozen drive mismatch")
    flux = [PlateauFlux(**p) for p in c["flux"]]
    frames = [(t, np.array(a)) for t, a in c["frames"]] + [(end, np.array(c["output_calibration_angles_rad"]))]
    need(all(math.isfinite(t) and a.shape == (4,) and np.isfinite(a).all() for t, a in frames), "invalid frames")
    context = CalibrationContext(origin, end, flux, pulses, frames)
    limits = context.boundaries()
    need(limits[0] == origin and limits[-1] == end and limits[reg["start_boundary"]] == start, "full schedule boundary mismatch")
    offsets = frame_at(frames, start)
    M, raw = maps(W, V, bits, f01, start, origin, offsets)
    need(d["frame_offsets_rad"].shape == (4,) and d["raw_map"].shape == d["computational_map"].shape == (16, 16),
         "invalid checkpoint frame/map shape")
    offset_delta = float(np.max(abs(offsets-d["frame_offsets_rad"])))
    raw_delta = float(np.linalg.norm(raw-d["raw_map"], 2))
    map_delta = float(np.linalg.norm(M-d["computational_map"], 2))
    need(max(offset_delta, raw_delta, map_delta) < COMPAT_TOL, "prefix virtual-Z/map readback mismatch")
    compatibility = dict(prefix_ns=start, end_ns=end, carrier_origin_ns=origin, prefix_isometry_defect=defect,
        embedding_isometry_defect=embed_defect, idle_assignment_weight=assign, rebuilt_embedding_delta=embed_delta,
        prefix_offsets_rad=offsets.tolist(), prefix_frame_offset_max_delta=offset_delta, prefix_raw_map_operator_delta=raw_delta,
        prefix_computational_map_operator_delta=map_delta, h2_archive_frame_reconstruction_error=review["nominal_frame_reconstruction_error"],
        h2_f01_GHz=f01.tolist(), h2_n01=n2.tolist(), h12_n01=current_n12.tolist(), applied_scales=applied_scales,
        tail_boundaries_ns=limits[reg["start_boundary"]:])
    return system, W, V, bits, f01, context, compatibility


def tail_segments(reg, context):
    limits = context.boundaries()
    return [(i, limits[i-1], limits[i]) for i in range(reg["start_boundary"]+1, len(limits))]


def preflight(reg):
    started = time.monotonic()
    activate()
    check_hashes(reg["hashes"])
    import numpy as np
    import scipy
    from qldpc_study.stationary_propagation import StationaryPropagator

    system, _, _, _, _, context, compat = prepare(reg)
    original = load(OLD_REVIEW)["host_admission"]
    need((np.__version__, scipy.__version__) == (original["numpy"], original["scipy"]) and
         sys.version.split()[0] == load(legacy.REG)["host"]["python"], "numerical version mismatch")
    stationary = StationaryPropagator(system, reg["numerics"]["constant_H"])
    classified = [dict(interval=i, start_ns=lo, end_ns=hi, split_steps=math.ceil((hi-lo)/reg["numerics"]["dt_ns"]),
                       constant_candidate=stationary.constant_flux(context, lo, hi) is not None)
                  for i, lo, hi in tail_segments(reg, context)]
    save(RAW / "compatibility.json", compat)
    now = legacy.benchmark(load(legacy.REG))
    threads = runtime_threads()
    steps = sum(x["split_steps"] for x in classified)
    per_step = max(now["per_step_with_dispatch_seconds"], original["per_step_with_dispatch_seconds"])
    save(RAW / "benchmark.json", dict(compatibility=compat, intervals=classified, all_split_steps=steps,
        current_kernel_batch_seconds=now["per_step_batch_seconds"], current_per_step_with_dispatch_seconds=now["per_step_with_dispatch_seconds"],
        predecessor_per_step_with_dispatch_seconds=original["per_step_with_dispatch_seconds"], forecast_seconds=1.35*steps*per_step+300,
        numpy=np.__version__, scipy=scipy.__version__, actual_thread_count=threads,
        peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, elapsed_seconds=time.monotonic()-started))


def write_array(path, arrays):
    import numpy as np

    with path.open("xb") as stream:
        np.savez(stream, **arrays)


def gate_check(metrics, limits):
    return dict(average_overlap=metrics["average_target_overlap"] >= limits["average_target_overlap_min"],
                average_leakage=metrics["average_final_leakage"] <= limits["average_leakage_max"],
                worst_leakage=metrics["worst_final_leakage"] <= limits["worst_leakage_max"])


def worker(reg):
    started = time.monotonic()
    activate()
    admission = load(ADMISSION)
    need(admission["admitted"] and admission["registration_sha256"] == sha(REG) and
         admission["raw_benchmark_sha256"] == sha(RAW / "benchmark.json"), "no valid pre-admission")
    check_hashes(reg["hashes"])
    import numpy as np
    from qldpc_study.dynamics import logical_cnot, map_metrics, map_difference
    from qldpc_study.fused_charge_propagation import FusedChargeSplit
    from qldpc_study.stationary_propagation import SegmentContext, StationaryPropagator

    system, W, V, bits, f01, context, compat = prepare(reg)
    need(compat == admission["benchmark"]["compatibility"], "worker/preflight compatibility changed")
    runtime_threads()
    save(RAW / "worker_started.json", dict(at_utc=stamp(), pid=os.getpid(), admission_sha256=sha(ADMISSION)))
    frames, pulses, flux = context.frames, context.microwave, context.flux
    origin, end = context.start_ns, context.end_ns
    U = logical_cnot(4, 2, 3) @ logical_cnot(4, 0, 1)
    st = StationaryPropagator(system, reg["numerics"]["constant_H"])
    split = FusedChargeSplit(system)
    rows, estimates = [], []
    for i, lo, hi in tail_segments(reg, context):
        setting = st.constant_flux(context, lo, hi)
        offsets = frame_at(frames, lo)
        save(RAW / f"segment-{i:02d}-started.json", dict(at_utc=stamp(), start_ns=lo, end_ns=hi,
             elapsed_seconds=time.monotonic()-started, stationary_candidate=setting is not None,
             input_drive_frame_offsets_rad=offsets.tolist()))
        updated, details = None, None
        if setting is not None:
            updated, _, details = st.constant_step(W, setting, hi-lo, V, [])
            save(RAW / f"segment-{i:02d}-stationary.json", details)
        steps = 0
        if updated is None:
            shifted = [replace(p, phase_offset=p.phase_offset-offsets[p.node]) for p in pulses]
            evolved = split.evolve(SegmentContext(lo, hi, flux, shifted, []), reg["numerics"]["dt_ns"], embedding=W)
            W, steps = evolved["final_states"], evolved["steps"]
        else:
            W = updated
            estimates.append(details["computed_state_error_estimate"])
        readout_angles = frame_at(frames, hi)
        M, raw = maps(W, V, bits, f01, hi, origin, readout_angles)
        path = RAW / f"boundary-{i:02d}.npz"
        write_array(path, dict(states=W, embedding=V, computational_map=M, raw_map=raw,
                   target=U if hi == end else np.eye(16), bits=bits, frame_offsets_rad=readout_angles, endpoint_ns=hi))
        defect, ok = guard(W, reg["gates"]["working_isometry_defect_max"])
        finite = bool(np.isfinite(M).all() and np.isfinite(raw).all() and np.isfinite(W).all())
        row = dict(interval=i, start_ns=lo, end_ns=hi, method=details["status"] if details else "DRIVEN_OR_RAMP_SPLIT",
                   elapsed_seconds=time.monotonic()-started, split_steps=steps, isometry_defect=defect,
                   finite=finite, guard_passed=bool(ok and finite), state_checkpoint=dict(path=relative(path), sha256=sha(path)))
        if finite:
            row["leakage"] = {k: v for k, v in map_metrics(M, np.eye(16)).items() if "final_leakage" in k}
        save(RAW / f"boundary-{i:02d}.json", row)
        need(row["guard_passed"], f"boundary {i} finite/isometry guard failed")
        rows.append(row)

    need(rows and rows[-1]["end_ns"] == end, "incomplete block")
    endpoint = RAW / "endpoint.npz"
    with endpoint.open("xb") as stream:
        stream.write(path.read_bytes())
    metrics = map_metrics(M, U)
    metrics["average_unpostselected_target_basis_probability"] = float(np.mean(abs(np.diag(U.conj().T @ M))**2))
    gates = gate_check(metrics, reg["gates"]["nominal_h2_original_gate_aspirations"])
    comparisons = {}
    for key, source in load(legacy.REG)["h2_endpoint_paths"].items():
        cycle = load(ROOT / source)["best"]["cycles"][0]
        B = np.array(cycle["map"]["real"]) + 1j*np.array(cycle["map"]["imag"])
        base = map_metrics(B, U)
        need(abs(cycle["metrics"]["average_target_overlap"] - base["average_target_overlap"]) < 1e-12,
             "archived h2 target mismatch")
        base["average_unpostselected_target_basis_probability"] = float(np.mean(abs(np.diag(U.conj().T @ B))**2))
        comparisons[key] = dict(source=source, metrics=base, map_difference=map_difference(B, M),
                                h12_minus_h2={k: v-base[k] for k, v in metrics.items() if isinstance(v, float)})
    save(RAW / "outcome.json", dict(status="FULL_MOTIF_DIAGNOSTIC_COMPLETE", endpoint_ns=end,
        endpoint=dict(path=relative(endpoint), sha256=sha(endpoint), fields=sorted(FIELDS)),
        elapsed_seconds=time.monotonic()-started, peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        actual_thread_count=runtime_threads(), progress=rows, metrics=metrics, archived_h2=comparisons, gate_checks=gates,
        maximum_isometry_defect=max([compat["prefix_isometry_defect"]]+[r["isometry_defect"] for r in rows]),
        sum_tail_accepted_stationary_estimates=sum(estimates),
        reference_stage="ELIGIBLE_FOR_SEPARATE_ADMISSION" if all(gates.values()) else "STOP_FIXED_CONTROL_GATE_FAILED",
        G4="NOT ESTABLISHED", time_margin=None, basis_margin=None, EM_margin=None,
        no_parasitic="NOT RUN", full_minus_no_parasitic=None, exact_risk="NOT EVALUATED BY PHYSICS WORKER",
        scientific_logical_admission="NOT ADMITTED"))


def supervise():
    started = time.monotonic()
    reg = load(REG)
    RAW.mkdir(parents=True, exist_ok=False)
    save(RAW / "attempt.json", dict(registration_sha256=sha(REG), at_utc=stamp(), supervisor_pid=os.getpid()))
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    env = {**os.environ, **{k: "1" for k in THREAD_KEYS}, "PYTHONDONTWRITEBYTECODE": "1"}

    def timed(stage, seconds):
        with (RAW / f"{stage}.log").open("xb") as log:
            t0 = time.monotonic()
            try:
                proc = subprocess.run([sys.executable, str(SCRIPT), stage], env=env,
                                      stdout=log, stderr=subprocess.STDOUT, timeout=seconds)
                status, rc = ("COMPLETED" if proc.returncode == 0 else "FAILED"), proc.returncode
            except subprocess.TimeoutExpired:
                status, rc = "TIME_LIMIT", None
        return dict(status=status, returncode=rc, elapsed_seconds=time.monotonic()-t0, timeout_seconds=seconds)

    def remaining():
        return TOTAL-reg["registration_seconds"]-(time.monotonic()-started)-10

    prep = timed("preflight", min(PREFLIGHT_CAP, remaining()))
    bench = load(RAW / "benchmark.json") if prep["status"] == "COMPLETED" else None
    decision = bool(bench is not None and bench["forecast_seconds"] < remaining())
    save(ADMISSION, dict(at_utc=stamp(), registration_sha256=sha(REG), admitted=decision,
        preflight=prep, benchmark=bench, raw_directory=relative(RAW),
        raw_benchmark_sha256=sha(RAW / "benchmark.json") if bench else None,
        status="TAIL_ADMITTED" if decision else "PREFLIGHT_FAILED" if bench is None else "FORECAST_EXCEEDS_BUDGET",
        remaining_wall_seconds_before_worker=remaining()))
    run = timed("worker", remaining()) if decision else None
    total = reg["registration_seconds"] + time.monotonic()-started
    save(RAW / "execution.json", dict(at_utc=stamp(), preflight=prep, worker=run,
         status=run["status"] if run else "NO_DYNAMICS_ADMISSION", total_wall_seconds=total,
         registration_sha256=sha(REG), admission_sha256=sha(ADMISSION)))


def launch():
    reg = load(REG)
    need(sha(SCRIPT) == reg["hashes"][relative(SCRIPT)], "registered runner changed")
    need(not RAW.exists() and not ADMISSION.exists(), "sole attempt already used")
    proc = subprocess.Popen([sys.executable, str(SCRIPT), "supervise"], start_new_session=True,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"h12 tail supervisor PID {proc.pid}; {relative(RAW)}", flush=True)


def publish():
    execution = load(RAW / "execution.json")
    need(execution["registration_sha256"] == sha(REG) and execution["admission_sha256"] == sha(ADMISSION), "inconsistent run registration")
    need(execution["total_wall_seconds"] <= TOTAL, "exceeded coordinator wall cap")
    checkpoints = [load(p) for p in sorted(RAW.glob("boundary-*.json"))]
    outcome = load(RAW / "outcome.json") if (RAW / "outcome.json").exists() else None
    if outcome:
        need(execution["status"] == "COMPLETED" and outcome["progress"] == checkpoints, "inconsistent outcome")
        need(sha(ROOT / outcome["endpoint"]["path"]) == outcome["endpoint"]["sha256"] ==
             checkpoints[-1]["state_checkpoint"]["sha256"], "endpoint bytes mismatch")
    for row in checkpoints:
        ref = row["state_checkpoint"]
        need(sha(ROOT / ref["path"]) == ref["sha256"], "checkpoint bytes mismatch")
    spectra = {p.name: load(p) for p in sorted(RAW.glob("segment-*-stationary.json"))}
    save(RESULT, dict(status=outcome["status"] if outcome else execution["status"], execution=execution,
         outcome=outcome, checkpoints=checkpoints, stationary_audit=spectra, raw_directory=relative(RAW),
         started_segments=[load(p) for p in sorted(RAW.glob("segment-*-started.json"))]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("register", "launch", "supervise", "preflight", "worker", "publish"))
    mode = parser.parse_args().mode
    if mode in ("preflight", "worker"):
        globals()[mode](load(REG))
    else:
        globals()[mode]()
