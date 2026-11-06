"""Import only the corrected BB8 software baseline using an explicit allowlist."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess


RUN_ID = "00_2026-09-30-bb8-toric-baseline-correction"
MANIFEST_SHA256 = "f34a29a245f0443d6e660e12a584384cde728925900ad7f43f7be857305847ec"
RECORDS = (
    "analysis_plan.json", "metadata.json", "note.md", "checks.csv", "metrics.csv",
    "confirmation.json", "sampling-metrics.csv", "environment.txt", "commands.log",
    "rebuild-comparison.txt", "validation.log", "schedule-audit.json",
)
SOURCES = (
    "qualify_bb8_toric_schedule.py", "run_phase0_confirmation.py", "audit_phase0_schedule.py",
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def collect(source):
    run = source / "results" / RUN_ID
    manifest_bytes = (run / "qualification/manifest.json").read_bytes()
    if sha(manifest_bytes) != MANIFEST_SHA256:
        raise ValueError("Reference manifest differs from the audited baseline")
    manifest = json.loads(manifest_bytes)
    metadata = json.loads((run / "metadata.json").read_text())
    files = {"qualification/manifest.json": manifest_bytes}
    for name, expected in manifest["artifacts"].items():
        if Path(name).name != name:
            raise ValueError(f"Unsafe artifact name: {name}")
        data = (run / "qualification" / name).read_bytes()
        if sha(data) != expected:
            raise ValueError(f"Reference artifact hash mismatch: {name}")
        if sha((run / "independent-rebuild/qualification" / name).read_bytes()) != expected:
            raise ValueError(f"Reference retained rebuild mismatch: {name}")
        files[f"qualification/{name}"] = data
    for name in RECORDS:
        files[f"record/{name}"] = (run / name).read_bytes()
    for name in SOURCES:
        data = (source / "scripts" / name).read_bytes()
        if sha(data) != metadata["source_hashes"][f"scripts/{name}"]:
            raise ValueError(f"Historical baseline source changed: {name}")
        files[f"source/{name}"] = data
    return files, metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("--output", type=Path, default=Path("reference/bb8-baseline"))
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(f"Refusing to overwrite reference snapshot: {args.output}")
    source = args.source_root.resolve()
    files, metadata = collect(source)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source, text=True).strip()
    for name, data in files.items():
        target = args.output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(data)
    provenance = dict(
        scope="Corrected BB8 software baseline only; no geometry, EM, dynamics or repair runs imported",
        source_root=str(source), source_run_id=RUN_ID,
        historical_source_commit=metadata["source_commit"], inspected_source_head=head,
        historical_source_worktree=metadata["source_worktree"],
        qualification_manifest_sha256=MANIFEST_SHA256,
        files={name: sha(data) for name, data in sorted(files.items())},
        exclusions=["all other runs", "geometry", "EM", "dynamics", "repair", "papers",
                    "historical validator whose current hash differs"],
        note="hardware-stack.json is preserved only as a historical baseline scope disclaimer, not adopted physical modeling",
    )
    (args.output / "PROVENANCE.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(dict(output=str(args.output), imported_files=len(files),
                          source_run_id=RUN_ID, status="PASS"), indent=2))


if __name__ == "__main__":
    main()
