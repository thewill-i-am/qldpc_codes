"""Write-once, single-attempt archived BB8 fixed-control h12/p3 follow-up."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = Path(__file__).resolve()
RECORD = ROOT / "docs/experiments/BB8_2026-11-24_pre-em-campaign/em_sensitivity/h12_full_h_followup"
REG = RECORD / "registration.json"
RAW = ROOT / "results/bb8_archived_em_h12_followup/attempt-01"
ML = ROOT / "docs/experiments/ML_2026-11-09_coherent-memory-loop"
ACCEL = ROOT / "configs/e5_stationary_acceleration.json"
THREAD_KEYS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS", "NUMEXPR_NUM_THREADS")
MODULES = ("__init__", "hamiltonian", "dynamics", "pulse_calibration", "validated_propagation",
           "fused_charge_propagation", "stationary_propagation")
DT = .0125
MEMORY = 4 * 1024**3
ACTIVE = 1200
METADATA = 30
EJ = (24, 18, 25, 19)
ISO_LIMIT = 1e-9
FIRST_CNOT_END = 1473.1307469348549  # first two-CNOT motif event's trailing idle excluded


def stamp():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def save(path, data):
    text = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)
    with path.open("x") as s:
        s.write(text + "\n")


def relative(path):
    return str(path.relative_to(ROOT))


def need(ok, message):
    if not ok:
        raise ValueError(message)


def register():
    """Archive/host metadata only; freeze the input bytes before launch."""
    started = time.monotonic()
    from bb8_archived_em_sensitivity import load_cases, FINAL, CIRCUIT, STACK, FROZEN

    cases, contract, _ = load_cases(ROOT)
    names = contract["geometry"]["terminal_order"]
    need([contract["electrical"]["EJmax_over_h"]["value"][n] for n in names] == list(EJ), "unexpected EJ")
    ml_manifest = load(ML / "EXPORT_MANIFEST.json")["files"]
    def ml_read(name):
        need(sha(ML / name) == ml_manifest[name], f"ML archive digest mismatch: {name}")
        return load(ML / name)
    sel = ml_read("selected_reference.json")
    ref_name, fine_name = (sel[k]["full"] for k in ("reference_results", "finest_results"))
    ref, fine = map(ml_read, (ref_name, fine_name))
    keys = ("physical_duration_ns", "microwave", "flux", "frames", "output_calibration_angles_rad", "events")
    controls = {k: ref["best"][k] for k in keys}
    need(all(v == fine["best"][k] for k, v in controls.items()), "h2 controls disagree across references")
    need(ref["job"]["arm"] == fine["job"]["arm"] == "full" and
         ref["job"]["numerics"] == {"levels": 9, "cutoff": 22, "dt": DT} and
         fine["job"]["numerics"] == {"levels": 9, "cutoff": 22, "dt": .00625}, "unexpected h2 references")
    need(all(x["best"]["cycles"][0]["cycle"] == 1 for x in (ref, fine)), "missing h2 one-cycle endpoints")
    first = min(p["start_ns"] for p in controls["microwave"])
    end = first + controls["physical_duration_ns"]
    controls.update(start_ns=first, end_ns=end)
    first_pair_pulses = [p for p in controls["microwave"] if p["node"] == 1]
    need(max(p["start_ns"]+p["duration_ns"] for p in first_pair_pulses) == FIRST_CNOT_END, "first CNOT cut changed")
    paths = {ROOT / cases[c]["provenance"]["result_path"] for c in ("h12_p3", "h2_p3")}
    prior = RECORD.parent / "driven_preflight.json"
    paths.update((SCRIPT, SCRIPT.with_name("bb8_archived_em_sensitivity.py"), ROOT / FINAL, ROOT / CIRCUIT, ROOT / STACK,
                  ML / ref_name, ML / fine_name, ML / "selected_reference.json", ML / "EXPORT_MANIFEST.json", prior,
                  ACCEL, ROOT / FROZEN / "finalist_confirmation_review.json"))
    modules = [ROOT / "src/qldpc_study" / f"{m}.py" for m in MODULES]
    paths.update(modules)
    report = dict(status="REGISTERED_BEFORE_DYNAMICS", registered_utc=stamp(),
        raw_directory=relative(RAW), arms_to_execute=["h12_p3"], archive_h2_cycle=1,
        hashes={relative(p): sha(p) for p in sorted(paths)}, snapshot_modules=[relative(p) for p in modules],
        h12_result=cases["h12_p3"]["provenance"]["result_path"], h2_canonical=str(FINAL),
        h2_endpoint_paths={"same_dt": relative(ML / ref_name), "fine_dt": relative(ML / fine_name)},
        terminal_order=names, stim_order=[8, 4, 9, 5], EJ_GHz=EJ, CJ_F=0, idle_flux_Phi0=0,
        controls=controls, target="CNOT(X1,D5) @ CNOT(X0,D4)",
        input_convention="Each matrix's own idle dressed V with the archive's one-to-one bare bit assignment and positive pivots; 16 inputs; no leakage postselection.",
        common_drive="Archived IQPulse.value(t, nominal accumulated frame offsets)/n01_h2(L9/N22). Adjust h12 rotation-unit scale by n01_h12/n01_h2 so charge coefficient is frozen.",
        common_frame="Remove archived h2 isolated f01 evolution from common time origin 540 ns and apply the exact archived accumulated virtual-Z and output angles. No phase fitting.",
        numerics={"levels": 9, "cutoff": 22, "dt_ns": DT, "constant_H": load(ACCEL)},
        gates={"nominal_h2_original_gate_aspirations": {"average_target_overlap_min": .99,
                "average_leakage_max": .001, "worst_leakage_max": .001},
               "working_isometry_defect_max": ISO_LIMIT, "idle_assignment_min": .5,
               "g4_mesh_order": "FAIL", "g4_domain": "NOT RUN", "G4": "NOT ESTABLISHED",
               "h12_time_basis_EM_margins": "UNAVAILABLE", "logical_admission": "NOT ADMITTED"},
        caps={"max_attempts": 1, "active_wall_seconds": ACTIVE, "metadata_wall_seconds": METADATA,
              "address_space_bytes": MEMORY, "threads": 1, "retry": False},
        admission={"historical_same_dt_three_cycles_s": ref["worker_wall_seconds"],
                   "historical_same_dt_peak_RSS_KiB": ref["worker_peak_RSS_KiB"],
                   "historical_fine_dt_three_cycles_s": fine["worker_wall_seconds"],
                   "historical_h2_cycle_1_constant_statuses": [s["status"] for s in ref["best"]["cycles"][0]["stationary_segments"]],
                   "prior_same_host_h12_L7_80ns_s": load(prior)["arms"]["h12_p3_L7_dt0.025"]["seconds"],
                   "rule": "Before arm evolution, synthetic L9 kernel microtiming (no state evolution). Full if 1.35 x measured 720 ns driven+ramp work + 220 s fits 1198 s; otherwise first complete CNOT prefix if the same forecast with 360 ns + 130 s fits. Preserve checkpoints / timeout; no retry. Forecast conditional on admitted constant-H acceleration, not a guarantee."},
        scope="Single finite numerical configuration; full-matrix fixed-control diagnostics only. No Palace, h2 evolution, refinement, channel/decoder job or risk claim.",
        host={"machine": platform.machine(), "kernel": platform.release(), "cpu_count": os.cpu_count(),
              "cpu_model": next((l.split(":", 1)[1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines() if l.startswith("model name")), None),
              "mem_available": next(l for l in Path("/proc/meminfo").read_text().splitlines() if l.startswith("MemAvailable")),
              "python": sys.version.split()[0], "python_executable": sys.executable})
    report["registration_seconds"] = time.monotonic()-started
    need(report["registration_seconds"] < METADATA, "registration exceeded metadata budget")
    RECORD.mkdir(parents=True, exist_ok=True)
    save(REG, report)


def verified(reg, snapshot=False):
    for path, digest in reg["hashes"].items():
        need(sha(ROOT / path) == digest, f"registered input changed: {path}")
    if snapshot:
        pkg = RAW / "frozen_sources/qldpc_study"
        pkg.mkdir(parents=True)
        for key in reg["snapshot_modules"]:
            blob = (ROOT / key).read_bytes()
            need(hashlib.sha256(blob).hexdigest() == reg["hashes"][key], f"source changed while snapshotting: {key}")
            with (pkg / Path(key).name).open("xb") as s:
                s.write(blob)


def use_snapshot(reg):
    for key in reg["snapshot_modules"]:
        f = RAW / "frozen_sources/qldpc_study" / Path(key).name
        need(sha(f) == reg["hashes"][key], f"frozen module mismatch: {key}")
    sys.path.insert(0, str(RAW / "frozen_sources"))
    need(resource.getrlimit(resource.RLIMIT_AS) == (MEMORY, MEMORY), "hard AS cap missing")
    need(all(os.environ.get(k) == "1" for k in THREAD_KEYS), "single-thread controls missing")


def benchmark(reg):
    """Time tensor factors and local exponentials only, without evolving an input."""
    use_snapshot(reg)
    import numpy as np
    import scipy
    from scipy.linalg import expm
    from qldpc_study.hamiltonian import apply_local

    rng = np.random.default_rng(71)
    W = rng.normal(size=(9**4, 16)) + 1j*rng.normal(size=(9**4, 16))
    G = rng.normal(size=(9, 9))
    G = 1j*.01*(G+G.T)
    U = expm(G)
    batches = []
    count = 70
    for batch in range(4):
        t = time.monotonic()
        for step in range(count):
            for _ in range(3):
                gate = expm(G*(1 + step/count))
                for axis in range(4):
                    W = apply_local(W, gate if axis == 1 else U, axis, (9,)*4)
                W *= (1+1j)/np.sqrt(2)
        if batch:
            batches.append((time.monotonic()-t)/count)
    # Allow for wrapper, dispatch and small-matrix bookkeeping plus another
    # host factor and eigensystem builds; h12 tail eligibility is checked in the run.
    per_step = max(batches)*1.12
    forecast = 1.35*per_step*720/DT + 220
    prefix = 1.35*per_step*360/DT + 130
    return dict(per_step_batch_seconds=batches, per_step_with_dispatch_seconds=per_step,
                full_forecast_seconds=forecast, prefix_forecast_seconds=prefix, numpy=np.__version__, scipy=scipy.__version__,
                admitted_scope="full_motif" if forecast < ACTIVE-2 else "first_CNOT_prefix" if prefix < ACTIVE-2 else "none",
                forecast_scope="Synthetic tensor/kernel primitives; no conditioned h12 spectral timing or guarantee.")


def worker(reg):
    from dataclasses import replace
    use_snapshot(reg)
    import numpy as np
    from qldpc_study.dynamics import logical_cnot, map_difference, map_metrics
    from qldpc_study.hamiltonian import TransmonSystem
    from qldpc_study.fused_charge_propagation import FusedChargeSplit
    from qldpc_study.pulse_calibration import CalibrationContext, IQPulse, PlateauFlux
    from qldpc_study.stationary_propagation import SegmentContext, StationaryPropagator

    t0 = time.monotonic()
    plan = load(RAW / "admission.json")
    need(plan["admitted_scope"] in ("full_motif", "first_CNOT_prefix"), "no admitted dynamics")
    save(RAW / "worker_started.json", dict(at_utc=stamp(), pid=os.getpid()))
    h12 = load(ROOT / reg["h12_result"])["matrix"]["C_F"]
    h2 = load(ROOT / reg["h2_canonical"])["C_F"]
    system = TransmonSystem(h12, EJ, 9, 22)
    nominal = TransmonSystem(h2, EJ, 9, 22)  # local coefficients only, no h2 embedding/evolution
    f01 = np.array([m.energies[1] for m in nominal.modes])
    norm2 = [float(m.charge[0, 1]) for m in nominal.modes]
    norm12 = [float(m.charge[0, 1]) for m in system.modes]
    dressed = system.computational_embedding()
    need(dressed["minimum_assignment_weight"] >= reg["gates"]["idle_assignment_min"], "h12 idle assignment failed")
    V, bits = dressed["embedding"], dressed["bits"]
    c = reg["controls"]
    need(all(abs(p["carrier_GHz"]-f01[p["node"]]) < 1e-10 for p in c["microwave"]), "nominal reference-frame mismatch")
    microwave = [IQPulse(**p) for p in c["microwave"]]
    microwave = [replace(p, scale=p.scale*norm12[p.node]/norm2[p.node]) for p in microwave]
    flux = [PlateauFlux(**p) for p in c["flux"]]
    frames = [(t, np.array(a)) for t, a in c["frames"]] + [(c["end_ns"], np.array(c["output_calibration_angles_rad"]))]
    context = CalibrationContext(c["start_ns"], c["end_ns"], flux, microwave, frames)
    limits = context.boundaries()
    need(FIRST_CNOT_END in limits, "prefix not a frozen boundary")
    stop = c["end_ns"] if plan["admitted_scope"] == "full_motif" else FIRST_CNOT_END
    target = logical_cnot(4, 2, 3)@logical_cnot(4, 0, 1)
    first_target = logical_cnot(4, 0, 1)
    W, offsets = V.copy(), np.zeros(4)
    stationary = StationaryPropagator(system, reg["numerics"]["constant_H"])
    split = FusedChargeSplit(system)
    progress = []
    save(RAW / "physical_input.json", dict(idle_assignment_weight=dressed["minimum_assignment_weight"],
         h2_isolated_f01_GHz=f01.tolist(), h2_n01=norm2, h12_n01=norm12,
         h12_applied_rotation_unit_scales=[float(p.scale) for p in microwave], planned_end_ns=stop))

    def current_map(high):
        end_offsets = offsets + sum((a for t, a in frames if t == high), start=np.zeros(4))
        phase = np.exp(2j*np.pi*(bits@f01)*(high-c["start_ns"]) - 1j*(bits@end_offsets))
        raw = V.conj().T@W
        return phase[:, None]*raw, raw, end_offsets

    def save_array(path, high, U):
        M, raw, end_offsets = current_map(high)
        with path.open("xb") as stream:
            np.savez(stream, states=W, embedding=V, computational_map=M, raw_map=raw, target=U,
                     bits=bits, frame_offsets_rad=end_offsets, endpoint_ns=high)

    for i, (low, high) in enumerate(zip(limits, limits[1:]), 1):
        for t, angles in frames:
            if low == t:
                offsets += angles
        setting = stationary.constant_flux(context, low, high)
        save(RAW / f"segment-{i:02d}-started.json", dict(at_utc=stamp(), start_ns=low, end_ns=high,
             stationary_candidate=setting is not None, elapsed_seconds=time.monotonic()-t0))
        updated, details = None, None
        if setting is not None:
            updated, _, details = stationary.constant_step(W, setting, high-low, V, [])
            save(RAW / f"segment-{i:02d}-stationary.json", details)
        steps = 0
        if updated is None:
            pulses = [replace(p, phase_offset=p.phase_offset-offsets[p.node]) for p in microwave]
            if setting is not None and (high-low)*plan["per_step_with_dispatch_seconds"]/DT*1.15 > ACTIVE-(time.monotonic()-t0)-10:
                stop = low
                break  # do not start a fallback that cannot plausibly fit; preserve last checkpoint
            result = split.evolve(SegmentContext(low, high, flux, pulses, []), DT, embedding=W)
            W, steps = result["final_states"], result["steps"]
        else:
            W = updated
        defect = float(np.linalg.norm(W.conj().T@W-np.eye(16), 2))
        M, _, _ = current_map(high)
        leakage = map_metrics(M, np.eye(16))
        row = dict(interval=i, start_ns=low, end_ns=high, elapsed_seconds=time.monotonic()-t0,
                   method=details["status"] if details else "DRIVEN_OR_RAMP_SPLIT", split_steps=steps,
                   isometry_defect=defect, average_leakage=leakage["average_final_leakage"], worst_leakage=leakage["worst_final_leakage"])
        if high == FIRST_CNOT_END:
            row["first_CNOT_prefix_metrics"] = map_metrics(M, first_target)
        # Compact checkpoints plus the full, unprojected state at each completed boundary.
        path = RAW / f"boundary-{i:02d}.npz"
        save_array(path, high, target if high == c["end_ns"] else first_target if high == FIRST_CNOT_END else np.eye(16))
        row["state_checkpoint"] = dict(path=relative(path), sha256=sha(path))
        save(RAW / f"boundary-{i:02d}.json", row)
        progress.append(row)
        need(np.isfinite(W).all() and defect <= ISO_LIMIT, "working isometry guard failed")
        if high == stop:
            break
    high = progress[-1]["end_ns"] if progress else c["start_ns"]
    full = high == c["end_ns"]
    out = dict(status=("FULL_MOTIF_DIAGNOSTIC_COMPLETE" if full else "PREFIX_ONLY"), endpoint_ns=high,
               elapsed_seconds=time.monotonic()-t0, peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               maximum_boundary_isometry_defect=max((r["isometry_defect"] for r in progress), default=None),
               progress=progress, no_time_basis_EM_margins=True, logical_risk="NOT EVALUATED")
    if full:
        path = RAW / "endpoint.npz"
        save_array(path, high, target)
        M, _, _ = current_map(high)
        h12_metrics = map_metrics(M, target)
        out.update(h12=h12_metrics, endpoint=dict(path=relative(path), sha256=sha(path)), archived_h2={})
        for key, source in reg["h2_endpoint_paths"].items():
            cycle = load(ROOT / source)["best"]["cycles"][0]
            B = np.array(cycle["map"]["real"]) + 1j*np.array(cycle["map"]["imag"])
            baseline = map_metrics(B, target)
            need(abs(cycle["metrics"]["average_target_overlap"] - baseline["average_target_overlap"]) < 1e-12,
                 "archive target/reference mismatch")
            out["archived_h2"][key] = dict(path=source, metrics=baseline,
                h12_minus_h2={k: v-baseline[k] for k, v in h12_metrics.items() if isinstance(v, float)},
                endpoint_map_difference=map_difference(B, M))
    save(RAW / "outcome.json", out)


def supervise():
    """One supervisor owns one attempt; the watchdog kills an overrunning worker."""
    start = time.monotonic()
    reg = load(REG)
    RAW.mkdir(parents=True, exist_ok=False)
    verified(reg, snapshot=True)
    save(RAW / "attempt.json", dict(registration_sha256=sha(REG), at_utc=stamp(), pid=os.getpid()))
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    env = {**os.environ, **{k: "1" for k in THREAD_KEYS}, "PYTHONDONTWRITEBYTECODE": "1"}
    command = [sys.executable, str(SCRIPT)]
    remaining = METADATA - reg["registration_seconds"] - (time.monotonic()-start) - .5
    try:
        completed = subprocess.run(command+["benchmark"], env=env, capture_output=True, text=True, timeout=remaining, check=True)
        plan = json.loads(completed.stdout)
        plan["metadata_seconds_including_registration"] = reg["registration_seconds"] + time.monotonic()-start
        save(RAW / "admission.json", plan)
        if plan["admitted_scope"] == "none":
            save(RAW / "execution.json", dict(status="NO_DYNAMIC_ADMISSION", at_utc=stamp()))
            return
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as error:
        save(RAW / "execution.json", dict(status="METADATA_PREFLIGHT_FAILED", error=str(error), at_utc=stamp()))
        return
    t = time.monotonic()
    with (RAW / "worker.log").open("xb") as stream:
        try:
            completed = subprocess.run(command+["worker"], env=env, stdout=stream, stderr=subprocess.STDOUT, timeout=ACTIVE-2)
            status = "WORKER_COMPLETED" if completed.returncode == 0 else "WORKER_FAILED"
            rc = completed.returncode
        except subprocess.TimeoutExpired:
            status, rc = "TIME_LIMIT", None
    save(RAW / "execution.json", dict(status=status, returncode=rc, active_wall_seconds=time.monotonic()-t, at_utc=stamp()))


def launch():
    reg = load(REG)
    verified(reg)
    need(not RAW.exists(), "the sole attempt has already been used")
    process = subprocess.Popen([sys.executable, str(SCRIPT), "supervise"], start_new_session=True,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"One registered attempt queued: supervisor PID {process.pid}, {relative(RAW)}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("register", "launch", "supervise", "benchmark", "worker"))
    mode = parser.parse_args().mode
    if mode == "register":
        register()
    elif mode == "launch":
        launch()
    elif mode == "supervise":
        supervise()
    elif mode == "benchmark":
        print(json.dumps(benchmark(load(REG))))
    else:
        try:
            worker(load(REG))
        except Exception:
            traceback.print_exc()
            sys.exit(1)
