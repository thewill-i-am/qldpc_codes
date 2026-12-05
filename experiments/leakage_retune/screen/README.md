# Serialized two-CNOT endpoint screen

From the **new worktree root**, run a single gap per process. Each run requires a new output directory. The CLI sets one BLAS thread and a 3 GiB address-space limit; at most two processes concurrently under a 6 GiB allocation. Full-tensor-checked seeds: `pilots/gap{80,100,120,160}.json`. **Best checked 100 µm:** `pilots/gap100_short.json`. Additional short-flank training seeds for the other gaps have `_short_screen.json` suffixes. See [commissioning results, readbacks and costs](COMMISSIONING.md).

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
PY=/home/aguilw/quantum-metal/.venv/bin/python
RUN=experiments.leakage_retune.screen.train
D=results/leakage_retune/screen
# Select G=80, G=100, G=120, or G=160 separately.
G=100
$PY -B -m $RUN benchmark --gap $G --archive ../qldpc-correlated-noise --out $D/agent${G}_baseline
SEED=experiments/leakage_retune/screen/pilots/gap$G.json
$PY -B -m $RUN orbit --gap $G --candidate $SEED --ramp-steps 128 --evals 1025 --out $D/agent${G}_orbit
$PY -B -m $RUN train --gap $G --family all --candidate $D/agent${G}_orbit/candidate.json --ramp-steps 128 --goal .9906 --iterations 8 --evals 370 --seconds 360 --out $D/agent${G}_all
$PY -B -m $RUN score --gap $G --candidate $D/agent${G}_all/candidate.json --ramp-steps 256 --iq-dt .25 --knots 41 --out $D/agent${G}_refine
```

API: `from experiments.leakage_retune.screen.model import Screen, baseline`; use `m=Screen(100,cap=6)`; `w=baseline()`; `m.evaluate(w)` reports fractions; `W,M=m.propagate(w)` returns the full retained isometry and unnormalized fixed-frame 16×16 map. `Screen` has per-instance LRU caches. For a custom optimizer, hold one instance for thousands of evaluations. `train.Run(m, path, seconds, evaluations)` supports `simulate(w,label)` and `optimize(w,family,iterations,radius)`; close `run.trace` at the end. The complete best waveform is written after each incumbent improvement. All FD probes, rejected steps, objective values and evaluated waveforms (including final explicit phase controls) are in `trials.jsonl`.

### Hamiltonian, clock and approximations

- C(d) from Dan's extracted signed Maxwell matrix or accepted 100 µm nominal. Isolated charge eigenvectors from the repository's `TransmonSystem`, cutoff ±22, EJ/h = 24,18,25,19 GHz. **All six** inverse-capacitance charge products enter the four-mode Hamiltonian, including counterrotating contributions. No tuning to Q2 endpoint numbers.
- Default CLI uses 210 product labels up to total excitation 6, with virtual states through 8 for static block downfolding. At a flux grid point diagonalize in the instantaneous isolated eigenbasis; identify each total-excitation manifold by overlap, take the orthogonal polar factor of its projected eigenvectors, and form the Hermitian effective Hamiltonian with the coupled eigenvalues. This polar decomposition defines coordinates for a Hamiltonian, **never** a repair of a propagated map. Use cubic splines of block Hamiltonians, not interpolated eigenvectors. IQ and CZ matrices share the idle dressed basis. Retain leakage from earlier segments coherently.
- CZ: exact constant plateau spectral evolution; midpoint flank product; symmetric descending flank is the transpose of the ascending operator. Same original endpoints, `hold=slot_length-2*ramp`. Default PlateauFlux rising fraction `sin(pi*u/2)^2`; optional `shape:"quintic"` uses `u^3*(10-15*u+6*u^2)` on the rise, reversed on fall. Omits nonadiabatic inter-excitation-manifold motion from the moving isolated basis. Very short ramps need separate validation.
- Microwave: dressed charge matrix divided by **nominal** n01. Keep adjacent-excitation drive in a carrier rotating frame with leading diagonal counterrotating correction; symmetric drift split and 6th-order polynomial short drive kick, using precomputed powers of the real charge matrix. Absolute IQ phase includes original origin, centered detuning and accumulated frame events. Cache phase-independent propagators. Evaluate coherent two-CNOT target after nominal-frequency demodulation and explicit output Z angles. Report `worst=1-lambda_min(M†M)`, not basis maximum. Check `||W†W-I||`.
- `core` tunes CZ amplitudes and flanks, eight IQ phases and four output angles. Changes in single-excitation CZ phase are used as coordinates for a corresponding explicit update to the internal frame, so the trust box can move without immediately losing overlap. `shared` also tunes amplitude, centered carrier detuning and DRAG shared between pre/post pulses of each kind. `all` tunes those three independently on all eight IQ pulses. `flux`, `phase`, `iq`, `iqonly` restrict the controls. Training steps linearize the **entire propagated leakage amplitude** and traceless target residual, then minimize their spectral-norm/overlap objective in a box, backtracking against actual simulations. Input/output waveform remains in archived units; no phase fitting when scoring. Best selection is overlap-feasible first, then minimum worst leakage. `--goal .9902` reserves a little overlap margin; independent full-H validation is required.

### Other useful starts

Omit `--candidate` to start at ML `finest_results.full/best`. `orbit` explores continuous and discrete phase transformations preserving the *ideal qubit* action of the Hadamard-CZ-Hadamard decomposition; the leakage and overlap are evaluated anew. `basins` explores one CZ slot; `joint` scans *both* simultaneously. The latter first proposes flanks around multiple 11–20 and 11–02 resonances using four-mode one- and two-excitation manifolds. Then it contracts forward and backward 210×16 columns across the long idle. The middle contraction is over **all 210 states**, never 16 intermediate logical states. It scores all actual two-CNOT maps and stores `joint_scores.npz` (right × left) and `joint_library.json` to reconstruct each waveform, including applied output-Z deltas. Best is independently replayed chronologically. Use ≥128 flank steps on long flanks; increase to 256 on final readback. Try near-feasible flux basins rather than insisting on .99 before retuning the IQ pulses:

```bash
$PY -B -m $RUN joint --gap $G --candidate $SEED --ramp-steps 128 --evals 9804 --seconds 300 --out $D/agent${G}_joint
$PY -B -m $RUN restarts --gap $G --library $D/agent${G}_joint --family core --ramp-steps 128 --iterations 6 --evals 650 --seconds 300 --out $D/agent${G}_jpolish
```

`benchmark` works from tracked scalar references alone; `--archive` also reads nonnominal full-H arrays for map and leakage-Gram comparisons. `tensor_check` is an optional single-grid engineering replay using the independent stock full-tensor Q2 kernel. Use the sibling validation workflow for the registered role grids. `python -B -m unittest experiments.leakage_retune.screen.test_screen` exercises the published nominal map/witness, explicit phases, midpoint contraction and clock rejection.
