"""The BB8 local motif, extraction, and gate-model evidence.

Read compact archive exports at build time. No solver or dynamics code is used.
"""

import csv
import json
from hashlib import sha256
from math import isclose, pi, sin
import re

from visual import Slide, Scene, ROOT, NAVY, BLUE, GREEN, PURPLE, ORANGE, RED, GRAY, LIGHT, LINE, WHITE, text_width
from qec import circuit_insertion_overview


EXP = "docs/experiments"
E9S = f"{EXP}/E9S_2026-11-10_spacing-preflight/preflight.json"
GEOMETRY = f"{EXP}/E3_2026-11-06_deterministic-motif/s100/geometry.json"
GF = f"{EXP}/GF_2026-11-07_h2-p3-rs02"
GC = f"{EXP}/GC_2026-11-07_workstation-02"
E5 = f"{EXP}/E5_2026-11-08_nominal-dynamics-02"
E5_STATIC = f"{E5}/static.json"
E5_HAMILTONIAN = f"{E5}/sources/src/qldpc_study/hamiltonian.py"
II = f"{EXP}/BB8_2026-11-24_leakage-transport"
III = f"{EXP}/BB8_2026-11-24_cz-optimal-control"
IV = f"{EXP}/BB8_2026-11-24_joint-chronology"
V = f"{EXP}/BB8_2026-11-24_production-closure"
MESH = "docs/visualizations/glass_h12_p2"
MATRIX = "data/em/bb8_glass_h2_p3_final.json"
HARDWARE = "docs/HARDWARE_CONTRACT.md"
STACK = "docs/models/GLASS_TOP_GROUND_V1.md"
DYNAMICS = "docs/PART_5_HAMILTONIAN_DYNAMICS.md"
WINDOW = "docs/PART_6_SCHEDULED_WINDOW.md"
SWEEP = "configs/e8_coupling_sweep.json"
SWEEP_METHOD = "docs/PART_8_FIXED_CONTROL_COUPLING.md"
SCHEDULE = "reference/bb8-baseline/qualification/schedule.json"
WINDOW_REGISTRATION = f"{EXP}/E6W_2026-11-10_scheduled-window/registration.json"
PULSE_IV = f"{IV}/search/agent6-handoff.json"
FINALIST = f"{V}/motif/finalist-result.json"
CLOSEOUT = f"{V}/audit/final-closeout.md"
CAPS = f"{V}/motif/README.md"

# Registered motif gates, fractions before the display conversion to percent.
MIN_OVERLAP, MAX_MEAN, MAX_WORST = .99, .001, .001
INTENDED = {frozenset(("X0", "D4")), frozenset(("X1", "D5"))}
NODE_COLOR = {"X0": GREEN, "D4": BLUE, "X1": GREEN, "D5": BLUE}
PALE_BLUE, PALE_ORANGE = "#E1EEF9", "#FBEADC"
PALE_RED, PALE_GREEN = "#F9E6E4", "#E2F3EC"


def _json(source):
    return json.loads((ROOT / source).read_text(encoding="utf-8"))


def _csv(source):
    with (ROOT / source).open(encoding="utf-8", newline="") as f:
        return [{key.strip(): value.strip() for key, value in row.items()}
                for row in csv.DictReader(f)]


def _label(s, x, y, text, size=24, color=NAVY):
    s.text(x, y, text, size=size, color=color, bold=True, align="center")


def _swatch(s, x, y, text, color, size=19, dashed=False):
    if dashed:
        s.line(x, y + size / 2, x + 24, y + size / 2, color=color, width=2, dash=True)
    else:
        s.rect(x, y + 4, 24, 13, fill=color)
    s.text(x + 34, y, text, size=size)


def _formula(s, x, y, parts, size, color):
    """Native text runs with explicit baseline offsets for scripts."""
    for text, script in parts:
        factor = .64 if script else 1
        offset = {"sub": .43, "sup": -.05, "": 0}[script]
        if script:
            # A capital J overhangs its advance box to the left in this font.
            x += .15 * size
        s.text(x, y + size * offset, text, size=size * factor, color=color, bold=True)
        x += text_width(text, size * factor, bold=True) + (1.5 if script else 0)


def _series(s, points, color=BLUE, width=3, dash=False, markers=0):
    """Use native line segments, without closing the two ends of a curve."""
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        s.line(x1, y1, x2, y2, color=color, width=width, dash=dash)
    if markers:
        for x, y in points:
            s.circle(x, y, markers, fill=color, stroke=WHITE)


def _axes(s, box, xlim, ylim, x_ticks=(), y_ticks=(), tick_size=19):
    """Editable linear axes; tick lists are (numeric coordinate, label)."""
    left, top, right, bottom = box

    def x(v):
        return left + (right - left) * (v - xlim[0]) / (xlim[1] - xlim[0])

    def y(v):
        return bottom - (bottom - top) * (v - ylim[0]) / (ylim[1] - ylim[0])

    for value, label in y_ticks:
        v = y(value)
        s.line(left, v, right, v, color=LINE, width=1)
        s.text(left - 10, v - tick_size / 2, label, size=tick_size, color=GRAY, align="right")
    s.line(left, top, left, bottom, color=GRAY)
    s.line(left, bottom, right, bottom, color=GRAY)
    for value, label in x_ticks:
        u = x(value)
        s.line(u, bottom, u, bottom + 5, color=GRAY)
        s.text(u, bottom + 8, label, size=tick_size, color=GRAY, align="center")
    return x, y


def _single_ring(wkt):
    # The archived signal and clearance polygons have one closed exterior ring.
    ring = re.fullmatch(r"POLYGON\s*\(\(([^()]+)\)\)", wkt).group(1)
    points = [tuple(map(float, pair.split())) for pair in ring.split(",")]
    if points[0] != points[-1]:
        raise ValueError("Nominal polygon is not closed")
    return points


def _motif():
    source = next(row for row in _json(E9S)["candidates"] if row["spacing_um"] == 100)
    s = Scene()
    s.text(40, 17, "Patterned plane at z = 0", size=27, bold=True)
    s.text(630, 17, "Which pairs interact?", size=27, bold=True)
    s.rect(40, 52, 530, 390, fill=LINE)

    def xy(x, y):
        return 277 + 376 * x, 251 - 376 * y

    for wkt in source["clearance_wkt"].values():
        s.poly([xy(*point) for point in _single_ring(wkt)], fill=WHITE, stroke=WHITE)
    for name, wkt in source["signal_wkt"].items():
        s.poly([xy(*point) for point in _single_ring(wkt)], fill=NODE_COLOR[name], stroke=NODE_COLOR[name])
    centers = {"X1": (-.22, .26), "D5": (.22, .26), "X0": (-.22, -.26), "D4": (.22, -.26)}
    for name, center in centers.items():
        x, y = xy(*center)
        _label(s, x + (42 if center[0] < 0 else -42), y - 37, name, 21)

    # Dimension endpoints are metal tips in the WKT; leaders are overlays.
    x0, y0 = xy(-.01, -.26)
    x1, _ = xy(.01, -.26)
    for x in (x0, x1):
        s.line(x, y0 + 6, x, y0 + 27, color=PURPLE)
    s.line(x0, y0 + 27, x1, y0 + 27, color=PURPLE)
    _label(s, 277, y0 + 32, f"{source['intended_gaps_um'][0]:.0f} µm", 20, PURPLE)
    x0, top = xy(.22, .05)
    _, bottom = xy(.22, -.05)
    for y in (top, bottom):
        s.line(x0 + 6, y, x0 + 26, y, color=PURPLE)
    s.line(x0 + 26, top, x0 + 26, bottom, color=PURPLE)
    s.text(x0 + 34, top + 7, f"{source['row_edge_gaps_um'][0]:.0f} µm", size=20, color=PURPLE, bold=True)
    s.text(40, 448, "Green: X check", size=20, color=GREEN, bold=True)
    s.text(245, 448, "Blue: data", size=20, color=BLUE, bold=True)
    s.text(40, 473, "Gray: coplanar ground     White: clearance", size=18, color=GRAY)

    # Pair membership, not a trace/routing or strength plot.
    graph = {"X1": (738, 139), "D5": (1050, 139), "X0": (738, 296), "D4": (1050, 296)}
    pairs = [(a, b) for i, a in enumerate(graph) for b in list(graph)[i + 1:]]
    for a, b in pairs:
        wanted = frozenset((a, b)) in INTENDED
        s.line(*graph[a], *graph[b], color=BLUE if wanted else ORANGE, width=5 if wanted else 3, dash=not wanted)
    for name, (x, y) in graph.items():
        color = NODE_COLOR[name]
        s.rect(x - 47, y - 28, 94, 56, fill=PALE_GREEN if color == GREEN else PALE_BLUE, stroke=color, width=3)
        _label(s, x, y - 15, name, 27, color)
    s.line(661, 378, 711, 378, color=BLUE, width=5)
    s.text(728, 364, "2 intended links", size=25, bold=True)
    s.line(661, 425, 711, 425, color=ORANGE, width=3, dash=True)
    s.text(728, 411, "4 unwanted cross-pair terms", size=25)
    s.text(633, 462, "Island geometry: SQuADDS, row 2 (Shanto et al., 2024)", size=18, color=GRAY)
    return Slide(
        "Four Xmon islands model two BB8 links", s,
        "Mixed — SQuADDS cross: 210 µm center to tip, 30 µm arm width, 30 µm ground clearance. Pair graph is schematic.",
        "The left view reproduces the archived nominal layout at equal scale in both in-plane directions. Green islands are X checks; blue islands are data qubits. Each cross has a 210 µm center-to-tip reach and 30 µm-wide arms. The white regions are openings in the coplanar ground; the openings merge within each row, but the two islands are still electrically distinct. The horizontal metal-tip gap is 20 µm on each intended link. The 100 µm label is the gap between facing metal tips in adjacent rows, not the row-center pitch of 520 µm. The solid blue links represent CNOTs requested by the first BB8 layer, with X0 and X1 controlling D4 and D5 respectively. All four other capacitive pairs still enter the electrical model. The orange dashed lines identify those pairs; they are not wires or additional checks. This motif represents neighboring links, not a routed full BB8 chip.",
        "Which dimension changes in a spacing study?",
        "The 100 µm nominal inter-row metal-tip gap is the spacing variable. The intended 20 µm horizontal gap is held fixed.",
        [E9S, GEOMETRY, HARDWARE, STACK, 'configs/hardware.yaml', 'data/reference_devices.json',
         'https://doi.org/10.22331/q-2024-09-09-1465'],
    )


def _stack():
    s = Scene()
    s.rect(94, 71, 1012, 356, fill=LIGHT)
    _series(s, [(94, 71), (1106, 71), (1106, 427), (94, 427), (94, 71)], GRAY, 2, True)
    _label(s, 600, 24, "Exterior faces: V = 0 to approximate far-field decay", 27, GRAY)
    _label(s, 600, 83, "Vacuum", 23, GRAY)
    s.rect(239, 157, 722, 72, fill=PALE_ORANGE)
    s.rect(239, 229, 722, 115, fill=PALE_GREEN)
    s.line(239, 157, 961, 157, color=NAVY, width=6)
    _label(s, 600, 123, "Physical top ground  ·  z = +2.2 µm", 25)
    _label(s, 600, 181, "Glass: 2.2 µm  ·  εᵣ = 4.0 (assumed)", 26)
    for lo, hi, color in ((239, 375, NAVY), (416, 579, GREEN), (621, 784, BLUE), (825, 961, NAVY)):
        s.line(lo, 229, hi, 229, color=color, width=6)
    _label(s, 600, 241, "z = 0: signal islands and coplanar ground", 24)
    _label(s, 600, 290, "Silicon: 280 µm  ·  εᵣ = 11.45", 27)
    s.line(239, 344, 961, 344, color=GREEN, width=2)
    _label(s, 600, 354, "Bare silicon underside  ·  no backside metal", 24, GREEN)
    _label(s, 600, 440, "Vertical distances exaggerated", 20, GRAY)
    return Slide(
        "The glass cover carries a separate ground plane", s,
        "Conceptual — section of the archived glass-stack model; heights and clearances are not to scale.",
        "The top-view islands sit in the patterned plane at z = 0. In the glass model the same plane contains the coplanar ground, which is electrically distinct from the signal islands. Glass fills the openings and the entire 2.2 µm layer over the patterned plane without a vacuum gap. The finite top ground shares the coplanar ground reference; it is not a fifth dynamical mode. The generic glass permittivity of 4.0 is an explicit assumption, not a cryogenic material measurement. Beneath the patterned plane, a 280 µm silicon substrate has a bare underside facing vacuum. The chip footprint is 2.92 by 3.00 mm. An exterior vacuum region extends 1 mm beyond the modeled chip on each side, above and below. Its distant zero-potential faces approximate exterior decay. Moving the outer faces would test numerical truncation; moving the physical top ground would change the modeled device.",
        "Why are two kinds of V = 0 surfaces shown?",
        "The top and coplanar grounds are physical conductors in the model. The distant V = 0 faces close the numerical domain; they do not represent package metal.",
        [STACK, f"{GF}/geometry_plan.json", f"{GF}/config.json"],
    )


def _extraction():
    volt_source = f"{GF}/postpro/terminal-V.csv"
    energy_source = f"{GF}/postpro/domain-E.csv"
    voltages = [float(row["V_inc[i] (V)"]) for row in _csv(volt_source)]
    energy = float(_csv(energy_source)[0]["E_elec (J)"])
    terminals = _json(MATRIX)["terminal_order"]
    s = Scene()
    s.text(40, 17, "Excite one conductor per solve; hold the other three at 0 V.", size=28, bold=True)
    for i, voltage in enumerate(voltages):
        x = 40 + 285*i
        s.rect(x, 65, 265, 230, fill=LIGHT, stroke=LINE)
        _label(s, x+132.5, 75, f"{i+1} / Excite {terminals[i]}", 24, NODE_COLOR[terminals[i]])
        for j, (dx, cy) in enumerate(((68, 221), (193, 221), (68, 141), (193, 141))):
            cx = x+dx
            color = NODE_COLOR[terminals[j]] if i == j else GRAY
            s.poly([(cx-25, cy-5), (cx-5, cy-5), (cx-5, cy-25), (cx+5, cy-25),
                    (cx+5, cy-5), (cx+25, cy-5), (cx+25, cy+5), (cx+5, cy+5),
                    (cx+5, cy+25), (cx-5, cy+25), (cx-5, cy+5), (cx-25, cy+5)],
                   fill=color if i == j else WHITE, stroke=color, width=1.5)
            _label(s, cx+1, cy+27, f"{terminals[j]} · {'V' if i == j else '0 V'}", 16, color)
        _label(s, x+132.5, 269, f"V = {voltage:.5f} V", 19, NODE_COLOR[terminals[i]])
    s.arrow(600, 304, 600, 334, BLUE, 3)
    _label(s, 600, 340, "Normalize the four potential solutions, then integrate their energy products.", 25)
    _label(s, 319, 400, "q = CV    ·    U = ½ VᵀCV", 29, BLUE)
    _label(s, 880, 394, f"Solve 1:  C₁₁ = 2U₁ / V₁² = {2 * energy / voltages[0] ** 2 * 1e15:.4f} fF", 23, GREEN)
    _label(s, 880, 435, "Off-diagonals use cross-energy between solves.", 19, GRAY)
    return Slide(
        "Palace extracts capacitance from four voltage solves", s,
        "Mixed — schematic conductors show the four verified excitations; voltages and the X0 diagonal come from the archive.",
        "Read the panels left to right. In each solve one colored conductor is excited and three outlined conductors stay at zero, along with the common ground. The icons show the boundary conditions, not a field map. Palace uses continuous finite elements to solve the electrostatic dielectric equation for the potential. Divide each solution by its excitation voltage to define a unit-voltage basis field. The archived table reports 19.40954 V in all four solves, so using one volt directly with the exported energies would give the wrong capacitance. Follow the first solve down to the example: twice the stored X0 energy divided by the voltage squared gives the first diagonal. Off-diagonals come from the energy bilinear form between pairs of normalized solutions; four scalar energies alone cannot determine them. A separate diagnostic integrates normal electric displacement on both sides of each internal sheet. That charge estimate was not used to rescale the accepted matrix.",
        "Can you reconstruct all 16 entries just from the four stored scalar energies?",
        "No. The energies give the diagonals after voltage normalization; the off-diagonals require the cross-energy terms between different basis solutions.",
        [volt_source, energy_source, MATRIX, f"{GF}/config.json", f"{GF}/raw_result.json", "docs/PART_4_EM_CONVERGENCE.md"],
    )


def _mesh():
    source = f"{MESH}/gap_indicator.png"
    s = Scene()
    s.text(48, 14, "Conceptual h/p sketches", size=23, bold=True)
    s.rect(48, 59, 320, 181, fill=LIGHT)
    s.text(63, 70, "Smaller h → finer mesh", size=22, bold=True)
    s.text(63, 102, "Same order; more elements", size=18, color=GRAY)
    for x in (84, 231):
        s.poly([(x, 210), (x + 86, 210), (x + 43, 145), (x, 210)], stroke=BLUE, width=2)
    s.poly([(252.5, 177.5), (295.5, 177.5), (274, 210), (252.5, 177.5)], stroke=BLUE, width=2)
    s.arrow(184, 180, 216, 180, color=GRAY, width=2)

    s.rect(48, 252, 320, 231, fill=LIGHT)
    s.text(63, 263, "Larger p → higher order", size=22, bold=True)
    s.text(63, 295, "Same element; richer polynomial", size=17, color=GRAY)
    for x, p in ((76, 1), (224, 3)):
        s.rect(x, 331, 108, 90, fill=WHITE, stroke=LINE)
        points = [(x + 108 * u, 407 - 62 * (u if p == 1 else u*u*(3 - 2*u)))
                  for u in (i / 16 for i in range(17))]
        s.poly(points, stroke=PURPLE, width=3)
        _label(s, x + 54, 431, f"p = {p}", 19, PURPLE)
    _label(s, 208, 458, "1D polynomial example", 16, GRAY)

    s.text(398, 14, "Archived h12/p2 mesh and recovery indicator", size=26, bold=True)
    s.text(398, 47, "20 µm tip gap · 2.2 µm glass (two intervals) · vertical scale expanded", size=19, color=GRAY)
    s.image(393, 77, 780, 312, ROOT / source)
    s.rect(398, 394, 765, 89, fill=LIGHT)
    _swatch(s, 414, 405, "Smaller η (dark)", "#24113E", 19)
    _swatch(s, 623, 405, "Larger η (pale)", "#FFF4B4", 19)
    s.text(823, 405, "η per tetrahedron (log scale)", size=19, bold=True)
    s.text(414, 446, "Gray edges: tetrahedral cuts   ·   Color is not |E| or a certified error", size=21)
    return Slide(
        "Mesh refinement changes resolution, not spacing", s,
        "Mixed — editable h/p sketches and the archived h12/p2 tetrahedral section and recovery indicator.",
        "The left sketches contrast smaller elements at fixed order with a higher-order polynomial on an unchanged element. The 1D curves illustrate polynomial degree; neither is a solved or measured potential. The archived section on the right passes through the lower intended link one nanometer off the row center to avoid slicing along mesh faces. Gray edges are cuts through actual saved tetrahedra. The vertical scale is expanded: the glass is 2.2 µm thick and has planes at z = 0, 1.1 and 2.2 µm. Here h is a near-edge in-plane size target and p is the degree of the polynomial potential on the linear mesh. The colors show the saved energy-normalized recovery indicator for all four excitations, not electric-field magnitude, error density or a certified capacitance error. The image is from h12/p2; the selected extraction uses h2/p3. Neither numerical choice changes the 20 µm intended gap or the 100 µm inter-row spacing.",
        "Does changing h from 12 µm to 2 µm change either physical gap?",
        "No. h controls the near-edge mesh target. The underlying metal polygons and gaps remain fixed.",
        [source, f"{MESH}/README.md", f"{MESH}/provenance.json", f"{GF}/geometry_plan.json", f"{GF}/config.json"],
    )


def _convergence():
    comparison = f"{GC}/comparisons.csv"
    review = f"{GF}/convergence_review.json"
    records = {row["comparison"]: row for row in _csv(comparison)}
    evidence = _json(review)
    diagnostic = evidence["absolute_h12_to_h2_phase_diagnostic"]
    resources = evidence["resources"]
    hours, remainder = divmod(round(resources["launcher_seconds"]), 3600)
    minutes, seconds = divmod(remainder, 60)
    palace_peak = resources["solver_reported_peak_per_node"].split(", ")[1].removeprefix("Max. ")
    max_f01_mhz = max(map(abs, evidence["comparisons"]["h12_p3__h2_p3"]["isolated_f01_change_Hz"])) / 1e6
    audit = _json(f"{GF}/audit.json")
    changes = [float(records[name]["max_conditional_change_Hz"]) for name in
               ("h20_p3__h16_p3", "h16_p3__h12_p3")] + [diagnostic["max_conditional_change_Hz"]]
    s = Scene()
    s.text(60, 18, "Unwanted static conditional frequency", size=27, bold=True)
    s.text(60, 53, "Largest absolute change (Hz)", size=22, color=GRAY)
    x, y = _axes(s, (112, 106, 690, 301), (0, 3), (0, 100),
                  [(i + .5, label) for i, label in enumerate(("h20 → h16", "h16 → h12", "h12 → h2"))],
                  [(v, str(v)) for v in (0, 25, 50, 75, 100)], 19)
    for i, value in enumerate(changes):
        xc = x(i + .5)
        last = i == len(changes) - 1
        color = ORANGE if last else BLUE
        s.rect(xc - 45, y(value), 90, y(0) - y(value), fill=color)
        s.rect(xc - 40, y(value) - 31, 80, 27, fill=WHITE)
        _label(s, xc, y(value) - 30, f"{value:.2f}", 22, color)
    _swatch(s, 112, 347, "Same build · workstation", BLUE, 18)
    _swatch(s, 394, 347, "Mesh + build change · rs02", ORANGE, 18)

    s.rect(738, 18, 408, 352, fill=LIGHT)
    s.text(759, 32, "Selected h2/p3 run · rs02", size=24, bold=True)
    s.text(759, 72, "6 MPI ranks · 1 thread per rank", size=20)
    s.text(759, 103, f"{audit['tetrahedra'] / 1e6:.2f}M tetrahedra · {audit['H1_p3'] / 1e6:.2f}M H¹ DOFs", size=19)
    s.line(760, 140, 1124, 140, color=LINE)
    s.text(759, 152, f"{hours}h{minutes:02}m{seconds:02}s", size=30, color=BLUE, bold=True)
    s.text(759, 194, "Reconstructed launcher wall time", size=19)
    s.text(759, 232, f"{resources['peak_summed_RSS_GiB_after_monitor_handover']:.2f} GiB", size=30, color=BLUE, bold=True)
    s.text(759, 273, "Sampled peak summed RSS after handover", size=17)
    s.text(759, 299, "Whole-run RSS peak unavailable", size=17, color=GRAY)
    s.line(760, 326, 1124, 326, color=LINE)
    s.text(759, 337, f"Palace log: {palace_peak} peak/node (estimate)", size=18, color=GRAY)
    for left, title, status, color, fill in (
        (60, "h2/p3 linear solves", "All four converged", GREEN, PALE_GREEN),
        (430, "Mesh convergence", "Trend failed; not established", RED, PALE_RED),
        (800, "Glass domain study", "Variations not run", GRAY, LIGHT),
    ):
        s.rect(left, 389, 346, 63, fill=fill)
        _label(s, left + 173, 394, title, 22)
        _label(s, left + 173, 424, status, 19, color)
    _label(s, 600, 464, "Owner selected the h2/p3 energy matrix as the nominal input.", 22, BLUE)
    return Slide(
        "Linear solves passed; mesh accuracy is unresolved", s,
        "Reconstructed — archived p3 finite differences at 100 µm and separate rs02 launcher, monitor and Palace records.",
        "All four h2/p3 linear solves converged in 150–151 iterations and passed the extraction's algebraic checks. The registered mesh screen expected non-increasing changes over equal p3 refinement steps; the maximum unwanted static change instead grew from 14.55 to 33.95 Hz. Raising p from two to three on h12 shifted capacitance entries by up to 14.07 fF. The unequal h12-to-h2 step changed both mesh and executable build. Its 81.96 Hz movement corresponds to 3.09 × 10⁻⁵ rad over 60 ns, within the 0.005 rad guard, but is not a continuum error. "
        f"The maximum isolated f₀₁ movement was {max_f01_mhz:.2f} MHz, a separate observable. "
        "The reconstructed launcher wall time is 62,372.93 s; the log's maximum-rank Palace Total is 62,371.299 s. The monitor's sampled peak sums resident set sizes only after handover and may double-count shared pages. Palace reports a separate memory estimate per node in its own G notation. Mesh convergence was not established and glass domain variations were not run. The owner selected the energy matrix without rescaling it to the direct charge estimates, which remained about 5.1% lower.",
        "Did the last step passing an absolute phase guard clear the historical convergence screen?",
        "No. The registered trend failed, the build changed on the last step, and the glass domain study was not run. Nominal selection only fixed the downstream input.",
        [comparison, f"{GC}/note.md", review, f"{GF}/audit.json", f"{GF}/note.md", f"{GF}/monitor_handover.json",
         f"{GF}/solve.stdout.log", f"{GF}/owner_acceptance.json", MATRIX],
    )


def _matrix():
    data = _json(MATRIX)
    labels, values = data["terminal_order"], data["C_F"]
    s = Scene()
    s.text(52, 20, "Energy-derived C  (fF)", size=30, bold=True)
    s.text(1150, 24, "h2/p3  ·  nominal 100 µm", size=23, color=GRAY, align="right")
    left, top, w, h = 145, 102, 240, 65
    for j, name in enumerate(labels):
        _label(s, left + (j + .5) * w, 60, name, 25, NODE_COLOR[name])
    for i, row in enumerate(values):
        y = top + i * h
        _label(s, 98, y + 13, labels[i], 25, NODE_COLOR[labels[i]])
        for j, value in enumerate(row):
            x = left + j * w
            diagonal = i == j
            intended = frozenset((labels[i], labels[j])) in INTENDED
            fill = LIGHT if diagonal else PALE_BLUE if intended else PALE_ORANGE
            s.rect(x, y, w - 6, h - 6, fill=fill)
            number = f"{value * 1e15:+.5f}".replace("-", "−")
            _label(s, x + (w - 6) / 2, y + 12, number, 28)
    for x, color, label in ((145, LIGHT, "Self"), (282, PALE_BLUE, "Intended pair"), (535, PALE_ORANGE, "Unwanted cross-pair")):
        s.rect(x, 380, 25, 25, fill=color, stroke=LINE)
        s.text(x + 35, 378, label, size=22)
    s.rect(145, 431, 954, 47, fill=LIGHT)
    _label(s, 622, 437, "q = CV    ·    Branch mutual = −Cᵢⱼ    ·    Ground branch = row sum", 24)
    return Slide(
        "The signed Maxwell matrix retains every pair", s,
        "Reconstructed — all 16 archived entries converted to fF; colors encode classes, not magnitude.",
        "Read both axes in terminal order X0, D4, X1, D5. The table is the selected h2/p3 energy matrix: only the display units and rounding have changed. With the other terminal voltages held at zero, exciting one terminal produces positive charge on that terminal and induces negative charge on the others in this convention. That is why the diagonal entries are positive and the off-diagonals negative. A circuit mutual branch capacitance is the negative of its off-diagonal entry, while the branch to reference ground equals the sum across that row. The diagonals are much larger than any mutual term, but neither class of unwanted cross-pair entries is zero. The archive also preserves the full inverse in reciprocal farads. The signs, reciprocity and positive energy are consistency checks on the extracted network; the numerical differences between extractions and the driven dynamics still have to be assessed separately.",
        "Is the positive diagonal the capacitance of the branch to ground?",
        "No. In the grounded lumped network, the diagonal includes mutual contributions. Its row sum gives the branch capacitance to reference ground.",
        [MATRIX, f"{GF}/postpro/terminal-C.csv", f"{GF}/raw_result.json", HARDWARE],
    )


def _hamiltonian():
    inv = _json(MATRIX)["C_inverse_per_F"]
    s = Scene()
    s.text(40, 22, "Invert the full node matrix", size=28, bold=True)
    s.text(40, 68, "Cₙ = C + diag(Cⱼ)  →  Cₙ⁻¹", size=30, color=BLUE, bold=True)
    s.text(40, 117, "Cⱼ is set to zero in this model.", size=21, color=GRAY)
    s.text(40, 185, "One local term per mode", size=23, bold=True)
    _formula(s, 40, 222, (("4 E", ""), ("C", "sub"), (" n² − E", ""), ("J", "sub"),
                          ("(Φ) cos φ", "")), 31, BLUE)
    s.text(40, 295, "One charge term per link  (i < j)", size=23, bold=True)
    s.text(40, 331, "4e² (Cₙ⁻¹)ᵢⱼ nᵢnⱼ", size=31, color=PURPLE, bold=True)
    s.text(40, 380, f"X0–D4: inverse entry ≈ {inv[0][1] / 1e9:.4f} × 10⁹ F⁻¹", size=20)
    s.line(605, 26, 605, 411, color=LINE)
    _label(s, 892, 22, "Six terms connect four modes", 26)
    points = {"X0": (725, 274), "D4": (1065, 274), "X1": (725, 124), "D5": (1065, 124)}
    nodes = tuple(points)
    for intended in (False, True):
        for i, a in enumerate(nodes):
            for b in nodes[i+1:]:
                if (frozenset((a, b)) in INTENDED) == intended:
                    s.line(*points[a], *points[b], BLUE if intended else ORANGE, 4 if intended else 2.5, not intended)
    for name, (x, y) in points.items():
        color = NODE_COLOR[name]
        if name.startswith("X"):
            s.rect(x-30, y-25, 60, 50, fill=PALE_GREEN, stroke=color, width=2)
        else:
            s.circle(x, y, 27, fill=PALE_BLUE, stroke=color, width=2)
        _label(s, x, y-16, name, 24, color)
    _swatch(s, 650, 343, "Two intended terms", BLUE, 20)
    _swatch(s, 650, 378, "Four cross-pair terms", ORANGE, 20, dashed=True)
    s.rect(40, 431, 1120, 48, fill=PALE_BLUE)
    _label(s, 600, 440, "Flux tunes the Josephson term; microwave control drives charge n.", 23, BLUE)
    return Slide(
        "The inverse capacitance sets the charge interactions", s,
        "Mixed — the six links are verified model terms; line widths do not encode strength. The annotated coefficient uses the archived inverse.",
        "Start on the left: invert the complete node matrix, not one mutual capacitance at a time. Junction capacitance is set to zero in this model. A diagonal inverse element sets E_C = e²(Cₙ⁻¹)ᵢᵢ/2 for one mode. Point to any link on the right and match it to the pair formula on the left: its inverse-matrix entry multiplies the product of two charge operators. The two solid links join the intended pairs. The four dashed links are the terms we turn off in the no-parasitic Hamiltonian. The graph records which terms occur, not their strengths. The flux waveform changes the Josephson term on the active check. Microwaves separately drive charge, and the retained multilevel basis allows transitions outside zero and one. The physical comparator masks only four cross-pair coefficients after inversion, keeping the diagonal, intended coefficients, full-arm embedding and controls fixed. That does not rebuild pair marginals or represent another layout.",
        "Why not zero the unwanted entries of C before computing the inverse?",
        "Inversion would then change other charging coefficients too. The controlled comparison masks only the specified pair terms after inversion.",
        [MATRIX, DYNAMICS, f"{E5}/note.md", HARDWARE],
    )


def _hamiltonian_to_circuit():
    scales = _json(SWEEP)["scales"]
    schedule = _json(SCHEDULE)
    wire_pairs = (("X0", "D4"), ("X1", "D5"))
    first_layer = {(f"{entry['basis']}{entry['check_row']}", f"D{entry['data_q']}")
                   for entry in schedule["layers"][0]}
    wire_order = [wire for pair in wire_pairs for wire in pair]
    if not set(wire_pairs) <= first_layer or _json(MATRIX)["terminal_order"] != wire_order:
        raise ValueError("The illustrated insertion must match the frozen first layer and EM terminal order")
    other_slots = schedule["rounds"] * sum(map(len, schedule["layers"])) - len(wire_pairs)

    s = Scene()
    s.text(37, 13, "1   SCALE THE FOUR PARASITIC TERMS", 23, BLUE, True)
    s.text(48, 52, "H(a,t) = H₀(t) +", 31, NAVY, True)
    _formula(s, 347, 52, (("a H", ""), ("cross", "sub")), 31, ORANGE)
    s.text(48, 98, "H₀ keeps the two intended couplings and the drives.", 19, GRAY)
    x0, x1 = 76, 511
    s.line(x0, 144, x1, 144, LINE, 2)
    for a in scales:
        x = x0 + (x1-x0)*(a-scales[0])/(scales[-1]-scales[0])
        s.circle(x, 144, 5.5, ORANGE)
        _label(s, x, 158, f"{a:g}", 20, ORANGE)
    s.text(x0, 186, "Cross-pair terms off", 17, GRAY)
    s.text(x1, 186, "Nominal couplings", 17, GRAY, align="right")

    s.arrow(550, 102, 602, 102, BLUE, 3)
    s.text(643, 13, "2   COMPUTE ONE JOINT PROCESS", 23, BLUE, True)
    s.rect(641, 54, 521, 139, fill=PALE_BLUE, stroke=LINE)
    s.text(660, 65, "Evolve all four transmons with H(a,t).", 23, NAVY, True)
    s.text(660, 111, "Keep the live quantum states and leakage flags.", 19, NAVY)
    s.text(660, 154, "Same geometry and pulses at each value of a.", 19, GRAY)

    s.line(37, 219, 1163, 219, LINE, 1.5)
    s.text(37, 232, "3   REPLACE THE TWO CNOTs  ·  BB8 ROUND 1, LAYER 1", 23, BLUE, True)
    _label(s, 298, 271, "Original: two ideal CNOTs", 22)
    _label(s, 902, 271, "Replacement: one four-mode block", 22)
    ys = (318, 353, 388, 423)
    for wire, y in zip(wire_order, ys, strict=True):
        for start in (40, 637):
            s.text(start, y-14, wire, 20, NODE_COLOR[wire], True)
            s.line(start+58, y, start+488, y, GRAY, 1.5)
    for yc, yt in zip(ys[::2], ys[1::2], strict=True):
        s.line(300, yc, 300, yt, BLUE, 2.5)
        s.circle(300, yc, 5.5, BLUE)
        s.circle(300, yt, 10, WHITE, BLUE, 2)
        s.line(293, yt, 307, yt, BLUE, 2)
        s.line(300, yt-7, 300, yt+7, BLUE, 2)
    s.arrow(550, 371, 604, 371, ORANGE, 3)
    s.rect(766, 303, 286, 135, fill=PALE_BLUE, stroke=BLUE, width=2)
    _label(s, 909, 339, "Physical process at a", 23, BLUE)
    _label(s, 909, 380, "One block on all four wires", 17, NAVY)
    s.rect(37, 451, 1126, 36, fill=LIGHT)
    _label(s, 600, 456, f"The other {other_slots} CNOT slots, scheduled SI1000 noise and decoder stay fixed.", 20)

    return Slide(
        "The transmon Hamiltonian drives a two-CNOT replacement", s,
        "Mixed — the diagram compresses the circuit to the four selected wires; the gate locations and five coefficients are verified.",
        "Start at the orange term. The inverse capacitance supplies the four cross-pair charge interactions. Their nominal values are all multiplied by the same dimensionless coefficient a. Zero switches those four terms off, one uses their nominal values, and the three intermediate points test fractions of those values. The two intended couplings, local transmon terms and drive waveforms stay fixed. Geometry does not change.\n\n"
        "Follow the arrow to the right. For each setting, the time-dependent Hamiltonian generates a joint evolution of all four transmons. The circuit receives the resulting process with its surviving quantum states and leakage flags. Now look at the bottom: replace X0 to D4 and X1 to D5 together in round one, layer one. The other 94 CNOT slots retain the circuit-level model under the declared continuation, and the original SI1000 noise is applied once at its scheduled locations. Run the same memory and decoder to score logical failure. The next slides explain where the higher levels and pulses enter this local evolution.",
        "When a is zero, have we put the two ideal CNOTs back?",
        "No. The joint block still comes from multilevel dynamics with the intended couplings and the same pulses. Only the four parasitic terms are zero; the ideal SI1000 reference is separate.",
        [SWEEP, SWEEP_METHOD, MATRIX, SCHEDULE, WINDOW, "docs/PART_7_COHERENT_FLAG_PILOT.md"],
    )


def _spectrum():
    idle = _json(E5_STATIC)["models"]["9"]["isolated"][0]
    f01 = idle["f01_Hz"]
    alpha = idle["alpha_Hz"]
    f12 = f01 + alpha
    s = Scene()
    _label(s, 374, 15, "Harmonic oscillator", 28)
    _label(s, 861, 15, "Isolated X0 transmon at idle", 28, GREEN)
    _label(s, 374, 52, "Conceptual normalized reference", 20, GRAY)
    _label(s, 861, 52, "Archived E5 h2/p3 model · L9", 20, GRAY)
    s.text(77, 85, "(E − E₀)/(h f₀₁)", size=22, color=GRAY)

    def y(energy):
        return 381 - 128 * energy

    s.arrow(151, y(0), 151, 119, color=GRAY)
    for i in range(3):
        for left, right in ((158, 212), (585, 701)):
            s.line(left, y(i), right, y(i), color=LINE, dash=True)
        s.text(135, y(i) - 11, str(i), size=21, align="right", color=GRAY)
    for x, color, energies, gaps in (
        (219, GRAY, (0, 1, 2), ("1 unit", "1 unit")),
        (708, GREEN, (0, 1, 1 + f12 / f01),
         (f"f₀₁ = {f01 / 1e9:.6f} GHz", f"f₁₂ = {f12 / 1e9:.6f} GHz")),
    ):
        for i, energy in enumerate(energies):
            s.line(x, y(energy), x + 299, y(energy), color=color, width=3)
            s.text(x + 314, y(energy) - 15, f"|{i}⟩", size=25, color=color, bold=True)
        for i, label in enumerate(gaps):
            lower, upper = y(energies[i]), y(energies[i + 1])
            s.arrow(x + 33, lower - 8, x + 33, upper + 8, color=color, width=2)
            s.text(x + 54, (lower + upper) / 2 - 15, label, size=24, color=color, bold=True)

    s.rect(76, 420, 1048, 62, fill=PALE_GREEN)
    alpha_label = f"{alpha / 1e6:.3f}".replace("-", "−")
    _label(s, 600, 429, f"Transmon anharmonicity: α = f₁₂ − f₀₁ = {alpha_label} MHz", 24, GREEN)
    _label(s, 600, 457, "A spectrally selective drive can distinguish the two transitions.", 18)
    return Slide(
        "Anharmonicity separates the transmon transitions", s,
        "Mixed — conceptual harmonic reference with unit spacing; isolated idle X0 model levels on the same normalized scale.",
        "A harmonic oscillator has identical spacings between adjacent levels. The left ladder is a conceptual reference: its ground is set to zero and its spacing to one unit, using the X0 first transition as the common energy unit. Here h in the axis label is Planck's constant. The right ladder uses the archived isolated X0 model at idle, not a device measurement or a dressed pair spectrum. The source reports f₀₁ and the difference α = f₁₂ − f₀₁, so adding α to f₀₁ gives the second transition. The cosine Josephson potential softens relative to its quadratic approximation, bringing the upper transition slightly closer. The small displacement is shown to scale. The lowest two states encode a qubit. A drive centered on f₀₁ can distinguish that transition from f₁₂ if its bandwidth and strength are chosen appropriately; anharmonicity does not itself eliminate leakage.",
        "Why is a drive at the first transition less selective in a harmonic oscillator?",
        "Every adjacent harmonic transition has the same frequency. In the transmon the next transition is about 34.24 MHz below the first, which permits spectral selectivity.",
        [E5_STATIC, f"{E5}/note.md", E5_HAMILTONIAN, MATRIX, DYNAMICS],
    )


def _crossing():
    data = _json(E5_STATIC)
    scan = data["pair_flux_scans"]["0-1"]
    rows = [row for row in scan["rows"] if .195 <= row["flux_Phi0"] <= .24]
    s = Scene()
    s.text(45, 19, "Which states mix?", size=28, bold=True)
    s.text(438, 19, "X0–D4 two-mode restriction", size=27, bold=True)
    s.text(45, 61, "Check X0 first, data D4 second", size=21, color=GRAY)
    for x, state, label, fill, color in ((45, "|11⟩", "Both in |1⟩", PALE_BLUE, BLUE),
                                          (226, "|20⟩", "X0 is in |2⟩", PALE_GREEN, GREEN)):
        s.rect(x, 105, 157, 98, fill=fill)
        _label(s, x + 78.5, 114, state, 32, color)
        _label(s, x + 78.5, 160, label, 19)
    s.line(45, 231, 383, 231, color=LINE)
    s.text(45, 251, "Without coupling", size=22, bold=True)
    s.text(45, 282, f"Energies cross at Φ/Φ₀ ≈ {scan['isolated_11_20_crossing_flux']:.4f}.", size=20)
    s.text(45, 337, "With coupling", size=22, color=BLUE, bold=True)
    s.text(45, 369, "The states mix and a gap opens.", size=20)
    s.text(438, 62, "Offset (MHz)", size=21, color=GRAY)
    s.line(616, 74, 651, 74, color=BLUE, width=3)
    s.circle(634, 74, 4, fill=BLUE, stroke=WHITE)
    s.text(661, 62, "±½ selected gap", size=20)
    s.line(874, 74, 909, 74, color=GRAY, dash=True)
    s.text(919, 62, "±½ uncoupled detuning", size=20)
    flux_ticks = [.195, .2025, .21, .2175, .225, .2325, .24]
    x, y = _axes(s, (495, 109, 1148, 391), (.194, .241), (-40, 40),
                 [(v, f"{v:g}") for v in flux_ticks], [(v, str(v)) for v in (-40, -20, 0, 20, 40)])
    crossing = x(scan["isolated_11_20_crossing_flux"])
    s.line(crossing, y(40), crossing, y(-40), color=LINE, width=2, dash=True)
    for sign in (-1, 1):
        _series(s, [(x(r["flux_Phi0"]), y(sign * r["uncoupled_11_20_detuning_MHz"] / 2)) for r in rows], GRAY, 2, True)
        _series(s, [(x(r["flux_Phi0"]), y(sign * r["relevant_dressed_gap_MHz"] / 2)) for r in rows], BLUE, 3, markers=5)
    _label(s, 821, 426, "Check flux Φ/Φ₀", 23)
    _label(s, 821, 461, "Pointwise gap samples; no tracked four-body branches.", 19, GRAY)
    return Slide(
        "CZ uses the avoided crossing with a higher level", s,
        "Reconstructed — E5 pointwise gap samples and uncoupled detuning from the two-mode restriction.",
        "In the pair labels, the check comes first. Flux shifts its spectrum so the uncoupled |11⟩ and |20⟩ energies would cross near 0.2184 flux quanta. The capacitive interaction mixes them and opens a gap. At each flux sample, E5 diagonalized the Hamiltonian restricted to X0 and D4 and selected the two eigenstates with greatest weight in the instantaneous uncoupled |11⟩/|20⟩ subspace. The blue dots plot plus and minus half their frequency gap; the dashed lines use plus and minus half the uncoupled detuning. The lines guide the eye; they do not track eigenstate identity across flux or show four-body branches. In a driven CZ, the excursion can shift the conditional phase toward π after local phase corrections. The static gap alone does not certify adiabaticity or return to the idle-dressed computational subspace.",
        "Why can a CZ visit higher levels and still have low endpoint leakage?",
        "Leakage is judged after returning to idle. Higher-level admixture can develop during the excursion and return coherently by the end; the crossing alone does not prove that it did.",
        [E5_STATIC, f"{E5}/note.md", f"{E5}/sources/src/qldpc_study/controls.py", f"{III}/spectrum/README.md", DYNAMICS],
    )


def _cz2_knots():
    flux = _json(PULSE_IV)["diagnostic_pairs"]["CZ2"]["controls"]["flux"]
    finalist = _json(FINALIST)["finalist"]
    edit = finalist["edit"]
    if any(edit[k] != 0 for k in ("cz1_ns", "total_cz2_ns", "jump_ns", "fall_ns", "knee_Phi0", "landing_split_ns")):
        raise ValueError("Finalist needs more than hold redistribution to reconstruct CZ2")
    times = [t - flux["times_ns"][0] for t in flux["times_ns"]]
    times[2:4] = [t + edit["redistribute_ns"] for t in times[2:4]]
    values, shapes = flux["values_Phi0"], flux["shapes"]

    # The tracked compact handoff and edit are sufficient for a clean checkout.
    # Check against the producer's exact frozen receipt when local results exist.
    pin = finalist["frozen_candidate"]
    path = ROOT / pin["path"]
    if path.is_file():
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != pin["sha256"]:
            raise ValueError("Frozen CZ2 candidate hash mismatch")
        archived = json.loads(raw)["physical"]["controls"]["flux_Phi0"][1]
        knots = archived["local_knots_ns"]
        if (len(times) != len(knots) or not all(isclose(a, b, rel_tol=0, abs_tol=1e-11) for a, b in zip(times, knots))
                or values != archived["values_Phi0"] or shapes != archived["shapes"]):
            raise ValueError("Reconstructed CZ2 differs from the frozen controls")
    return times, values, shapes


def _wave_segments(times, flux, shapes):
    easing = {
        "linear": lambda u: u,
        "raised_cosine": lambda u: sin(pi * u / 2) ** 2,
        "quintic_smoothstep": lambda u: u**3 * (10 - 15 * u + 6 * u*u),
    }
    for t0, t1, f0, f1, shape in zip(times, times[1:], flux, flux[1:], shapes):
        n = 1 if f0 == f1 else 24
        yield [(t0 + (t1 - t0) * i / n, f0 + (f1 - f0) * easing[shape](i / n)) for i in range(n + 1)]


def _waveform():
    t, f, shapes = _cz2_knots()
    segments = list(_wave_segments(t, f, shapes))
    s = Scene()
    s.rect(54, 14, 1092, 82, fill=LIGHT)
    s.text(72, 27, "CNOT = Hₜ · CZ · Hₜ", size=28, bold=True)
    s.text(72, 63, "Ideal circuit sequence", size=20, color=GRAY)
    for p, name, color in ((38, "X1 control", GREEN), (73, "D5 target", BLUE)):
        s.text(611, p - 13, name, size=20, color=color, align="right")
        s.line(626, p, 1127, p, color=color)
    s.line(878, 38, 878, 73, color=BLUE, width=3)
    for p in (38, 73):
        s.circle(878, p, 6, fill=BLUE, stroke=BLUE)
    s.text(891, 42, "CZ", size=19, color=BLUE, bold=True)
    for u in (733, 1017):
        s.rect(u - 18, 56, 36, 33, fill=WHITE, stroke=NAVY, width=2)
        _label(s, u, 59, "H", 22)

    s.text(54, 109, "Finalist CZ₂ flux Φ/Φ₀", size=23, bold=True)
    s.rect(383, 103, 349, 34, fill=PALE_ORANGE)
    _label(s, 557.5, 108, "V diagnostic; not risk-scored", 20, ORANGE)
    s.text(1146, 109, "Time since CZ₂ start (ns)", size=20, color=GRAY, align="right")
    x, y = _axes(s, (114, 145, 1128, 292), (-12, 1105), (0, .26),
                 [(u, str(u)) for u in range(0, 1001, 200)], [(0, "0"), (.1, "0.10"), (.2, "0.20")])
    for points in segments:
        _series(s, [(x(u), y(v)) for u, v in points], GREEN, 3)
    for i, name in ((1, "A"), (3, "B")):
        _label(s, x((t[i] + t[i + 1]) / 2), y(f[i]) - 31,
               f"{name}: {f[i]:.5f} · {t[i + 1] - t[i]:.2f} ns", 21, GREEN)

    for left, right, i, j, title, lo, hi, ticks in (
        (105, 371, 0, 1, "Rise", 0, .227, [(0, "0"), (.2, ".20")]),
        (479, 745, 2, 3, "Step between holds", .20745, .20985, [(.208, ".208"), (.209, ".209")]),
        (853, 1128, 4, 6, "Two-piece fall", 0, .227, [(0, "0"), (.2, ".20")]),
    ):
        dt = t[j] - t[i]
        _label(s, (left + right) / 2, 339, title, 21)
        u, v = _axes(s, (left, 369, right, 451), (0, dt), (lo, hi),
                     [(0, "0"), (dt, f"{dt:g} ns" if dt == round(dt) else f"{dt:.2g} ns")], ticks, 17)
        for points in segments[i:j]:
            _series(s, [(u(time - t[i]), v(value)) for time, value in points], GREEN, 3)
    return Slide(
        "Target Hadamards turn a flux-driven CZ into CNOT", s,
        "Mixed — conceptual ideal circuit; reconstructed Campaign V finalist CZ2 waveform with local-time zooms.",
        "For a zero control, CZ does nothing to the target and the Hadamards cancel. For a one control, CZ applies Z to the target, and HZH equals X, the required conditional flip. In the driven model each target Hadamard is compiled into finite microwave rotations, and the controlled phase requires a phase reference. The plot shows only the X1 flux input for CZ2 on X1–D5, not the target microwaves or the entire motif. It uses Campaign IV knots and interpolation laws with the Campaign V finalist's archived 1.08 ns transfer from hold B to hold A. The total CZ2 duration is unchanged. The inter-slot idle edit adds 4 ns elsewhere in the schedule and is not on this local clock. The zooms show the short shaped edges, including the two-piece fall. Returning flux to zero specifies the control endpoint, not the return of quantum population or gate qualification.",
        "Are these two holds a measured pulse or the standalone CZ2 candidate?",
        "Neither. These knots specify the analytic X1 flux input for the Campaign V chronological finalist 8069cc23…, whose motif did not qualify.",
        [PULSE_IV, FINALIST, CAPS, CLOSEOUT, HARDWARE, DYNAMICS],
    )


def _quality():
    e5_source = f"{E5}/cases.csv"
    tail_source = f"{II}/em_sensitivity/h12_tail_result.json"
    initial, = [r for r in _csv(e5_source) if (r["context"], r["arm"], r["levels"], r["dt"], r["cutoff"])
                == ("sequence", "full", "9", "0.025", "22")]
    outcome = _json(tail_source)["outcome"]
    arms = (("E5 · h2/p3", "Initial short pulses", initial),
            ("Archive · h2/p3", "Selected h2 controls", outcome["archived_h2"]["same_dt"]["metrics"]),
            ("Campaign II · h12/p3", "Same frozen h2 controls", outcome["metrics"]))
    metrics = (("Target overlap", "average_target_overlap", MIN_OVERLAP, "≥"),
               ("Mean leakage", "average_final_leakage", MAX_MEAN, "≤"),
               ("Coherent worst loss", "worst_final_leakage", MAX_WORST, "≤"))
    s = Scene()
    _label(s, 600, 21, "Full two-CNOT endpoints  ·  same 100 µm glass geometry", 27)
    columns = (548, 784, 1033)
    for x, (label, _, cap, inequality) in zip(columns, metrics):
        _label(s, x, 77, label, 24)
        _label(s, x, 111, f"{inequality} {cap:.2%}", 22, GRAY)
    for i, (name, sub, row) in enumerate(arms):
        y = 150 + 80 * i
        s.rect(57, y, 1086, 68, fill=LIGHT if i == 0 else PALE_BLUE)
        s.text(74, y + 7, name, size=25, bold=True)
        s.text(74, y + 39, sub, size=20, color=GRAY)
        for x, (_, key, cap, inequality) in zip(columns, metrics):
            value = float(row[key])
            passed = value >= cap if inequality == "≥" else value <= cap
            _label(s, x, y + 15, f"{value:.2%}", 29, GREEN if passed else RED)
    s.line(58, 407, 1142, 407, color=LINE)
    _label(s, 600, 419, "Target overlap: Haar-average squared overlap with the ideal output, without postselection.", 20)
    _label(s, 600, 452, "Last two rows hold waveform, frame and L9/N22/0.0125 ns fixed.", 21, GRAY)
    return Slide(
        "The frozen h2 controls did not transfer to h12", s,
        "Reconstructed — full-arm endpoints; only the bottom two rows are the matched fixed-control replay.",
        "Target overlap is the unpostselected Haar average over pure computational inputs: average |⟨Uψ|Mψ⟩|², where U is the ideal two-CNOT action and M is the computational return map. We do not renormalize surviving population. The initial E5 sequence used a 60 ns sinusoidal-squared flux excursion and 20 ns Gaussian rotations. It missed the target overlap and left substantial leakage. The later archived h2 controls improved the model substantially but fell short of the displayed goals. The controlled comparison is the bottom two rows, where the h12 replay keeps the h2 physical charge-drive coefficients, timing, and frame, with nine retained levels per node, charge cutoff 22 and a 0.0125 ns step. The full two-CNOT overlap falls to 6.58%. The unpostselected correct basis-output probability also falls from 99.44% to 25.33%, so a reference-phase difference alone does not explain the drop. Both extractions describe exactly the same 100 µm geometry, and the solver build also differs, so this is not a spacing point or an isolated mesh-error estimate. A separate h12 retuning campaign asks a different question.",
        "Which two rows isolate changing the archived extraction at fixed controls?",
        "Compare archived h2/p3 with the Campaign II h12/p3 replay. The E5 row uses earlier pulses and different timestep settings.",
        [e5_source, f"{E5}/note.md", f"{E5}/sources/src/qldpc_study/dynamics.py", tail_source, f"{II}/em_sensitivity/README.md", CAPS],
    )


def _loss_spectrum():
    result = _json(FINALIST)["finalist"]["spectral_loss"]
    eigenvalues = result["loss_spectrum"]
    mean, worst = result["average_final_leakage"], result["worst_final_leakage"]
    # Audit reports the maximum diagonal separately, rounded as a fraction.
    basis = .00287312
    s = Scene()
    s.text(58, 18, "Endpoint leakage (%)", size=26, bold=True)
    s.text(720, 21, "Constructive interference", size=25, bold=True)
    x, y = _axes(s, (106, 81, 681, 350), (.35, 16.75), (0, .42),
                  [(i, str(i)) for i in (1, 4, 8, 12, 16)], [(i / 10, f"{i / 10:.2f}") for i in range(5)])
    for i, value in enumerate(eigenvalues, 1):
        s.rect(x(i) - 14, y(100 * value), 28, y(0) - y(100 * value), fill=RED if i == len(eigenvalues) else BLUE)
    s.line(x(.35), y(100 * MAX_WORST), x(16.75), y(100 * MAX_WORST), color=RED, width=2, dash=True)
    s.text(720, 57, "Toy: both paths reach the same leak state |ℓ⟩", size=18, color=GRAY)
    s.text(736, 114, "From |a⟩", size=21, color=BLUE, bold=True)
    s.text(736, 166, "From |b⟩", size=21, color=PURPLE, bold=True)
    s.arrow(891, 128, 1001, 128, BLUE, 4)
    s.arrow(891, 180, 1001, 180, PURPLE, 4)
    s.text(1028, 138, "In phase", size=20, color=ORANGE, bold=True)
    s.arrow(934, 207, 934, 231, GRAY, 2)
    s.arrow(814, 256, 924, 256, BLUE, 4)
    s.arrow(924, 256, 1034, 256, PURPLE, 4)
    s.text(720, 286, "Add amplitudes, then square the norm.", size=20, bold=True)
    s.text(720, 318, "Arrow lengths are illustrative.", size=18, color=GRAY)
    _label(s, 390, 382, "16 sorted loss eigenvalues · V finalist", 21)
    s.line(36, 424, 1164, 424, LINE)
    _label(s, 600, 440, f"Mean {mean:.5%}   ·   Largest basis loss {basis:.4%}   ·   Coherent worst {worst:.4%}   ·   Cap {MAX_WORST:.2%}", 22)
    return Slide(
        "A superposition can leak more than any basis state", s,
        "Mixed — saved Campaign V loss spectrum at left; illustrative weighted amplitude arrows at right.",
        "Start on the right. Two basis components in one normalized superposition can both leak to the same state. If their weighted amplitudes point in the same complex-plane direction, add them head to tail and square the length. The positive cross term is why it need not agree with a mixture of the two basis inputs. Opposite phases could instead cancel; the arrows are illustrative, not measured amplitudes. On the left, M = V†W maps the computational inputs back to the dressed computational space. The loss operator I − M†M measures the missing norm without postselection. Its trace divided by 16 gives mean leakage, its largest diagonal gives the largest basis-state loss, and its largest eigenvalue gives the coherent worst. The saved finalist reaches 0.3869% versus a largest basis loss of 0.2873%. Mean and coherent worst exceed the applicable 0.10% limits. A terminal frame update can change overlap without changing this loss spectrum.",
        "Why is the largest diagonal entry of I − M†M not enough?",
        "It covers only individual basis states. The largest eigenvalue allows coherent superpositions, including interference governed by the off-diagonal entries.",
        [FINALIST, CLOSEOUT, CAPS, DYNAMICS],
    )


def _final_status():
    diagnosis = f"{V}/diagnosis/iv_primary.json"
    endpoints = f"{V}/endpoint_summary.csv"
    cuts = _json(diagnosis)["boundaries"]
    losses = [100 * cuts[i]["fixed_inputs"]["final_worst"]["leakage"] for i in (13, 17, 19)]
    rows = {row["measurement"]: row for row in _csv(endpoints)}
    final = rows["V_L9_motif_final"]
    common = rows["V_L9_motif_final_common"]
    matched_iv, matched_v = (rows[key] for key in ("campaign_IV_motif_reference", "V_selected_same_grid_motif"))
    if matched_iv["numerical_role"] != matched_v["numerical_role"]:
        raise ValueError("IV/V retiming comparison lost its matched grid")
    improvement = 1 - float(matched_v["coherent_worst_leakage"]) / float(matched_iv["coherent_worst_leakage"])
    s = Scene()
    s.text(50, 15, "IV: follow one fixed input", size=28, bold=True)
    s.text(641, 15, "V: h12/p3 finalist endpoint", size=28, bold=True)
    s.text(50, 54, "Idle-dressed leakage (%) at saved cuts", size=21, color=GRAY)
    s.text(641, 54, "Native frame · no postselection", size=21, color=GRAY)
    _swatch(s, 53, 87, "IV final-worst input (fixed at every cut)", BLUE, 18)
    x, y = _axes(s, (93, 127, 574, 272), (0, 3), (0, 4.2), y_ticks=[(i, str(i)) for i in range(5)], tick_size=17)
    for i, (value, cut) in enumerate(zip(losses, ("CZ₂ hold A", "CZ₂ fall", "After post pulses"))):
        u = x(i + .5)
        s.rect(u - 31, y(value), 62, y(0) - y(value), fill=BLUE)
        s.text(u, 284, cut, size=18, align="center")
        _label(s, u, 310, f"{value:.4f}%", 20, BLUE)
    s.line(608, 78, 608, 339, color=LINE)
    s.text(992, 89, "Value", size=18, color=GRAY, align="right", bold=True)
    s.text(1129, 89, "Gate", size=18, color=GRAY, align="right", bold=True)
    for i, (label, key, cap, inequality) in enumerate((
        ("Target overlap", "overlap", MIN_OVERLAP, "≥"),
        ("Mean leakage", "mean_leakage", MAX_MEAN, "≤"),
        ("Coherent worst", "coherent_worst_leakage", MAX_WORST, "≤"),
    )):
        p = 115 + 57 * i
        value = float(final[key])
        passed = value >= cap if inequality == "≥" else value <= cap
        s.rect(641, p, 505, 49, fill=PALE_GREEN if passed else PALE_RED)
        s.text(656, p + 10, label, size=21, bold=True)
        s.text(992, p + 10, f"{value:.4%}", size=21, bold=True, align="right", color=GREEN if passed else RED)
        s.text(1129, p + 11, f"{inequality} {cap:.2%}", size=19, align="right")
    s.text(641, 308, f"Archived-common frame overlap: {float(common['overlap']):.2%}", size=20, color=GRAY)
    _label(s, 600, 350, f"Matched L7 retiming reduced worst endpoint loss by {improvement:.2%}.", 22)
    _label(s, 600, 380, "Half-step check stops at CZ₂ fall; no full endpoint holdout.", 21, RED)
    s.rect(50, 414, 1097, 65, fill=LIGHT)
    _label(s, 600, 420, "Next: original h2/p3 archive for one-window conditional risk", 24, BLUE)
    _label(s, 600, 452, "Campaign V’s h12/p3 finalist did not supply those risk inputs.", 20, GRAY)
    return Slide(
        "The h12 finalist still fails both leakage limits", s,
        "Reconstructed — IV checkpoints on one fixed input and the separate, final V L9 endpoint.",
        "In the IV trajectory, keep the final-worst input fixed at every cut. Its leakage falls from 3.4943% at the first CZ2 hold to 0.3540% at the fall, then rises to 0.4246% after the D5 post rotations. These are changes in one coherent evolution, not independent fault rates. On the matched L7 grid, the V timing edits cut coherent worst endpoint loss by 8.71%. The L9 finalist also changes the basis truncation and phase selection, so it is a separate diagnostic. Its native 99.51% unpostselected Haar-average overlap passes, but both leakage goals fail. Placing the same endpoint in the archived-common frame gives 23.34% overlap without changing leakage. The independently checked half-step trajectory stops at CZ2 fall before the target post rotations and settling; the settled time, basis and crossed holdouts are missing. No prospective candidate risk or spacing result was admitted. The next section returns to the original h2/p3 endpoints at the same 100 µm geometry. The historical single-window risk is conditional on that archive and the chosen leakage-response and circuit models; the Campaign V h12/p3 finalist never replaced those endpoints.",
        "Does 99.51% overlap and a passed prefix check qualify the full gate motif?",
        "No. Both endpoint leakage gates fail, and the finer check ended before the final endpoint. The saved diagnostic cannot qualify prospective logical risk or spacing.",
        [diagnosis, endpoints, FINALIST, CAPS, f"{V}/validation/agent4-8069-diagnostic.md", CLOSEOUT, WINDOW, WINDOW_REGISTRATION],
    )


def slides() -> list[Slide]:
    """Build the lecture scenes, in deck order, from archived inputs."""
    return [build() for build in (
        _motif, _stack, _extraction, _mesh, _convergence, _matrix,
        _hamiltonian, _hamiltonian_to_circuit, circuit_insertion_overview,
        _spectrum, _crossing, _waveform, _quality, _loss_spectrum, _final_status,
    )]
