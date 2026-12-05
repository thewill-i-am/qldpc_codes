# Smooth plateau endpoint training

Commissioned freezes are in `pilots/gap{80,100,120,160}_v1.json`; **prefer `pilots/gap160_margin.json` at 160 µm**, which improves both overlap and worst leakage. `gap80_margin.json` trades a small amount of leakage for higher overlap at 80 µm. See [training and replay evidence](COMMISSIONING.md). For a continuation, **use that gap's freeze as `--candidate` and omit `--anchors`**. Example from the worktree root:

```bash
G=80; D=results/leakage_retune/modulation
/home/aguilw/quantum-metal/.venv/bin/python -B -m experiments.leakage_retune.modulation.train train \
  --gap $G --candidate experiments/leakage_retune/modulation/pilots/gap${G}_v1.json \
  --substeps 8 --phase-track --edges --iq --iq-every 3 --goal .9909 --floor .9905 \
  --iterations 24 --evals 150 --seconds 420 --out $D/next${G}
```

Run from the BB8 leakage-retune worktree. `Modulated` wraps the unchanged 210-state geometry-specific screen. The only new physical control is optional `flux[j].plateau_correction_Phi0`: **3–97** equally spaced numeric offsets on the hold, first/last exactly zero, |c|≤.015 and 0≤A+c≤.3. Between successive anchors use `A + c[j] + (c[j+1]-c[j])*(1-cos(pi*v))/2`, `0≤v≤1`. No rescaling, moving knots, or change to the archived edge shape. IQ voltage units remain nominal n01. Complete physical candidates include both internal frames and the output angles; scoring applies exactly those angles.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
P=/home/aguilw/quantum-metal/.venv/bin/python
RUN=experiments.leakage_retune.modulation.train
D=results/leakage_retune/modulation
G=160                         # or 80, 100, 120
S=experiments/leakage_retune/screen/pilots/gap${G}_short_screen.json
[ "$G" = 100 ] && S=experiments/leakage_retune/screen/pilots/gap100_short.json
$P -B -m $RUN train --gap $G --candidate "$S" --anchors 33 --substeps 4 --iterations 24 --seconds 180 --out $D/agent${G}_start
$P -B -m $RUN train --gap $G --candidate $D/agent${G}_start/candidate.json --anchors 65 --iq --phase-track --substeps 4 --iterations 25 --evals 180 --seconds 600 --out $D/agent${G}_iq
$P -B -m $RUN score --gap $G --candidate $D/agent${G}_iq/candidate.json --exact --substeps 16 --iq-dt .25 --knots 41 --ramp-steps 256 --out $D/agent${G}_fine
```

Use a **new** destination per CLI run. One thread and ≤3 GiB address space per CLI process. `--transfer-from` explicitly takes control values from another gap, recomputing the entire endpoint. `--anchors` **resamples** an existing physical control, potentially changing its score: omit when evaluating a freeze. `--substeps` is the number of midpoint-exponential slices **per anchor interval**. `--iq` unlocks scale, DRAG and detuning independently on all eight IQ pulses. Without it, IQ phases, output angles and all interior plateau anchors are active. `--edges` also unlocks base amplitude and flank length with the same total slot. `--phase-track` writes explicit post-CZ frame changes based on the single-excitation phase response; the objective is always computed from the physical two-CNOT propagation. Goal and trust settings are adjustable (`--help`).

**API.** `from experiments.leakage_retune.modulation.model import Modulated,seed`; `m=Modulated(80,substeps=8)`; `m.evaluate(w)` returns the three fractions and isometry guard. `m.endpoint(w)` returns the propagated columns and the framed map as its first two results. `m.endpoint(w,grad=True,iq_controls=True)` additionally returns `dW,dM,names` in actual anchor-Phi0, phase-rad and archived IQ units. `seed(w,n)` adds zero offsets or explicitly resamples a previous field.

**Integrator and objective.** Each hold slice uses the actual four-island effective Hamiltonian at its midpoint. Panels tabulate the *exponential matrix* (never eigenvectors) with degree-12 Chebyshev interpolation, split at Hamiltonian spline knots. `--exact` independently diagonalizes at every slice and uses the exponential divided difference for Fréchet derivatives. A prefix-adjoint sweep accumulates sensitivities from both ends of each cosine interval, then transports them through the complete remaining sequence. No between-gate projection. Base amplitudes and edge lengths also have discrete propagator derivatives (including `d(hold)/d(ramp)=-2`). IQ tangents differentiate the calibrated drift/DRAG/kick polynomial and clock phases. `--iq-every N` refreshes the more costly 24 IQ shape coordinates every N iterations. The smooth trust-region model uses the leakage matrix `L=(1−VV†)W`, its largest singular value squared and `||L||²_F/16` for all-column loss. The overlap constraint uses the identity `1-F = ||L||²_F/16 + ||M−T tr(T†M)/16||²_F/17`. Real trials backtrack against `worst + meanweight*mean + penalty*max(goal-overlap,0) + roughness`. Roughness penalizes second differences; hard physical bounds apply at all times. Incumbents prefer overlap ≥.9903 (overridable with `--floor`), then minimize coherent worst leakage. `candidate.json`, `trials.jsonl`, `iterations.json` and `settings.json` retain evidence, complete waveforms and costs. These simulations are reduced-space training screens.

**Other basins and numerical checks.** `bank` proposes random tapered Fourier + optional IQ phase perturbations (`--orbit`); `splice --sources ...` combines distinct trained or unmodulated seeds at the long idle. Each uses a complete 210-state midpoint contraction and stores the grid, sources and explicit output phase deltas. Both replay finalists chronologically. `audit convergence --gap G --candidate FILE --high --substeps 4 8 16 32 --out DIR` compares unitarity, same-frame map, leakage Gram and witness against the finest setting. `audit lab` uses the independent truncated moving-local-basis Hamiltonian with basis-derivative terms, real lab IQ, DOP853 and no drive RWA. `tensor_holdout` uses the separate validator's physical pulse source, stock full-H split and endpoint audit for a single-grid engineering check. All commands use the module prefix `experiments.leakage_retune.modulation.`; none fits output phases on readback.

For a margin-focused continuation, try `--quotient .8 --goal .9931 --floor .9926 --penalty 12`. In the *local subproblem only* this blends the physical leakage residual with `R=sqrt(L†L)` and its Sylvester derivative `R dR + dR R = d(L†L)`. Their input Gram is identical. This avoids penalizing irrelevant rotations of the leaked output when stepping the controls. Backtracking, ranking and held-out scoring still use the actual full chronological simulation. The optional `--conic` inner solver instead adds violated worst-input witnesses to a convex bundle; it can fall back to the normal SQP step and is not necessary to reproduce the v1 pilots.
