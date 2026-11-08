"""Bounded source capture for the E4 successor; downloads are never executed."""

from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess
import time
from urllib.request import Request, urlopen

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"external/evidence/e4_adaptive"


class Text(HTMLParser):
    def __init__(self): super().__init__(); self.parts=[]; self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style"): self.skip+=1
        if tag in ("p","h1","h2","h3","h4","tr","li","section"): self.parts.append("\n")
    def handle_endtag(self,tag):
        if tag in ("script","style"): self.skip=max(0,self.skip-1)
    def handle_data(self,data):
        if not self.skip: self.parts.append(data)


def main():
    started=time.monotonic(); OUT.mkdir(parents=True,exist_ok=True)
    targets={
      "R2_sqdmetal.pdf":"https://arxiv.org/pdf/2511.01220v1",
      "R3_reaction.pdf":"https://academic.oup.com/jom/article-pdf/doi/10.1093/jom/ufac006/43846735/ufac006.pdf",
      "R3_metadata.json":"https://api.openalex.org/works/https://doi.org/10.1093/jom/ufac006",
      "R4_fringing.html":"https://doc.comsol.com/6.3/doc/com.comsol.help.models.acdc.capacitor_fringing_fields/capacitor_fringing_fields.html",
      "R5_surface_loss.html":"https://www.nature.com/articles/s41534-022-00530-6",
      "R6_sesq.pdf":"https://arxiv.org/pdf/2603.28524v1"}
    records=[]
    for name,url in targets.items():
        record=dict(file=name,url=url,retrieved_at=datetime.now(timezone.utc).isoformat())
        try:
            path=OUT/name
            if path.exists(): payload=path.read_bytes()
            else:
                with urlopen(Request(url,headers={"User-Agent":"BB8 academic E4 source review"}),timeout=45) as response:
                    payload=response.read(16_000_001)
                    if len(payload)>16_000_000: raise ValueError("Source exceeds bounded 16 MB download")
                    record["http_status"]=response.status
                if name.endswith(".pdf") and not payload.startswith(b"%PDF"): raise ValueError("Non-PDF access/challenge response")
                path.write_bytes(payload)
            record.update(status="FETCHED",sha256=hashlib.sha256(payload).hexdigest(),bytes=len(payload))
            if name.endswith(".pdf"):
                from pypdf import PdfReader
                pages=PdfReader(path).pages
                (OUT/(name+".txt")).write_text("\n\n".join(f"## PDF page {i+1}\n{p.extract_text()}" for i,p in enumerate(pages)))
                record["pages"]=len(pages)
            elif name.endswith(".html"):
                parser=Text(); parser.feed(payload.decode("utf-8",errors="replace"))
                (OUT/(name+".txt")).write_text("".join(parser.parts))
        except Exception as error: record.update(status="UNAVAILABLE",error=str(error))
        records.append(record)
    repos=[]
    for name,files in {
      "palace":["docs/src/config/model.md","docs/src/examples/spheres.md","docs/src/reference.md",
        "palace/drivers/basesolver.cpp","palace/drivers/electrostaticsolver.cpp","palace/fem/errorindicator.cpp",
        "palace/linalg/errorestimator.cpp","palace/fem/coefficient.hpp","palace/models/postoperator.cpp",
        "palace/models/postoperator.hpp","palace/utils/configfile.cpp","scripts/schema/config-schema.json"],
      "SQDMetal":["SQDMetal/PALACE/Model.py","SQDMetal/PALACE/Utilities/GMSH_Geometry_Builder.py",
        "SQDMetal/PALACE/Utilities/GMSH_Mesh_Builder.py","LICENSE"]}.items():
        directory=ROOT/"external"/name
        repos.append(dict(name=name,url=subprocess.check_output(["git","remote","get-url","origin"],cwd=directory,text=True).strip(),
            commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=directory,text=True).strip(),license="Apache-2.0",
            worktree=subprocess.check_output(["git","status","--short"],cwd=directory,text=True),
            files={file:hashlib.sha256((directory/file).read_bytes()).hexdigest() for file in files if (directory/file).is_file()}))
    output=dict(sources=records,repositories=repos,active_capture_seconds=time.monotonic()-started,
        limits="Public full text only; no authentication, bot challenge bypass, proprietary execution or new solver installation")
    (OUT/"sources.json").write_text(json.dumps(output,indent=2)+"\n")
    print(json.dumps(output,indent=2))


if __name__=="__main__": main()
