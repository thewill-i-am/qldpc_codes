"""Archived results, literature comparisons, and the spacing decision."""

import csv
import json
from math import log10
from pathlib import Path

from visual import Slide, Scene, ROOT, NAVY, BLUE, GREEN, PURPLE, ORANGE, RED, GRAY, LIGHT, LINE, WHITE


FINAL = "docs/final/BB8_FINAL_2026-11-10"
EXP = "docs/experiments/BB8_2026-11-24_"
PRE_EM = EXP + "pre-em-campaign"
CLOSURE = EXP + "scientific-closure"
BRAVYI = EXP + "bravyi_benchmark_reproduction"
GRID = f"{FINAL}/coupling_grid.csv"
DECODER_GRID = f"{PRE_EM}/decoder/decoder_grid.csv"
PAIRED = f"{FINAL}/paired_counts.csv"
FRAMED = f"{CLOSURE}/exact_risk/contrasts.csv"
DIFFERENCES = f"{CLOSURE}/power/archived_differences.csv"
BB72 = f"{BRAVYI}/statistics/production/summary.csv"
DI_BELLA = f"{CLOSURE}/di_bella_versions/README.md"
SPACING = EXP + "joint-chronology/spacing/readiness.json"
GATE_METRICS = f"{PRE_EM}/spacing/spacing_results.json"

SCALES = (0.0, 0.25, 0.5, 0.75, 1.0)
SCALE_LABELS = ("0", "0.25", "0.50", "0.75", "1")
ARMS = ("correlated", "matched_independent")
FLOOR = 4e-4


def _csv(path: str) -> list[dict[str, str]]:
    with (Path(ROOT) / path).open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def _json(path: str) -> dict:
    return json.loads((Path(ROOT) / path).read_text(encoding="utf-8"))


def _axis(lo, hi, start, end):
    return lambda value: start + (value - lo) / (hi - lo) * (end - start)


def _whisker(s, x, lo, hi, color, cap=5, width=2):
    s.line(x, lo, x, hi, color, width)
    s.line(x - cap, lo, x + cap, lo, color, width)
    s.line(x - cap, hi, x + cap, hi, color, width)


def _range(s, lo, hi, y, color, cap=5, width=2):
    s.line(lo, y, hi, y, color, width)
    s.line(lo, y - cap, lo, y + cap, color, width)
    s.line(hi, y - cap, hi, y + cap, color, width)


def _band(s, text, y=438):
    s.rect(20, y, 1160, 46, fill=LIGHT)
    s.text(600, y + 10, text, 21, bold=True, align="center")


def _coupling(grid):
    s = Scene()
    s.text(24, 16, "BP+OSD failure per shot (%)", 23, bold=True)
    styles = (
        (ARMS[0], "Full four-transmon process", BLUE, "#DBEBF6", "#7BA9C5", False),
        (ARMS[1], "Matched-independent control", ORANGE, "#F6E6D7", "#CA916A", True),
    )
    overlap_fill = "#DDE2E5"

    def marker(x, y, color, square):
        if square:
            s.rect(x-5, y-5, 10, 10, fill=WHITE, stroke=color, width=2)
        else:
            s.circle(x, y, 5.5, fill=color, stroke=WHITE)

    s.rect(449, 9, 729, 41, fill=WHITE, stroke=LINE, width=1.5)
    for px, (_, label, color, fill, _, dashed) in zip((460, 811), styles):
        s.rect(px, 21, 45, 20, fill=fill)
        s.line(px, 31, px + 45, 31, color, 3, dashed)
        marker(px + 22.5, 31, color, dashed)
        s.text(px + 53, 18, label, 18, color, bold=True)
    marker(503, 62, BLUE, False)
    marker(523, 62, ORANGE, True)
    s.text(546, 50, "Markers: dark / fair leaked bit", 18, GRAY)
    s.rect(842, 53, 45, 18, fill=overlap_fill, stroke=LINE)
    s.text(898, 50, "Overlap of response ranges", 18, GRAY)

    rates = {(float(r["scale"]), r["basis"], r["bridge"], float(r["leaked_one"]), r["arm"]):
             100 * float(r["exact_finite_model_rate"]) for r in grid}
    responses = [(bridge, leaked) for bridge in ("dark", "randomize") for leaked in (0, 0.5, 1)]
    top, bottom = 124, 361
    y = _axis(7.92, 8.30, bottom, top)

    for basis, left, right in (("x", 92, 571), ("z", 685, 1164)):
        s.text((left + right) / 2, 78, f"{basis.upper()} memory", 27, bold=True, align="center")
        x = _axis(0, 1, left + 19, right - 19)
        for tick in (7.95, 8.00, 8.05, 8.10, 8.15, 8.20, 8.25, 8.30):
            s.line(left, y(tick), right, y(tick), LINE, 1)
            s.text(left - 12, y(tick) - 13, f"{tick:.2f}", 21, GRAY, align="right")
        for scale, label in zip(SCALES, SCALE_LABELS):
            s.line(x(scale), top, x(scale), bottom, LINE, 1)
            s.line(x(scale), bottom, x(scale), bottom + 6, GRAY, 1)
            s.text(x(scale), bottom + 10, label, 21, align="center")
        s.line(left, top, left, bottom, GRAY, 1)
        s.line(left, bottom, right, bottom, GRAY, 1)

        layers = []
        for arm, _, color, fill, edge, dashed in reversed(styles):
            low, high, points = [], [], []
            for scale in SCALES:
                values = [rates[scale, basis, bridge, leaked, arm] for bridge, leaked in responses]
                px = x(scale)
                low.append((px, y(min(values))))
                high.append((px, y(max(values))))
                points.append((px, y(rates[scale, basis, "dark", 0.5, arm])))
            s.poly(low + high[::-1], fill=fill, stroke=None)
            layers.append((low, high, points, color, edge, dashed))

        # The archived bands overlap at all five X points and are disjoint in Z.
        overlap_top = [(px, max(a, b)) for (px, a), (_, b) in zip(layers[0][1], layers[1][1])]
        overlap_bottom = [(px, min(a, b)) for (px, a), (_, b) in zip(layers[0][0], layers[1][0])]
        if all(hi[1] <= lo[1] for hi, lo in zip(overlap_top, overlap_bottom)):
            s.poly(overlap_bottom + overlap_top[::-1], fill=overlap_fill, stroke=None)

        # Draw both sets of bounds over the fills so the overlap stays readable.
        for low, high, _, _, edge, dashed in layers:
            s.poly(low, stroke=edge, width=1.3, dash=dashed)
            s.poly(high, stroke=edge, width=1.3, dash=dashed)
        for _, _, points, color, _, dashed in layers:
            s.poly(points, stroke=color, width=3, dash=dashed)
            for px, py in points:
                marker(px, py, color, dashed)

    s.text(600, 405, "Cross-pair coefficient a (dimensionless)", 23, bold=True, align="center")
    _band(s, "Shading: min–max of six leakage responses  ·  Not confidence intervals")
    return Slide(
        "Absolute failure rates across the coupling grid", s,
        "Reconstructed from E8A: five registered coefficients in each basis, scored exactly under frozen BP+OSD.",
        "Read the absolute BP+OSD block-failure probability on the same percent scale in both panels: X on the "
        "left, Z on the right. At each of the five tested coefficients, the full physical process is compared with "
        "an independent product rebuilt from its own prepared flagged pair marginals. The markers show dark "
        "continuation with a fair leaked bit. The shaded ranges take the minimum and maximum over dark and "
        "randomize, each with leaked-bit-one probability zero, one half, or one. They summarize model choices, "
        "not statistical uncertainty. The lines only guide the eye between archived points. At nominal coupling "
        "the marked full rate is above its match in X and below its match in Z. The comparison to physical zero "
        "asks a different question; the two-intervention example shows why the differences can have opposite signs. "
        "Next, divide each rate by its own zero-coefficient rate and compare the result with doubling.",
        "Why can there be a nonzero full-minus-matched contrast at zero cross-pair coefficient?",
        "The physical zero switch removes four charge terms only. It neither undresses the common preparation "
        "nor forces the complete flagged output to be the product of its two gate-pair marginals.",
        [GRID, f"{FINAL}/REPORT.md", "docs/PART_8_FIXED_CONTROL_COUPLING.md"],
    )


def _ratios(grid, decoder_grid):
    s = Scene()
    ratios = [float(r["ratio_to_physical_zero"]) for r in grid]
    lsd = [float(r[f"{arm}_ratio_to_own_zero"]) for r in decoder_grid
           if r["decoder"] == "BP_LSD" and r["role"] == "reference" for arm in ARMS]
    resolved = sum(r["contrast_status"] == "WORKING_NUMERICALLY_RESOLVED" for r in grid)
    doubled = sum(r >= 2 for r in ratios)
    max_rise = 100 * (max(ratios) - 1)
    s.text(48, 15, "For each arm, divide risk at a by its own risk at a = 0.", 28, bold=True)
    s.text(48, 62, "Keep the memory basis, leakage response and decoder fixed.", 22, GRAY)
    x = _axis(0.90, 2.10, 65, 1135)
    s.line(x(.90), 237, x(2.10), 237, GRAY, 2)
    for tick in (1.00, 1.25, 1.50, 1.75, 2.00):
        s.line(x(tick), 226, x(tick), 249, GRAY, 2)
        s.text(x(tick), 254, f"{tick:.2f}×", 22, GRAY, align="center")
    _range(s, x(min(ratios)), x(max(ratios)), 237, BLUE, 16, 6)
    s.line(x(2), 160, x(2), 239, RED, 3)
    s.text(x(2), 118, "Doubling criterion", 24, RED, bold=True, align="right")
    s.arrow(327, 157, x(max(ratios))+6, 221, BLUE, 2.5)
    s.text(99, 118, f"BP+OSD range: {min(ratios):.4f}–{max(ratios):.4f}×", 25, BLUE, bold=True)
    s.text(48, 312, f"{doubled} of {len(ratios)} ratios reached 2×", 45, NAVY, bold=True)
    s.text(48, 378, f"Largest relative increase: {max_rise:+.2f}%   ·   Doubling would require +100%.", 26, BLUE, bold=True)
    _band(s, "This was a five-point coefficient test. It does not give a crossover in micrometers.")
    return Slide(
        "No tested coefficient doubled logical risk", s,
        "Reconstructed — the marks show the observed range over 120 BP+OSD own-zero ratios and the registered 2× criterion.",
        "Read the axis from the blue range near one to the red mark at two. For the physical arm, divide by physical risk at zero coefficient. For its matched arm, divide by the matched risk at zero. Keep the basis, leakage response and decoder fixed. The ideal SI1000 baseline is a different reference. The largest rise within the observed BP+OSD range is "
        f"{max_rise:.2f} percent, against a 100 percent rise needed for doubling. BP+LSD independently gives a range of {min(lsd):.6f} to {max(lsd):.6f}. "
        f"Of the {len(grid)} BP+OSD differences, {resolved} meet the separate working contrast rule: absolute difference at least 4 times ten to the minus four and combined time and basis margin no greater than 20 percent of that difference. "
        "That rule is not a confidence interval. The small range and the absence of doubling only apply to the tested coefficients. The next slide checks whether the contrast signs survive a change in decoder.",
        "Does the absence of a factor-two point mean the correlation effect is zero?",
        "No. Doubling uses an own-zero denominator, whereas a dependence contrast subtracts the own-matched risk "
        "at the same coefficient. Neither comparison validates a geometric distance.",
        [GRID, DECODER_GRID, f"{FINAL}/REPORT.md"],
    )


def _decoder_check(decoder_grid):
    s = Scene()
    paired = _csv(PAIRED)
    exact = {}
    for r in decoder_grid:
        if r["role"] == "reference":
            key = (r["basis"], r["bridge"], float(r["leaked_one"]), float(r["scale"]))
            exact.setdefault(key, {})[r["decoder"]] = float(r["full_minus_matched"])
    agree = sum(v["BP_OSD"] * v["BP_LSD"] > 0 for v in exact.values())
    intervals = [json.loads(r["simultaneous95_paired_difference"]) for r in paired]
    includes_zero = sum(lo <= 0 <= hi for lo, hi in intervals)
    rejects = sum(r["McNemar_Holm_reject"] == "True" for r in paired)

    s.rect(42, 44, 538, 334, fill=LIGHT)
    s.rect(620, 44, 538, 334, fill=LIGHT)
    s.text(70, 68, "Same model · two decoders", 27, BLUE, bold=True)
    s.text(70, 130, f"{agree} / {len(exact)}", 73, BLUE, bold=True)
    s.text(70, 234, "Exact full−own matched\ncontrast signs agree.", 28, NAVY, bold=True)
    s.text(70, 329, "5 coefficients × 2 bases × 6 responses", 21, GRAY)
    s.text(648, 68, "Same records · two decoders", 27, PURPLE, bold=True)
    s.text(648, 130, f"{includes_zero} / {len(paired)}", 73, PURPLE, bold=True)
    s.text(648, 234, "Paired LSD−OSD intervals\ninclude zero.", 28, NAVY, bold=True)
    s.text(648, 329, f"{rejects} Holm-adjusted rejections", 21, GRAY)
    _band(s, "Agreement on these signs does not establish decoder equivalence.")
    return Slide(
        "The decoder swap preserves the contrast signs", s,
        "Reconstructed — exact grid sign counts and paired same-record interval counts answer different questions.",
        "Use the left panel for sensitivity to the choice of decoder. In each of the 60 fixed model contexts, score the full process and its own matched control with BP+OSD. Then do the same with BP+LSD. All 60 signs agree. The numbers need not be equal: this check compares signs only. The panel on the right asks a different question. It pairs BP+LSD and BP+OSD on the same observed records within each of the 52 arms and forms simultaneous intervals on the difference in failure rate. Each interval includes zero, with no rejection after Holm adjustment. The estimand there is LSD minus OSD, not full minus own matched. Neither finding rules out other decoder settings or makes the two decoders equivalent. Next, keep the decoder fixed and change how the physical output is interpreted at the insertion.",
        "Does the absence of a resolved paired difference prove the decoders are equivalent?",
        "No. Both decoders can disagree on individual records. The data did not resolve a rate advantage in the tested settings.",
        [PAIRED, DECODER_GRID, f"{FINAL}/REPORT.md"],
    )


def _readout_check():
    s = Scene()
    framed = [r for r in _csv(FRAMED) if float(r["scale"]) == 1 and r["contrast"] == "full_minus_matched"]
    x_readout = {}
    for r in framed:
        if r["basis"] == "x" and r["variant"] in {"bare_framed", "bare_fixed_phase_probe"}:
            key = (r["bridge"], float(r["leaked_one"]), r["decoder"])
            x_readout.setdefault(key, {})[r["variant"]] = float(r["delta"]) * 1e4
    straddles = sum(v["bare_framed"] * v["bare_fixed_phase_probe"] < 0 for v in x_readout.values())
    example = x_readout[("randomize", 0.5, "BP_OSD")]
    s.text(48, 20, "One X-memory example at nominal coupling", 28, bold=True)
    s.text(48, 68, "BP+OSD · randomize · leaked bit equally likely 0 or 1", 22, GRAY)
    rx = _axis(-.5, 2.3, 437, 1092)
    for tick in (-.5, 0, .5, 1, 1.5, 2):
        s.line(rx(tick), 121, rx(tick), 304, GRAY if tick == 0 else LINE, 2 if tick == 0 else 1, tick == 0)
        s.text(rx(tick), 311, f"{tick:g}", 21, GRAY, align="center")
    s.line(437, 304, 1092, 304, GRAY, 2)
    for y, key, label, color in ((162, "bare_framed", "Archived live phase", BLUE),
                                  (246, "bare_fixed_phase_probe", "Active +π/2 on live X0", RED)):
        value = example[key]
        s.text(48, y-17, label, 26, color, bold=True)
        s.circle(rx(value), y, 9, fill=color)
        s.text(rx(value)-15 if value > 0 else rx(value)+15, y-34, f"{value:+.3f}", 22, color,
               bold=True, align="right" if value > 0 else "left")
    s.text(767, 352, "Full − own matched (×10⁻⁴ probability)", 21, NAVY, bold=True, align="center")
    s.text(48, 392, f"{straddles}/{len(x_readout)} X cells change sign under this active probe.", 25, RED, bold=True)
    floor_counts = {}
    for basis in ("x", "z"):
        contexts = {}
        for r in framed:
            if r["basis"] == basis and r["variant"] in {"legacy_dressed", "bare_framed"}:
                key = (r["bridge"], r["leaked_one"], r["decoder"])
                contexts.setdefault(key, []).append(float(r["delta"]))
        count = sum(min(v) > FLOOR or max(v) < -FLOOR for v in contexts.values())
        floor_counts[basis] = f"{count}/{len(contexts)}"
    return Slide(
        "An active readout probe can reverse the X contrast", s,
        "Reconstructed — one exact occupation-readout contrast before and after the active phase probe; this is not a hardware uncertainty interval.",
        "Keep the BP+OSD decoder, nominal scale and continuation fixed. The blue point uses the archived live phase in the isolated-occupation instrument. The red point rotates live X0 by plus pi over two while holding the downstream effect fixed. It moves the full-minus-own-matched contrast from positive to negative in this example. Across the two decoders and six response settings, four of the twelve X cells cross zero under this active probe. No Z rates move under this probe in the archived contexts. The two framed instruments, dressed and isolated occupation with the archived phase, are a different comparison. They agree on positive X and negative Z nominal contrasts. Using the strict four-times-ten-to-minus-four magnitude floor in both instruments gives "
        f"{floor_counts['x']} X and {floor_counts['z']} Z cases. Passive co-rotation of state and effect leaves rates invariant. The chosen probe angle is not a calibrated readout tolerance. Next we turn to the separate BB72 literature benchmark.",
        "Does the active probe uncover a coordinate ambiguity or a measured readout tolerance?",
        "Neither. The effect stays fixed while the live state changes. Co-rotating both would leave every probability "
        "unchanged; the chosen angle is a diagnostic, not a hardware uncertainty estimate.",
        [FRAMED, f"{CLOSURE}/exact_risk/README.md", f"{CLOSURE}/bounds/README.md"],
    )


def _bb72():
    s = Scene()
    rows = sorted(_csv(BB72), key=lambda r: float(r["p"]))
    n = sum(int(r["shots"]) for r in rows)
    s.text(24, 14, "Nature Fig. 3a · six noisy cycles", 23, bold=True)
    s.circle(33, 62, 4.5, fill=BLUE)
    s.text(47, 50, "Local 95% exact CI", 18, BLUE)
    s.poly([(240, 56), (246, 62), (240, 68), (234, 62)], fill=WHITE, stroke=ORANGE)
    s.text(256, 50, "Published marker extent", 18, ORANGE)
    s.text(24, 83, "Per-cycle block failure pₗ (log scale)", 18, GRAY)
    s.line(589, 15, 589, 420, LINE, 1)
    x = _axis(0.003, 0.005, 150, 508)
    log_y = _axis(log10(0.004), log10(0.052), 332, 114)

    def y(rate):
        return log_y(log10(rate))

    for tick in (0.005, 0.01, 0.02, 0.04):
        s.line(85, y(tick), 563, y(tick), LINE, 1)
        s.text(75, y(tick) - 11, f"{tick:g}", 18, GRAY, align="right")
    s.line(85, 114, 85, 332, GRAY, 1)
    s.line(85, 332, 563, 332, GRAY, 1)
    for row in rows:
        p = float(row["p"])
        px = x(p)
        ly, gy = y(float(row["p_L"])), y(float(row["graph_p_L"]))
        _whisker(s, px - 9, y(float(row["p_L_ci95_hi"])), y(float(row["p_L_ci95_lo"])), BLUE)
        _whisker(s, px + 9, y(float(row["graph_p_L_hi"])), y(float(row["graph_p_L_lo"])), ORANGE)
        _range(s, x(float(row["graph_p_lo"])) + 9, x(float(row["graph_p_hi"])) + 9, gy, ORANGE, 3, 1)
        s.circle(px - 9, ly, 5, fill=BLUE, stroke=WHITE)
        s.poly([(px + 9, gy - 6), (px + 15, gy), (px + 9, gy + 6), (px + 3, gy)], fill=WHITE, stroke=ORANGE)
        s.text(px, 341, f"{p:.3f}", 19, bold=True, align="center")
        s.text(px, 370, f"{int(row['failures']):,}/{int(row['shots']):,}", 18, GRAY, align="center")
    s.text(310, 399, "Physical fault probability p  ·  failures/trials", 19, bold=True, align="center")

    s.text(610, 14, "Registered graphical comparison", 23, bold=True)
    s.text(610, 51, "Local CI ÷ published ordinate range", 19, GRAY)
    rx = _axis(0.70, 1.43, 792, 1157)
    s.rect(rx(0.8), 97, rx(1.25) - rx(0.8), 244, fill=LIGHT)
    s.line(rx(1), 97, rx(1), 341, LINE, 1, True)
    s.line(792, 341, 1157, 341, GRAY, 1)
    for tick in (0.80, 1.00, 1.25):
        s.text(rx(tick), 353, f"{tick:.2f}", 18, GRAY, align="center")
    for y0, row in zip((134, 215, 296), rows):
        consistent = row["conditional_status"] == "graph_coordinate_consistent"
        label = "Consistent" if consistent else "Inconclusive"
        color = GREEN if consistent else GRAY
        suffix = "  primary" if row["priority"] == "primary" else ""
        s.text(612, y0 - 24, f"p = {float(row['p']):.3f}{suffix}", 19, bold=True)
        s.text(612, y0 + 2, label, 18, color)
        lo, hi = (float(row[f"conditional_ratio_{key}"]) for key in ("lo", "hi"))
        _range(s, rx(lo), rx(hi), y0, color, cap=7, width=4)
        s.text((rx(lo) + rx(hi)) / 2, y0 + 13, f"[{lo:.4f}, {hi:.4f}]", 18, color, align="center")
    s.text(975, 399, "Shaded: prespecified [0.80, 1.25] band", 18, bold=True, align="center")

    low = .80 - float(rows[0]['conditional_ratio_lo'])
    high = float(rows[-1]['conditional_ratio_hi']) - 1.25
    _band(s, f"Ratio bounds: {low:.6f} below 0.80 at p = 0.003   ·   {high:.6f} above 1.25 at p = 0.005")
    return Slide(
        "Bravyi BB72: one of three markers was consistent", s,
        "Reconstructed: local 95% sampling intervals versus digitized Nature Fig. 3a marker extents. Symbols are offset horizontally for clarity.",
        "This is a separate released-protocol benchmark, not a calibration of the BB8 physical model. A BB72 "
        "trial fails if a residual logical Pauli survives anywhere on the block. From q equal to failures divided "
        "by trials, transform the count estimate and exact binomial interval using pₗ = 1 − (1 − q)^(1/6). "
        "The two noiseless closing cycles do not enter the denominator. The orange ranges are digitized figure "
        "coordinates, not author sampling intervals. Divide the local confidence interval by the graph ordinate "
        "range. Only the prespecified secondary point at p = 0.004 lies wholly inside [0.80, 1.25]; the primary "
        f"0.003 and secondary 0.005 remain inconclusive. At the primary point, the ratio was {rows[0]['local_to_graph_center_ratio']}, with bounds [{rows[0]['conditional_ratio_lo']}, {rows[0]['conditional_ratio_hi']}]. The production cohort included {n:,} shots. Later diagnostics found zero disagreements among 96 "
        "held-out paired histories at 0.005; they are outside production and do not recover the historical runtime, "
        "counts or stopping rules. This redrawing supports one marker comparison, not a curve or a threshold. "
        "Next, a different BB72 study asks how routed geometry changes simulated risk.",
        "Why not call the two non-overlapping local and marker ranges a failed reproduction?",
        "A digitized marker range measures graphical reading precision only. The predeclared practical ratio rule "
        "straddles its boundary at those points, and unknown author sampling variability precludes an exact-count verdict.",
        [BB72, f"{BRAVYI}/paper/nature_fig3a_bb72_raw_reference.json", f"{BRAVYI}/README.md",
         f"{CLOSURE}/bravyi_versions/readback.json", "https://www.nature.com/articles/s41586-024-07107-7#Fig3"],
    )


def _di_bella():
    s = Scene()
    # Transcribed reported point and binomial bounds from the version audit, v2 §§VI.C–D.
    layouts = (
        ("Monomial", 0.2868, 0.2839, 0.2897, BLUE),
        ("Logical-aware", 0.2054, 0.2025, 0.2082, PURPLE),
        ("Biplanar", 0.0581, 0.0566, 0.0596, GREEN),
    )
    s.text(24, 14, "Di Bella v2 · change the routing", 25, bold=True)
    s.text(24, 52, "BB72 · X sector · six cycles", 20, GRAY)
    s.text(24, 80, "Power-law kernel: J₀τ = 0.04, α = 3, p = 0.001", 19, GRAY)
    hx = _axis(0, 0.30, 184, 480)
    for tick in (0, 0.1, 0.2, 0.3):
        s.line(hx(tick), 124, hx(tick), 297, GRAY if tick == 0 else LINE, 1)
        s.text(hx(tick), 305, f"{100 * tick:g}%", 18, GRAY, align="center")
    for y0, (label, value, lo, hi, color) in zip((150, 209, 268), layouts):
        s.text(24, y0 - 12, label, 19, bold=True)
        _range(s, hx(lo), hx(hi), y0, color, cap=8, width=2)
        s.circle(hx(value), y0, 3, fill=color)
        s.text(570, y0 - 11, f"{100 * value:.2f}%", 18, color, bold=True, align="right")
    s.text(332, 332, "Decoded failure (95% binomial intervals)", 18, align="center")
    s.rect(24, 365, 546, 62, fill=LIGHT)
    s.text(38, 369, "26.11% lower maximum exposure", 22, PURPLE, bold=True)
    s.text(38, 398, "Across 36 selected BB72 supports.", 18, GRAY)

    s.line(592, 15, 592, 422, LINE, 1)
    s.text(613, 14, "BB8 · change the dependence", 25, bold=True)
    s.text(613, 52, "Fixed modeled site, schedule, preparation and waveform", 18, GRAY)

    s.rect(635, 112, 525, 109, fill=LIGHT, stroke=LINE)
    s.text(655, 125, "Prepared full output", 22, bold=True)
    s.text(655, 163, "Flagged pair A", 20, BLUE, bold=True)
    s.line(831, 178, 950, 178, PURPLE, 3, True)
    s.text(880, 151, "dependence", 18, PURPLE, align="center")
    s.text(974, 163, "Flagged pair B", 20, ORANGE, bold=True)
    s.arrow(897, 226, 897, 276, GRAY, 2)
    s.text(911, 236, "Replace by own product", 18, GRAY)

    for x0, label, color in ((635, "Same marginal A", BLUE), (905, "Same marginal B", ORANGE)):
        s.rect(x0, 282, 255, 67, fill=WHITE, stroke=color, width=2)
        s.text(x0 + 127.5, 302, label, 20, color, bold=True, align="center")
    s.text(897, 378, "Score both with the same decoder.", 21, bold=True, align="center")
    _band(s, "Fixed operating settings across routes ≠ matched pair outputs at one insertion.")
    return Slide(
        "Di Bella varies routing; BB8 varies pair dependence", s,
        "Mixed: one reported Di Bella v2 BB72 operating point with binomial intervals; conceptual BB8 matched-output diagram.",
        "Di Bella already links routed geometry to decoded BB-memory performance and searches layouts using logical "
        "support exposure. On the left, the three values come from the same reported power-law setting and six-cycle "
        "BB72 X-sector protocol. They are not Bravyi’s per-cycle block rates. Optimizing the single-layer layout "
        "reduced maximum weighted exposure over 36 selected supports by 26.11 percent; that number is an exposure "
        "result, not a decoded-failure reduction. Changing routes at fixed operating settings changes closest approaches "
        "and therefore can change the local marginal faults. The production emulator samples leading pair events from "
        "a twirled interaction. BB8 instead compares a multilevel four-transmon process with a product of its own "
        "complete flagged pair marginals at the actual prepared insertion. That preserves within-pair dependence and "
        "live coherence while removing inter-pair dependence for this preparation. The literature comparison claims a "
        "different estimand, not priority or a common risk scale. Next, follow the BB8 construction and its two distinct "
        "interventions to a signed numerical example.",
        "Why do independent pair-event indicators in Di Bella not give the BB8 matched control?",
        "One sampled joint indicator can still fault both legs. The BB8 control is a product of the complete "
        "two gate-pair outputs matched for one prepared prefix, not a statement about independence of fault locations.",
        [DI_BELLA, f"{CLOSURE}/contribution/README.md", "https://arxiv.org/pdf/2604.01040v2#page=14"],
    )


def _contribution(grid):
    s = Scene()
    example = {(float(r["scale"]), r["arm"]): float(r["exact_finite_model_rate"]) for r in grid
               if r["basis"] == "x" and r["bridge"] == "dark" and float(r["leaked_one"]) == 0}
    full, matched = (example[(1.0, arm)] for arm in ARMS)
    zero, zero_matched = (example[(0.0, arm)] for arm in ARMS)
    differences = _csv(DIFFERENCES)
    unresolved = sum(float(r["low"]) <= 0 <= float(r["high"]) for r in differences)

    s.text(24, 13, "One archived insertion · geometry to decoded risk", 24, bold=True)
    stages = (
        ("Maxwell C", "100 µm model", BLUE),
        ("Inverse-C H", "Four transmons", BLUE),
        ("Driven maps", "Frozen waveform", PURPLE),
        ("Flagged pairs", "Own match", PURPLE),
        ("Align records", "Frozen BB8 suffix", GREEN),
        ("Exact failure", "Frozen BP+OSD", GREEN),
    )
    for i, (title, detail, color) in enumerate(stages):
        x0 = 24 + 194 * i
        s.rect(x0, 60, 171, 86, fill=LIGHT, stroke=LINE)
        s.rect(x0, 60, 171, 4, fill=color)
        s.text(x0 + 85.5, 76, title, 20, color, bold=True, align="center")
        s.text(x0 + 85.5, 111, detail, 18, GRAY, align="center")
        if i < len(stages) - 1:
            s.arrow(x0 + 175, 103, x0 + 191, 103, GRAY, 2)

    s.text(24, 174, "Archived example · X memory / dark / leaked-bit-one = 0", 23, bold=True)
    s.text(24, 206, "Exact block failure (%)", 19, GRAY)
    hx = _axis(8.08, 8.25, 122, 1132)
    s.line(hx(8.08), 297, hx(8.25), 297, GRAY, 2)
    for tick in (8.08, 8.12, 8.16, 8.20, 8.24):
        s.line(hx(tick), 292, hx(tick), 302, GRAY, 1)
        s.text(hx(tick), 307, f"{tick:.2f}", 18, GRAY, align="center")
    for value, label, color, above in (
        (matched, "Own matched", ORANGE, True), (zero_matched, "Zero’s own matched", GRAY, True),
        (full, "Full", BLUE, False), (zero, "No parasitic", PURPLE, True),
    ):
        px = hx(100 * value)
        s.line(px, 297, px, 260 if above else 331, color, 2)
        s.circle(px, 297, 5, fill=color, stroke=WHITE)
        s.text(px, 231 if above else 331, f"{label}  {100 * value:.4f}%", 18, color, bold=True, align="center")

    s.rect(24, 370, 555, 55, fill=LIGHT)
    s.rect(604, 370, 572, 55, fill=LIGHT)
    s.text(37, 381, f"Full − own matched  =  {(full - matched) * 1e4:+.2f} × 10⁻⁴", 23, BLUE, bold=True)
    s.text(617, 381, f"Full − no parasitic  =  {(full - zero) * 1e4:+.2f} × 10⁻⁴", 23, PURPLE, bold=True)
    _band(s, f"Simultaneous 95% intervals include zero for {unresolved}/{len(differences)} sampled physical/control differences.")
    return Slide(
        "The BB8 pipeline separates two interventions", s,
        "Mixed: pipeline and four archived X-context rates. Full minus own matched is positive; full minus physical zero is negative.",
        "The contribution is the checked chain from an accepted nominal Maxwell input to a conditional logical "
        "risk, with both physical and statistical controls. Inverse capacitance enters the four-transmon Hamiltonian. "
        "The driven map feeds one scheduled window, retaining coherence inside each leakage sector. The registered "
        "Pauli replacement failed the BB8 absolute guard; its largest discrepancy was 0.009784 against 0.001. "
        "Corrected alignment follows semantic measurement indices, without moving measurement or reset. Then frozen "
        "BP+OSD scores the exact conditional law. In the shown X context the full arm is worse than its own matched "
        "product but better than the physical cross-terms-removed arm. The difference between the two own-matched "
        "contrasts is about 1.61×10⁻⁴, below the working floor. All 48 sampled physical/control differences "
        "include zero in their simultaneous 95 percent intervals. Exact scoring removes sampling error from the model "
        "expectation, not uncertainty in dynamics, EM or readout. Next, state what would be needed to carry this "
        "pipeline to physical spacing.",
        "How can the two effects have opposite signs in one context?",
        "Turning off cross-pair terms changes the physical dynamics and can change both pair marginals. The own-matched "
        "product keeps the full process’s prepared marginals and changes only their dependence at the insertion.",
        [GRID, DIFFERENCES, f"{FINAL}/REPORT.md", f"{CLOSURE}/contribution/README.md", f"{CLOSURE}/compliance/METHODS.md"],
    )


def _spacing():
    s = Scene()
    readiness = _json(SPACING)
    gates = _json(GATE_METRICS)["points"]["100"]["gates"]["full"]
    s.text(24, 14, "Registered physical row-edge gaps (µm)", 24, bold=True)
    s.text(24, 51, "Candidate gaps on a linear axis", 20, GRAY)
    x = _axis(80, 160, 136, 1064)
    s.line(116, 153, 1084, 153, LINE, 3)
    for point in readiness["points"]:
        spacing = point["spacing_um"]
        px = x(spacing)
        accepted = point["em_status"] == "OWNER_ACCEPTED_FINAL"
        color = ORANGE if accepted else GRAY
        s.circle(px, 153, 9, fill=color if accepted else WHITE, stroke=color, width=2)
        if accepted:
            s.text(px, 81, f"{spacing} µm · nominal only", 22, color, bold=True, align="center")
            s.text(px, 110, "Matrix accepted · Gate veto · EM margin unknown", 18, GRAY, align="center")
            s.line(px, 135, px, 143, color, 1)
        else:
            s.text(px, 165, str(spacing), 22, bold=True, align="center")
            s.text(px, 192, "EM not run", 18, GRAY, align="center")

    s.rect(24, 225, 400, 192, fill=LIGHT)
    s.text(42, 235, "100 µm nominal · full arm", 21, bold=True)
    for y, label, key, target in (
        (272, "Target overlap", "average_target_overlap", "≥99%"),
        (309, "Average leakage", "average_final_leakage", "≤0.1%"),
        (346, "Worst leakage", "worst_final_leakage", "≤0.1%"),
    ):
        s.text(42, y, label, 18)
        s.text(293, y, f"{100 * gates[key]:.3f}%", 20, RED, bold=True, align="right")
        s.text(405, y, f"goal {target}", 18, GRAY, align="right")
    s.text(42, 382, "No-parasitic arm also misses the goals.", 18, GRAY)

    for y, heading, detail, color in (
        (232, "Established", "No 2× rise vs own zero on the tested coefficient grid.", GREEN),
        (269, "Not established", "No validated distance map, crossover or safe gap.", ORANGE),
        (306, "Next", "Audit C(d) and EM margins; rebuild the full inverse.\n"
                      "Screen frozen controls; qualify any retuning separately.\n"
                      "Validate gates, numerics, readout and both arms’ risks.", BLUE),
    ):
        s.text(452, y, heading, 19, color, bold=True)
        s.text(630, y, detail, 19)
    s.text(452, 390, "Spatial 2× test: full vs no parasitic at the same gap and policy.", 19, bold=True)
    _band(s, f"{len(readiness['admitted_tested_spacings_um'])} admitted spacings  ·  No spatial crossover or safe spacing established")
    return Slide(
        "Safe spacing remains an open question", s,
        "Mixed: reconstructed intake statuses and archived 100 µm gate metrics; prospective pointwise qualification sequence.",
        "Established: at one fixed-control BB8 insertion, no registered coefficient doubles its own-zero risk. "
        "The 100 µm gap identifies the nominal Maxwell input.\n\n"
        "Not established: no coefficient, including zero, maps to a physical gap. The axis shows the minimum "
        "signal-metal row-edge gap, not the mesh size. The nominal input still lacks EM margins and both archived "
        "arms miss gate goals. The other three candidates await audited EM returns.\n\n"
        "Next: qualify the extraction and comparators. C(d) changes the complete inverse and can change intended "
        "couplings. Screen the frozen waveform, and separately register, freeze and replay "
        "any retuned policy. Each point needs physical, numerical, readout and exact risk evidence. Compare full "
        "and no-parasitic at the same distance, policy and context; for qualified rates use the margin on their "
        "difference after doubling the reference. A missing margin stays unknown, and a threshold-straddling "
        "result is unresolved. Close the lecture here and transition to questions about which evidence could actually "
        "change the spacing conclusion.",
        "When could we classify a tested spatial point as below 2×?",
        "After pointwise qualification and a positive lower bound on the same-distance physical reference r, "
        "require p − 2r + mₚ + 2mᵣ < 0. A missing margin or a straddling bound is unresolved. "
        "One qualifying point would still not establish a minimum safe separation.",
        [SPACING, GATE_METRICS, f"{CLOSURE}/DAN_READINESS.md", f"{CLOSURE}/contribution/README.md",
         "docs/PART_9_PHYSICAL_SPACING_STUDY.md"],
    )


def slides() -> list[Slide]:
    """Return the archived results and contribution slides before the Q2 update."""
    grid = _csv(GRID)
    decoder_grid = _csv(DECODER_GRID)
    return [
        _coupling(grid),
        _ratios(grid, decoder_grid),
        _decoder_check(decoder_grid),
        _readout_check(),
        _bb72(),
        _di_bella(),
        _contribution(grid),
    ]
