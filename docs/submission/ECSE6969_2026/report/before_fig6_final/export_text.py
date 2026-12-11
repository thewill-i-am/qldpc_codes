"""Export this edition as reflowable text, including the numbers behind its figures."""

import argparse
import os
import re
import subprocess
from pathlib import Path


def aligned(headers, rows):
    lines = [headers, *rows]
    widths = [max(map(len, column)) for column in zip(*lines, strict=True)]
    return "\n".join("  ".join(cell.rjust(w) for cell, w in zip(row, widths)) for row in lines)


def export(tex, pandoc):
    data = {name: [line.split() for line in rows.strip().splitlines()[1:]]
            for rows, name in re.findall(r"\\pgfplotstableread\{([^{}]+)\}\\(\w+)", tex)}
    refs = re.findall(r"\\bibitem\{(\w+)\}", tex)
    body = tex.split(r"\begin{document}", 1)[1].split(r"\end{document}", 1)[0]
    body = body.replace(r"\clearpage", "").replace(r"\newpage", "")
    body = body.replace(r"\begin{center}", "").replace(r"\end{center}", "")
    body = re.sub(r"\\\\\[\d+pt\]", "\n\n", body)
    body = body.replace(r"\begin{thebibliography}{99}", "\n\nReferences\n\n").replace(r"\end{thebibliography}", "")
    body = re.sub(r"\\bibitem\{(\w+)\}", lambda m: f"\n\n[{refs.index(m[1]) + 1}] ", body)
    body = re.sub(r"\\cite\{([\w,]+)\}", lambda m: "[" + ", ".join(str(refs.index(k) + 1) for k in m[1].split(",")) + "]", body)
    body = re.sub(r"\\href\{([^{}]+)\}\{([^{}]+)\}", lambda m: m[2] + r" (\verb|" + m[1] + "|)", body)
    body = re.sub(r"\\path\{([^}]+)\}", lambda m: r"\verb|" + m[1] + "|", body)
    body = body.replace(r"\um", r"\,\mu\mathrm{m}").replace(r"\pL", r"p_{\mathrm{L}}")
    # Transcribe the displayed equations rather than relying on a PDF font's reading order.
    body = re.sub(r"\\begin\{equation\}.*?\\end\{equation\}",
                  "\n\nEQUATIONONE\n\n", body, flags=re.S)
    body = re.sub(r"\\\[.*?\\\]", "\n\nPAIROUTPUT\n\n", body, flags=re.S)
    supplements = {
        "EQUATIONONE": "H(t;s) = (2e)² nᵀ C(s)⁻¹ n / 2 − Σᵢ Eⱼ,ᵢ(Φᵢ(t)) cos φᵢ + H_drive(t).   (1)",
        "PAIROUTPUT": "R_A(a) ⊗ R_B(a),   R_A = Tr_B(R_AB),   R_B = Tr_A(R_AB).",
    }
    labels = {}
    header_rows = {
        "tab:gate": ("Gap (µm)", "Worst old (%)", "Worst new (%)", "Mean old (%)", "Mean new (%)", "Overlap old (%)", "Overlap new (%)"),
        "tab:reset": ("Gap (µm)", "Basis", "P(L)", "P(F|L)", "P(L|F)", "P(F)", "Reset (%)", "Drop (pp)"),
        "tab:bb72": ("p", "Failures/shots", "Local rate", "95% interval", "Graph approx.", "Ratio bounds"),
        "tab:emsensitivity": ("Near-edge h (µm)", "D4–D5 mutual (aF)", "Charge coefficient (MHz)"),
    }

    def visual(match):
        kind, block = match[1], match[0]
        cap, label = re.search(r"\\caption\{(.*?)\}\s*\\label\{([^}]+)\}", block, re.S).groups()
        count = 1 + sum(key.split(":")[0] == label.split(":")[0] for key in labels)
        labels[label] = count
        if kind == "table":
            rows = re.findall(r"^([\d.]+ & .+?)\\\\", block, re.M)
            parsed = [r.replace("$", "").split(" & ")[:len(header_rows[label])] for r in rows]
            content = aligned(header_rows[label], parsed)
        elif label == "fig:pipeline":
            content = ("1. Physical model: Q2 varies the metal-edge gap of two rows of transmons; Gmsh and "
                       "four Palace electrostatic solves provide C(s). The full inverse sets charge interactions. "
                       "Q1 varies four cross-pair terms at 100 µm with a frozen waveform. Q2 compares the original pulse policy and gap-specific recalibration.\n"
                       "2. Gate output and controls: Pauli plus uniform erasure fails the event test. Retain the "
                       "joint live state in each of 16 leakage sectors; check overlap and final leakage. Score the "
                       "full process, a product of its own prepared pair marginals, and a separate propagation "
                       "with cross terms off at the same gap.\n"
                       "3. Circuit and decoding: one joint insertion replaces two of 96 CNOTs in round 1, layer 1. "
                       "After three rounds, 32 record bits give 16 detectors and two logical outcomes. Frozen "
                       "BP+OSD predicts from detectors alone; BP+LSD scores the same records. Either wrong bit fails.\n"
                       "4. Risk and checks: sum failure over sectors at their Born weights. Compare full and matched "
                       "at fixed strength, each curve to its own zero, and full to off at the same gap. Cross-check "
                       "with the nominal 52 × 50,000 sampled shots, three Q2 resolutions and readout variants; "
                       "use the endpoint flags separately to measure coincidence and test selective reset.")
        elif label == "fig:site":
            content = ("Nominal layout: s = 100 µm between the facing vertical metal tips, as marked by the arrow. Within each row the facing-tip gap stays at 20 µm. Rows (top to bottom): X1 → D5 and X0 → D4. Four dashed cross-row links: "
                       "X0–X1, X0–D5, D4–X1 and D4–D5. The joint process occupies two of "
                       "eight CNOT slots in round 1, layer 1.")
        elif label == "fig:q1":
            content = ("Solid circles: full four-transmon process. Dashed open squares: own matched product.\n\n" +
                       '\n\n'.join(policy+'\n'+aligned(("a", "X full (%)", "X matched (%)", "Z full (%)", "Z matched (%)"), data[key])
                                   for policy,key in [('Original pulse','couplingdata'),('Recalibrated pulse','retunecoupling')]))
        elif label == 'fig:emgaps':
            content = aligned(('Gap (µm)','D4–D5 mutual (aF)','D4–D5 charge term (MHz)'), data['emgaps'])+'\n\nWorst-input leakage (%), limit 0.10%:\n'+aligned(('Gap (µm)','Original full','Original off','Retuned full','Retuned off'),data['worstgaps'])
        elif label == 'fig:spacingarms':
            rows=[]
            for policy,prefix in [('Original','spacing'),('Retuned','retuneSpacing')]:
                for basis in 'XZ':
                    for s,*v in data[prefix+basis]:
                        for i,arm in enumerate(('Full','Matched','Cross terms off')):
                            mid,lo,hi=v[3*i:3*i+3]; rows.append((policy,basis,s,arm,mid,lo+'–'+hi))
            content=aligned(('Policy','Memory','Gap (µm)','Arm','Dark/fair (%)','Six-response range (%)'),rows)
        elif label == "fig:gaps":
            content = aligned(("Gap (µm)", "X original (%)", "X retuned (%)", "Z original (%)", "Z retuned (%)"), data['policydata'])
        else:
            raise ValueError(label)
        tag = "VISUAL" + label.split(":")[1].upper()
        supplements[tag] = content
        return f"\n\n{kind.title()} {count}: {cap}\n\n{tag}\n\n"

    body = re.sub(r"\\begin\{(figure|table)\}.*?\\end\{\1\}", visual, body, flags=re.S)
    body = body.replace(r"\ref{sec:bb72}", "4.7")
    body = re.sub(r"\\ref\{([^}]+)\}", lambda m: str(labels[m[1]]), body)
    section, sub = 0, 0

    def heading(m):
        nonlocal section, sub
        if m[1] == "section":
            section, sub = section + 1, 0
        else:
            sub += 1
        n = f"{section}.{sub}" if sub else str(section)
        return f"\n\n{n}  {m[2]}\n\n"

    body = re.sub(r"\\(section|subsection)\{([^}]+)\}", heading, body)
    out = subprocess.run([pandoc, "-f", "latex", "-t", "plain", "--wrap=auto", "--columns=95"],
                         input=body, text=True, capture_output=True, check=True)
    if out.stderr:
        raise RuntimeError(out.stderr)
    text = out.stdout.replace(" ⋅", " · ")
    for tag, value in supplements.items():
        if text.count(tag) != 1:
            raise ValueError(f"Missing or duplicate export marker: {tag}")
        text = text.replace(tag, value)
    return text


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pandoc", default=os.environ.get("PANDOC", "pandoc"))
    parser.add_argument("--output", type=Path, default=here / "Final_Report.txt")
    args = parser.parse_args()
    args.output.write_text(export((here / "Final_Report.tex").read_text(encoding="utf-8"), args.pandoc), encoding="utf-8")
