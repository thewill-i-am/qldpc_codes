# Frozen-grid evidence report

From the **leakage-retune worktree root**, after all twelve jobs have finished:

```bash
py=/home/aguilw/quantum-metal/.venv/bin/python
report=experiments/leakage_retune/report
"$py" -I -B "$report/summarize.py"
"$py" -I -B "$report/summarize.py" --verify
```

Open `report/frozen-grid-v1/report.md` (relative to `experiments/leakage_retune/`) or `comparison.pdf` beside it. The first command reads [the pinned grid](../final_grid.py) and the existing physical endpoints, without starting simulations. Missing inputs, changed digests, inconsistent metadata or a failed readback exit nonzero. The complete report is staged privately and published as a directory. A **scientific** failure of a scalar threshold or map refinement is published as a failure; it is not a reason to discard a run. Re-running checks the original endpoints again and compares to the existing package without overwriting it.

### What to keep

Keep the entire generated `frozen-grid-v1/` directory together with the version-matched worktree. `--verify` uses **no ignored `results/` files**. It verifies the package manifest, replay software and input pins, all compact maps and role receipts, the historical baselines and the typed JSON decisions. `manifest.json` is a byte inventory, not an external signature. The large endpoint hash in each original `result.json` is verified during publication; rechecking that particular hash or rebuilding the projected maps from physical columns requires the original endpoint.

| Artifact | Contents |
|---|---|
| `report.md`, `comparison.pdf` | Reference-resolution before/after results at each spacing, with scalar qualification distinguished from convergence. |
| `summary.json`, `roles.csv` | Twelve like-resolution comparisons with original and retuned metrics, separate pass flags, sources and hashes. Probabilities are fractions. A relative reduction of 50 means **50%**; a reduction fraction of 0.001 means **0.1 percentage points**. |
| `refinements.csv` | Eight time-vs-reference or time-vs-basis comparisons. Only a global phase is aligned. Absolute leakage/overlap shifts are fractions, map/isometry norms dimensionless. |
| `readback/d{gap}-{role}/` | Byte copies of plan, result, controls and replay candidate, plus `small.npz`: 16×16 raw and framed maps, target, input bit order, frame metadata, singular values, worst input, physical complement Gram and both column Grams. No large states or embeddings. Load with `numpy.load(..., allow_pickle=False)`. |

### Inputs and scope

The [freeze](../FREEZE.md) selects [80](../modulation/pilots/gap80_v1.json), [100](../modulation/pilots/gap100_v1.json), [120](../modulation/pilots/gap120_v1.json) and [160 µm](../modulation/pilots/gap160_margin.json). See [training](../modulation/README.md), [replay contract](../validation/README.md), [physical endpoint audit](../validation/endpoint.py) and [original targets](../../../configs/e6_memory_loop.json). All results refer to one closed-system four-mode gate block; they do not establish hardware bandwidth, measured device performance or QEC outcomes.

The three non-nominal baseline sources are the byte-pinned GRIDS used by [the Q2 presentation](../../../docs/presentations/BB8_RESEARCH_LECTURE/q2_update.py). The [nominal ML selection](../../../docs/experiments/ML_2026-11-09_coherent-memory-loop/selected_reference.json) points to the L9 fine and coarse full jobs; the [basis register](../../../docs/experiments/ML_2026-11-09_coherent-memory-loop/10_continuous_basis.json) identifies L11. Use each job's **cycle-one** map and metrics, not its last cycle or top-level `best.metrics`.

For a quick read-only test before holdout completion:

```bash
"$py" -I -B "$report/test_report.py" -v
```

This checks the archived baselines, coherent-worst readback on the existing L5 commissioning endpoint (when present), distinction between a global and local phase in the refinement decision, rejection of bad singulars/target and PDF rendering in memory. It does not generate a final report.
