"""Verify the editable PPTX package and the PDF rendered directly from it."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unicodedata

from PIL import Image, ImageDraw
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.util import Pt
import pymupdf


HERE = Path(__file__).resolve().parent
WINDOWS_PS = '/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe'


def inside(inner, outer, tolerance=0.03):
    return all(a >= b - tolerance for a, b in zip(inner[:2], outer[:2])) and all(
        a <= b + tolerance for a, b in zip(inner[2:], outer[2:]))


def close_rect(a, b, tolerance=0.35):
    return len(a) == len(b) and all(abs(x - y) <= tolerance for x, y in zip(a, b))


def intersects(a, b, tolerance=0.15):
    return (min(a[2], b[2]) - max(a[0], b[0]) > tolerance and
            min(a[3], b[3]) - max(a[1], b[1]) > tolerance)


def norm(value):
    return ''.join(c for c in unicodedata.normalize('NFKC', value)
                   if not c.isspace() and unicodedata.category(c) != 'Cf')


def require(test, message):
    if not test:
        raise ValueError(message)


def check_package(pptx, manifest, dimensions):
    """Read back native shapes, speaker notes bodies and original PNG streams."""
    pres = Presentation(pptx)
    w, h = dimensions
    require((pres.slide_width, pres.slide_height) == (Pt(w), Pt(h)), 'wrong PPTX slide dimensions')
    require(len(pres.slides) == len(manifest), 'wrong PPTX slide count')
    for slide, row in zip(pres.slides, manifest):
        sid = row['id']
        require(slide.has_notes_slide, f'slide {sid}: no notes-slide relationship')
        tf = slide.notes_slide.notes_text_frame
        require(tf is not None, f'slide {sid}: no actual notes body placeholder')
        require([p.text for p in tf.paragraphs] == [p.replace('\n', '\v') for p in row['notes']],
                f'slide {sid}: notes did not round-trip to genuine PowerPoint notes')
        native = {}
        pictures = []
        for shape in slide.shapes:
            rect = [shape.left.pt, shape.top.pt, (shape.left + shape.width) / 12700,
                    (shape.top + shape.height) / 12700]
            require(inside(rect, [0, 0, w, h]), f'slide {sid}: {shape.name} outside slide: {rect}')
            if shape.has_text_frame and shape.text_frame.text.strip():
                require(shape.name not in native, f'slide {sid}: duplicate native text name {shape.name}')
                native[shape.name] = (shape.text_frame.text, rect)
            if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                pw, ph = shape.image.size
                require(not any((shape.crop_left, shape.crop_right, shape.crop_top, shape.crop_bottom)),
                        f'slide {sid}: source PNG is cropped')
                require(abs(shape.width.pt - shape.height.pt * pw / ph) < 0.04,
                        f'slide {sid}: source PNG aspect ratio was altered')
                pictures.append((hashlib.sha256(shape.image.blob).hexdigest(), rect))
        expected = row['text']
        require(set(native) == {r['name'] for r in expected}, f'slide {sid}: lost editable text shapes')
        for i, box in enumerate(expected):
            actual, rect = native[box['name']]
            require(norm(actual) == norm(box['text']) and close_rect(rect, box['rect'], 0.03),
                    f'slide {sid}: {box["name"]} failed text/geometry round trip')
            for other in expected[:i]:
                require(not intersects(rect, other['rect']),
                        f'slide {sid}: {box["name"]} overlaps {other["name"]}')
        if 'image' in row:
            img = row['image']
            require(len(pictures) == 1 and pictures[0][0] == img['sha256'] and
                    close_rect(pictures[0][1], img['rect'], 0.03),
                    f'slide {sid}: PNG bytes/placement changed')
            for box in expected:
                require(not intersects(img['rect'], box['rect']), f'slide {sid}: PNG overlaps {box["name"]}')
        else:
            require(not pictures, f'slide {sid}: unexpected raster image')


def run(command, timeout=300):
    try:
        proc = subprocess.run(command, capture_output=True, text=True, errors='replace', timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f'renderer timed out: {command[0]}') from exc
    if proc.returncode:
        raise RuntimeError(f'{command[0]} failed ({proc.returncode}):\n{proc.stdout}{proc.stderr}')
    return proc.stdout.strip()


def export_pdf(pptx, pdf, qa_dir, engine):
    """No PDF reimplementation: render using an installed presentation engine."""
    ps = shutil.which('powershell.exe') or (WINDOWS_PS if Path(WINDOWS_PS).is_file() else None)
    wslpath = shutil.which('wslpath')
    soffice = shutil.which('soffice') or shutil.which('libreoffice')
    if engine in ('auto', 'powerpoint') and ps and wslpath:
        def windows(path):
            return run([wslpath, '-w', str(path)], timeout=15)

        metrics = pptx.parent / 'powerpoint-bounds.json'
        try:
            run([ps, '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
                 '-File', windows(HERE / 'render_powerpoint.ps1'), '-InputPptx', windows(pptx),
                 '-OutputPdf', windows(pdf), '-MetricsJson', windows(metrics)])
            require(pdf.is_file() and metrics.is_file(), 'PowerPoint export did not produce both PDF and bounds')
            result = json.loads(metrics.read_text(encoding='utf-8-sig'))
        except (ValueError, RuntimeError) as exc:
            if engine == 'powerpoint' or not soffice:
                raise
            (qa_dir / 'powerpoint-export-error.txt').write_text(str(exc) + '\n', encoding='utf-8')
            pdf.unlink(missing_ok=True)
        else:
            shutil.move(metrics, qa_dir / metrics.name)
            return result['renderer'], result
    if engine in ('auto', 'libreoffice') and soffice:
        with tempfile.TemporaryDirectory(dir=pptx.parent) as temp:
            run([soffice, f'-env:UserInstallation={Path(temp).as_uri()}', '--headless',
                 '--convert-to', 'pdf:impress_pdf_Export', '--outdir', str(pdf.parent), str(pptx)])
        require(pdf.is_file(), 'LibreOffice produced no PDF')
        return run([soffice, '--version'], timeout=30), None
    raise RuntimeError('No renderer available. Use WSL PowerPoint interop or an isolated LibreOffice in PATH.')


def make_sheets(previews, qa_dir):
    ncols, per_sheet, tw, th, pad = 3, 12, 400, 225, 16
    for start in range(0, len(previews), per_sheet):
        batch = previews[start:start + per_sheet]
        rows = (len(batch) + ncols - 1) // ncols
        page = Image.new('RGB', (ncols * (tw + pad) + pad, rows * (th + 2 * pad) + pad), '#DAE7F3')
        draw = ImageDraw.Draw(page)
        for i, preview in enumerate(batch):
            x = pad + (tw + pad) * (i % ncols)
            y = pad + (th + 2 * pad) * (i // ncols)
            with Image.open(preview) as image:
                frame = image.resize((tw, th), Image.Resampling.LANCZOS)
            page.paste(frame, (x, y))
            draw.text((x, y + th + 3), f'SLIDE {start + i + 1:02}', fill='#14253B')
        page.save(qa_dir / f'contact-{start + 1:02}-{start + len(batch):02}.png')


def pdf_text_lines(page):
    flags = pymupdf.TEXTFLAGS_RAWDICT & ~pymupdf.TEXT_PRESERVE_IMAGES
    return [[c for span in line['spans'] for c in span['chars']]
            for block in page.get_text('rawdict', flags=flags)['blocks']
            for line in block.get('lines', [])]


def pdf_text_for_box(lines, rect):
    # Assign glyphs by baseline origin. PDF ascender/descender font metrics can
    # touch an adjacent box even though the actual glyph and baseline do not.
    x0, y0, x1, y1 = rect
    result = []
    for line in lines:
        glyphs = [c for c in line if x0 - 1.0 <= c['origin'][0] < x1 + 1.0 and
                  y0 <= c['origin'][1] < y1]
        if glyphs:
            result.append(''.join(c['c'] for c in glyphs))
    return '\n'.join(result)


def check_and_preview(pdf, manifest, dimensions, metrics, qa_dir):
    w, h = dimensions
    frame = (0, 0, w, h)
    errors, previews, report = [], [], []
    measured = {}
    if metrics:
        require(close_rect([metrics['width'], metrics['height']], [w, h]), 'PowerPoint measured wrong slide size')
        measured = {r['id']: {t['name']: t['bounds'] for t in r['text']} for r in metrics['slides']}
        require(list(measured) == [r['id'] for r in manifest], 'PowerPoint measured wrong slide IDs or order')
    with pymupdf.open(pdf) as doc:
        require(len(doc) == len(manifest), f'PDF contains {len(doc)} pages; expected {len(manifest)}')
        for page, row in zip(doc, manifest):
            sid = row['id']
            require(close_rect(tuple(page.rect), frame), f'PDF slide {sid}: incorrect media box {page.rect}')
            preview = qa_dir / f'slide-{sid:02}.png'
            page.get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5), alpha=False).save(preview)
            previews.append(preview)
            slide_report = {'id': sid, 'layout': row['layout'], 'checked_text_boxes': len(row['text']),
                            'visual_room_fraction': round(row['visual_room_fraction'], 4)}
            pow_text = measured.get(sid, {})
            if metrics and pow_text.keys() != {t['name'] for t in row['text']}:
                errors.append(f'slide {sid}: PowerPoint text shape names differ from manifest')
            pdf_lines = pdf_text_lines(page)
            for box in row['text']:
                label = f'slide {sid}, {box["name"]}'
                if bounds := pow_text.get(box['name']):
                    if not inside(bounds, box['rect'], 1.5) or not inside(bounds, frame):
                        errors.append(f'{label}: PowerPoint bounds {bounds} exceed expected {box["rect"]}')
                    for other in row['text']:
                        if other['name'] != box['name'] and intersects(bounds, other['rect'], 0.75):
                            errors.append(f'{label}: PowerPoint text encroaches on {other["name"]}')
                pdf_text = pdf_text_for_box(pdf_lines, box['rect'])
                if norm(pdf_text) != norm(box['text']):
                    errors.append(f'{label}: PDF text clip gave {pdf_text!r}; expected {box["text"]!r}')
            if img := row.get('image'):
                boxes = [r['bbox'] for r in page.get_image_info()]
                img_box = next((box for box in boxes if close_rect(box, img['rect'], 1.5)), None)
                if img_box is None:
                    errors.append(f'slide {sid}: no PDF image at expected bounds {img["rect"]}; got {boxes}')
                else:
                    slide_report['pdf_image_rect'] = img_box
                    img_w, img_h = img_box[2] - img_box[0], img_box[3] - img_box[1]
                    slide_report['placed_png_fraction'] = round(img_w * img_h / (w * h), 4)
                    slide_report['placed_png_size_pt'] = [round(img_w, 2), round(img_h, 2)]
            report.append(slide_report)
    make_sheets(previews, qa_dir)
    (qa_dir / 'qa.json').write_text(json.dumps({'pages': report, 'errors': errors,
                                              'powerpoint_bounds_checked': bool(metrics)}, indent=2) + '\n',
                                    encoding='utf-8')
    if errors:
        detail = '\n'.join(errors[:20])
        raise ValueError(f'PDF/PowerPoint QA found {len(errors)} issue(s); see {qa_dir / "qa.json"}\n{detail}')
