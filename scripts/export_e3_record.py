"""Verify and preserve a compact completed E3 record without modifying raw runs."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def export_record(run):
    summary=json.loads((run/"summary.json").read_text())
    registration=json.loads((run/"registration.json").read_text())
    if summary["status"]!="COMPLETE" or summary["g3"]!="PASS":
        raise ValueError("Only passing G3 records may be exported as complete")
    for name,expected in registration["input_source_hashes"].items():
        if sha(ROOT/name)!=expected:
            raise ValueError(f"Registered local input/source changed: {name}")
    for name,expected in summary["artifact_sha256"].items():
        if sha(run/name)!=expected:
            raise ValueError(f"Raw artifact changed: {name}")
    target=ROOT/"docs/experiments"/run.name
    target.mkdir(parents=True,exist_ok=False)

    def preserve(relative, data):
        destination=target/relative
        destination.parent.mkdir(parents=True,exist_ok=True)
        with destination.open("xb") as stream: stream.write(data)

    def save(name,data):
        preserve(name,(json.dumps(data,indent=2)+"\n").encode())

    for name in ("registration.json","metrics.csv"):
        preserve(name,(run/name).read_bytes())
    rows=[]
    for check in summary["checks"]:
        rows.append(dict(scope="campaign",**check))
    case_reports=[]; handoff=[]; memory=[]
    for build in summary["builds"]:
        audit=build["audit"]
        name=f"s{build['spacing_um']}-repeat-{build['repeat']}"
        for check in audit["checks"]:
            rows.append(dict(scope=name,**check))
        for resource_text in build["resources"].values():
            match=re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)",resource_text)
            if match: memory.append(int(match.group(1)))
        case_reports.append(dict(case=name,spacing_um=build["spacing_um"],repeat=build["repeat"],
            status=audit["status"],audit_check_count=len(audit["checks"]),
            planar=audit["planar"],mesh=audit["mesh"],id_map=audit["id_map"],
            canonical_config_sha256=audit["canonical_config_sha256"],terminal_map_sha256=audit["terminal_map_sha256"],
            commands=build["commands"],resources=build["resources"]))
        if build["repeat"]==1:
            directory=ROOT/build["directory"]/"export"
            for filename in ("geometry.json","placement.json","terminals.json","motif/motif.json"):
                preserve(f"s{build['spacing_um']}/{filename}",(directory/filename).read_bytes())
            handoff.append(dict(spacing_um=build["spacing_um"],preferred_for_E4=build["spacing_um"]==100,
                mesh=str((directory/"motif/motif.msh").relative_to(ROOT)),mesh_sha256=sha(directory/"motif/motif.msh"),
                config=str((directory/"motif/motif.json").relative_to(ROOT)),config_sha256=sha(directory/"motif/motif.json"),
                geometry_sha256=audit["planar"]["canonical_geometry_sha256"],id_map=audit["id_map"]))
    with (target/"checks.csv").open("x",newline="",encoding="utf-8") as stream:
        writer=csv.DictWriter(stream,fieldnames=["scope","check_id","status","observed"],lineterminator="\n")
        writer.writeheader()
        writer.writerows({**row,"observed":json.dumps(row["observed"],sort_keys=True)} for row in rows)
    status_counts={status:sum(row["status"]==status for row in rows) for status in ("PASS","FAIL","NOT RUN")}
    report=dict(run_id=run.name,status="COMPLETE",g3="PASS",check_counts=status_counts,
                elapsed_seconds=summary["elapsed_seconds"],peak_subprocess_rss_kib=max(memory),
                raw_run_bytes=sum(path.stat().st_size for path in run.rglob("*") if path.is_file()),
                cases=case_reports,comparisons=summary["comparisons"],
                raw_summary_sha256=sha(run/"summary.json"),raw_inventory=summary["artifact_sha256"],
                em_convergence="NOT RUN",native_gate_validation="NOT RUN",physical_QEC="NOT RUN")
    save("report.json",report)
    save("e4_handoff.json",dict(inputs=handoff,scope="Use as immutable geometry/mesh inputs; new output directories for all E4 studies",
        required_next_checks=["Fixed-geometry charge versus energy diagnostic", "Mesh/order sensitivity", "Separate domain study"],
        inherited_unresolved_findings=["E2 charge-based self C differs from energy-based by approximately 58–59% on coarse mesh",
                                      "E2 useful-exchange estimate approximately 61 MHz exceeded 5–40 MHz design target"],
        prohibition="Do not infer convergence or tune geometry to mask unresolved numerical error"))
    save("EXPORT_MANIFEST.json",dict(source_run=str(run.relative_to(ROOT)),
         source_summary_sha256=sha(run/"summary.json"),
         files={str(path.relative_to(target)):sha(path) for path in sorted(target.rglob("*")) if path.is_file()},
         note="Registration, metrics and nominal-per-spacing exports are byte-preserved; report/checks/handoff are derived. Original run was not modified."))
    print(json.dumps(dict(export=str(target),check_counts=status_counts,
                          peak_rss_MiB=max(memory)/1024,elapsed_seconds=summary["elapsed_seconds"],
                          raw_mesh_pairs_equal=sum(c["raw_mesh_bytes_equal"] for c in summary["comparisons"].values())),indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_directory",type=Path)
    export_record(parser.parse_args().run_directory.resolve())
