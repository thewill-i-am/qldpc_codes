"""Register, run once and publish the bounded archived-h12 recalibration."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time


SCRIPT = Path(__file__).resolve()
ROOT = SCRIPT.parents[1]
DOC = ROOT / "docs/experiments/BB8_2026-11-24_leakage-transport/calibration"
PRE = ROOT / "docs/experiments/BB8_2026-11-24_pre-em-campaign/em_sensitivity"
FIXED = PRE / "driven_preflight.json"
FOLLOW = PRE / "h12_full_h_followup/registration.json"
REG = DOC / "registration.json"
RAW = ROOT / "results/bb8_recalibration_h12/attempt-01"
THREADS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS", "NUMEXPR_NUM_THREADS")
MEMORY = 4*1024**3
TIME = 1500
MODULES = ("__init__", "hamiltonian", "dynamics", "pulse_calibration", "validated_propagation",
           "fused_charge_propagation", "stationary_propagation", "bb8_recalibration")


def load(path):
    return json.loads(path.read_bytes())


def save(path, row):
    text = json.dumps(row, indent=2, allow_nan=False)
    with path.open("x") as f:
        f.write(text+"\n")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rel(path):
    return path.relative_to(ROOT).as_posix()


def stamp():
    return datetime.now(timezone.utc).isoformat()


def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def register():
    t0 = time.monotonic()
    sys.path.insert(0, str(ROOT / "src"))
    from qldpc_study.bb8_recalibration import FAMILY, PLAN

    prior, baseline = load(FOLLOW), load(FIXED)
    inputs = [FIXED, ROOT/prior["h12_result"], ROOT/prior["h2_canonical"], ROOT/baseline["control_source"]]
    require(all(sha(p) == prior["hashes"][rel(p)] for p in inputs), "archive input digest mismatch")
    require(baseline["input_sha256"][prior["h12_result"]] == sha(inputs[1]) and
            prior["controls"]["microwave"][0] == baseline["pulse"] and
            prior["terminal_order"] == ["X0", "D4", "X1", "D5"] and prior["CJ_F"] == prior["idle_flux_Phi0"] == 0,
            "archive layout or first-pulse comparator mismatch")
    modules = [ROOT / "src/qldpc_study" / f"{m}.py" for m in MODULES]
    require(all(sha(m) == prior["hashes"][rel(m)] for m in modules[:-1]), "historical numerical kernel changed")
    files = [*inputs, FOLLOW, SCRIPT, *modules]
    metadata = dict(status="REGISTERED_BEFORE_DYNAMICS", at_utc=stamp(), family=FAMILY,
        python=sys.executable, attempt=rel(RAW), policy=PLAN,
        caps=dict(address_space_bytes=MEMORY, total_actual_wall_seconds=TIME, threads=1, heavy_workers=1),
        archives=dict(fixed_80ns=rel(FIXED), fixed_prefix_registration=rel(FOLLOW),
            h12=prior["h12_result"], nominal_C=prior["h2_canonical"],
            baseline_arm="h12_p3_L5_dt0.025", matrix_path="matrix.C_F"),
        fit_policy="All six pairs, all 16 idle dressed inputs. Carrier midpoint anchor about a frozen L5 h12 full-arm ground-spectator dressed f01 per node. Then one-factor amplitude then DRAG; leakage-eligible optimum with minimum overlap gain for later coordinates. Never replay fixed 80 ns, no arm-specific refit. Freeze each winner before holdouts; stop on first failed microwave or CZ.",
        metric_policy="Unprojected propagation, unrenormalized idle-dressed computational maps. Score native one-body reference with no fitted microwave Zs or removal of conditional phases. Also report archived common reference, gauge differences, and phase-qualified spectator contrasts. Fixed preflight supports common-reference metrics only, not a baseline map distance.",
        cz_policy="First, full-H standalone archived flux diagnostic; bounded hold-only changes permitted on healthy population/return with unresolved conditional CZ phase. Only on a healthy selected endpoint, fit two active local output phases from circular averages, no spectator phase fit; freeze and independently validate with no reselection. High leakage or bad basis return veto both knobs. Existing non-CZ frame events and final output phases are retained; timing moves subsequent events without changing other durations.",
        budget_policy="Single write-once attempt. Fixed external deadline with 10 s overhead headroom. Reserve max(180 s, measured forecast for the three held-out MW runs) before every MW candidate; no use of reserve for extra candidates. Check every split fallback. Full motif only after all local checks and measured L9 forecast: 1.5 x (720 ns driven/ramp cost + 150 s stationary allowance), plus deadline guard. Same controls for any pair replay and separately check remaining time. No whole-motif L/time admission from a single point.",
        source_hashes={rel(p):sha(p) for p in files}, modules=[rel(p) for p in modules])
    metadata["registration_wall_seconds"] = time.monotonic()-t0
    DOC.mkdir(parents=True, exist_ok=True)
    save(REG, metadata)


def verify(reg):
    for key, digest in reg["source_hashes"].items():
        require(sha(ROOT/key) == digest, f"registered file changed: {key}")


def worker(deadline):
    require(resource.getrlimit(resource.RLIMIT_AS) == (MEMORY,MEMORY), "4 GiB cap missing")
    require(all(os.environ.get(k) == "1" for k in THREADS), "thread limit missing")
    reg = load(REG)
    verify(reg)
    sys.path.insert(0,str(RAW / "frozen"))
    for m in reg["modules"]:
        require(sha(RAW/"frozen/qldpc_study"/Path(m).name) == reg["source_hashes"][m], "snapshot changed")
    import numpy as np
    import scipy
    from qldpc_study.bb8_recalibration import ArchiveCalibration, FAMILY, PLAN
    from qldpc_study.hamiltonian import TransmonSystem

    require(json.dumps(PLAN,sort_keys=True)==json.dumps(reg["policy"],sort_keys=True) and FAMILY==reg["family"], "unregistered policy")
    t0 = time.monotonic()
    prior, baseline = load(FOLLOW),load(FIXED)
    C = load(ROOT / prior["h12_result"])["matrix"]["C_F"]
    nominal = TransmonSystem(load(ROOT / prior["h2_canonical"])["C_F"],prior["EJ_GHz"],5,PLAN["charge_cutoff"])
    n01 = [float(m.charge[0,1]) for m in nominal.modes]
    require(abs(n01[1]-baseline["physical_charge_drive_normalizer_n01"]) < 1e-12, "80 ns charge units mismatch")
    save(RAW/"worker.json",dict(at_utc=stamp(),pid=os.getpid(),numpy=np.__version__,scipy=scipy.__version__,
        address_space_bytes=resource.getrlimit(resource.RLIMIT_AS),thread_env={k:os.environ[k] for k in THREADS},
        h2_n01=n01))

    def emit(tag, row, arrays=None):
        if arrays is not None:
            path = RAW/f"{tag}.npz"
            with path.open("xb") as f:
                np.savez_compressed(f, **arrays)
            row = dict(**row, arrays=dict(path=rel(path), sha256=sha(path), keys=list(arrays)))
        save(RAW/f"{tag}.json",row)

    calibration = ArchiveCalibration(C,prior["EJ_GHz"],prior["controls"],
        baseline["common_output_frame_frequency_GHz"],n01,prior["numerics"]["constant_H"],emit,
        lambda: deadline-time.monotonic())
    result = calibration.run()
    archive = baseline["arms"][reg["archives"]["baseline_arm"]]
    result["fixed_baseline"] = dict(source=rel(FIXED), sha256=sha(FIXED), archive=archive, new_propagations=0)
    selected = result["selected_microwave"].get("D4_Ry90")
    if selected:
        a,b = archive["metrics"],selected["primary_metrics"]["common"]
        result["D4_Ry90_common_reference_delta_vs_fixed"] = {k:b[k]-v for k,v in a.items() if isinstance(v,float)}
    result.update(wall_seconds=time.monotonic()-t0,peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save(RAW/"outcome.json",result)


def run():
    t0 = time.monotonic()
    reg = load(REG)
    verify(reg)
    RAW.mkdir(parents=True, exist_ok=False)
    pkg = RAW / "frozen/qldpc_study"
    pkg.mkdir(parents=True)
    for m in reg["modules"]:
        blob = (ROOT/m).read_bytes()
        require(hashlib.sha256(blob).hexdigest() == reg["source_hashes"][m], "source changed during snapshot")
        with (pkg/Path(m).name).open("xb") as f:
            f.write(blob)
    deadline = t0+TIME-reg["registration_wall_seconds"]-10
    save(RAW/"attempt.json",dict(at_utc=stamp(),registration_sha256=sha(REG)))
    env = {**os.environ, **dict.fromkeys(THREADS,"1"), "PYTHONDONTWRITEBYTECODE":"1"}
    with (RAW/"worker.log").open("xb") as f:
        try:
            result = subprocess.run([sys.executable,str(SCRIPT),"worker",str(deadline)], stdout=f,
                stderr=subprocess.STDOUT, env=env, timeout=max(.01,deadline-time.monotonic()),
                preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_AS,(MEMORY,MEMORY)))
            status = "COMPLETED" if result.returncode == 0 else "FAILED"
        except subprocess.TimeoutExpired:
            status = "TIMEOUT"
    save(RAW/"execution.json",dict(at_utc=stamp(),status=status,
         wall_seconds_including_registration=time.monotonic()-t0+reg["registration_wall_seconds"]))


def publish():
    """Copy compact results and selected-control/trial receipts; no evolution."""
    reg, attempt, execution = load(REG), load(RAW/"attempt.json"), load(RAW/"execution.json")
    require(sha(REG)==attempt["registration_sha256"], "attempt registration mismatch")
    excluded = {"worker.json", "execution.json", "outcome.json", "attempt.json"}
    trials = {}
    for p in sorted(RAW.glob("*.json")):
        if p.name in excluded:
            continue
        row = load(p)
        if "arrays" in row:
            require(sha(ROOT/row["arrays"]["path"]) == row["arrays"]["sha256"], "raw arrays mismatch")
        trials[p.stem] = row
    save(DOC/"result.json",dict(family=reg["family"],attempt=attempt,execution=execution,
        worker=load(RAW/"worker.json") if (RAW/"worker.json").exists() else None,
        outcome=load(RAW/"outcome.json") if (RAW/"outcome.json").exists() else None,
        stage_ledger_sha256={k:sha(RAW/f"{k}.json") for k in trials},
        trial_index={k: {x:v[x] for x in ("levels","dt_ns","seconds","metadata","arrays") if x in v} for k,v in trials.items()}))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("register","launch","run","worker","publish"))
    p.add_argument("deadline",type=float,nargs="?")
    args = p.parse_args()
    if args.mode == "register":
        register()
    elif args.mode == "launch":
        verify(load(REG))
        require(not RAW.exists(), "attempt already used")
        process = subprocess.Popen([sys.executable,str(SCRIPT),"run"],start_new_session=True,
                                   stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        print(f"Supervisor PID {process.pid}; {rel(RAW)}",flush=True)
    elif args.mode == "run":
        run()
    elif args.mode == "worker":
        worker(args.deadline)
    else:
        publish()
