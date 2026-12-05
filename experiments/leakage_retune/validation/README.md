# Independent per-gap gate replay

From the **leakage-retune worktree root** (Linux, project physics environment):

```sh
py=/home/aguilw/quantum-metal/.venv/bin/python
val=experiments/leakage_retune/validation
out=results/leakage_retune/validation
cand=results/leakage_retune/flux_design/candidate_160.json  # substitute the frozen file
"$py" -I -B "$val/replay.py" --candidate "$cand" --check-only
"$py" -I -B "$val/replay.py" --candidate "$cand" --levels 9 --dt .00625 --out "$out/selected-d160-ref"
```

Use `--levels 9 --dt .0125` for the time comparison and `--levels 11 --dt .0125` for the basis comparison, each with a **new** output directory and the **same frozen input**. Each invocation runs one full arm, one cycle, one resolution. Run serially. The CLI pins itself to one available CPU, sets BLAS threads to one before importing NumPy/SciPy, and caps virtual address space at 3 GiB (or the incoming lower limit). Progress is printed at physical boundaries. A completed gate that misses an engineering target is still a completed replay: read `result.json` → `gate.checks`. An interrupted run has no valid completion receipt; use a new directory on retry.

For the archived ML controls substitute `--baseline-gap 80|100|120|160` for `--candidate FILE`. This selects tracked `docs/experiments/ML_2026-11-09_coherent-memory-loop/selected_reference.json` → `finest_results.full` → `best`; start/end come from its events. The reconstructed waveform has the published Q2 canonical SHA-256 `55908634bd0ac3c22e47d4714a0ae0dadcaebf5714700cdb23f544ca445fe322`. A complete, editable example input is `results/leakage_retune/validation/d160-baseline-L5-dt025/candidate.json`.

## Frozen specification

- Input is `{"gap_um": integer, "waveform": {...}}`. Require `start_ns`, `end_ns`, `physical_duration_ns`, `flux`, `microwave`, `frames`, and `output_calibration_angles_rad`. `events` can be omitted; if present it must equal the archive. Model and target cannot be supplied by the optimizer. Matrix bytes are pinned in `spec.py`: owner-accepted GF/h2/p3 for 100 µm, Dan's primary E9S extractions for 80, 120 and 160 µm. Check terminal order, signed Maxwell matrix, SPD, units and inverse consistency before use.
- Q2 `TransmonSystem`: all six pair interactions from the **complete** inverse, four symmetric SQUIDs, EJ/h `[24,18,25,19]` GHz, charge states −22…22. Retain `L` isolated levels per island. Prepare all 16 full-H idle dressed binary states in `[X0,D4,X1,D5]` order (last bit fastest); verify continuation against nominal **in charge coordinates** with Q2 `embedding`. The same embedding is used for final readout.
- Absolute start/origin **540 ns**, end **2571.735662024877 ns**, duration **2031.735662024877 ns**. Keep both CZs on X0 and X1, and all eight physical sin² IQ pulses on D4/D5 in their fixed slots (target rotations before and after each CZ), both settling intervals and the intervening 150 ns idle. For CZs change `amplitude` in `[0,.3]` Phi0, `ramp_ns>0` and `hold_ns>=0`; preserve each `start + 2*ramp + hold` to within 1e−12 ns. Absent `shape` or `"sin2"` uses project `pulse_calibration.PlateauFlux`. `"quintic"` uses `bb8_cz_search.ShapedFlux` with normalized edge `u³(10−15u+6u²)`, symmetric rise/fall and constant hold. Other shapes fail input validation.
- Optional CZ field `"plateau_correction_Phi0": [0, 0.014, -0.011, 0.004, 0]` modifies **only the hold**. Supply 3–97 finite numbers on a positive hold. First and last must equal zero, `abs(c[j]) <= .015` and `0 <= amplitude + c[j] <= .3` for every anchor. The first anchor is at `start_ns + ramp_ns`, the last at the fall start; the intervening anchors are equally spaced in absolute ns. With `v` the fractional time between adjacent anchors, flux is `amplitude + c[j] + (c[j+1] - c[j]) * (1 - cos(pi*v))/2`. Slopes vanish at both ends of every interval. `plateau.py` delegates both ramps to the original edge object and includes **every** anchor in the split grid, even for equal-valued neighbors. Omitting the field uses the original class and grid. The direct-split policy still applies to the entire pulse.
- Preserve IQ nodes, starts, durations, base carriers, shared origin, angle, base axis phase and envelope. The supplied ML-style `scale` (`.5…1.5`), pulse-centered `detuning_MHz` (`−5…5`), `drag_ns` and `phase_offset` are physical controls. Use nominal positive `n01` normalization: compensate the worker's local denominator by multiplying its scale by `n01_gap/n01_nominal`. No retuning to the gap's isolated transition frequency during validation.
- Use the four predeclared virtual-Z events at the archived times and the candidate's final calibration vector. Freeze them **before** propagation. Q2 software tracking subtracts accumulated offsets from subsequent IQ phases without rotating the physical state. Demodulate `B = V†W` on its **rows** by `exp(+2πi (bits·f01_nominal) duration − i bits·offsets)`. Do not use the propagator's native-gap framed map. No fitted frame, polar projection, computational postselection or state normalization. `TARGET` is checked against the full truth table `(a,b,c,d) → (a,b xor a,c,d xor c)`.
- Only direct `ContinuousPropagator(full, {'eigenvector_prefixes': []})` / `FusedChargeSplit` is used, including both holds and idles. Each segment takes `ceil(duration/dt)` equal fourth-order split steps. No projected or stationary solver. Full-space isometry guard is `1e−9`; the projected 16×16 map need **not** be unitary. `endpoint.py` checks its contraction, the projected raw/framed maps, and bounds on Haar target overlap. It rederives mean and worst leakage as `1−sum(s²)/16` and `1−min(s²)` and checks both against Q2 metrics and the physical complement `W−VB`. The last right singular vector is the coherent worst-input witness.
- Gate thresholds per role: average target overlap ≥ .99, mean and worst leakage each ≤ .001. For Q2 numerical refinement compare **time vs reference** and **time vs basis** using the same candidate, gap, frame convention and target; Q2's `dynamics.map_difference` allows only a global phase for the map-distance diagnostic. Operator-norm and absolute mean/worst leakage movement thresholds are each `2e−4`, with the isometry guard above. One role's `gate.passed` does not establish numerical convergence.

## Artifacts and executed checks

`plan.json` binds the candidate, both matrix artifacts, solver, code hashes, versions and resource limits. `controls.json` records the compiled drive representation, knots, frame and dressing checks. `endpoint.npz` stores unrepaired physical columns `states` and `embedding`, `raw_map`, `computational_map`, `target`, frame metadata, ordered `bits`, `singular_values`, `worst_input`, `leaked_witness` (unnormalized physical complement) and `leakage_gram`. Load with `np.load(..., allow_pickle=False)`. `result.json` binds all artifacts by digest and includes metrics, checks and resources.

| Check at d160 | Observation |
|---|---|
| New complete L5, dt=.025 ns archived-pulse replay | 81,271 steps, 157.69 s. Overlap .766596866, mean leakage .029337239, worst .112033243. Isometry defect 4.73e−11. **Smoke only**; L5 is not converged. |
| Separate full L5 replay using historical Q2 `wave_context` + `shifted_cycle` | Same raw map, framed map, offsets, embedding and **all physical columns** (absolute differences zero, no phase alignment). Combined check with contract and L9 readback: 170.98 s, 92,396 KiB resident high-water mark. |
| Read-only readback of published L9/.00625 endpoint | Grid → checkpoint → NPZ verified by SHA-256. Reconstructed overlap .989897391942, mean leakage .001630933000 and worst leakage .005886040418; all three agree with publication. This uses archived L9 columns, **not new L9 gate propagation**. |
| New L9 and L11 short idle propagations at all three production resolutions | Gap and nominal dressed embeddings built inside the cap. Compare all propagated columns against exact idle eigenphases: maximum norm difference 4.67e−9, elapsed 72.58 s, peak RSS 595,352 KiB. |

Receipts are `results/leakage_retune/validation/{d160-baseline-L5-dt025/result.json,crosscheck-d160.json,three-grid-idle-check.json}`. The initial smoke's `ru_maxrss` field includes the pre-exec launcher high-water mark on this host; its `plan.json` records the enforced 3 GiB address-space cap. Current CLI and crosscheck resource reporting uses `/proc/self/status` `VmHWM` and `VmPeak` for the worker process image.

To reproduce the bounded checks (use fresh receipt paths):

```sh
"$py" -I -B "$val/replay.py" --baseline-gap 160 --levels 5 --dt .025 --out "$out/repeat-l5"
"$py" -I -B "$val/crosscheck.py" --smoke-run "$out/repeat-l5" --out "$out/repeat-check.json"
"$py" -I -B "$val/crosscheck.py" --probe-grids --out "$out/repeat-idle.json"
```

`crosscheck.py` alone checks the four matrix inputs, pulse-shape conventions and rejected clock/constraint violations. Optional `--published-d160-run PATH` reads only `checkpoint.json` and `attempt-01/endpoint.npz` from the archived `results/bb8_q2_fixed_31894aa/d160-full-reference-split-screen/`. The validator itself does not need this archive or import from it. No new per-gap candidate campaign or complete reference-resolution run was launched here.

**Corrected-hold check:** `"$py" -I -B "$val/check_plateau.py"` tests both edge shapes, symmetric and asymmetric corrections, knot values, midpoints, one-sided continuity, slot placement and invalid inputs. It also propagates all 16 d160 L5 dressed inputs over a 0.5 ns non-flat hold and compares the unaligned physical columns to a separate scalar sin² interpolation driving a full-H DOP853 integration. The operator-norm discrepancy decreased from `1.40e−6` at `.0125 ns` to `8.76e−8` at `.00625 ns`; replacing the correction by a flat hold changed the columns by `0.2711`. Receipt: `results/leakage_retune/validation/plateau-check.json`.
