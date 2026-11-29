"""Shared scene primitives for editable PowerPoint artwork and standalone SVGs."""

from base64 import b64encode
from dataclasses import dataclass
from functools import lru_cache
from html import escape
from math import hypot
from pathlib import Path

from PIL import Image, ImageFont
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.util import Pt


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
NAVY, BLUE, GREEN, PURPLE = "#142C43", "#226C9B", "#13715A", "#664594"
ORANGE, RED, GRAY = "#9F4A13", "#A1323D", "#4D6272"
LIGHT, LINE, WHITE = "#F0F5F8", "#C6D5DE", "#FFFFFF"
SCALE = 0.8
WIDTH, HEIGHT = 1200, 500
FIGURE_Y = 101
FONT = "DejaVu Sans"


@dataclass
class Slide:
    title: str
    scene: "Scene"
    caption: str
    notes: str
    question: str
    answer: str
    sources: list[str]


class Scene:
    def __init__(self):
        self.ops = []

    def text(self, x, y, text, size=24, color=NAVY, bold=False, align="left"):
        self.ops.append(("text", (x, y, str(text), size, color, bold, align)))

    def rect(self, x, y, w, h, fill=WHITE, stroke=None, width=1):
        self.ops.append(("rect", (x, y, w, h, fill, stroke, width)))

    def line(self, x1, y1, x2, y2, color=GRAY, width=2, dash=False):
        self.ops.append(("line", (x1, y1, x2, y2, color, width, dash)))

    def circle(self, x, y, r, fill=WHITE, stroke=None, width=1):
        self.ops.append(("circle", (x, y, r, fill, stroke, width)))

    def arrow(self, x1, y1, x2, y2, color=GRAY, width=2, dash=False):
        length = hypot(x2-x1, y2-y1)
        if length == 0:
            raise ValueError("zero-length arrow")
        ux, uy = (x2-x1)/length, (y2-y1)/length
        head = min(length*.45, 7+width*1.7)
        a, b = x2-ux*head, y2-uy*head
        wing = head*.46
        self.line(x1, y1, a, b, color, width, dash)
        self.poly([(x2, y2), (a-uy*wing, b+ux*wing), (a+uy*wing, b-ux*wing)], color, None)

    def poly(self, points, fill=None, stroke=NAVY, width=2, dash=False):
        self.ops.append(("poly", (tuple(points), fill, stroke, width, dash)))

    def image(self, x, y, w, h, path):
        path = Path(path).resolve()
        with Image.open(path) as im:
            iw, ih = im.size
        scale = min(w/iw, h/ih)
        self.ops.append(("image", (x+(w-iw*scale)/2, y+(h-ih*scale)/2, iw*scale, ih*scale, path)))


def rgb(color):
    return RGBColor.from_string(color.lstrip("#").upper())


def _style(shape, fill, stroke, width, dash=False):
    if fill:
        shape.fill.solid()
        shape.fill.fore_color.rgb = rgb(fill)
    else:
        shape.fill.background()
    if stroke:
        shape.line.color.rgb = rgb(stroke)
        shape.line.width = Pt(width*SCALE)
        if dash:
            shape.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    else:
        shape.line.fill.background()


@lru_cache(maxsize=2)
def _font(bold):
    return ImageFont.truetype("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", 100)


def text_width(value, size, bold=False):
    return max((_font(bold).getlength(row)*size/100 for row in value.split("\n")), default=0)


def screen_text(slide, x, y, value, size, color, bold, align):
    width = text_width(value, size, bold) * 1.055 + 5
    anchor = {"left": 0, "center": .5, "right": 1}[align]
    lines = value.split("\n")
    box = slide.shapes.add_textbox(Pt((x-width*anchor)*SCALE), Pt(y*SCALE), Pt(width*SCALE),
                                   Pt((len(lines)*1.17+.20)*size*SCALE))
    box.name = "Label · " + lines[0][:85]
    tf = box.text_frame
    tf.word_wrap = False
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}[align]
        p.line_spacing = Pt(1.17*size*SCALE)
        p.space_after = p.space_before = Pt(0)
        run = p.add_run()
        run.text = line
        run.font.name = FONT
        run.font.size = Pt(size*SCALE)
        run.font.bold = bold
        run.font.color.rgb = rgb(color)
    return box


def add_scene(slide, scene, top=FIGURE_Y):
    def pt(v):
        return Pt(v*SCALE)

    def yy(v):
        return pt(top+v)

    for kind, args in scene.ops:
        if kind == "text":
            x, y, *rest = args
            screen_text(slide, x, y+top, *rest)
        elif kind == "line":
            x1, y1, x2, y2, stroke, width, dash = args
            line = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, pt(x1), yy(y1), pt(x2), yy(y2))
            line.line.color.rgb = rgb(stroke)
            line.line.width = pt(width)
            if dash:
                line.line.dash_style = MSO_LINE_DASH_STYLE.DASH
        elif kind == "rect":
            x, y, w, h, fill, stroke, width = args
            _style(slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, pt(x), yy(y), pt(w), pt(h)), fill, stroke, width)
        elif kind == "circle":
            x, y, r, fill, stroke, width = args
            _style(slide.shapes.add_shape(MSO_SHAPE.OVAL, pt(x-r), yy(y-r), pt(2*r), pt(2*r)), fill, stroke, width)
        elif kind == "poly":
            points, fill, stroke, width, dash = args
            vertices = [(round(x*100), round((y+top)*100)) for x, y in points]
            builder = slide.shapes.build_freeform(*vertices[0], scale=pt(1)/100)
            builder.add_line_segments(vertices[1:], close=fill is not None or vertices[0] == vertices[-1])
            _style(builder.convert_to_shape(), fill, stroke, width, dash)
        elif kind == "image":
            x, y, w, h, path = args
            slide.shapes.add_picture(str(path), pt(x), yy(y), pt(w), pt(h)).name = path.name
        else:
            raise ValueError(kind)


def svg(scene, title, caption):
    def num(x):
        return f"{x:.3f}".rstrip("0").rstrip(".")

    def style(fill, stroke, width, dash=False):
        dashed = f' stroke-dasharray="{num(max(4, width*3))} {num(max(3, width*2))}"' if dash else ""
        return f'fill="{fill or "none"}" stroke="{stroke or "none"}" stroke-width="{num(width)}"{dashed}'

    items = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="500" viewBox="0 0 1200 500" role="img">',
             f'<title>{escape(title)}</title>', f'<desc>{escape(caption)}</desc>',
             '<rect width="1200" height="500" fill="#FFFFFF"/>']
    for kind, args in scene.ops:
        if kind == "text":
            x, y, value, size, color, bold, align = args
            anchor = {"left": "start", "center": "middle", "right": "end"}[align]
            weight = "700" if bold else "400"
            runs = "".join(f'<tspan x="{num(x)}" y="{num(y+size*(.94+i*1.17))}">{escape(row)}</tspan>'
                           for i, row in enumerate(value.split("\n")))
            items.append(f'<text font-family="{FONT}, sans-serif" font-size="{num(size)}" font-weight="{weight}" '
                         f'fill="{color}" text-anchor="{anchor}">{runs}</text>')
        elif kind == "line":
            x1, y1, x2, y2, stroke, width, dash = args
            items.append(f'<line x1="{num(x1)}" y1="{num(y1)}" x2="{num(x2)}" y2="{num(y2)}" '
                         f'{style(None, stroke, width, dash)}/>')
        elif kind == "rect":
            x, y, w, h, fill, stroke, width = args
            items.append(f'<rect x="{num(x)}" y="{num(y)}" width="{num(w)}" height="{num(h)}" '
                         f'{style(fill, stroke, width)}/>')
        elif kind == "circle":
            x, y, r, fill, stroke, width = args
            items.append(f'<circle cx="{num(x)}" cy="{num(y)}" r="{num(r)}" {style(fill, stroke, width)}/>')
        elif kind == "poly":
            pts, fill, stroke, width, dash = args
            coords = " ".join(f"{num(x)},{num(y)}" for x, y in pts)
            tag = "polygon" if fill else "polyline"
            items.append(f'<{tag} points="{coords}" {style(fill, stroke, width, dash)}/>')
        elif kind == "image":
            x, y, w, h, path = args
            mime = {".jpg": "jpeg", ".jpeg": "jpeg", ".png": "png"}[path.suffix.lower()]
            data = b64encode(path.read_bytes()).decode("ascii")
            items.append(f'<image x="{num(x)}" y="{num(y)}" width="{num(w)}" height="{num(h)}" '
                         f'href="data:image/{mime};base64,{data}"/>')
    return "\n".join([*items, "</svg>", ""])
