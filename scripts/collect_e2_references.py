"""Bounded public-reference capture for E2 (no credentials, no remote code execution)."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "external/evidence"
DATA = ROOT / "data"
REV = "0e25705f54c343fb96571ff15b6fd8375ca899aa"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fetch(url, name, limit=16_000_000):
    path = OUT / name
    if path.exists():
        return path.read_bytes()
    with urlopen(Request(url, headers={"User-Agent": "BB8-academic-E2/1.0"}), timeout=90) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"Bounded download exceeded {limit}: {url}")
    path.write_bytes(data)
    return data


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    DATA.mkdir(exist_ok=True)
    repos = []
    for name, license_file in [("SQDMetal", "LICENSE"), ("SQuADDS", "LICENSE"),
                               ("HAL", "LICENSE"), ("QDesignOptimizer", "LICENSE.txt"),
                               ("palace", "LICENSE")]:
        repo = ROOT / "external" / name
        git = lambda *args: subprocess.check_output(["git", *args], cwd=repo, text=True).strip()
        repos.append(dict(name=name, url=git("remote", "get-url", "origin"), commit=git("rev-parse", "HEAD"),
                          inspected_at=datetime.now(timezone.utc).isoformat(), status=git("status", "--short"),
                          license_file=license_file, license_sha256=sha((repo / license_file).read_bytes())))
    # Convert notebook source cells only, preserving cell indices and source paths for review.
    notebook_paths = list((ROOT / "external/SQDMetal/doc-sphinx/source/examples").glob("*.ipynb"))
    notebook_paths += [ROOT / "external/SQuADDS/tutorials" / name for name in (
        "Tutorial-1_Getting_Started_with_SQuADDS.ipynb", "Tutorial-7_Simulate_designs_with_palace.ipynb")]
    for path in notebook_paths:
        if path.exists():
            cells = json.loads(path.read_text())["cells"]
            text = "\n\n".join(f"## Cell {i} ({cell['cell_type']})\n{''.join(cell['source'])}"
                                  for i, cell in enumerate(cells))
            (OUT / (path.stem + ".txt")).write_text(text, encoding="utf-8")
    api_url = "https://huggingface.co/api/datasets/SQuADDS/SQuADDS_DB"
    metadata_bytes = fetch(api_url, "dataset_metadata.json")
    metadata = json.loads(metadata_bytes)
    if metadata["sha"] != REV:
        raise ValueError("Dataset revision moved; review the selection before proceeding")
    selected_config = "qubit-TransmonCross-cap_matrix"
    row_url = ("https://datasets-server.huggingface.co/rows?dataset=SQuADDS%2FSQuADDS_DB"
               f"&config={selected_config}&split=train&offset=0&length=5")
    rows_bytes = fetch(row_url, "squadds_rows_0_4.json", 300_000)
    rows = json.loads(rows_bytes)
    # Cross-check against the revision-pinned raw JSON prefix, without downloading the full dataset.
    raw_url = f"https://huggingface.co/datasets/SQuADDS/SQuADDS_DB/resolve/{REV}/{selected_config}.json"
    with urlopen(Request(raw_url, headers={"Range": "bytes=0-65535"}), timeout=90) as response:
        prefix = response.read(65536)
        etag = response.headers.get("ETag")
        content_range = response.headers.get("Content-Range")
    (OUT / "qubit_raw_prefix.bin").write_bytes(prefix)
    decoder = json.JSONDecoder()
    text = prefix.decode("utf-8")
    pos = text.index("[") + 1
    original = []
    for _ in range(5):
        while text[pos] in " \r\n\t,":
            pos += 1
        item, pos = decoder.raw_decode(text, pos)
        original.append(item)
    (OUT / "pinned_original_rows.json").write_text(json.dumps(original, indent=2) + "\n")
    devices = []
    api_differences = []
    for index, row in enumerate(original):
        # Dataset-server may insert nullable schema keys; compare original fields recursively.
        def subset(a, b):
            return all(k in b and subset(v, b[k]) for k, v in a.items()) if isinstance(a, dict) else a == b
        def differences(a, b, path=""):
            if isinstance(a, dict):
                return [d for k, v in a.items() for d in differences(v, b.get(k), path + "/" + k)]
            return [] if a == b else [dict(path=path, pinned_raw=a, rows_api=b)]
        api_differences.append(dict(row_index=index, differences=differences(row, rows["rows"][index]["row"])))
        devices.append(dict(id=f"SQuADDS:{selected_config}:train:{index}", row_index=index,
                            original_record=row, original_record_sha256=sha(json.dumps(row, sort_keys=True).encode()),
                            evidence_class="original_simulated_record", measured_validation="not established for this row",
                            missing=["substrate thickness/material", "metal thickness/material", "full 3D boundaries",
                                     "raw signed Maxwell matrix", "row-specific measured device link"],
                            note="Original simulator label retained; capacitance values are positive processed entries, not a full signed matrix"))
    measured_url = f"https://huggingface.co/datasets/SQuADDS/SQuADDS_DB/resolve/{REV}/measured_device_database.json"
    measured_bytes = fetch(measured_url, "measured_device_database.json", 500_000)
    dataset = dict(url=api_url, revision=REV, license=metadata["cardData"]["license"],
                   configs=metadata["cardData"]["configs"], selected_config=selected_config,
                   selection="Rows 0–4 of the explicit TransmonCross capacitance subset: bounded geometry-size candidates, not a quality ranking",
                   num_rows_total=rows["num_rows_total"], schema=rows["features"], rows_url=row_url,
                   rows_response_sha256=sha(rows_bytes), pinned_raw_url=raw_url, prefix_sha256=sha(prefix),
                   prefix_length=len(prefix), etag=etag, content_range=content_range,
                   raw_record_crosscheck=all(not d["differences"] for d in api_differences),
                   rows_api_differences=api_differences, authoritative_record="revision-pinned raw JSON; API values may be rounded",
                   measured_database_url=measured_url,
                   measured_database_sha256=sha(measured_bytes))
    (DATA / "reference_devices.json").write_text(json.dumps(dict(dataset=dataset, candidates=devices,
        measured_database=json.loads(measured_bytes)), indent=2) + "\n", encoding="utf-8")
    (DATA / "reference_revisions.json").write_text(json.dumps(dict(repositories=repos, dataset=dataset), indent=2) + "\n", encoding="utf-8")
    papers = {
        "dtc_prx.pdf": "https://harvest.aps.org/v2/journals/articles/10.1103/PhysRevX.14.041050/fulltext",
        "multichip_arxiv.pdf": "https://arxiv.org/pdf/2308.09240v2",
        "hal_supplement.pdf": "https://static-content.springer.com/esm/art%3A10.1038%2Fs41534-026-01243-w/MediaObjects/41534_2026_1243_MOESM1_ESM.pdf",
        "direct_xmon.pdf": "https://arxiv.org/pdf/1402.4848v1",
    }
    from pypdf import PdfReader
    downloads = []
    for name, url in papers.items():
        try:
            payload = fetch(url, name)
            pages = PdfReader(OUT / name).pages
            (OUT / (name + ".txt")).write_text("\n\n".join(
                f"## PDF page {i+1}\n{p.extract_text()}" for i, p in enumerate(pages)), encoding="utf-8")
            downloads.append(dict(url=url, file=name, sha256=sha(payload), pages=len(pages), status="FETCHED"))
        except Exception as error:
            downloads.append(dict(url=url, file=name, status="FAILED", error=str(error)))
    (OUT / "downloads.json").write_text(json.dumps(downloads, indent=2) + "\n")
    print(json.dumps(dict(repositories=[(r["name"],r["commit"]) for r in repos],
                          candidates=len(devices), dataset_revision=REV, papers=downloads), indent=2))


if __name__ == "__main__":
    main()
