"""Plot saved convergence comparisons only; no new numerical solve."""

import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

directory = Path(__file__).resolve().parent
with (directory / "cases.csv").open() as stream:
    cases = {row["case"]: row for row in csv.DictReader(stream)}
output = directory / "convergence.png"
if output.exists():
    raise FileExistsError("Preserve the existing plot; use a separate record for revisions")
ordered = [cases[key] for key in ("linear_tight", "h16_p2", "h12_p2")]
fig, axes = plt.subplots(1, 2, figsize=(10, 4.3))
for ax, key, scale, ylabel in (
    (axes[0], "C_X0_fF", 1, "X0 Maxwell diagonal C (fF)"),
    (axes[1], "lambda_X0_X1_Hz", 1e-3, "Conditional f_lambda, X0--X1 (kHz)"),
):
    ax.plot([float(row["h_um"]) for row in ordered], [float(row[key])*scale for row in ordered],
            "o-", label="p2, two glass cells")
    for name, marker, label in (("vertical_h16", "s", "p2, refined vertical layers"),
                                ("h12_p1", "^", "p1 on the same h12 mesh")):
        row = cases[name]
        ax.scatter(float(row["h_um"]), float(row[key])*scale, marker=marker, s=60, label=label)
    ax.set(xlabel="Near-conductor mesh length (um); finer to the right", ylabel=ylabel, xticks=[20, 16, 12])
    ax.invert_xaxis()
    ax.grid(alpha=.25)
    ax.legend(fontsize=8)
fig.suptitle("Fixed glass-stack model: observed numerical differences, not error bounds")
fig.tight_layout()
fig.savefig(output, dpi=150)
plt.close(fig)
