"""Read-only audit of the archived-h12 calibration receipts; optionally publish a CSV."""

import argparse
import csv
import sys

import numpy as np

from bb8_recalibrate_h12 import DOC, RAW, REG, ROOT, load, require, sha, verify

sys.path.insert(0, str(ROOT / "src"))
from qldpc_study.bb8_recalibration import BITS, FAMILY, waveform
from qldpc_study.dynamics import map_metrics
from qldpc_study.pulse_calibration import CalibrationContext, IQPulse, PlateauFlux


def close(a, b, atol=1e-11):
    np.testing.assert_allclose(a,b,rtol=0,atol=atol)


def audit_waveform(spec, path):
    ctx = CalibrationContext(spec["start_ns"],spec["end_ns"],
        [PlateauFlux(**p) for p in spec["flux_Phi0"]],
        [IQPulse(**p) for p in spec["microwave_charge_coefficient_GHz"]],spec["frame_events_rad"])
    with np.load(path,allow_pickle=False) as dat:
        for key,x in waveform(ctx).items():
            close(dat[key],x)


def audit():
    reg = load(REG)
    verify(reg)
    rep = load(DOC/"result.json")
    require(rep["family"] == FAMILY and sha(REG) == rep["attempt"]["registration_sha256"], "unsealed family")
    require(rep["execution"]["status"] == "COMPLETED" and
            rep["execution"]["wall_seconds_including_registration"] <= reg["caps"]["total_actual_wall_seconds"],
            "execution is incomplete or over budget")
    out = rep["outcome"]
    archived = load(ROOT/reg["archives"]["fixed_prefix_registration"])["controls"]
    origin = archived["start_ns"]
    rows = []
    kept = {}
    for label,digest in rep["stage_ledger_sha256"].items():
        file = RAW/f"{label}.json"
        require(sha(file) == digest,"raw receipt hash changed")
        row = kept[label] = load(file)
        arrays = row.get("arrays")
        if arrays is None:
            continue
        npz = ROOT/arrays["path"]
        require(sha(npz) == arrays["sha256"],"raw numerical artifact changed")
        if "metrics" not in row:
            continue
        ctrl = row["controls"]
        require(ctrl["family"] == FAMILY,"trial used wrong waveform family")
        offset = np.sum([a for _,a in ctrl["frame_events_rad"]], axis=0) if ctrl["frame_events_rad"] else np.zeros(4)
        for sec,f_key in (("native","native_h12_full_idle_dressed_frame_GHz"),("common","archived_frame_GHz")):
            with np.load(npz,allow_pickle=False) as dat:
                diagonal = 2*np.pi*(BITS@np.asarray(out[f_key]))
                M = (np.exp(1j*((ctrl["end_ns"]-origin)*diagonal-BITS@offset))[:,None]*dat["raw_map"]*
                    np.exp(-1j*(ctrl["start_ns"]-origin)*diagonal)[None,:])
                if sec == "native":
                    close(M,dat["native_map"])
                m = map_metrics(M,dat["target"])
            for key in ("average_target_overlap","average_final_leakage","worst_final_leakage"):
                close(m[key],row["metrics"][sec][key])
            for key in ("average_final_leakage","worst_final_leakage"):
                close(m[key],row["metrics"]["native"][key])
        n,c = (row["metrics"][k] for k in ("native","common"))
        p = row["metrics"]["native_phases"]
        metadata = row["metadata"] or {}
        choice = metadata.get("choice",{})
        rows.append(dict(trial=label,arm=row["arm"],levels=row["levels"],dt_ns=row["dt_ns"],
            factor=metadata.get("factor",""),carrier_shift_MHz=choice.get("carrier_shift_MHz",""),
            scale_factor=choice.get("scale_factor",""),drag_delta_ns=choice.get("drag_delta_ns",""),
            cz_hold_delta_ns=metadata.get("hold_delta_ns",""),native_overlap=n["average_target_overlap"],
            archived_frame_overlap=c["average_target_overlap"],average_leakage=n["average_final_leakage"],
            worst_leakage=n["worst_final_leakage"],spectator_spread_rad=p["spectator_conditional_spread_rad"],
            native_phase_free_basis_return=p["phase_free_basis_return"],
            max_isometry_defect=max(i["isometry_defect"] for i in row["intervals"]),seconds=row["seconds"]))
    require(len(rows) <= out["propagation_count"] <= reg["policy"]["max_propagations"],"trial count outside policy")
    for name,pulse in out["selected_microwave"].items():
        spec = kept[pulse["primary"]]["controls"]
        require(spec == pulse["controls"],"recorded waveform and chosen trial differ")
        require(all(kept[c["trial"]]["controls"] == spec for c in pulse["holdouts"]),"holdout retuned controls")
        audit_waveform(spec,ROOT/kept[f"{name}-frozen"]["arrays"]["path"])
    for name,pulse in out["cz"].items():
        spec = kept[pulse["selected"]]["controls"]
        if "validation" in pulse:
            require(kept[pulse["validation"]["trial"]]["controls"] == spec,"CZ validation changed physical flux")
        audit_waveform(spec,ROOT/kept[f"{name}-frozen"]["arrays"]["path"])
    if "motif-no_parasitic" in kept:
        require(kept["motif-full"]["controls"] == kept["motif-no_parasitic"]["controls"],"motif replay fitted different arms")
    require(all(row["carrier_shift_MHz"] == "" or abs(row["carrier_shift_MHz"]) > 1e-10 for row in rows),
            "unexpected rerun of archived fixed-carrier point")
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--publish-trials",action="store_true")
    args = p.parse_args()
    rows = audit()
    if args.publish_trials:
        with (DOC/"trials.csv").open("x",newline="") as stream:
            writer = csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    print(f"Audited {len(rows)} completed propagations and sealed trial receipts")
