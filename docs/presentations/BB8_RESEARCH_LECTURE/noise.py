"""Eight editable scenes on the archived BB8 noise and risk methods."""

import csv
import json
from math import cos, radians, sin
from pathlib import Path

from visual import Slide, Scene, ROOT, NAVY, BLUE, GREEN, PURPLE, ORANGE, RED, GRAY, LIGHT, LINE, WHITE


_QUAL = "reference/bb8-baseline/qualification"
_X_STIM = f"{_QUAL}/primary_circuit.stim"
_Z_STIM = f"{_QUAL}/z_basis_circuit.stim"
_WINDOW = "docs/PART_6_SCHEDULED_WINDOW.md"
_E7 = "docs/experiments/E7R_2026-11-10_record-aligned-pilot"
_WINDOW_REG = f"{_E7}/sources/results/e6/E6W2_2026-11-10_stable-window/registration.json"
_FINAL = "docs/final/BB8_FINAL_2026-11-10"
_REPORT = f"{_FINAL}/REPORT.md"
_RATES = f"{_FINAL}/nominal_rates.csv"
_V_CLOSEOUT = "docs/experiments/BB8_2026-11-24_production-closure/audit/final-closeout.md"
_VII = "docs/experiments/BB8_2026-11-24_scientific-closure"
_DIFFS = f"{_VII}/power/archived_differences.csv"
_PILOT = "docs/PART_7_COHERENT_FLAG_PILOT.md"
_ALIGNMENT = "docs/E7_RECORD_ALIGNMENT_RECOVERY.md"
_METHODS = f"{_VII}/compliance/METHODS.md"
_VC = "docs/experiments/VC_2026-11-08_frozen-controls"
_ML = "docs/experiments/ML_2026-11-09_coherent-memory-loop"
_VC_SCREEN = f"{_VC}/candidate_e6_review.json"
_ML_SCREEN = f"{_ML}/bb8_context_review.json"
_ML_RETURN = f"{_ML}/temporal_memory_review.json"
_SELECTED = ((8, 4), (9, 5))
_WIRES = tuple(wire for pair in _SELECTED for wire in pair)
_ORANGE_WASH = "#FBF0E6"


def _rows(path):
    with (Path(ROOT) / path).open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def _json(path):
    return json.loads((Path(ROOT) / path).read_text(encoding="utf-8"))


def _frozen_window():
    """Check the registered support and its position in both frozen circuits."""
    registration = _json(_WINDOW_REG)["plan"]["config"]
    if tuple(registration["support"]) != _WIRES:
        raise ValueError("Registered BB8 insertion support changed")
    batches = []
    for path in (_X_STIM, _Z_STIM):
        lines = (Path(ROOT) / path).read_text(encoding="utf-8").splitlines()
        repeat_start = lines.index("REPEAT 2 {")
        round_one = lines[:repeat_start]
        cx = [i for i, line in enumerate(round_one) if line.startswith("CX ")]
        targets = round_one[cx[0]].split()[1:]
        edges = tuple(zip(map(int, targets[::2]), map(int, targets[1::2])))
        h_before, h_after = (i for i, line in enumerate(round_one) if line == "H 8 9 10 11")
        measure = next(i for i, line in enumerate(round_one) if line.startswith("M("))
        post_noise = f"DEPOLARIZE2(0.001) {' '.join(targets)}"
        if not (len(cx) == 4 and h_before < cx[0] < cx[-1] < h_after < measure
                and len(edges) == 8 and sorted(map(int, targets)) == list(range(16))
                and set(_SELECTED) <= set(edges) and round_one[cx[0] + 1] == post_noise
                and lines[repeat_start + 1].strip() == "R 8 9 10 11 12 13 14 15"):
            raise ValueError(f"Unexpected first-window schedule: {path}")
        batches.append(edges)
    if batches[0] != batches[1]:
        raise ValueError("Frozen X and Z first CX batches differ")
    return len(batches[0]) - len(_SELECTED)


def _role(wire):
    if wire < 8:
        return f"D{wire}", BLUE
    if wire < 12:
        return f"X{wire - 8}", GREEN
    return f"Z{wire - 12}", PURPLE


def _residual():
    s = Scene()
    s.text(25, 8, "TOY EXAMPLE · BLOCH SPHERE SEEN ALONG THE X AXIS", 20, GRAY, True)
    for x, label, start, stop, color in (
        (206, "Actual: +190°", 0, 190, BLUE), (600, "Undo ideal: −180°", 190, 10, GRAY),
        (994, "Net rotation: +10°", 0, 10, ORANGE),
    ):
        s.text(x, 37, label, 23, color, True, "center")
        cy, r = 145, 58
        s.circle(x, cy, r, WHITE, LINE, 1.6)
        s.line(x-69, cy, x+69, cy, LINE, 1.5)
        s.line(x, cy-66, x, cy+66, LINE, 1.5)
        s.text(x-10, 60, "+Z", 16, GRAY, align="right")
        s.text(x+75, 133, "−Y", 16, GRAY)

        def pt(angle, radius=r):
            return x+radius*sin(radians(angle)), cy-radius*cos(radians(angle))

        path = [pt(start + (stop-start)*j/40) for j in range(41)]
        s.poly(path, stroke=color, width=3)
        if abs(stop-start) > 90:
            mid = (start+stop)/2
            step = 18 if stop > start else -18
            s.arrow(*pt(mid-step), *pt(mid), color, 2.4)
        s.arrow(x, cy, *pt(start, r-6), GRAY, 1.6, True)
        s.arrow(x, cy, *pt(stop, r+1), color, 3.5)
        s.circle(*pt(start), 4, WHITE, color, 1.7)
        s.circle(*pt(stop), 4, color)
    s.arrow(356, 145, 441, 145, GRAY, 3)
    s.arrow(757, 145, 837, 145, GRAY, 3)
    s.text(600, 220, "Rₓ(180°)† Rₓ(190°) = Rₓ(10°)", 25, NAVY, True, "center")
    s.line(25, 264, 1175, 264, LINE)
    s.text(25, 278, "ARCHIVED FOUR-MODE MAP  ·  PROJECT THE OUTPUT, THEN UNDO THE IDEAL", 20, GRAY, True)
    for x, label, detail, color in (
        (25, "Propagated map W", "Multilevel output", BLUE),
        (425, "Return block M = V†W", "Project in the dressed frame", BLUE),
        (825, "Residual N = U†M", "U is the ideal CX pair", ORANGE),
    ):
        s.rect(x, 316, 350, 67, fill=WHITE, stroke=color, width=2)
        s.text(x + 175, 320, label, 21, color, True, "center")
        s.text(x + 175, 350, detail, 19, NAVY, False, "center")
    for x in (380, 780):
        s.arrow(x, 349, x + 39, 349, GRAY, 2)
    s.rect(25, 400, 1150, 42, fill=_ORANGE_WASH)
    s.text(600, 408, "Missing weight = leakage   ·   Q = I − N†N   ·   No renormalization", 23, ORANGE, True, "center")
    s.text(600, 455, "Risk input: archived nominal h2/p3 · The Campaign V h12/p3 finalist was not scored.", 19, NAVY, True, "center")
    return Slide(
        "Undo the ideal gate to isolate the residual", s,
        "Mixed — single-axis rotation is pedagogical; the lower diagram uses the archived map and loss convention.",
        "Follow the blue arc from plus Z through 190 degrees around X. In the middle, start at that endpoint and go back by 180 degrees. The state ends 10 degrees from plus Z, which the small orange arc shows directly. The angles are pedagogical. Removing the ideal means composing with its inverse, not subtracting matrices. For the four-mode system, W propagates inputs from the dressed computational embedding V into the multilevel output. Project onto that embedding and express the return block M in the frozen output frame. Left-multiplication by the ideal two-CX adjoint gives N, the pre-ideal residual; the circuit would restore the ideal when using that error-frame convention.\n\n"
        "For input ρ the return has trace Tr(NρN†) and the complement has probability Tr(Qρ). Dividing out the missing mass would hide input-dependent leakage. The actual flagged risk insertion uses the archived nominal h2/p3 process. The h12/p3 finalist failed leakage gates and was not admitted for prospective risk.",
        "If the projection loses weight, why not normalize M before comparing models?",
        "That would condition on successful return. The comparison is unconditional: keep the original return weight and account for the missing mass on the leakage branch.",
        [_METHODS, _WINDOW, _REPORT, _V_CLOSEOUT],
    )


def _twirl():
    s = Scene()
    vc = _json(_VC_SCREEN)["arms"]["full"]["maximum_outcome_difference"]
    ml = max(row["maximum_event_difference"] for row in _json(_ML_SCREEN)["contexts"])
    guard = 0.001
    assert vc > guard and ml > guard
    p = sin(radians(5))**2
    s.text(25, 13, "TOY REPEAT TEST  ·  SAME ONE-STEP FLIP PROBABILITY, DIFFERENT BUILDUP", 22, GRAY, True)
    for x, label, tile, color, formula, outcome in (
        (25, "Coherent: same over-rotation", "+10°", BLUE, "Angles add: 10° → 20° → 30°", sin(radians(15))**2),
        (615, "Stochastic: independent Pauli draws", "I or X", PURPLE, "X drawn with p = sin²(5°) each step", (1 - (1 - 2*p)**3)/2),
    ):
        s.rect(x, 47, 560, 207, fill=LIGHT, stroke=LINE)
        s.text(x + 18, 59, label, 22, color, True)
        for k in range(3):
            start = x + 35 + 170*k
            s.rect(start, 100, 145, 42, fill=WHITE, stroke=color, width=2)
            s.text(start + 72.5, 106, tile, 23, color, True, "center")
            if k < 2:
                s.arrow(start + 148, 121, start + 167, 121, color, 2)
        s.text(x + 18, 155, formula, 21)
        s.text(x + 18, 201, f"After 3 steps: P(0 → 1) = {outcome:.2%}", 24, color, True)

    s.text(25, 274, "ARCHIVE TEST  ·  PAULI TWIRL + UNIFORM ERASURE", 22, NAVY, True)
    for x, value, label, detail in (
        (25, vc, "VC · confirmed local screen", "Full arm · local X/Z outcomes"),
        (615, ml, "ML · BB8 context screen", "No-parasitic arm · D0 and return"),
    ):
        s.rect(x, 312, 560, 102, fill=WHITE, stroke=LINE)
        s.text(x + 18, 320, label, 21, NAVY, True)
        s.text(x + 18, 358, f"{value:.8f}".rstrip("0"), 29, RED, True)
        s.text(x + 235, 366, detail, 18, GRAY)
    s.rect(25, 430, 1150, 45, fill=_ORANGE_WASH)
    s.text(43, 439, "Both maximum absolute event errors exceed the 0.001 probability guard.", 22, RED, True)
    return Slide(
        "Pauli twirling changes how errors build up", s,
        "Mixed — toy repeated X error above; numerical discrepancies from the archived VC and ML screens below.",
        "Starting from zero, three identical coherent X over-rotations add to 30 degrees. With the same single-step flip probability p, the stochastic model flips the bit only when an odd number of independent X draws occurs. Two X faults cancel, leaving 3p(1−p)² + p³ after three draws. That illustrates why matching one step does not validate a repeated model. The registered four-qubit candidate uses 256 weights |Tr(PN)/16|² and an input-independent erasure probability Tr(Q)/16. The coherent reference keeps NρN† and the input-dependent loss Tr(Qρ). Each comparison uses identical events and preparations with all trials in the denominator.\n\n"
        "VC screens all 6⁴ product inputs in local X/Z bases on the confirmed controls. ML's worst error is D0 jointly with return in the no-parasitic X context with three gate folds and one syndrome round (tied with three rounds). Gate folds are not physical syndrome rounds. Both maxima exceed 0.001; the 20% relative checks on resolved contrasts (|Δcoh| > 0.0004) also failed. These are model discrepancies, not fault rates or decoded logical risks.",
        "Did the BB8 test reject the Pauli channels in baseline SI1000?",
        "No. It rejected this physical-block surrogate. The scheduled SI1000 Pauli noise remains in the model; the inserted physical process retains live coherence.",
        [_VC_SCREEN, f"{_VC}/note.md", _ML_SCREEN, f"{_ML}/note.md", _METHODS],
    )


def _recovery():
    s = Scene()
    row = _json(_ML_RETURN)["arms"]["full"]["cycles"][1]
    assert row["cycle"] == 2 and row["resolved_return_witness"]
    gain = row["maximum_input_population_return"]
    s.rect(25, 16, 635, 360, fill=LIGHT, stroke=LINE)
    s.text(43, 30, "Continuous multilevel evolution", 24, NAVY, True)
    for x, label in ((254, "Input"), (427, "Block 1"), (600, "Block 2")):
        s.text(x, 85, label, 21, GRAY, True, "center")
    s.text(43, 140, "Computational", 21, BLUE, True)
    s.text(43, 282, "Outside", 21, ORANGE, True)
    s.line(254, 157, 600, 157, LINE, 2)
    s.line(254, 298, 600, 298, LINE, 2)
    s.arrow(266, 157, 415, 157, BLUE, 3)
    s.arrow(439, 157, 588, 157, BLUE, 3)
    s.arrow(264, 169, 418, 287, ORANGE, 3)
    s.arrow(439, 298, 588, 298, ORANGE, 3)
    s.arrow(436, 287, 590, 168, GREEN, 3, dash=True)
    s.text(284, 219, "Exit", 20, ORANGE, True)
    s.text(531, 219, "Return", 20, GREEN, True)
    for x, y, color in ((254, 157, BLUE), (427, 157, BLUE), (600, 157, BLUE),
                         (427, 298, ORANGE), (600, 298, ORANGE)):
        s.circle(x, y, 9, color)
    s.text(43, 331, "No projection or reset between blocks.", 21, GRAY, True)

    s.rect(681, 16, 494, 360, fill=WHITE, stroke=LINE)
    s.text(699, 30, "ML full-arm return witness", 24, NAVY, True)
    s.text(699, 87, "Same normalized input · block 1 → 2", 21, GRAY)
    s.text(699, 128, f"{100*gain:+.5f}", 53, GREEN, True)
    s.text(699, 196, "percentage points of survival", 24, GREEN, True)
    s.line(699, 247, 1157, 247, LINE)
    s.text(699, 268, "Survival increased for this input.", 22, NAVY, True)
    s.text(699, 310, "An absorbing model cannot do that.", 21, GRAY)

    s.rect(25, 404, 1150, 61, fill=_ORANGE_WASH)
    s.text(43, 420, "BB8 scoring uses one insertion and scheduled resets, with no fitted return probability.", 21, NAVY, True)
    return Slide(
        "Leaked population can return coherently", s,
        "Mixed — arrows are schematic, not transition probabilities; the return witness is from archived ML dynamics.",
        "Leakage is population outside the dressed computational subspace. A continuous multilevel evolution can bring some of that amplitude back. ML carried the whole state across consecutive local blocks with the same clock, without resetting or projecting between them. Let Mₖ be the return map from the original input through block k. The maximum eigenvalue of M₂†M₂ − M₁†M₁ gives the change in survival for its normalized eigenvector: +0.00598490 as a probability. An absorbing computational-only model has nonincreasing survival for every input, even if its steps vary with time. The mean survival can still fall while a specific input recovers.\n\n"
        "This is a gate-block diagnostic, not a BB8 syndrome-round measurement or a universal recovery rate. The scored BB8 circuit inserts the archived multilevel process once. After the boundary it uses the declared flags and continuation; an ancilla flag clears only at its scheduled reset, and a data flag persists to final readout.",
        "Should we add a 0.59849% return rule to the BB8 suffix?",
        "No. The +0.59849 percentage points is a survival difference for a particular coherent input in uninterrupted local dynamics. It does not specify a transition probability for flagged shots in the circuit.",
        [_ML_RETURN, f"{_ML}/note.md", _WINDOW, _METHODS],
    )


def _instrument():
    s = Scene()
    s.text(25, 16, "FOUR LIVE/LEAK FLAGS  ·  16 SECTORS IN THE DECLARED LOGICAL FRAME", 22, NAVY, True)
    s.text(25, 58, "0 = live    1 = flagged    ·    Order: X0, D4, X1, D5", 22, GRAY)
    for x, flag, desc in ((25, "0000", "16 × 16 live state"), (415, "0010", "8 × 8 live state"), (805, "1111", "Probability weight only")):
        s.rect(x, 106, 370, 122, fill=LIGHT, stroke=LINE)
        for i, (wire, bit) in enumerate(zip(_WIRES, flag)):
            xc = x + 59 + 84*i
            role, color = _role(wire)
            s.text(xc, 113, role, 17, color, True, "center")
            s.rect(xc - 24, 140, 48, 39, fill=_ORANGE_WASH if bit == "1" else WHITE, stroke=LINE)
            s.text(xc, 143, bit, 26, ORANGE if bit == "1" else NAVY, True, "center")
        s.text(x + 185, 191, desc, 21, NAVY, True, "center")
    s.rect(25, 246, 1150, 164, fill=WHITE, stroke=LINE)
    s.text(44, 258, "EXAMPLE WITHIN SECTOR 0010", 21, BLUE, True)
    s.text(44, 297, "Live order: X0, D4, D5", 22, GRAY)
    s.text(44, 336, "|ψ⟩ = (|000⟩ + |101⟩) / √2", 25, NAVY, True)
    s.arrow(453, 337, 519, 337, BLUE, 3)
    s.text(544, 258, "|000⟩     |101⟩", 18, GRAY)
    for i in range(2):
        for j in range(2):
            x, y = 542 + j*63, 285+i*49
            s.rect(x, y, 60, 46, fill=_ORANGE_WASH if i != j else LIGHT, stroke=LINE)
            s.text(x+30, y+7, "½", 23, ORANGE if i != j else NAVY, True, "center")
    s.text(704, 289, "Keep these off-diagonal coherences", 22, BLUE, True)
    s.text(704, 329, "and the sector’s separate weight.", 22)
    s.text(704, 371, "Toy submatrix; all other entries are zero.", 18, GRAY)
    s.text(25, 432, "Coherence across flag sectors is discarded. The flags are internal model labels.", 23, NAVY, True)
    return Slide(
        "A flag instrument keeps coherence within each sector", s,
        "Mixed — verified flag order and live dimensions; the displayed three-qubit state is pedagogical.",
        "At the insertion boundary, group the output in the declared dressed coordinates by four live or leaked labels. The order is X0, D4, X1, D5. In 0010, X1 is flagged and the live state is on X0, D4 and D5, so its density matrix has eight rows and eight columns. The panel displays a toy normalized state in that register: only two basis states have support, and their coherence shows up in orange off-diagonal entries. The actual model traces away the leaked degrees of freedom in each sector and retains an unnormalized live density matrix. Its trace gives the branch weight, equivalent to multiplying a normalized conditional state by that weight. Even 1111 contributes a weight, though it has no live quantum state to propagate.\n\n"
        "The instrument discards coherence between different sectors. This reduction is scoped to the block-diagonal continuation used at this one insertion. A later coherent physical operation could make discarded coherence observable. No device measurement or hardware-calibrated leak sensor is added at this boundary.",
        "Does 0010 mean a device reported leakage on X1?",
        "No. It labels the modeled output block in the declared frame. The circuit readout remains at its scheduled position and follows a separate leakage-response hypothesis.",
        [_WINDOW, _WINDOW_REG, _REPORT, _METHODS],
    )


def _cx(s, x, y_control, y_target):
    s.line(x, y_control, x, y_target, ORANGE, 2)
    s.circle(x, y_control, 4, ORANGE)
    s.circle(x, y_target, 7, WHITE, ORANGE, 2)
    s.line(x - 5, y_target, x + 5, y_target, ORANGE, 2)
    s.line(x, y_target - 5, x, y_target + 5, ORANGE, 2)


def _models():
    s = Scene()
    unchanged = _frozen_window()
    s.text(25, 10, "IDEAL REFERENCE  ·  ROUND 1, LAYER 1", 21, NAVY, True)
    s.rect(25, 44, 1150, 152, fill=LIGHT, stroke=LINE)
    s.rect(368, 46, 199, 148, fill=_ORANGE_WASH, stroke=ORANGE, width=2)
    for x, label, color in (
        (227, "Noisy prep + H", NAVY), (468, "Selected CX pair", ORANGE),
        (669, "SI1000 once", NAVY), (847, "CX layers 2–4, H", NAVY), (1050, "Check readout → reset", NAVY),
    ):
        s.text(x, 52, label, 17, color, True, "center")
    ys = (88, 116, 144, 172)
    for y, wire in zip(ys, _WIRES):
        role, color = _role(wire)
        s.text(44, y - 10, f"{role} · {wire}", 17, color, True)
        s.arrow(122, y, 1150, y, GRAY, 1.6)
    for control, target in zip(ys[::2], ys[1::2]):
        s.rect(215, control - 10, 24, 20, fill=WHITE, stroke=GREEN)
        s.text(227, control - 9, "H", 14, GREEN, True, "center")
        _cx(s, 468, control, target)
        s.rect(637, control - 7, 64, target - control + 14, fill=WHITE, stroke=LINE)
        s.text(669, control + 3, "Depol₂", 16, GRAY, True, "center")

    s.text(25, 212, "FOUR REPLACEMENTS ON THOSE SAME FOUR WIRES", 21, NAVY, True)
    for x, label, detail, color, product in (
        (25, "Full", "Nominal cross-pair terms", BLUE, False),
        (319, "Full’s own match", "Pair channels from full", BLUE, True),
        (613, "No parasitic", "Four cross-pair terms off", PURPLE, False),
        (907, "No-parasitic match", "Pair channels from no parasitic", PURPLE, True),
    ):
        s.rect(x, 246, 268, 169, fill=WHITE, stroke=color, width=2)
        s.text(x + 13, 254, label, 18, color, True)
        s.text(x + 13, 280, detail, 15, GRAY)
        for y, wire in zip((318, 341, 367, 390), _WIRES):
            role, role_color = _role(wire)
            s.text(x + 13, y - 9, role, 16, role_color, True)
            s.line(x + 51, y, x + 250, y, GRAY, 1.5)
        if product:
            for y, pair in ((309, "Pair A"), (358, "Pair B")):
                s.rect(x + 85, y, 132, 41, fill=LIGHT, stroke=color, width=2)
                s.text(x + 151, y + 9, pair, 17, color, True, "center")
        else:
            s.rect(x + 85, 309, 132, 90, fill=LIGHT, stroke=color, width=2)
            s.text(x + 151, 341, "Joint block", 17, color, True, "center")
    for x, color in ((293, BLUE), (881, PURPLE)):
        s.arrow(x + 3, 331, x + 23, 331, color, 2)
    s.rect(25, 433, 1150, 42, fill=LIGHT)
    s.text(43, 440, f"Other {unchanged} CX slots stay ideal. All eight post-CX SI1000 channels stay once.", 22, NAVY, True)
    return Slide(
        "One circuit isolates four replacement choices", s,
        "Reconstructed — The ideal circuit shows only the selected wires; shared prefix and suffix are compressed.",
        "In the frozen X and Z circuits, noisy preparation and the X-ancilla Hadamards lead to the same first batch of eight disjoint CX slots. On these four wires, replace X0 to D4 and X1 to D5 together. This identifies circuit locations, not simultaneous execution of the corresponding physical pulses. The six other CX slots in that batch remain ideal. All eight scheduled post-CX depolarizing channels remain once, as do the later layers, readout and actual next-round reset. Data are not reset after the first readout; the reset in the suffix is for ancillas at the next round.\n\n"
        "The four inserts are full, full’s own matched product, no parasitic and no parasitic’s own matched product. No parasitic removes four cross-pair charge terms, with the intended terms, embedding and controls held fixed. It is a physical intervention, not a product construction. The ideal SI1000 reference leaves both original CXs in place; native Stim checks that software baseline separately.",
        "Is the joint process placed after the two selected ideal CXs?",
        "No. It replaces them as one block in round one, layer one. Only the scheduled post-CX noise follows at the same locations as before.",
        [_X_STIM, _Z_STIM, _WINDOW_REG, _WINDOW, _PILOT, _METHODS],
    )


def _marginals():
    s = Scene()
    s.text(25, 13, "TOY EVENTS  ·  E₁ ON PAIR A, E₂ ON PAIR B  ·  P(E₁) = P(E₂) = 10%", 22, GRAY, True)
    for x, heading, values, color in (
        (25, "Joint toy model", ((5, 5), (5, 85)), ORANGE),
        (615, "Matched product", ((1, 9), (9, 81)), BLUE),
    ):
        s.rect(x, 50, 560, 226, fill=LIGHT, stroke=LINE)
        s.text(x + 18, 59, heading, 24, color, True)
        for xc, label in ((235, "E₂ yes"), (361, "E₂ no"), (484, "Total")):
            s.text(x + xc, 98, label, 19, GRAY, True, "center")
        for i, (a, b) in enumerate(values):
            y = 126 + i*52
            s.text(x + 48, y + 13, ("E₁ yes", "E₁ no")[i], 20, GRAY, True)
            for j, value in enumerate((a, b)):
                xc = x + 235 + j*126
                both = i == j == 0
                s.rect(xc - 63, y, 126, 52, fill=_ORANGE_WASH if both else WHITE,
                       stroke=color if both else LINE, width=2 if both else 1)
                s.text(xc, y + 9, f"{value}%", 26, color if both else NAVY, both, "center")
            s.text(x + 484, y + 13, f"{a+b}%", 21, NAVY, True, "center")
        for xc, total in ((235, "10%"), (361, "90%"), (484, "100%")):
            s.text(x + xc, 239, total, 20, NAVY, True, "center")
        s.text(x + 48, 239, "Total", 19, GRAY, True)

    s.text(600, 289, "Both events: 5% jointly  →  10% × 10% = 1% independently", 23, NAVY, True, "center")
    s.rect(25, 335, 1150, 132, fill=WHITE, stroke=LINE)
    s.text(43, 345, "BB8: BUILD PAIR CHANNELS AT THE PREPARED INPUT σₐ ⊗ σᵦ", 21, NAVY, True)
    s.text(43, 382, "For Φₐ: fix B’s input, trace out B’s flagged output.", 20, BLUE, True)
    s.text(43, 422, "For Φᵦ: fix A’s input, trace out A’s flagged output.", 20, BLUE, True)
    s.arrow(585, 414, 643, 414, BLUE, 2)
    s.rect(664, 378, 491, 74, fill=LIGHT)
    s.text(909, 384, "Φₐ ⊗ Φᵦ   →   Rₐ ⊗ Rᵦ", 24, NAVY, True, "center")
    s.text(909, 418, "Same flagged marginals; no pair dependence", 19, GRAY, False, "center")
    return Slide(
        "The product keeps marginals and removes dependence", s,
        "Mixed — the 2×2 tables are toy probabilities, not BB8 rates; the pair-channel construction is the archived control.",
        "The row and column totals match in the two toy tables. The joint arm gives five percent probability to both events; an independent product with ten percent marginals gives one percent. This example does not specify any BB8 fault probability. In BB8, A is (X0, D4) and B is (X1, D5). Their prepared input factorizes as σₐ ⊗ σᵦ. For each physical instrument Φ, define Φₐ(ρₐ) = Trᵦ Φ(ρₐ ⊗ σᵦ) and Φᵦ(ρᵦ) = Trₐ Φ(σₐ ⊗ ρᵦ). These are linear, completely positive, trace-preserving pair channels.\n\n"
        "At the prepared input their product produces Rₐ ⊗ Rᵦ, matching both complete flagged marginal outputs, including flag weights and coherent live states. It deletes dependence between pairs, not within a pair. Rebuild the product for each physical arm. Matching need not hold at other spectator preparations or for final detector singles after later interactions.",
        "Why not use the full arm’s product for the no-parasitic arm?",
        "It need not match the no-parasitic arm’s prepared pair marginals. Comparing each physical arm with its own product controls for changes to those marginals.",
        [_WINDOW, _WINDOW_REG, _PILOT, _METHODS],
    )


def _exact():
    s = Scene()
    s.text(29, 16, "TOY JOINT LAW · ONE DETECTOR, TWO LOGICAL BITS", 22, NAVY, True)
    for x, column in zip((47, 205, 421, 562), ("Detector d", "Predicted", "Actual o", "P(d,o)")):
        s.text(x, 73, column, 19, GRAY, True)
    for i, (d, pred, actual, weight, fail) in enumerate((
        (0, "00", "00", "0.74", False), (0, "00", "01", "0.06", True),
        (1, "10", "10", "0.17", False), (1, "10", "01", "0.03", True),
    )):
        y = 111+i*54
        s.rect(29, y, 629, 48, fill=_ORANGE_WASH if fail else LIGHT)
        for x, entry in zip((47, 205, 421, 562), (str(d), pred, actual, weight)):
            s.text(x, y+7, entry, 23, ORANGE if fail else NAVY, fail)
    s.rect(29, 342, 629, 77, fill=_ORANGE_WASH)
    s.text(45, 353, "Add the failing rows once each:", 20, ORANGE, True)
    s.text(45, 382, "0.06 + 0.03 = 0.09", 26, ORANGE, True)
    s.line(681, 55, 681, 419, LINE)
    s.text(709, 70, "The same steps in BB8", 25, BLUE, True)
    for y, label, detail in (
        (121, "1   Build the joint law", "Weight the 16 flag sectors."),
        (210, "2   Convert the 32 raw bits", "16 detector bits + 2 logical bits."),
        (299, "3   Sum over failing cells", "2¹⁸ possible labels; some have zero mass."),
    ):
        s.text(709, y, label, 23, NAVY, True)
        s.text(709, y+35, detail, 21, GRAY)
    s.text(709, 388, "q = ∑ P(d,o) 1[f(d) ≠ o]", 22, BLUE, True)
    s.rect(29, 438, 1142, 43, fill=LIGHT)
    s.text(47, 445, "Exact in the declared finite model: no Monte Carlo error; model uncertainty remains.", 22)
    return Slide(
        "Weight the flag sectors to score exact risk", s,
        "Mixed — the four listed probabilities are pedagogical. BB8 counts and scoring conventions follow the frozen converter.",
        "Start with the toy joint law. The decoder sees only d, so both rows with the same detector bit get the same prediction. Compare the predicted and actual logical pairs row by row. The highlighted rows fail; the last row is still only one failure outcome even though both bits disagree. Add their probabilities, 0.06 and 0.03, to get 0.09 exactly in this toy law. These values are not BB8 results.\n\n"
        "In BB8, fix the arm, memory basis and one leakage response. Each conditional Born law contributes its flag-sector probability: P(d,o) = ∑ₛ w(s)P(d,o|s). E7R aligned the 32 readouts by scheduled measurement index, since allocating a wire for a leaked readout can change internal IDs. The frozen converter and XOR-noise calculation produce the joint detector and logical law over 2¹⁸ labels, including zero-mass cells. A frozen decoder sees only the detector part. Sum the mass of every mismatch as in the toy example. The finite-model expectation has no sampling error; it still depends on the physical model and continuation. The next slide compares this with the sampled estimate.",
        "Does normalizing inside each flag sector discard leakage shots?",
        "No. Each conditional law is multiplied by its sector weight, including leaked sectors. The decoder uses the joint detector word and is scored against both logical parities from that same outcome.",
        [_WINDOW, _PILOT, _ALIGNMENT, _REPORT, f"{_E7}/note.md"],
    )


def _sampling():
    s = Scene()
    rates = _rows(_RATES)
    shots = sum(int(r["shots"]) for r in rates)
    assert len(rates) == 52 and all(int(r["shots"]) == 50_000 for r in rates)
    example = [r for r in rates if r["basis"] == "z" and r["bridge"] == "dark" and float(r["leaked_one"]) == .5]
    full, match = (next(r for r in example if r["arm"] == arm) for arm in ("full", "independent_full"))
    contrast = next(r for r in _rows(_DIFFS) if r["basis"] == "z" and r["bridge"] == "dark"
                    and float(r["leaked_one"]) == .5 and r["comparison"] == "full_minus_independent")
    failures = (int(full["failures"]), int(match["failures"]))
    n = int(full["shots"])
    assert n == int(match["shots"])
    estimate, low, high, exact = (100 * float(contrast[key]) for key in ("estimate", "low", "high", "exact_delta"))

    s.rect(25, 16, 1150, 124, fill=LIGHT, stroke=LINE)
    s.text(43, 28, f"E7R fixed cohort: {len(rates)} × {n:,} = {shots:,} shots", 27, NAVY, True)
    s.text(43, 70, "12 contexts × 4 physical/control arms + 2 bases × 2 software baselines", 22)
    s.text(43, 103, "Two streams per arm, each 2,500 + 22,500 shots · pilots excluded · no discards", 21, GRAY)

    s.rect(25, 168, 574, 224, fill=WHITE, stroke=LINE)
    s.text(43, 180, "From arm bands to a contrast band", 23, BLUE, True)
    s.text(43, 222, "Armwise Wilson 95% is pointwise.\nUse exact-binomial component bands\nwith error 0.05 / 52 for joint coverage.", 21)
    s.text(43, 318, "Full − match: subtract opposite endpoints.", 21, NAVY, True)
    s.text(43, 351, "Lower = full low − match high; reverse for upper.", 20)

    s.rect(621, 168, 554, 224, fill=WHITE, stroke=LINE)
    s.text(639, 180, "Worked example · Z / dark / fair bit", 23, BLUE, True)
    s.text(639, 222, f"Full: {failures[0]:,}/{n:,}  ·  Match: {failures[1]:,}/{n:,}", 21)
    s.text(639, 260, f"Sample: {estimate:+.3f} pp   ·   Exact: {exact:+.3f} pp", 22)
    s.text(639, 302, "Simultaneous 95% interval", 21, GRAY)
    s.text(639, 346, f"[{low:+.4f}, {high:+.4f}] pp  ·  includes zero", 23, NAVY, True)

    s.rect(25, 416, 1150, 51, fill=LIGHT)
    s.text(43, 427, "Next → Absolute failure rates across the coupling grid (exact model)", 22, BLUE, True)
    return Slide(
        "The fixed-cohort sample has its own uncertainty", s,
        "Reconstructed — The archived Z/dark/fair-bit full-versus-own-match example is in percentage points (pp).",
        "The November tenth E7R cohort includes twelve contexts with four physical or control arms each, plus two software baseline implementations per memory basis. The five-thousand-shot checkpoint is part of the fifty-thousand total, not extra data or a chance to extend based on a result. Leaked shots stay in the denominator and pilots are excluded. A Wilson interval describes uncertainty in one sampled rate. For simultaneous contrasts, give the fifty-two binomial component bands joint coverage via Bonferroni-adjusted Clopper–Pearson intervals, then project by subtracting opposite endpoints.\n\n"
        "In the example the sampled contrast points in the opposite direction from the exact contrast, but its simultaneous interval includes zero. The interval describes uncertainty from sampling the finite model, not a range of hardware predictions. Next, read the absolute exact failure rates over the coupling grid. There the bands describe the range over leakage responses, not confidence intervals.",
        "Can I subtract the two point estimates and attach the Wilson interval from the full arm?",
        "No. Both rates are sampled, and the registered contrast uses both arms’ simultaneous component intervals.",
        [_RATES, _DIFFS, f"{_E7}/registration.json", f"{_E7}/sampling_counts.csv", f"{_VII}/power/README.md",
         f"{_FINAL}/coupling_grid.csv"],
    )


def slides() -> list[Slide]:
    """Return the eight noise-section scenes in lecture order."""
    return [_residual(), _twirl(), _recovery(), _instrument(), _models(), _marginals(), _exact(), _sampling()]
