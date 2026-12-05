# BB8 after per-gap pulse recalibration

Question: at each physical gap, what is the modeled probability of at least one incorrect logical bit in the three-round `[[8,2,2]]` memory when the original pulses are replaced by that gap's [frozen calibrated pulses](../FREEZE.md)? Inputs, suffix, SI1000 rates, measurement locations, detector conversion and flag-unaware BP+OSD/BP+LSD decision functions are held fixed. No additional pulse fitting or control-error perturbations enter this calculation.

- [Results and before/after table](RESULTS.md) · [two-panel comparisons (PDF)](logical_failure.pdf) · [main CSV](four-gap-v1/rates.csv) · [Q1 coefficient sweep](q1-v1/rates.csv) · [sector contributions](four-gap-v1/reference_decomposition.csv).
- **Reference**: nine local levels, charge cutoff 22, maximum step 0.00625 ns. The two other Q2 resolutions are nine and eleven levels at 0.0125 ns. X and Z are separate memory experiments. `reduction_pp = 100 × (p_fixed − p_retuned)` is positive for improvement. All `p_` columns are fractions. Rows must match on gap, role, basis, response, leaked bit probability and decoder.
- The full retained propagated columns (not merely the computational map or a scalar leakage) are passed through the same dressed-coordinate completion as the earlier report. The prepared-prefix state for each basis yields sixteen live-sector density matrices. For each physical arm, taking the product of **its own** two flagged output marginals supplies the matched-independent control. No branch is discarded. Each exact risk is the sum of the frozen decoder’s failure effect against each live-qubit block, with only a common trace-roundoff normalization.
- Q2 compares the full process with a newly propagated off arm at the **same** gap and frozen waveform. Off starts from the very same sixteen dressed columns as full (including at nonnominal gaps) and removes only four post-inversion charge coefficients. The nominal Q1 experiment fixes the 100 µm **retuned** controls at all five strengths. Its physical `a=0,1` endpoints are the nominal Q2 off/full pair; its interior points are explicit reference-step propagations using `coupling_sweep.scaled_system`. Each Q1 curve has its own zero in its doubling denominator.
- Independent checks in `score.py` compile the circuit kernels, aggregate the joint law of detectors and logical outcomes for the reference dark/fair rows, then score the same fixed decisions. The seeded 50,000-shot samples per gap/basis/arm score both decoders on identical records. These are stochastic cross-checks of the finite-model expectations, with pointwise Wilson intervals. No reset is injected in these runs.

## Reproduction

The portable `sector_pack.npz` includes all full/off/own-matched states and all context/decoder effects; `q1-v1/interior_states.npz` adds the interior coefficient states. The following verifies both numerical grids and generates the comparison figure/readout from these compact inputs in the isolated worktree:

```sh
PY=/home/aguilw/quantum-metal/.venv/bin/python
D=experiments/leakage_retune/logical
"$PY" -I -B "$D/report.py"
```

For a raw replay, first produce/verify the full endpoints using `experiments/leakage_retune/final_grid.py`. Then run the off and nominal coefficient propagations and two scorers below. `--archive-root` points to the **same BB8 project's** historical working archive with E7R record kernels and E8V decoder effects under `results/` and their hash-pinned registration records. It is read-only. Source digests, job input references and pack digests are in both `receipt.json` files. Propagations retain the absolute clock, nominal n01, full-derived dressed input, frozen virtual-Z events and final frame; no fit on readback. The physics runs are bounded per-worker jobs and complete receipts can be reused. The scoring scripts require fresh destinations; preserve any already released data. `score_sweep.py` reads the `four-gap-v1` release; `report.py` reads the named release directories.

```sh
"$PY" -B "$D/run_off_grid.py"
"$PY" -B "$D/sweep.py" --queue
"$PY" -I -B "$D/score.py" --archive-root ../qldpc-correlated-noise
"$PY" -I -B "$D/score_sweep.py" --archive-root ../qldpc-correlated-noise
```
