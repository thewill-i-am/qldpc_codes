"""Build the editable BB8 lecture and audit its PowerPoint PDF round-trip."""

import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import file_digest
import json
from os.path import relpath
from pathlib import Path
import re
import shutil
import sys
import tempfile
from urllib.parse import quote
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

import pymupdf
from pptx import Presentation
from pptx.util import Pt

from visual import BLUE, GRAY, HERE, NAVY, ROOT, WHITE, Scene, add_scene, rgb, screen_text, svg, text_width
import hardware, noise, qec, results
import q2_update, retuned_defense, teaching

WALKTHROUGH = HERE.parent / "BB8_RESEARCH_WALKTHROUGH"
sys.path.insert(0, str(WALKTHROUGH))
import qa_deck

TITLE = "From Physical Layout to Logical Errors: Modeling Correlated Noise in Superconducting qLDPC Codes"
STEM = "BB8_From_Physical_Layout_to_Logical_Errors_Research_Lecture"
SECTIONS = [
    (7, "01 / Research question"), (20, "02 / The BB8 memory"),
    (26, "03 / Geometry and electrostatics"), (36, "04 / Multilevel control"),
    (40, "05 / From gates to noise"), (49, "06 / Original pulses: comparisons and results"),
    (52, "07 / Research contribution"), (58, "08 / Spacing with original pulses"),
    (65, "09 / Recalibrated pulses and final conclusions"),
]
SUBMISSION = "December 8, 2026"
CUTOFF = 'December 1, 2026'
DIM = (960, 540)
PROVENANCE = {"Conceptual", "Reconstructed", "Pedagogical", "Mixed", "Original"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def normalized(value):
    return " ".join(value.split())


def source_path(ref):
    if ref.startswith(("https://", "http://")):
        return None
    p = (ROOT / ref.split("#", 1)[0]).resolve()
    require(p.is_relative_to(ROOT) and p.is_file(), f"Unresolved evidence source: {ref}")
    return p


def word_count(text):
    return len(re.findall(r"\b[^\W_]+(?:[’'-][^\W_]+)*\b", text))


def collect():
    slides = qec.slides() + hardware.slides() + noise.slides() + results.slides() + q2_update.slides()[:-2] + retuned_defense.slides()
    inserts = teaching.inserts()
    slides = [entry for i,slide in enumerate(slides,1) for entry in ([slide,inserts[i]] if i in inserts else [slide])]
    require(len(slides) == SECTIONS[-1][0], f"Unexpected number of slides: {len(slides)}")
    require(len({item.title for item in slides}) == len(slides), "Duplicate slide title")
    for i, item in enumerate(slides, 1):
        match = re.match(r"[A-Za-z]+", item.caption)
        label = match[0] if match else ""
        require(label in PROVENANCE and item.scene.ops and item.sources, f"Missing provenance on slide {i}")
        require(100 <= word_count(item.notes) <= 220 and item.question and item.answer, f"Incomplete notes on slide {i}")
        paths = {source_path(ref) for ref in item.sources}
        for kind, args in item.scene.ops:
            if kind == "image":
                require(args[-1] in paths, f"Slide {i} contains an uncited raster")
    return slides


def slide_name(i, item):
    return f"{i:02d}-" + re.sub(r"[^a-z0-9]+", "-", item.title.lower()).strip("-") + ".svg"


def note_parts(item):
    return [*item.notes.strip().split("\n\n"), "Professor's question: " + item.question,
            "Suggested answer: " + item.answer, "Figure provenance: " + item.caption,
            "Evidence sources:", *item.sources]


def make_pptx(slides, path):
    pres = Presentation()
    pres.slide_width, pres.slide_height = map(Pt, DIM)
    props = pres.core_properties
    props.author = "William Aguilar Calvo and Dan Fiumara"
    props.title, props.subject = TITLE, "BB8 Research Lecture and Defense · ECSE 6969"
    props.keywords = "qLDPC; CSS; BB8; transmon; correlated noise; leakage; lecture"
    props.created = props.modified = datetime(2026, 11, 30, tzinfo=timezone.utc)
    for i, item in enumerate(slides, 1):
        slide = pres.slides.add_slide(pres.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = rgb(WHITE)
        section = next(name for last, name in SECTIONS if i <= last)
        chrome = Scene()
        chrome.rect(0, 0, 1200, 5, fill=BLUE)
        chrome.line(24, 93, 1176, 93, "#C6D5DE", 1)
        chrome.line(24, 604, 1176, 604, "#C6D5DE", 1)
        add_scene(slide, chrome, 0)
        screen_text(slide, 24, 15, section.upper(), 15, BLUE, True, "left")
        font = min(47 if i == 1 else 42, int(1144/text_width(item.title, 1, True)))
        require(font >= 28, f"Overlong slide title {i}: {item.title}")
        screen_text(slide, 24, 37, item.title, font, NAVY, True, "left")
        add_scene(slide, item.scene)
        caption_size = min(17, int(1138/text_width(item.caption, 1)))
        require(caption_size >= 13, f"Overlong provenance label {i}: {item.caption}")
        screen_text(slide, 24, 613, item.caption, caption_size, GRAY, False, "left")
        screen_text(slide, 24, 646, "BB8 RESEARCH LECTURE / ECSE 6969", 13, GRAY, True, "left")
        screen_text(slide, 1175, 641, f"{i:02d} / {len(slides)}", 17, GRAY, True, "right")
        tf = slide.notes_slide.notes_text_frame
        tf.clear()
        for j, text in enumerate(note_parts(item)):
            p = tf.paragraphs[0] if j == 0 else tf.add_paragraph()
            p.text = text.replace("\n", "\v")
    pres.save(str(path))


def notes_markdown(slides):
    blocks = [f"# Speaker notes — {TITLE}", f"Evidence through {CUTOFF} · ECSE 6969 · {SUBMISSION}",
              "The same narration, defense question and answer are included in the PowerPoint Notes pane."]
    for i, item in enumerate(slides, 1):
        blocks.extend([f"## {i:02d}. {item.title}", item.notes,
                       "**Defense question:** " + item.question, "**Suggested answer:** " + item.answer])
    return "\n\n".join(blocks) + "\n"


def evidence_files(slides, stage, output, renderer):
    source_audit = quote(Path(relpath(HERE / "SOURCE_AUDIT.md", output)).as_posix(), safe="/")
    blocks = ["# BB8 lecture — evidence manifest", f"Evidence cutoff: **{CUTOFF}**.",
              "Each slide lists its figure classification, native-art SVG, and supporting records. "
              f"Use the [source audit]({source_audit}) for the quantitative claim ledger, including "
              "numerators, denominators, uncertainty definitions and the scientific limits."]
    entries = []
    figures = stage / "figures"
    figures.mkdir()
    for i, item in enumerate(slides, 1):
        name = slide_name(i, item)
        (figures / name).write_text(svg(item.scene, item.title, item.caption), encoding="utf-8")
        blocks.extend([f"## {i:02d}. {item.title}", item.caption,
                       f"[Editable figure](figures/{name}) · [Speaking notes](SPEAKER_NOTES.md)"])
        rows = []
        shown = []
        for ref in dict.fromkeys(item.sources):
            path = source_path(ref)
            entry = {"reference": ref}
            if path is not None:
                entry["sha256"] = sha(path)
                target = quote(Path(relpath(path, output)).as_posix(), safe="/")
                if "#" in ref:
                    target += "#" + ref.split("#", 1)[1]
            else:
                target = ref
                entry["status"] = "external citation"
            rows.append(entry)
            shown.append(f"- [`{ref}`](<{target}>)")
        blocks.append("\n".join(shown))
        entries.append({"slide": i, "title": item.title, "provenance": item.caption,
                        "editable_figure": f"figures/{name}", "figure_sha256": sha(figures / name),
                        "sources": rows})
    (stage / "EVIDENCE_MANIFEST.md").write_text("\n\n".join(blocks) + "\n", encoding="utf-8")
    (stage / "SPEAKER_NOTES.md").write_text(notes_markdown(slides), encoding="utf-8")
    with ZipFile(stage / "EDITABLE_FIGURES.zip", "w", compression=ZIP_DEFLATED) as z:
        for figure in sorted(figures.iterdir()):
            z.write(figure, f"figures/{figure.name}")
    package = {"evidence_cutoff": '2026-12-01', "renderer": renderer, "slides": entries,
               "build_sources": {str(p.relative_to(ROOT)): sha(p) for p in
                                 (*sorted(HERE.glob("*.py")), WALKTHROUGH / "qa_deck.py",
                                  WALKTHROUGH / "render_powerpoint.ps1", WALKTHROUGH / "requirements.lock")},
               "outputs": {p.name: sha(p) for p in sorted(stage.iterdir()) if p.is_file()}}
    (stage / "EVIDENCE_MANIFEST.json").write_text(json.dumps(package, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def verify(slides, pptx, pdf, qa, renderer, metrics):
    opened = Presentation(str(pptx))
    require(len(opened.slides) == len(slides), "Unexpected PPTX slide count")
    require((opened.slide_width, opened.slide_height) == tuple(map(Pt, DIM)), "PPTX is not widescreen")
    with ZipFile(pptx) as z:
        require(z.testzip() is None, "Invalid PPTX archive")
    inventory, warnings = [], []
    for i, (slide, item) in enumerate(zip(opened.slides, slides, strict=True), 1):
        actual = [normalized(p.text) for p in slide.notes_slide.notes_text_frame.paragraphs]
        require(actual == [normalized(p) for p in note_parts(item)], f"Notes round-trip mismatch: {i}")
        counts = Counter(shape.shape_type.name for shape in slide.shapes)
        require(counts.get("PICTURE", 0) == sum(kind == "image" for kind, _ in item.scene.ops), f"Unexpected raster on slide {i}")
        inventory.append({"slide": i, "title": item.title, "shapes": dict(counts), "notes_words": word_count(item.notes)})
    if metrics:
        require(len(metrics["slides"]) == len(slides), "PowerPoint bounds count mismatch")
        for slide in metrics["slides"]:
            for box in slide["text"]:
                x0, y0, x1, y1 = box["bounds"]
                if x0 < -1 or y0 < -1 or x1 > DIM[0] + 1 or y1 > DIM[1] + 1:
                    warnings.append(f'Outside slide {slide["id"]}: {box["name"]} {box["bounds"]}')
    previews = []
    with pymupdf.open(pdf) as doc:
        require(len(doc) == len(slides), "PDF page count mismatch")
        for i, (page, item) in enumerate(zip(doc, slides, strict=True), 1):
            require((page.rect.width, page.rect.height) == DIM, f"PDF page {i} not widescreen")
            data = normalized(page.get_text())
            require(normalized(item.title) in data and f"{i:02d} / {len(slides)}" in data, f"PDF title or page number missing on {i}")
            require("\ufffd" not in data, f"Replacement character on slide {i}")
            out = qa / f"slide-{i:02d}.png"
            page.get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5), alpha=False).save(out)
            previews.append(out)
    qa_deck.make_sheets(previews, qa)
    report = {"renderer": renderer, "dimensions_pt": DIM, "pages": inventory, "warnings": warnings}
    (qa / "qa.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for warning in warnings:
        print(warning)
    require(not warnings, "PowerPoint reported out-of-bounds text")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--renderer", choices=("powerpoint", "libreoffice", "auto"), default="powerpoint")
    parser.add_argument("--output-dir", type=Path, default=HERE / "teaching-defense")
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    slides = collect()
    for i, item in enumerate(slides, 1):
        ET.fromstring(svg(item.scene, item.title, item.caption))
    if args.validate_only:
        print(f"Validated {len(slides)} scene sources, notes and SVGs")
        return 0
    output = args.output_dir.resolve()
    qa = output / "results" / "qa"
    qa.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="bb8-lecture-", dir="/tmp/opencode") as tmp:
        stage = Path(tmp)
        pptx, pdf = stage / (STEM + ".pptx"), stage / (STEM + ".pdf")
        make_pptx(slides, pptx)
        renderer, metrics = qa_deck.export_pdf(pptx, pdf, qa, args.renderer)
        verify(slides, pptx, pdf, qa, renderer, metrics)
        evidence_files(slides, stage, output, renderer)
        for p in stage.iterdir():
            if p.is_dir():
                shutil.copytree(p, output / p.name, dirs_exist_ok=True)
            else:
                shutil.copy2(p, output / p.name)
    print(f"Built and verified {len(slides)} slides with {renderer}: {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
