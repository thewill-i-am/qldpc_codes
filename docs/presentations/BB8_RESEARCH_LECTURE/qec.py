"""Research question, QEC concepts, and the frozen BB8 memory.

The figures read archived records and draw editable shapes; building the
slides does not build a circuit, sample shots, or run a physical model.
"""

import csv
import hashlib
import json
import re
from collections import Counter
from math import hypot
from pathlib import Path
from textwrap import dedent

from visual import Slide, Scene, ROOT, NAVY, BLUE, GREEN, PURPLE, ORANGE, RED, GRAY, LIGHT, LINE, WHITE
from q2_update import EVIDENCE_DATE, GAPS as Q2_AVAILABLE, INTAKE as Q2_INTAKE


QUAL = "reference/bb8-baseline/qualification/"
CODE = QUAL + "code.json"
CERT = QUAL + "toric-certificate.json"
SCHEDULE = QUAL + "schedule.json"
TIMING = QUAL + "schedule-timing.json"
PRIMARY = QUAL + "primary_circuit.stim"
Z_MEMORY = QUAL + "z_basis_circuit.stim"
X_DEM = QUAL + "primary_dem.stim"
Z_DEM = QUAL + "z_basis_dem.stim"
DECODERS = QUAL + "decoders.json"
NOISE = QUAL + "noise.json"
MANIFEST = QUAL + "manifest.json"
P1 = "docs/experiments/P1_2026-11-06_bb8-baseline-reproduction/"
HISTORICAL = "reference/bb8-baseline/record/sampling-metrics.csv"
PREFLIGHT = "docs/experiments/E9S_2026-11-10_spacing-preflight/preflight.json"
SPACING = "configs/e9_spacing_study.json"
SWEEP = "configs/e8_coupling_sweep.json"
GRID = "docs/experiments/E8A_2026-11-10_fixed-control-coupling/logical_risk_grid.csv"
MATRIX = "data/em/bb8_glass_h2_p3_final.json"
REPORT = "docs/final/BB8_FINAL_2026-11-10/REPORT.md"
PROPOSAL = "docs/experiments/BB8_2026-11-24_bravyi_benchmark_reproduction/proposal/README.md"
COMPLIANCE = "docs/experiments/BB8_2026-11-24_scientific-closure/compliance/README.md"
HARDWARE = "docs/HARDWARE_CONTRACT.md"
CONTRACT = "docs/STUDY_CONTRACT.md"
E7 = "docs/reviews/NAVNIL_E7_2026-11-10/README.md"
E7_WINDOW = "src/qldpc_study/window_context.py"
PART1 = "docs/PART_1_BB8_BASELINE.md"
PART8 = "docs/PART_8_FIXED_CONTROL_COUPLING.md"
PART9 = "docs/PART_9_PHYSICAL_SPACING_STUDY.md"
SPATIAL_TEST = "docs/experiments/BB8_2026-11-24_scientific-closure/contribution/README.md#what-a-future-spacing-result-would-require"
SPACING_STATUS = "docs/experiments/BB8_2026-11-24_scientific-closure/DAN_READINESS.md"

# In this module, D# denotes data wire #. Detector symbols are written δ.
CHECKS = tuple(f"{basis}{i}" for i in range(4) for basis in "XZ")
MOTIF = ((8, 4), (9, 5))  # E7_WINDOW: replace these edges at the first CX only.
X_WASH, Z_WASH, BLUE_WASH, ORANGE_WASH = "#E7F4EE", "#F1ECF8", "#E8F2FA", "#FFF0E4"
ROLE_COLOR = {"D": BLUE, "X": GREEN, "Z": PURPLE, "C": GRAY}
ROLE_WASH = {"D": BLUE_WASH, "X": X_WASH, "Z": Z_WASH, "C": LIGHT}


def _read(path):
    return (Path(ROOT) / path).read_text(encoding="utf-8")


def _json(path):
    return json.loads(_read(path))


def _need(condition, message):
    if not condition:
        raise ValueError(message)


def _qualification():
    hashes = _json(MANIFEST)["artifacts"]
    for path in (CODE, CERT, SCHEDULE, TIMING, PRIMARY, Z_MEMORY, X_DEM, Z_DEM, NOISE, DECODERS):
        file = Path(ROOT) / path
        _need(hashlib.sha256(file.read_bytes()).hexdigest() == hashes[file.name],
              f"Unexpected bytes in the corrected baseline: {path}")


def _wire(node):
    return {"D": 0, "X": 8, "Z": 12}[node[0]] + int(node[1:])


def _node(wire):
    return f"D{wire}" if wire < 8 else f"X{wire-8}" if wire < 12 else f"Z{wire-12}"


def _motif_label():
    return "   ·   ".join(f"{_node(a)}→{_node(b)}" for a, b in MOTIF)


def _edges(code):
    return {(f"{basis}{r}", f"D{q}")
            for basis in "XZ" for r, row in enumerate(code[f"matrix_{basis.lower()}"])
            for q, bit in enumerate(row) if bit}


def _rank(rows):
    pivots = {}
    for row in rows:
        word = sum(bit << i for i, bit in enumerate(row))
        while word:
            lead = word.bit_length() - 1
            if lead not in pivots:
                pivots[lead] = word
                break
            word ^= pivots[lead]
    return len(pivots)


def _circuit_records(path):
    """Read the one nonnested REPEAT and the relevant ops in these frozen files."""
    expanded, repeats = re.subn(r"(?m)^REPEAT (\d+) \{\n([^{}]*)^\}",
                                lambda m: m[2] * int(m[1]), _read(path))
    _need(repeats == 1 and "{" not in expanded, f"Unexpected circuit structure: {path}")
    batches, measurements, detectors, observables = [], [], Counter(), {}
    for line in expanded.splitlines():
        fields = line.split()
        if not fields:
            continue
        op = fields[0].split("(", 1)[0]
        if op == "CX":
            targets = list(map(int, fields[1:]))
            batches.append(tuple(zip(targets[::2], targets[1::2], strict=True)))
        elif op in ("M", "MX"):
            measurements.append(len(fields) - 1)
        elif op == "DETECTOR":
            detectors[len(measurements)] += 1
        elif op == "OBSERVABLE_INCLUDE":
            index = int(re.search(r"\((\d+)\)", fields[0])[1])
            observables[index] = tuple(int(m) for m in re.findall(r"rec\[(-\d+)\]", line))
    return batches, tuple(measurements), tuple(detectors.values()), observables


def _schedule(code):
    saved = _json(SCHEDULE)
    layers = []
    edges = []
    for layer in saved["layers"]:
        frame = []
        for entry in layer:
            basis = entry["basis"]
            check, data = f"{basis}{entry['check_row']}", f"D{entry['data_q']}"
            edges.append((check, data))
            frame.append((_wire(check), _wire(data)) if basis == "X"
                         else (_wire(data), _wire(check)))
        _need(sorted(q for pair in frame for q in pair) == list(range(16)),
              "A schedule frame is not an eight-pair matching")
        layers.append(tuple(frame))
    _need(len(layers) == 4 and len(edges) == 32 and set(edges) == _edges(code),
          "The four schedule frames do not cover the 32 matrix incidences once")
    rounds = saved["rounds"]
    shots = {}
    for basis, path in (("X", PRIMARY), ("Z", Z_MEMORY)):
        batches, raw, detectors, logical = _circuit_records(path)
        _need(batches == layers * rounds and rounds == 3, f"CX schedule mismatch: {path}")
        _need(raw == (8, 8, 8, 8) and detectors == (4, 4, 4, 4) and set(logical) == {0, 1},
              f"Shot inventory mismatch: {path}")
        shots[basis] = (raw, detectors, logical)
    _need(set(MOTIF) <= set(layers[0]), "E7 cut is not present in the first CX frame")
    return layers, rounds, shots


def _pair_parts(pair):
    a, b = map(_node, pair)
    return (b, a) if a.startswith("D") else (a, b)


def _slide(title, scene, caption, notes, question, answer, *sources):
    return Slide(title, scene, caption, " ".join(dedent(notes).split()),
                 question, answer, list(sources))


def _text(s, x, y, value, size=24, color=NAVY, bold=False, align="center"):
    s.text(x, y, value, size=size, color=color, bold=bold, align=align)


def _rule(s, x1, y, x2, color=LINE, width=1):
    s.line(x1, y, x2, y, color=color, width=width)


def _glyph(s, x, y, label, r=21, emphasis=False):
    """Blue data circles, green X-ancilla squares, purple Z-ancilla squares."""
    kind = label[0]
    color = ROLE_COLOR[kind]
    fill = WHITE if kind == "D" and not emphasis else ROLE_WASH[kind]
    width = 4 if emphasis else 2
    if kind == "D":
        s.circle(x, y, r, fill=fill, stroke=color, width=width)
    else:
        s.rect(x-r, y-r, 2*r, 2*r, fill=fill, stroke=color, width=width)
    size = max(14, round(r * .85))
    _text(s, x, y - size * .63, label, size, color, True)


def _link(s, p, q, color=GRAY, width=2, *, trim=0, arrow=False, dash=False):
    x, y = p
    u, v = q
    length = hypot(u-x, v-y)
    dx, dy = (u-x)*trim/length, (v-y)*trim/length
    draw = s.arrow if arrow else s.line
    draw(x+dx, y+dy, u-dx, v-dy, color=color, width=width, dash=dash)


def _cnot(s, x, control_y, target_y):
    s.line(x, control_y, x, target_y, color=BLUE, width=3)
    s.circle(x, control_y, 7, fill=BLUE)
    s.circle(x, target_y, 13, fill=WHITE, stroke=BLUE, width=2)
    _rule(s, x-8, target_y, x+8, BLUE, 2)
    s.line(x, target_y-8, x, target_y+8, color=BLUE, width=2)


def _polygon(wkt):
    # Each saved signal and clearance is a simple closed exterior ring.
    match = re.fullmatch(r"POLYGON\s*\(\(([^()]*)\)\)", wkt)
    _need(match is not None, "Expected a simple analytic preflight polygon")
    pts = [tuple(map(float, p.split())) for p in match[1].split(",")]
    _need(len(pts) >= 4 and pts[0] == pts[-1] and all(len(p) == 2 for p in pts),
          "Expected a closed 2D ring")
    return pts[:-1]


def _cover(candidate, frame):
    s = Scene()
    nominal = candidate["spacing_um"]
    _text(s, 260, 12, f"FOUR TRANSMONS  ·  {nominal} µm NOMINAL", 21, NAVY, True)
    _text(s, 875, 12, "TWO CNOT SLOTS  ·  ROUND 1 / LAYER 1", 21, NAVY, True)

    s.rect(58, 47, 404, 204, fill=LINE)
    for key, fill in (("clearance_wkt", WHITE), ("signal_wkt", None)):
        for node, wkt in candidate[key].items():
            pts = [(260 + 185*x, 149 - 185*y) for x, y in _polygon(wkt)]
            metal = fill or ROLE_COLOR[node[0]]
            s.poly(pts, fill=metal, stroke=metal, width=0)
    for node, x, y in (("X1", 121, 101), ("D5", 399, 101), ("X0", 121, 197), ("D4", 399, 197)):
        _glyph(s, x, y, node, 18)
    _text(s, 260, 257, "Saved metal and ground clearances · equal-scale crop", 17, GRAY)
    s.arrow(482, 149, 558, 149, color=GRAY, width=3)

    s.rect(838, 47, 115, 204, fill=BLUE_WASH)
    for i, pair in enumerate(MOTIF):
        _need(pair in frame, "Missing cover CX pair")
        cy, ty = 76 + i*98, 120 + i*98
        for j, y in zip(pair, (cy, ty), strict=True):
            node = _node(j)
            color = ROLE_COLOR[node[0]]
            _glyph(s, 622, y, node, 18)
            _text(s, 654, y-13, f"wire {j}", 18, color, align="left")
            _rule(s, 728, y, 1104, color, 2)
            _text(s, 1125, y-17, "…", 23, GRAY)
        _cnot(s, 896, cy, ty)
    _text(s, 875, 257, "Circuit excerpt · 4 of 16 wires", 17, GRAY)

    _rule(s, 34, 285, 1166)
    _text(s, 600, 300, "How do unintended capacitive interactions influence decoded\n"
          "logical failure in superconducting qLDPC codes?", 30, NAVY, True)
    s.rect(34, 405, 1132, 50, fill=BLUE_WASH)
    _text(s, 600, 413, "Logical failure rate pL = P(either decoded bit is wrong in a complete shot)", 24, BLUE, True)
    _text(s, 34, 467, "William Aguilar Calvo  ·  Dan Fiumara", 19, NAVY, True, "left")
    _text(s, 600, 469, "RPI  /  ECSE 6969", 16, GRAY, True)
    _text(s, 1166, 469, f"December 8, 2026  ·  Evidence through {EVIDENCE_DATE.split(',')[0]}", 16, GRAY, align="right")
    return _slide("From Physical Layout to Logical Errors", s,
        "Mixed — nominal preflight polygons and a two-slot excerpt of the corrected BB8 schedule.",
        """
        Start on the left, where four transmon islands sit in two rows of a nominal chip layout.
        The pale cutouts are clearances in the ground plane. On the right, these same four labels
        are circuit wires. The schedule asks X0 to control D4 and X1 to control D5 in the same
         layer. It does not specify their positions, and it does not make the other physical
         interactions disappear. We ask the question on the slide for BB8, using a fixed software
         baseline and controls that distinguish changing the coupling from changing statistical
         dependence. The full memory has eight data qubits and eight check ancillas. Only four
         modes receive detailed physical treatment, at
        one insertion. That distinction matters throughout the lecture: a local change can alter
        the distribution of a full memory shot without amounting to a model of a full fabricated
        chip. The final outcome we count is decoded logical failure.
        """,
        "What is the measured outcome of the memory study?",
        "Whether either of the two decoded logical bits is wrong in a shot.",
          PREFLIGHT, SPACING, SCHEDULE, PRIMARY, E7_WINDOW, PROPOSAL + "#source-register", "AGENTS.md", REPORT,
        "docs/presentations/BB8_RESEARCH_WALKTHROUGH/SPEAKER_NOTES.md")


def _geometry_question():
    s = Scene()
    left, right = 170, 555
    top, bottom = 127, 344
    _text(s, 357, 30, "SCHEDULED OPERATIONS VS. PHYSICAL INTERACTIONS", 20, NAVY, True)
    for p, q in (((left, top), (left, bottom)), ((right, top), (right, bottom)),
                 ((left, top), (right, bottom)), ((left, bottom), (right, top))):
        _link(s, p, q, ORANGE, 3, trim=35, dash=True)
    for y, check, data in ((top, "X1", "D5"), (bottom, "X0", "D4")):
        _link(s, (left, y), (right, y), BLUE, 4, trim=35, arrow=True)
        _glyph(s, left, y, check, 29)
        _glyph(s, right, y, data, 29)
    _rule(s, 76, 428, 112, BLUE, 4)
    _text(s, 125, 413, "Intended CNOTs", 19, BLUE, True, "left")
    s.line(362, 428, 398, 428, color=ORANGE, width=3, dash=True)
    _text(s, 410, 413, "Parasitic links", 19, ORANGE, True, "left")

    s.line(688, 53, 688, 452, color=LINE, width=2)
    for i, (heading, detail) in enumerate((
        ("Coupled evolution", "The two gates share a physical environment."),
        ("Joint record statistics", "Single-pair rates do not fix joint outcomes."),
        ("Decoded logical risk", "The controls can shift risk in opposite ways."),
    )):
        y = 74 + 132*i
        s.circle(738, y+14, 12, fill=(ORANGE, BLUE, GREEN)[i])
        _text(s, 766, y-4, heading, 28, NAVY, True, "left")
        _text(s, 766, y+45, detail, 17, GRAY, align="left")
        if i < 2:
            s.arrow(738, y+33, 738, y+113, color=LINE, width=3)
    return _slide("Why chip geometry matters for error correction", s,
        "Conceptual — intended circuit directions and the cross-pair interactions retained in the local model.",
        """
        The circuit tells us who is supposed to interact and when. Geometry tells us which pieces
        of metal can interact even when the schedule is silent. The two horizontal arrows are
        intended CNOTs. The dashed links are the other four pair interactions retained in the
        local charge Hamiltonian; their drawn lengths do not measure their strength. With joint
        evolution, a disturbance on one pair can be statistically related to what happens on the
        other. Knowing the two separate output distributions then leaves information missing about
        which outcomes occur together. The decoder cares about the resulting detector pattern and
        how it is associated with logical flips. Changing the joint law can therefore raise or
        lower the failure rate. Later we will compare the physical process with a product
        constructed to match its prepared pair marginals, using the same frozen decoder in both
        arms. Simply removing cross-pair Hamiltonian terms answers a different question, and in
        the archived model those two interventions can move risk in opposite directions.
        """,
        "Do the dashed links add stabilizer checks?",
        "No. They are physical interactions outside the requested pair gates.",
        HARDWARE, REPORT, E7, SWEEP)


def _two_tests(scales, spacing):
    s = Scene()
    reference = spacing["reference_spacing_um"]
    grid = list(csv.DictReader(_read(GRID).splitlines()))
    _need(set(scales) == {float(r["scale"]) for r in grid} and
          all(r["admitted"] == "True" and r["factor_two_observed"] == "False" for r in grid),
          "Unexpected coefficient grid disposition")
    peak = max(float(r["ratio_to_physical_zero"]) for r in grid)
    _need(peak < 2, "At least one archived own-zero ratio doubled")
    s.line(600, 29, 600, 419, color=LINE, width=2)
    for x, heading, subtitle, color in (
        (308, "Q1  /  FIXED-CONTROL COEFFICIENT", "Scale four cross-pair Hamiltonian terms", PURPLE),
        (892, "Q2  /  PHYSICAL SPACING", "Move the rows; re-extract the full matrix", GREEN),
    ):
        _text(s, x, 30, heading, 22, color, True)
        _text(s, x, 70, subtitle, 21)
    _rule(s, 79, 139, 537, PURPLE, 2)
    for a in scales:
        x = 88 + 440*a
        s.circle(x, 139, 8, fill=PURPLE)
        _text(s, x, 154, f"{a:g}", 20, PURPLE, True)
    _text(s, 308, 189, "α is dimensionless · marks are inputs, not risk", 18, GRAY)

    gaps = spacing["spacings_um"]
    x_at = lambda d: 678 + (d-min(gaps))/(max(gaps)-min(gaps))*428
    s.line(666, 139, 1118, 139, color=GREEN, width=2, dash=True)
    for d in gaps:
        x = x_at(d)
        s.circle(x, 139, 9, fill=GREEN if d in Q2_AVAILABLE else WHITE, stroke=GREEN, width=2)
        _text(s, x, 154, str(d), 20, GREEN, d == reference)
    _text(s, 892, 189, f"µm · filled = matrix available; {reference} µm is nominal", 18, GRAY)

    s.rect(40, 225, 536, 153, fill=Z_WASH)
    s.rect(624, 225, 536, 153, fill=X_WASH)
    _text(s, 308, 234, "Normalize each arm to its own α = 0", 21, PURPLE, True)
    _text(s, 308, 279, "pL(physical at α) / pL(physical at 0)", 21, NAVY, True)
    _text(s, 308, 324, "pL(matched at α) / pL(matched at 0)", 21, NAVY, True)
    _text(s, 892, 234, "Compare arms at the same gap d", 20, GREEN, True)
    _text(s, 892, 279, "pL(full at d)", 23, NAVY, True)
    _rule(s, 721, 313, 1063, GREEN, 2)
    _text(s, 892, 324, "pL(cross-pair terms off at d)", 22, NAVY, True)
    _text(s, 308, 388, f"Peak archived ratio: {peak:.3f}×", 21, PURPLE, True)
    _text(s, 892, 388, "No validated spacing-to-risk curve", 21, RED, True)
    s.rect(40, 432, 1120, 46, fill=LIGHT)
    _text(s, 600, 439, "Doubling requires a ratio ≥ 2 · neither test divides by the ideal-CX software baseline", 21, NAVY, True)
    return _slide("Coupling and spacing are different tests", s,
        "Reconstructed — registered coefficient settings and geometry gaps; no interpolated data or risk curves.",
        """
        The course progress check asked for a controlled logical-risk sweep and a physical
        interpretation. The main study was subsequently narrowed to BB8, while a later larger-code
        exercise was tracked separately. Here the left-hand experiment changes four cross-pair
        coefficients of the Hamiltonian and leaves the intended couplings, local modes and controls
        fixed. The zero setting removes those terms by construction. It is neither an ideal gate
         nor a claim about infinite distance. Divide the physical curve by the physical zero and
         the matched-independent curve by its own zero, keeping memory basis, continuation and
         decoder fixed. No tested coefficient doubled either curve's rate. Moving metal can also
         change intended couplings and local modes. A future spatial doubling test compares full
         with cross-pair terms off at the same qualified gap and control policy, with a positive
          reference and uncertainty on both rates. Filled marks now indicate the available primary
          matrices at 80, 100 and 120 micrometers. The open 160 micrometer mark is still pending.
        """,
        "Is α = 0 a physical distance?", "No. It switches off four Hamiltonian coefficients.",
          PROPOSAL, "AGENTS.md", SWEEP, GRID, PART8, SPACING, PREFLIGHT, MATRIX,
          PART9, SPATIAL_TEST, COMPLIANCE, Q2_INTAKE)


def _q1_strength(scales, reference):
    s = Scene()
    _text(s, 600, 12, f"Same four transmons and the same {reference} µm row gap in every panel", 25, NAVY, True)
    _need(scales == [0, 0.25, 0.5, 0.75, 1], "Update the visual encoding for the new coefficient grid")
    oranges = (None, "#D28A54", "#C47437", "#B65D24", ORANGE)
    for i, (a, cross_color) in enumerate(zip(scales, oranges, strict=True)):
        x = 136 + i*232
        s.rect(x-105, 66, 210, 338, fill=LIGHT, stroke=LINE)
        _text(s, x, 78, f"a = {a:g}", 31, ORANGE, True)
        lx, rx, ty, by = x-60, x+60, 174, 304
        for y in (ty, by):
            s.line(lx, y, rx, y, BLUE, 4.5)
        if cross_color:
            for p, q in (((lx, ty), (lx, by)), ((rx, ty), (rx, by)),
                         ((lx, ty), (rx, by)), ((rx, ty), (lx, by))):
                _link(s, p, q, cross_color, 8*a, trim=19, dash=True)
        for q, u, v in (("X1", lx, ty), ("D5", rx, ty), ("X0", lx, by), ("D4", rx, by)):
            color = ROLE_COLOR[q[0]]
            s.circle(u, v, 20, fill=WHITE, stroke=LINE)
            s.rect(u-15, v-3, 30, 6, fill=color)
            s.rect(u-3, v-15, 6, 30, fill=color)
            _text(s, u, v-49 if v == ty else v+26, q, 18, color, True)
        if i in (0, len(scales)-1):
            _text(s, x, 371, "Parasitic terms off" if i == 0 else "Nominal strength", 19, ORANGE, True)
    s.line(82, 438, 132, 438, BLUE, 4.5)
    _text(s, 148, 424, "Intended couplings stay fixed", 22, BLUE, True, "left")
    s.line(626, 438, 676, 438, ORANGE, 5, dash=True)
    _text(s, 692, 424, "Thicker orange = larger multiplier a", 22, ORANGE, True, "left")
    _text(s, 600, 466, "Geometry and pulses are fixed; a is dimensionless.", 19, GRAY)
    return _slide("Q1: Turn up the parasitic coupling without moving the transmons", s,
        "Conceptual — line weight encodes the verified multiplier shared by four terms; it does not show their individual strengths.",
        "Read the panels left to right. Each repeats exactly the same four transmon positions. The two solid blue links represent the intended pairs X0 to D4 and X1 to D5. Those links stay the same. The vertical and diagonal orange links represent the four unwanted cross-pair terms. All four are switched off at a equals zero. At each later panel they receive a larger fraction of their own nominal coefficient, up to one. The orange widths illustrate the shared multiplier, not the relative magnitude of different links. The local terms, geometry and pulse waveforms stay fixed. The question is how the decoded BB8 failure probability responds to these five model settings. Zero still has multilevel physical dynamics. The next slide shows the different experiment in which the positions actually change.",
        "Does a larger orange line mean the rows moved closer?",
        "No. It means a larger multiplier on that link’s nominal Hamiltonian coefficient, with the same 100 µm geometry.",
        SWEEP, PART8, MATRIX, HARDWARE)


def _q2_spacing(candidates, spacing):
    s = Scene()
    reference = spacing["reference_spacing_um"]
    gaps = spacing["spacings_um"]
    _need([c["spacing_um"] for c in candidates] == gaps and
          all(c["units"] == "mm" and c["status"] == "PASS_ANALYTIC_POLYGONS_ONLY" and not c["capacitance_extracted"]
              and c["chip_bounds_mm"] == candidates[0]["chip_bounds_mm"] for c in candidates),
          "The spacing panels must use the registered, fixed-chip analytic layouts")
    scale, zoom = 210, 420
    for i, candidate in enumerate(candidates):
        d = candidate["spacing_um"]
        nominal = d == reference
        x = 172 + i*285
        s.rect(x-134, 7, 268, 320, fill=LIGHT, stroke=GREEN if nominal else LINE, width=2 if nominal else 1)
        _text(s, x, 14, f"{d} µm", 40, GREEN if nominal else NAVY, True)
        status = ("Accepted nominal matrix" if nominal else "Primary matrix available"
                  if d in Q2_AVAILABLE else "Extraction pending")
        _text(s, x, 66, status, 17, GREEN if nominal else BLUE if d in Q2_AVAILABLE else GRAY, True)

        def xy(u, v):
            return x+scale*u, 207-scale*v

        signals = {key: _polygon(wkt) for key, wkt in candidate["signal_wkt"].items()}
        for key, pts in signals.items():
            color = ROLE_COLOR[key[0]]
            s.poly([xy(u, v) for u, v in pts], fill=color, stroke=color, width=0)
            # The labels sit just outside the outer horizontal arm, in the panel margin.
            u = -0.43 if key.startswith("X") else 0.43
            v = (min(p[1] for p in pts) + max(p[1] for p in pts))/2
            tx, ty = xy(u, v)
            _text(s, tx + (-17 if u < 0 else 17), ty-11, key, 16, color, True)

        lower = max(y for _, y in signals["D4"])
        upper = min(y for _, y in signals["D5"])
        _need(abs(1000*(upper-lower)-d) < 1e-6, "Gap bracket does not match the recorded signal-edge spacing")
        lower_tip = sorted({u for u, y in signals["D4"] if y == lower})
        upper_tip = sorted({u for u, y in signals["D5"] if y == upper})
        _need(len(lower_tip) == 2 and lower_tip == upper_tip, "Facing tips must align for the common-scale inset")
        u = sum(lower_tip)/2
        mx1, my1 = xy(u, upper)
        mx2, my2 = xy(u, lower)
        s.line(mx1+4, my1, mx1+29, my1, GRAY, 1)
        s.line(mx2+4, my2, mx2+29, my2, GRAY, 1)
        s.line(mx1+25, my1, mx2+25, my2, NAVY, 2)

        # At the same 2× zoom in each panel, show the facing signal-metal tips
        # cropped above and below, and measure the gap between their exact edges.
        mid = (lower+upper)/2
        ya, yb = (410-zoom*(v-mid) for v in (upper, lower))
        tip_left = x-29
        tip_width = (lower_tip[1]-lower_tip[0])*zoom
        s.rect(x-134, 364, 268, 92, fill=BLUE_WASH, stroke=LINE)
        s.rect(tip_left, 365, tip_width, ya-365, fill=BLUE)
        s.rect(tip_left, yb, tip_width, 455-yb, fill=BLUE)
        for y in (ya, yb):
            s.line(tip_left+tip_width, y, x+16, y, NAVY, 1.6)
        s.line(x+10, ya, x+10, yb, NAVY, 1.8)
        _text(s, x+28, 398, f"{d} µm", 19, NAVY, True, "left")

    _text(s, 600, 333, "2× CLOSE-UP  /  DISTANCE BETWEEN THE FACING METAL EDGES", 20, NAVY, True)
    _text(s, 600, 466, "Same scale across scenarios. A spacing-to-risk curve remains unvalidated.", 18, GRAY)
    return _slide("Q2: Move the rows to change the physical gap", s,
        "Reconstructed — registered metal polygons at a common scale, with equally magnified views of the D4–D5 edge gap.",
        "Now look at the shapes rather than at the coupling lines. The two intact rows move apart symmetrically, and the within-row shapes and intended twenty micrometer gap stay fixed. Compare all four layouts at the same scale. The close-ups below magnify only the facing tips, by the same factor in each panel. The bracket touches the signal metal edges, so its length represents eighty, one hundred, one hundred twenty, or one hundred sixty micrometers. It does not measure the distance between row centers. A physical geometry changes the entire capacitance matrix and can change more than the four unwanted terms. The archived one hundred micrometer matrix is the nominal input, and audited primary extractions are available at eighty and one hundred twenty. The one hundred sixty micrometer return is still pending. We do not map these four gaps to the five Q1 coefficients or infer a safe spacing.",
        "Does the 160 µm layout correspond to a particular value of a?",
        "No. It is a registered physical geometry. Its new capacitance matrix is needed before determining couplings or decoded risk.",
        SPACING, PREFLIGHT, MATRIX, PART9, Q2_INTAKE)


def _factor_two():
    s = Scene()
    _text(s, 600, 20, "PEDAGOGICAL EXAMPLE  /  MADE-UP SHOT COUNTS", 23, ORANGE, True)
    _text(s, 600, 62, "pL = failed shots / complete memory shots", 26, NAVY, True)
    x0, width = 353, 540
    for y, label, fail, color in ((159, "Reference setting", 80, BLUE),
                                  (252, "Test setting", 160, PURPLE)):
        _text(s, 49, y-2, label, 24, NAVY, True, "left")
        _text(s, 49, y+33, f"{fail} failures / 1,000 shots", 20, GRAY, align="left")
        s.rect(x0, y, width, 43, fill=LIGHT)
        s.rect(x0, y, width*(fail/200), 43, fill=color)
        _text(s, 955, y-8, f"{fail/10:g}%", 46, color, True, "left")
    for tick in range(0, 21, 4):
        x = x0 + width*tick/20
        s.line(x, 305, x, 314, color=GRAY, width=2)
        _text(s, x, 319, f"{tick}%", 18, GRAY)
    s.rect(49, 377, 1102, 60, fill=ORANGE_WASH)
    _text(s, 600, 386, "16% ÷ 8% = 2×   ·   an increase of 8 percentage points", 27, ORANGE, True)
    _text(s, 600, 453, "Use the designated reference from the same comparison context.", 22, NAVY, True)
    return _slide("What would doubling logical failure look like?", s,
        "Pedagogical — invented counts on a shared rate scale; neither bar is a BB8 result.",
        """
        Imagine running one thousand complete memory shots at each of two settings. If either
        decoded logical bit is wrong, the shot contributes exactly one failure. Eighty failures
        give eight percent; one hundred sixty give sixteen percent. The ratio is two, so the test
        setting has twice the reference failure rate, even though the absolute increase is eight
        percentage points. Equal shot counts here make the arithmetic easy; in general divide
        each failure count by its own number of complete shots before taking the ratio. These
        numbers are made up, including the eight percent. They are not the observed baseline and
        do not demonstrate a crossover. In a real comparison the reference and context are fixed
        in advance; sampled rates also need uncertainty to support a doubling claim.
        """,
        "If both logical bits are wrong, how many failures enter the numerator?", "One: the unit is a complete memory shot.",
        CONTRACT, PART8, SPATIAL_TEST)


def _qldpc_family():
    s = Scene()
    for left, title, color, wash in ((43, "SPARSE FAMILY", GREEN, X_WASH),
                                     (624, "DENSE FAMILY", PURPLE, Z_WASH)):
        _text(s, left+267, 23, title, 25, color, True)
        for j, n in enumerate((6, 12)):
            degree = 2 if color == GREEN else n//2
            x = left + (120, 398)[j]
            size = 15*n
            y0 = 213-size/2
            _text(s, x, 80, "Smaller" if j == 0 else "Larger", 22, NAVY, True)
            for r in range(n):
                for q in range(n):
                    active = (q-r) % n < degree
                    s.rect(x-size/2+q*15, y0+r*15, 14, 14, fill=color if active else LIGHT)
            _text(s, x, 316, f"{degree} per row and column", 19, color, True)
        s.arrow(left+196, 213, left+286, 213, color=GRAY, width=3)
        s.rect(left, 361, 533, 49, fill=wash)
    _text(s, 310, 370, "Both degrees stay bounded", 24, GREEN, True)
    _text(s, 891, 370, "Both degrees grow with size", 24, PURPLE, True)
    s.line(600, 22, 600, 410, color=LINE, width=2)
    _text(s, 600, 434, "qLDPC: bounded check weight AND bounded checks per data qubit as the code grows", 22, NAVY, True)
    _text(s, 600, 466, "Filled cells = participation in a check", 18, GRAY)
    return _slide("qLDPC means sparsity that survives growth", s,
        "Pedagogical — toy support patterns illustrate family scaling; they are not proposed quantum codes.",
        """
        Low density is a property of a family, not a visual judgment about a single tiny matrix.
        A filled cell means the row's check acts on that column's data qubit. Counting across a
        row gives the check weight. Counting down a column tells us how many checks involve the
        same data qubit. As we add data and checks, both counts stay bounded in a quantum
        low-density parity-check family. The sparse cartoon keeps two entries per row and column
        at either size. The dense cartoon fills half of each row and column, so the number of
        interactions grows with size. These patterns illustrate support only and do not assert
        commutation, distance or any performance scaling. Our experiment studies just the corrected
        BB8 instance. Next we count its actual data and checks on the periodic toric patch.
        """,
        "Does bounding the size of each check alone establish qLDPC sparsity?",
        "No. The number of checks involving each data qubit must stay bounded too.",
         "https://doi.org/10.1038/s41586-024-07107-7", CODE, PART1, "AGENTS.md")


def _tanner():
    s = Scene()
    data_x = (110, 260, 410, 560)
    checks = (188, 467)
    _text(s, 50, 30, "TOY PARITY EXAMPLE", 22, NAVY, True, "left")
    _text(s, 260, 88, "flip here", 19, ORANGE, True)
    for r, neighbors in enumerate(((0, 1), (1, 2, 3))):
        for q in neighbors:
            _link(s, (data_x[q], 162), (checks[r], 333), BLUE if q == 1 else LINE,
                  4 if q == 1 else 2)
    for q, x in enumerate(data_x):
        _glyph(s, x, 162, f"D{q}", 27, q == 1)
    for r, x in enumerate(checks):
        _glyph(s, x, 333, f"C{r}", 27)
        _text(s, x, 373, "parity changes", 19, ORANGE, True)
    s.line(638, 72, 638, 434, color=LINE, width=2)
    _text(s, 692, 44, "Same graph as a matrix", 25, NAVY, True, "left")
    for q in range(4):
        _text(s, 818+84*q, 112, f"D{q}", 18, BLUE, True)
    for r, row in enumerate(((1, 1, 0, 0), (0, 1, 1, 1))):
        y = 149+62*r
        _text(s, 716, y+8, f"C{r}", 20, ROLE_COLOR["C"], True)
        for q, bit in enumerate(row):
            x = 818+84*q
            s.rect(x-34, y, 68, 45, fill=ORANGE_WASH if q == 1 else LIGHT)
            _text(s, x, y+6, str(bit), 23, ORANGE if q == 1 else NAVY, bool(bit))
    _rule(s, 686, 291, 1144)
    _text(s, 686, 315, "Flip D1       →   (1, 1)", 24, ORANGE, True, "left")
    _text(s, 686, 363, "Flip D0, D2  →   (1, 1)", 24, NAVY, True, "left")
    return _slide("A Tanner graph maps checks to data", s,
        "Pedagogical — a toy binary graph and matrix, not the BB8 check matrices.",
        """
        A square is a check and a circle is a data position. An edge means that the data bit
        participates in that check, which is the same as a one in the corresponding matrix cell.
        Start with all bits zero, so both checked parities are even. Flip D1. Both checks touch it,
        so both parities change. There is another way to get the same two changed parities: flip
        D0 and D2 together. These two explanations have different supports but the same syndrome.
         A decoder therefore needs a model of which error histories are plausible. This toy uses
         classical bits to introduce syndrome ambiguity. In BB8, separate sparse X and Z check
         matrices act on the same data qubits. Keep the roles straight: a Tanner edge marks check
         participation. It gives no physical wire length, gate direction, or time slot.
        """,
        "Does syndrome (1, 1) uniquely identify D1?", "No. D0 and D2 together give the same syndrome.",
        "src/qldpc_study/codes.py", CODE, CONTRACT)


def _toric(code, cert):
    s = Scene()
    grid = {f"{b}{2*a+c}": (2*a+d, 2*c+d)
            for b, d in (("X", 0), ("Z", 1)) for a in range(2) for c in range(2)}
    for wire, label in code["toric_data_mapping"].items():
        axis, a, b = label
        grid[f"D{wire[1:]}"] = (2*int(a)+(axis == "h"), 2*int(b)+(axis == "v"))

    def xy(p):
        return 753+95*p[0], 375-95*p[1]

    _text(s, 895, 23, "2  /  CONNECT THE SAME QUBITS", 22, NAVY, True)
    s.rect(705, 64, 380, 357, fill=LIGHT, stroke=LINE, width=2)
    for check, data in sorted(_edges(code)):
        (a, b), (c, d) = grid[check], grid[data]
        color = ROLE_COLOR[check[0]]
        if abs(a-c) == 3:
            _link(s, xy((-.73, b)), xy((0, b)), color, dash=True)
            _link(s, xy((3, b)), xy((3.73, b)), color, dash=True)
        elif abs(b-d) == 3:
            _link(s, xy((a, -.73)), xy((a, 0)), color, dash=True)
            _link(s, xy((a, 3)), xy((a, 3.73)), color, dash=True)
        else:
            _link(s, xy((a, b)), xy((c, d)), color)
    for label, p in grid.items():
        _glyph(s, *xy(p), label, 19)

    s.line(616, 54, 616, 448, color=LINE, width=2)
    n, k, d = code["parameters"]
    _text(s, 303, 23, "1  /  COUNT THE 16 CIRCUIT WIRES", 22, NAVY, True)
    for i, (role, count, label) in enumerate((("D", n, "8 data qubits"), ("X", 4, "4 X-check ancillas"),
                                            ("Z", 4, "4 Z-check ancillas"))):
        y = 83 + i*91
        _text(s, 41, y, label, 24, ROLE_COLOR[role], True, "left")
        for j in range(count):
            _glyph(s, 63 + j*66, y+55, f"{role}{j}", 21)
    _rule(s, 41, 360, 566)
    _text(s, 41, 372, f"BB [[{n},{k},{d}]]", 41, NAVY, True, "left")
    _text(s, 41, 436, f"{n} data − {cert['stabilizer_rank']} constraints = {k} logical qubits", 22, BLUE, True, "left")
    s.line(687, 462, 730, 462, color=GRAY, width=3, dash=True)
    _text(s, 741, 449, "Dashed links wrap across the edges", 21, NAVY, True, "left")
    return _slide("BB8 encodes two qubits in eight data qubits", s,
        "Reconstructed — all 32 BB8 Tanner incidences on the exact 2 × 2 periodic toric relabeling.",
        """
         Start on the left with the unconnected inventory. Count eight blue data circles, four green
         X-check squares and four purple Z-check squares. Now find the same labels on the right:
         they have been rearranged to show the periodic toric connectivity, not added to the circuit.
         The three code numbers are the data count, the number of encoded qubits, and the code distance.
         Distance two means every weight-one data Pauli is detectable by the ideal checks, but
         correction of all single errors is not guaranteed. For example, Z on D1 and Z on D3
         individually give the same syndrome. Their product has zero syndrome but flips the first
         logical X, whose saved representative acts on D2 and D3.
         On the patch, green X checks touch the data edges around a vertex and purple Z checks
         touch the edges around a plaquette. Dashed links continue on the opposite side of the patch.
         Each ancilla measures one row, even though only six rows are independent. That leaves a
         space encoding two qubits. Next, see why a Tanner graph and a matrix encode the same checks.
        """,
        "How many qubits does the memory circuit use?", "Sixteen: eight data and eight check ancillas.",
         CODE, CERT, SCHEDULE, PRIMARY, PART1)


def _matrices(code, cert):
    s = Scene()
    mx, mz = code["matrix_x"], code["matrix_z"]
    ranks = [_rank(m) for m in (mx, mz)]
    _need(sum(ranks) == cert["stabilizer_rank"] and ranks == [3, 3]
          and all(sum(a*b for a, b in zip(x, z, strict=True)) % 2 == 0 for x in mx for z in mz),
          "CSS rank or commutation mismatch")
    support = [q for q, bit in enumerate(mx[0]) if bit]
    for start, basis, matrix, rank in ((44, "X", mx, ranks[0]), (626, "Z", mz, ranks[1])):
        color, wash = ROLE_COLOR[basis], ROLE_WASH[basis]
        _text(s, start+256, 10, f"H{basis}  ·  {basis}-CHECK SUPPORTS", 24, color, True)
        for q in range(8):
            x = start+85+57*q
            _text(s, x, 48, f"D{q}", 19, BLUE, True)
            _text(s, x, 72, code["toric_data_mapping"][f"q{q}"], 15, GRAY)
        for r, row in enumerate(matrix):
            y = 100+37*r
            featured = basis == "X" and r == 0
            if featured:
                s.rect(start+1, y-2, 512, 37, fill=X_WASH, stroke=GREEN, width=2)
            _text(s, start+25, y+2, f"{basis}{r}", 21, color, True)
            for q, bit in enumerate(row):
                x = start+85+57*q
                solid = featured and bit
                s.rect(x-25, y, 50, 33, fill=color if solid else wash if bit else LIGHT)
                _text(s, x, y+1, str(bit), 23, WHITE if solid else color if bit else GRAY, bool(bit))
        _text(s, start+256, 255, f"Rank {rank} over GF(2)  ·  all four rows XOR to zero", 19, color, True)
    s.line(600, 15, 600, 274, color=LINE, width=2)
    _text(s, 600, 291, "HX HZᵀ = 0 (mod 2)   ·   k = 8 − 3 − 3 = 2", 20, NAVY)

    s.rect(44, 329, 1112, 149, fill=X_WASH, stroke=GREEN, width=2)
    _text(s, 74, 349, "X0 ROW AS A PAULI STABILIZER", 21, GREEN, True, "left")
    pauli = " ".join(f"X(D{q})" for q in support)
    _text(s, 74, 386, pauli, 29, NAVY, True, "left")
    _text(s, 74, 430, "Each 1 gives an X; each 0 gives identity.", 20, GRAY, align="left")
    hub = (856, 385)
    _text(s, 655, 350, "TANNER", 19, GREEN, True, "left")
    _text(s, 655, 374, "EDGES", 19, GREEN, True, "left")
    for i, q in enumerate(support):
        endpoint = (708+99*i, 449)
        _link(s, hub, endpoint, GREEN, 3)
        _glyph(s, *endpoint, f"D{q}", 20)
    _glyph(s, *hub, "X0", 20, True)
    return _slide("The two check matrices explain the redundancy", s,
        "Reconstructed — exact binary check matrices in the corrected data-column order; ranks computed over GF(2).",
        """
        These are the actual matrix cells from the corrected code record. The column order is the
         same in both panels and matches the data wire numbers. The first X row applies X to
         D0, D2, D4 and D5, and identity everywhere else. Those same four ones are the four
         edges from X0 in the Tanner graph. Each row contains four ones. Each
        column occurs in two rows of each type, so the XOR of the four X rows is zero and the same
        is true for the Z rows. Binary elimination finds three independent rows in each matrix.
        To check that an X row and a Z row commute, count their overlap. At every shared data
        qubit, switching the two Pauli operators contributes a minus sign. An even overlap cancels
        those signs; the matrix product at the bottom records that all the overlaps are even.
        Thus the eight measured rows really do define commuting checks, with six independent
        constraints. The circuit can still measure all eight rows. Counting independent rows is
        what gives two encoded qubits; it does not tell us the schedule or the distance by itself.
        """,
        "Why do eight measured rows impose only six constraints?",
        "Each four-row block has rank three over GF(2).",
         CODE, CERT, "src/qldpc_study/codes.py", PART1)


def _parity_circuit(s, left, top, basis):
    """Three wires, with a reset ancilla and a final Z-basis measurement."""
    color = ROLE_COLOR[basis]
    a, b, ancilla = (top+52*i for i in range(3))
    for y, label in ((a, "Data 1"), (b, "Data 2"), (ancilla, "A: |0⟩")):
        _text(s, left+12, y-14, label, 21, color if y == ancilla else BLUE, True, "left")
        _rule(s, left+98, y, left+(460 if y == ancilla else 491), color if y == ancilla else GRAY, 2)
    for i, data in enumerate((a, b)):
        cx = left+219+89*i
        control, target = (ancilla, data) if basis == "X" else (data, ancilla)
        _cnot(s, cx, control, target)
    gates = [(440, "MZ", 49)]
    if basis == "X":
        gates[:0] = [(147, "H", 34), (372, "H", 34)]
    for x, label, width in gates:
        s.rect(left+x-width/2, ancilla-17, width, 34, fill=ROLE_WASH[basis], stroke=color, width=2)
        _text(s, left+x, ancilla-14, label, 21, color, True)
    s.arrow(left+465, ancilla, left+488, ancilla, color=color, width=2)
    _text(s, left+504, ancilla-14, "m", 21, color, True, "left")


def _z_parity():
    s = Scene()
    _text(s, 311, 25, "IDEAL TWO-DATA Z CHECK", 23, PURPLE, True)
    _text(s, 311, 66, "Two CX gates: data control, ancilla target", 21, NAVY)
    _parity_circuit(s, 47, 155, "Z")
    _text(s, 308, 324, "● control    ⊕ target    MZ ancilla readout", 20, GRAY)
    s.line(600, 34, 600, 391, color=LINE, width=2)
    for y, heading, equation, conclusion in (
        (20, "BASIS EXAMPLE  /  ODD", "|10⟩|0⟩  →  |10⟩|1⟩", "m = 1 ⊕ 0 = 1"),
        (205, "SUPERPOSITION  /  EVEN", "|Φ⁺⟩|0⟩  →  |Φ⁺⟩|0⟩", "|Φ⁺⟩ = (|00⟩ + |11⟩) / √2;  m = 0"),
    ):
        s.rect(627, y, 528, 166, fill=Z_WASH)
        _text(s, 891, y+9, heading, 21, PURPLE, True)
        _text(s, 891, y+51, equation, 31, NAVY, True)
        _text(s, 891, y+113, conclusion, 23, PURPLE, True)
    s.rect(45, 415, 1110, 55, fill=LIGHT)
    _text(s, 600, 426, "The ancilla reveals parity, not which data state made it even or odd.", 25, NAVY, True)
    return _slide("A Z check reads parity without reading the data", s,
        "Pedagogical — ideal weight-two check; BB8 uses four data interactions per check.",
        """
        Read the circuit from left to right. The ancilla starts in zero. A CNOT toggles its
        target only if its control is one. With two data controls, the final ancilla bit is
        the XOR of the two computational-basis values. For ten, the first gate toggles the
        ancilla and the second leaves it alone. The final ancilla is one, the odd outcome and
        the minus-one eigenvalue of the two-data Z product. Now put the data in an equal
        superposition of zero-zero and one-one. Both branches are even: the ancilla toggles
        zero or two times and finishes in zero either way. Reading it cannot distinguish the
        branches, so the superposition survives. More generally the ideal measurement projects
        onto the measured parity sector while preserving coherence within that sector.
        """,
        "Does an even result tell us whether the data were 00 or 11?", "No. Both have even parity.",
        PRIMARY, Z_MEMORY, SCHEDULE, PART1)


def _check_circuits():
    s = Scene()
    for left, basis, direction in ((30, "X", "Ancilla controls both CX gates"),
                                   (620, "Z", "Data control both CX gates")):
        color, wash = ROLE_COLOR[basis], ROLE_WASH[basis]
        s.rect(left, 15, 550, 82, fill=wash)
        _text(s, left+275, 23, f"{basis} CHECK  /  {basis} ⊗ {basis}", 25, color, True)
        _text(s, left+275, 59, direction, 23, NAVY)
        _parity_circuit(s, left+9, 132, basis)
        s.rect(left, 282, 550, 151, fill=wash)
    _text(s, 305, 289, "PHASE KICKBACK", 21, GREEN, True)
    _text(s, 305, 324, "First H prepares |+⟩ on the ancilla.", 21, NAVY)
    _text(s, 305, 357, "Data eigenvalue ±1 sets ancilla to |±⟩.", 21, NAVY)
    _text(s, 305, 390, "Final H maps |+⟩ → |0⟩ and |−⟩ → |1⟩.", 21, NAVY, True)
    _text(s, 895, 289, "DIRECT XOR", 21, PURPLE, True)
    _text(s, 895, 324, "No H: the ancilla starts in |0⟩.", 21, NAVY)
    _text(s, 895, 357, "Each data 1 toggles the ancilla.", 21, NAVY)
    _text(s, 895, 390, "The readout bit is the data XOR.", 21, NAVY, True)
    _text(s, 600, 451, "● control    ⊕ target    H Hadamard    MZ ancilla readout   ·   0 reports +1, 1 reports −1", 21, GRAY)
    return _slide("X and Z checks use opposite CNOT directions", s,
        "Pedagogical — ideal weight-two circuits show the same direction and ancilla basis choices as BB8.",
        """
        Both circuits read only the ancilla, and the bit convention is zero for a plus-one
        eigenvalue and one for minus one. In the X check, the first Hadamard prepares the
        ancilla's plus state. Its zero branch leaves both data qubits alone; its one branch
        applies the product of two X operators. If the data are an eigenstate of that product,
        its eigenvalue multiplies only the one branch. This is phase kickback. The final
        Hadamard turns the ancilla's relative sign into the Z readout bit. The Z check instead
        accumulates XOR with the data controlling. In actual BB8, reset, the first X-ancilla
        Hadamards, four CX layers, the final X-ancilla Hadamards and readout make one round.
        Both check types run in both memory experiments. The primary X memory prepares
        logical plus and reads X; logical Z or Y flips its bit. The Z validation prepares
        logical zero and reads Z; logical X or Y flips its bit.
        """,
        "Which qubit gets the Hadamards in the X check?", "The check ancilla, which controls the CX gates.",
        PRIMARY, Z_MEMORY, SCHEDULE, TIMING, CONTRACT, PART1, P1 + "observable-map.json")


def _frames(layers):
    s = Scene()
    saved = _json(SCHEDULE)
    for i, pairs in enumerate(layers):
        left = 33 + 289*i
        s.rect(left, 12, 267, 396, fill=WHITE, stroke=LINE, width=2)
        s.rect(left, 12, 267, 69, fill=BLUE_WASH if i == 0 else LIGHT)
        _text(s, left+133, 16, f"LAYER {i+1}", 25, NAVY, True)
        _text(s, left+121, 50, f"X {saved['x_order'][i]}", 19, GREEN, True, "right")
        _text(s, left+133, 50, "/", 19, GRAY)
        _text(s, left+145, 50, f"Z {saved['z_order'][i]}", 19, PURPLE, True, "left")
        for j, pair in enumerate(pairs):
            y = 103 + j*40
            check, data = _pair_parts(pair)
            featured = i == 0 and pair in MOTIF
            if featured:
                s.rect(left+13, y-18, 241, 36, fill=BLUE_WASH, stroke=BLUE, width=2)
            cx, dx = left+57, left+207
            direction = ((cx, y), (dx, y)) if check.startswith("X") else ((dx, y), (cx, y))
            _link(s, *direction, BLUE, 4 if featured else 2, trim=30, arrow=True)
            _text(s, cx, y-16, check, 23, ROLE_COLOR[check[0]], True)
            _text(s, dx, y-16, data, 23, BLUE, True)
    s.rect(33, 424, 1134, 53, fill=BLUE_WASH)
    _text(s, 56, 437, "Arrow: control → target", 21, NAVY, True, "left")
    _text(s, 1144, 431, f"Selected in layer 1:   {_motif_label()}", 26, BLUE, True, "right")
    return _slide("Four CNOT layers cover all BB8 interactions", s,
        "Reconstructed — four exact eight-gate frames from the schedule, verified against both frozen Stim circuits.",
        """
        Here are all four frames for one round. The rows in each frame preserve the target-list
        order in the archived CX instruction. That list order is not an execution order within a
        frame: the gates are disjoint and the baseline schedules them together. Green X ancillas
        control their gates, while purple Z ancillas are targets. Each column uses all
        eight data wires and all eight check wires exactly once. Compare the same check across
        four frames and it visits all four data positions in its matrix row. The named top, left,
        right and bottom order comes from transferring the Tomita–Svore schedule through the
        toric relabeling. The two highlighted gates are the intended pair interactions selected
        for the physical motif. Only their first occurrence in the shot changes in E7. The same
        two gates appear unchanged under the schedule in rounds two and three.
        """,
        "Can two CNOTs in one frame share a wire?", "No. Every wire appears exactly once per frame.",
        SCHEDULE, CODE, PRIMARY, Z_MEMORY, HARDWARE, E7_WINDOW, "https://arxiv.org/html/1404.3747v3#S3.SS2")


def _slots(layers, rounds, timing):
    s = Scene()
    count = sum(map(len, layers))*rounds
    per_round = timing["syndrome_round_duration_ns"]
    final_ns = timing["memory_experiment"]["final_data_measurement_ns"]
    total_ns = timing["memory_experiment"]["total_duration_ns"]
    _need(count == 96 and rounds*per_round + final_ns == total_ns, "Invalid slot count or memory timing")
    _text(s, 41, 11, "X row: check → data   ·   Z row: data → check", 21, NAVY, True, "left")
    _text(s, 1159, 11, "Each cell is one CX slot; time runs right.", 21, GRAY, align="right")
    for r in range(rounds):
        left = 103+355*r
        wash = BLUE_WASH if r == 0 else LIGHT
        s.rect(left, 51, 345, 39, fill=wash)
        _text(s, left+172, 54, f"ROUND {r+1}", 24, BLUE if r == 0 else NAVY, True)
        for layer, pairs in enumerate(layers):
            x = left+42+87*layer
            _text(s, x, 95, f"L{layer+1}", 21, GRAY, True)
            by_check = {_pair_parts(pair)[0]: (pair, _pair_parts(pair)[1]) for pair in pairs}
            for j, check in enumerate(CHECKS):
                pair, data = by_check[check]
                y = 143+34*j
                selected = (r, layer) == (0, 0) and pair in MOTIF
                s.rect(x-39, y-15, 78, 30, fill=BLUE if selected else ROLE_WASH[check[0]])
                _text(s, x, y-15, data, 22, WHITE if selected else BLUE, True)
    for j, check in enumerate(CHECKS):
        _text(s, 65, 143+34*j-15, check, 23, ROLE_COLOR[check[0]], True)
    s.rect(41, 406, 1117, 54, fill=BLUE_WASH)
    _text(s, 62, 414, "E7 REPLACES ONLY ROUND 1 / LAYER 1:", 22, NAVY, True, "left")
    _text(s, 1137, 411, _motif_label(), 30, BLUE, True, "right")
    _text(s, 600, 467, f"Simulation clock: {rounds} × {per_round} ns + {final_ns} ns final data readout = {total_ns} ns", 18, GRAY)
    return _slide("Three rounds give 96 CNOT slots per shot", s,
        "Reconstructed — all 96 scheduled CX slots; reset, Hadamard and readout layers are outside this grid.",
        """
        This picture expands the schedule across the whole shot rather than showing one round on
        repeat. Read one column as a parallel layer. A cell gives the data partner for the check
        named on the left. Use the check type to recover the direction of its CNOT. Four such
        columns make thirty-two gates in one round, and the three rounds make ninety-six slots.
        There are still ancilla resets, basis rotations and measurements around those columns. The
        simulation clock counts three rounds and a final data measurement; it is a timing label
         for the software experiment, not the duration of the driven motif. Notice the two blue
        cells in the first column. E7 replaces those particular occurrences by one four-mode
        process, not those row labels everywhere else. The same data and check labels recur in
        later rounds, and those later ideal CX slots stay in the schedule with the declared noise
        and leakage continuation.
        """,
        "Are both highlighted gates also replaced in round two?",
        "No. The joint insertion is only in round one, layer one.",
        SCHEDULE, TIMING, PRIMARY, Z_MEMORY, E7_WINDOW, E7)


def circuit_insertion_overview():
    """Show the local physical insertion in the verified three-round circuit."""
    layers, rounds, _ = _schedule(_json(CODE))
    count = sum(map(len, layers))*rounds
    selected_slots = []
    s = Scene()

    _text(s, 40, 10, "ONE BB8 MEMORY SHOT  ·  16 QUBITS", 23, BLUE, True, "left")
    _text(s, 40, 46, "Data preparation → three syndrome rounds → final data readout", 20, NAVY, align="left")
    for r in range(rounds):
        first = 109 + 238*r
        s.rect(first-25, 89, 218, 36, fill=BLUE_WASH if r == 0 else LIGHT)
        _text(s, first+84, 94, f"ROUND {r+1}  ·  32 CX", 19, BLUE if r == 0 else GRAY, True)
        for layer, pairs in enumerate(layers):
            x = first + 56*layer
            _text(s, x, 133, f"L{layer+1}", 17, GRAY, True)
            partners = {_pair_parts(pair)[0]: (pair, _pair_parts(pair)[1]) for pair in pairs}
            for j, check in enumerate(CHECKS):
                y = 174 + 26*j
                pair, data = partners[check]
                selected = (r, layer) == (0, 0) and pair in MOTIF
                if selected:
                    selected_slots.append((x+24, y))
                s.rect(x-24, y-11, 48, 22, fill=ORANGE if selected else LIGHT,
                       stroke=None if selected else LINE)
                _text(s, x, y-11, data, 17, WHITE if selected else GRAY, selected)
    _need(count == 96 and len(selected_slots) == len(MOTIF) == 2, "Unexpected CX count or insertion location")
    for j, check in enumerate(CHECKS):
        _text(s, 57, 163+26*j, check, 18, ROLE_COLOR[check[0]], True)

    # Route the two highlighted slots to the inset through the column gap
    # and the whitespace below the grid, without crossing any other cell.
    elbow = selected_slots[0][0]+4
    for x, y in selected_slots:
        s.line(x, y, elbow, y, ORANGE, 1.8)
    s.poly([(elbow, min(y for _, y in selected_slots)), (elbow, 379), (803, 379), (803, 265)],
           stroke=ORANGE, width=1.8)
    s.arrow(803, 265, 833, 265, ORANGE, 1.8)

    s.rect(833, 10, 333, 411, fill=ORANGE_WASH, stroke=ORANGE, width=1.5)
    _text(s, 999, 24, "ZOOM  ·  ROUND 1 / LAYER 1", 18, ORANGE, True)
    _text(s, 999, 68, f"{len(selected_slots)} of {count}", 53, ORANGE, True)
    _text(s, 999, 137, "CNOT slots replaced", 24, NAVY, True)
    _text(s, 999, 175, _motif_label(), 20, ORANGE, True)
    for i, wire in enumerate(q for pair in MOTIF for q in pair):
        node = _node(wire)
        y = 226 + 36*i
        _text(s, 847, y-12, node, 18, ROLE_COLOR[node[0]], True, "left")
        s.line(887, y, 1148, y, GRAY, 1.5)
    s.rect(921, 208, 188, 145, fill=WHITE, stroke=ORANGE, width=2)
    _text(s, 1015, 239, "Joint physical\nprocess at a", 22, ORANGE, True)
    _text(s, 999, 373, "One block on four wires", 20, NAVY, True)

    _text(s, 40, 391, "Each tile is one CNOT.  X check → data;  data → Z check.", 18, GRAY, align="left")
    _text(s, 40, 418, "Each round: ancilla reset + X-check H → L1–L4 → X-check H + readout", 17, GRAY, align="left")
    s.rect(40, 453, 1126, 38, fill=LIGHT)
    _text(s, 603, 459, f"The other {count-len(selected_slots)} CNOT slots keep the circuit-level model. SI1000 stays scheduled.", 20, NAVY, True)

    return _slide("Only two of 96 CNOT slots change in BB8", s,
        "Reconstructed — one tile per verified CNOT slot; non-CNOT operations are summarized around the grid.",
        "Start with the whole shot at left. Eight data qubits and eight check ancillas participate. Read each round across its four parallel layers: each column has eight disjoint CNOTs, for thirty-two per round and ninety-six in total. The row gives the check and the tile names its data partner. Ancilla resets, Hadamards and measurements are still part of each round, with data preparation before the rounds and final data readout after them. Now follow the two orange tiles in the first column to the zoom. Only X0 to D4 and X1 to D5 in round one, layer one are replaced. For a given multiplier a, the four-transmon Hamiltonian generates one joint process for those four wires. The same pair labels recur in later rounds as ordinary circuit-level slots under the declared leakage rules. The other ninety-four slots and the scheduled SI1000 noise keep their roles in the full experiment.",
        "Is the first CNOT layer replaced as a whole?",
        "No. Only two of its eight CNOTs are replaced together by one block. The six other gates in that layer stay on the circuit schedule.",
        SCHEDULE, CODE, PRIMARY, Z_MEMORY, E7_WINDOW, PART8, "docs/PART_6_SCHEDULED_WINDOW.md")


def _score(records):
    s = Scene()
    raw, detectors, _ = records["X"]
    points = (255, 506, 757, 1008)
    detector_groups = ("m₁", "m₂ ⊕ m₁", "m₃ ⊕ m₂", "H b ⊕ m₃")
    for i, (x, raw_count, detector_count) in enumerate(zip(points, raw, detectors, strict=True)):
        _text(s, x, 14, f"ROUND {i+1}" if i < 3 else "FINAL DATA", 20, NAVY, True)
        _text(s, x, 42, f"{raw_count} {'check' if i < 3 else 'data'} bits", 19, GRAY)
        if i < 3:
            s.arrow(x+83, 34, points[i+1]-85, 34, color=LINE, width=3)
        s.arrow(x, 72, x, 97, color=GRAY)
        s.rect(x-105, 104, 210, 72, fill=BLUE_WASH)
        _text(s, x, 109, detector_groups[i], 23, BLUE, True)
        _text(s, x, 143, f"{detector_count} detector bits", 18, BLUE)
    _text(s, 36, 34, f"{sum(raw)} raw bits", 20, NAVY, True, "left")
    _text(s, 36, 122, "Converter", 19, BLUE, True, "left")
    _rule(s, 255, 189, 1008, BLUE, 2)
    for x in points:
        s.line(x, 176, x, 189, color=BLUE, width=2)
    _text(s, 600, 201, "mᵣ: 4 check bits in round r    ·    H: HX or HZ in the memory basis    ·    b: 8 final data bits", 20, NAVY, True)
    _rule(s, 36, 238, 1164)
    _text(s, 278, 247, f"{sum(detectors)} detector bits → BP+OSD", 22, BLUE, True)
    s.arrow(280, 283, 280, 324, color=BLUE, width=3)
    _text(s, 281, 331, "2 predicted flips", 24, BLUE, True)
    _text(s, 920, 247, "Final data → 2 logical parities", 22, NAVY, True)
    for i, (basis, (_, _, logical)) in enumerate(records.items()):
        parities = [" ⊕ ".join(f"D{raw[-1]+k}" for k in logical[j]) for j in (0, 1)]
        _text(s, 920, 278+25*i, f"{basis}:  {parities[0]}   /   {parities[1]}", 18, ROLE_COLOR[basis])
    _text(s, 920, 331, "2 observed flips", 24, NAVY, True)
    s.arrow(404, 351, 504, 380, color=BLUE, width=3)
    s.arrow(796, 351, 696, 380, color=NAVY, width=3)
    s.rect(387, 389, 426, 47, fill=ORANGE_WASH)
    _text(s, 600, 394, "Either bit differs → one failure", 24, ORANGE, True)
    _text(s, 600, 451, "Failure rate = failed shots / complete three-round shots", 21, NAVY, True)
    return _slide("Logical failure is scored once per memory shot", s,
        "Mixed — counts and X/Z readout parities come from the frozen circuits; arrows show the scoring logic.",
        """
        A shot produces eight ancilla bits in each of three rounds and eight final data bits.
         Let mᵣ be the four check bits of the chosen basis in round r, H its check matrix, and b
         the final data word. The other four checks are measured but do not enter these parities.
        The first detectors compare the initial check results with their expected signs. The next
        eight compare consecutive rounds, and the last four combine last-round checks with the
        corresponding final data parities. The sixteen detector bits are kept even though their
        XOR is constrained: the converter has rank fifteen. The noiseless-reference convention
         is built into the converter. The two actual logical flips come from separate parities of final data, not from the detector
        word. The weight-four Z observable is the actual frozen parity, even though there is
        a weight-two representative of its logical class. The fixed decoder
        predicts two flips from detectors alone. If either prediction disagrees with the actual
        logical result, count one failed shot. Two wrong bits are still one failure, and the
        denominator is all complete shots rather than the number of logical qubits or rounds.
        """,
        "How many failures do two wrong logical predictions contribute?", "One failed shot.",
        PRIMARY, Z_MEMORY, CODE, P1 + "observable-map.json", CONTRACT,
         "docs/experiments/E8V_2026-11-10_reachable-decoder-comparison/decoder_domain_note.md")


def _decoder():
    s = Scene()
    _text(s, 36, 17, "TOY DETECTOR ERROR MODEL", 23, NAVY, True, "left")
    _text(s, 36, 67, "Candidate faults", 20, GRAY, align="left")
    _text(s, 36, 262, "Observed detectors", 20, GRAY, align="left")
    xs = (157, 313, 469)
    for i, js in enumerate(((0, 1), (1, 2), (0, 2))):
        for j in js:
            s.line(xs[i], 139, xs[j], 217, BLUE if i == 0 else GRAY, 3 if i == 0 else 2, i != 0)
    for i, x in enumerate(xs):
        s.circle(x, 120, 25, BLUE_WASH, BLUE, 2)
        _text(s, x, 102, ("f₁", "f₂", "f₃")[i], 26, BLUE, True)
        s.rect(x-25, 214, 50, 45, fill=ORANGE_WASH if i < 2 else LIGHT, stroke=ORANGE if i < 2 else LINE)
        _text(s, x, 219, str(int(i < 2)), 26, ORANGE if i < 2 else GRAY, True)
    _text(s, 36, 315, "Solid blue: f₁ flips detectors 1 and 2.", 22, BLUE, True, "left")
    _text(s, 36, 355, "f₂ and f₃ together also give (1, 1, 0).", 22, NAVY, align="left")
    s.line(567, 22, 567, 409, LINE, 2)
    for i, (head, text, color) in enumerate((
        ("1   BP exchanges messages", "Use the fault priors and detector bits\nto update how likely each fault is.", BLUE),
        ("2   OSD repairs an inconsistent guess", "Use BP’s ranking to find a fault pattern\nthat gives the observed parities.", PURPLE),
        ("3   Predict two logical flips", "Combine the logical effects of the\nchosen faults with XOR.", GREEN),
    )):
        y = 28 + i*125
        _text(s, 610, y, head, 24, color, True, "left")
        _text(s, 610, y+39, text, 22, NAVY, align="left")
    s.rect(36, 429, 1128, 47, fill=LIGHT)
    _text(s, 600, 438, "Two fault histories can agree on the detectors and disagree on the logical flips.", 22, NAVY, True)
    return _slide("BP+OSD infers faults, then predicts logical flips", s,
        "Pedagogical — invented fault graph and detector bits; the real decoder uses the frozen BB8 error model.",
        """
        The decoder's graph is a circuit-level detector error model. Its variables are candidate
        fault mechanisms, not the eight bare data positions. Each mechanism has a prior and a
         column that lists the detectors it flips. In this toy graph, the first fault alone flips
         the first two detectors. The second and third faults together do the same: their shared
         flip on detector three cancels. Product-sum belief propagation exchanges soft
        messages between faults and those detector constraints. The frozen BB8 decoder allows up
        to eighty parallel iterations and accepts a hard guess that reproduces the detector word.
        Otherwise, order-zero ordered statistics decoding uses BP reliabilities to prioritize
        columns and solves the binary constraints on an independent pivot set, without a higher
        order search. Then it combines the logical effects of the inferred mechanisms. The actual
        logical results are held back for scoring. Two histories can have the same detectors and
        different logical effects, so syndrome consistency alone does not ensure success. The
        decoder and its priors are frozen; leakage flags and inferred geometry do not enter it.
        """,
        "Can a syndrome-consistent fault guess still fail?", "Yes. It can predict the wrong logical effects.",
        DECODERS, X_DEM, Z_DEM, PART1, CONTRACT,
        "scripts/e7_pilot_worker.py", "https://arxiv.org/abs/2005.07016")


def _memory_bases():
    s = Scene()
    _text(s, 263, 18, "PREPARE DATA", 21, GRAY, True)
    _text(s, 512, 18, "3 SYNDROME ROUNDS", 21, GRAY, True)
    _text(s, 942, 18, "READOUT · ONE-QUBIT EXAMPLE", 21, GRAY, True)
    _rule(s, 40, 61, 1160)

    for y, basis, role, color, wash, prep, fault, flipped in (
        (145, "X", "Primary", GREEN, X_WASH, "|+⟩", "Z", "|−⟩"),
        (321, "Z", "Validation", PURPLE, Z_WASH, "|0⟩", "X", "|1⟩"),
    ):
        _text(s, 40, y-32, f"{basis} memory", 30, color, True, "left")
        _text(s, 40, y+8, role, 21, GRAY, align="left")
        s.line(304, y, 723, y, color, 3)
        s.circle(263, y, 41, fill=wash, stroke=color, width=2)
        _text(s, 263, y-25, prep, 34, color, True)
        for i, x in enumerate((405, 507, 609), 1):
            s.circle(x, y, 24, fill=WHITE, stroke=color, width=2.5)
            _text(s, x, y-15, str(i), 22, color, True)
        s.circle(723, y, 5, fill=color)
        _text(s, 710, y-51, f"Measure {basis}", 18, color, True, "right")
        for bit, yy, label, state, tone in (
            (0, y-36, "No error", prep, color),
            (1, y+36, f"{fault} error", flipped, ORANGE),
        ):
            s.line(723, y, 765, yy, tone, 3, dash=bool(bit))
            s.arrow(765, yy, 953, yy, tone, 3, dash=bool(bit))
            _text(s, 845, yy-31, label, 20, tone, True)
            _text(s, 992, yy-21, state, 29, tone, True)
            s.arrow(1023, yy, 1075, yy, tone, 2)
            s.circle(1111, yy, 26, fill=tone)
            _text(s, 1111, yy-17, str(bit), 24, WHITE, True)

    _rule(s, 40, 233, 1160)
    _rule(s, 40, 422, 1160)
    _text(s, 600, 434, "Both memories measure X and Z checks in every round.", 23, NAVY, True)
    _text(s, 600, 468, "The memory basis determines which checks enter the detector parities.", 19, GRAY)
    return _slide("The readout basis determines which error flips the bit", s,
        "Mixed — the two paths summarize the frozen BB8 circuits; the branches show single-qubit Pauli examples.",
        "Follow the green path first. X memory prepares all eight data wires in plus, runs three syndrome rounds, and measures the data in X. In the one-qubit example on the right, plus gives bit zero. A Z error takes plus to minus, which yields bit one. The purple path prepares zero and reads the data in Z. In that example, an X error takes zero to one. Read the dashed branches as basis examples rather than as a claim about when faults occur in the circuit. Either memory may encounter errors at many points. A Pauli Y flips either example readout, up to phase. An individual physical fault is not automatically a logical failure. Both BB8 circuits measure all eight check ancillas in each round. The converter combines the checks of the chosen basis with the appropriate final data readout to form detector parities. The two experiments thus share the schedule but probe different logical components.",
        "Does X memory measure only X checks?", "No. It measures both check types. Its declared detector parities use X checks and the final data outcomes in X.",
        PRIMARY, Z_MEMORY, CODE, CONTRACT)


def _run_rows():
    metric_path = P1 + "metrics.csv"
    actual = list(csv.DictReader(_read(metric_path).splitlines()))
    historical = list(csv.DictReader(_read(HISTORICAL).splitlines()))
    records = []
    counter = Counter()
    for row, ref in zip(actual, historical, strict=True):
        fields = ("arm_id", "estimate", "units", "uncertainty", "status")
        _need(all(row[k] == ref[k] for k in fields) and row["status"] == "PASS",
              "Local and historical sampled records do not agree")
        arm, seed = row["arm_id"].split("-seed-")
        match = re.fullmatch(r"95% Wilson CI \[([\d.]+);([\d.]+)\]; (\d+)/(\d+)", row["uncertainty"])
        _need(match is not None, "Missing baseline Wilson interval")
        lo, hi = map(float, match.group(1, 2))
        fail, shots = map(int, match.group(3, 4))
        p = float(row["estimate"])
        _need(lo < p < hi and p == fail/shots and shots == 20000, "Invalid baseline interval or count")
        records.append((arm, seed, fail, p, lo, hi))
        counter[arm] += 1
    _need(len(counter) == 3 and set(counter.values()) == {2}, "Expected three seeded baseline pairs")
    return records


def _baseline(records):
    s = Scene()
    primary_p = _json(NOISE)["primary"]["p"]
    decoder = _json(DECODERS)["primary"]["constructor_kwargs"]
    _text(s, 45, 20, f"X MEMORY  ·  THREE ROUNDS  ·  SI1000 p = {primary_p:g}", 22, GREEN, True, "left")
    _text(s, 45, 59, f"Primary: product-sum BP, up to {decoder['max_iter']} iterations; OSD order {decoder['osd_order']}",
          20, GRAY, align="left")
    _text(s, 45, 109, "Arm", 17, GRAY, True, "left")
    _text(s, 300, 109, "Seed", 17, GRAY, True, "left")
    _text(s, 400, 109, "Failed / 20,000", 17, GRAY, True, "left")
    _text(s, 855, 104, "Any-observable failure per shot · 95% Wilson", 19, GRAY, True)

    def x(rate):
        return 577 + (rate-.02)/.07*556

    groups = {
        "primary_si1000_bp_osd": ("SI1000 + BP+OSD", BLUE, "primary"),
        "primary_si1000_bp_lsd": ("SI1000 + BP+LSD", PURPLE, "decoder variant"),
        "generic_depolarizing_bp_osd": ("Depol. + BP+OSD", GRAY, "descriptive noise control"),
    }
    s.rect(40, 138, 1093, 81, fill=BLUE_WASH)
    for tick in range(2, 10):
        u = x(tick/100)
        s.line(u, 139, u, 390, color=LINE)
        _text(s, u, 398, f"{tick}%", 16, GRAY)
    for i, (arm, seed, fail, rate, lo, hi) in enumerate(records):
        y = 158+41*i
        name, color, role = groups[arm]
        if i % 2 == 0:
            _text(s, 45, y-11, name, 20, color, True, "left")
            _text(s, 45, y+17, role, 16, color, align="left")
        _text(s, 300, y-13, seed, 19, NAVY, align="left")
        _text(s, 400, y-13, f"{fail:,}", 19, NAVY, align="left")
        _rule(s, x(lo), y, x(hi), color, 3)
        for rate_end in (lo, hi):
            s.line(x(rate_end), y-6, x(rate_end), y+6, color=color, width=2)
        if arm == "primary_si1000_bp_lsd":
            s.rect(x(rate)-6, y-6, 12, 12, fill=WHITE, stroke=color, width=2)
        elif arm == "generic_depolarizing_bp_osd":
            u = x(rate)
            s.poly([(u, y-7), (u+7, y+6), (u-7, y+6)], fill=WHITE, stroke=color, width=2)
        else:
            s.circle(x(rate), y, 6, fill=color)
        if i in (1, 3):
            _rule(s, 45, y+21, 1133)
    _rule(s, 45, 438, 1152)
    _text(s, 600, 449, "All six local counts match the corrected historical record at the same seeds.",
          20, GREEN, True)
    return _slide("A fixed protocol makes the baseline reproducible", s,
        "Reconstructed — local P1 seed counts and pointwise 95% Wilson intervals; same-seed historical counts agree.",
        """
        The primary corrected reference is the three-round X memory under SI1000 at p equals
        point zero zero one, with no layout process inserted. The primary decoder uses product-sum
        belief propagation for at most eighty iterations in parallel and order-zero ordered
        statistics decoding. In the two highlighted repeats, the local replay found 1,601 and
        1,548 failures out of 20,000 shots per seed. The dots show rates and the capped bars are
        the archived pointwise Wilson intervals. The middle rows switch to BP plus localized
        statistics decoding. The last rows change the baseline noise to generic depolarizing
        noise, a descriptive control, not the matched-pair control introduced later. All six
        local repeats match the corrected historical counts using their registered seeds. Those
        historical and local runs must not be pooled as independent shots. This establishes the
        reproducible software comparison protocol, not the performance of a device or the
        equivalence of the two decoders.
        """,
        "Is the generic depolarizing run the matched-pair control?",
        "No. It changes baseline noise rather than matching the physical pair marginals.",
        P1 + "metrics.csv", P1 + "note.md", HISTORICAL, DECODERS, NOISE,
        "configs/bb8_baseline.json", CONTRACT)


def slides() -> list[Slide]:
    """Build the opening lecture scenes from the corrected local archive."""
    _qualification()
    code, cert, timing = (_json(path) for path in (CODE, CERT, TIMING))
    layers, rounds, records = _schedule(code)
    spacing = _json(SPACING)["geometry"]
    preflight = _json(PREFLIGHT)
    scales = _json(SWEEP)["scales"]
    matrix = (Path(ROOT) / MATRIX).read_bytes()
    _need(preflight["source_sha256"][MATRIX] == hashlib.sha256(matrix).hexdigest()
          and json.loads(matrix)["status"] == "OWNER_ACCEPTED_FINAL",
          "The nominal matrix is not the one pinned to the preflight")
    (nominal,) = (c for c in preflight["candidates"] if c["spacing_um"] == spacing["reference_spacing_um"])
    _need(nominal["units"] == "mm" and nominal["status"] == "PASS_ANALYTIC_POLYGONS_ONLY"
          and set(nominal["signal_wkt"]) == {_node(q) for pair in MOTIF for q in pair},
          "The E9S nominal geometry does not match the E7 support")
    return [
        _cover(nominal, layers[0]),
        _geometry_question(),
        _two_tests(scales, spacing),
        _q1_strength(scales, spacing["reference_spacing_um"]),
        _q2_spacing(preflight["candidates"], spacing),
        _factor_two(),
        _qldpc_family(),
        _toric(code, cert),
        _tanner(),
        _matrices(code, cert),
        _z_parity(),
        _check_circuits(),
        _memory_bases(),
        _frames(layers),
        _score(records),
        _decoder(),
        _slots(layers, rounds, timing),
        _baseline(_run_rows()),
    ]
