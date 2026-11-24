# h12/p3 fixed-control continuation

The [registration](h12_tail_registration.json) links the previous campaign's sealed [registration](../../BB8_2026-11-24_pre-em-campaign/em_sensitivity/h12_full_h_followup/registration.json), [review](../../BB8_2026-11-24_pre-em-campaign/em_sensitivity/h12_full_h_followup/review.json) and unprojected checkpoint `results/bb8_archived_em_h12_followup/attempt-01/boundary-07.npz`. The tail starts at **1473.1307469348549 ns**, before the first CNOT's trailing idle, with the original **540 ns** carrier and demodulation origin; the full two-CNOT insertion ends at **2571.735662024877 ns**. The run uses all 16 input columns in the saved native h12 idle embedding, all six interactions, and the same L9/N22/0.0125 ns split numerics. The physical coefficient of each charge drive is held fixed by compensating the IQ API's isolated `n01` normalization. The original virtual-Z events and final output angles are applied at the archived absolute times. There is no waveform fit, postselection or renormalization.

## Pre-run admission

The [admission record](h12_tail_admission.json) was written before dynamics. The checkpoint's raw and demodulated maps, accumulated offsets and idle embedding reconstructed with zero difference. The idle assignment weight was 0.9972394757, and the input isometry defect was `3.4843e-11` against the unchanged `1e-9` guard. The prior campaign's byte-checked kernel snapshot was reused directly; the observed Python, NumPy and SciPy versions matched it. The measured one-thread kernel benchmark forecast **3671.42 s** for 87,889 split steps including every constant-H fallback and a spectral-build reserve. This fit the **5370.89 s** remaining before worker launch under the **5400 s** shared cap. The worker had a hard 4 GiB address-space limit and checked the actual thread count. The benchmark did not propagate a physical state.

## Full-block result and stopping decision

The sole tail completed in **624.52 worker wall seconds**, **643.70 s** including registration and preflight, with **345,376 KiB** worker peak RSS. All ten tail boundaries (08–17) passed the finite and isometry checks; the maximum defect was `6.53e-11`. The four constant intervals (08, 09, 13, 17) passed the unchanged spectral guard and the other six used the original split (28,800 steps). The accepted stationary estimates sum to `1.61e-6` for the tail, or `3.04e-6` including the archived prefix. That sum is an estimate for the accepted constant-H approximations of this finite model, not a timestep, basis or EM margin. An [independent per-mode phase and metric readback](h12_tail_readback.json) verified every checkpoint; at the endpoint the frame-map operator difference was `1.05e-11`. [Result and stationary audits](h12_tail_result.json).

| Full-block metric | h12/p3 tail endpoint | Archived h2/p3, same step | Archived h2/p3, finer step |
|---|---:|---:|---:|
| Average target overlap | 6.5846% | 98.9775% | 98.9775% |
| Mean correct dressed-basis probability, unpostselected | 25.3287% | 99.4380% | 99.4380% |
| Average final leakage | 3.2107% | 0.2973% | 0.2973% |
| Worst final leakage | 12.3537% | 1.2540% | 1.2541% |

The h12 drop persists in the phase-insensitive correct-basis probability. The phase-aligned map operator distance to the same-step h2 comparison is 1.9624. This comparison uses the archived matrices, which differ in both mesh and build; it cannot isolate either contribution. The finer h2 archive is a reference for h2 only. All three h12 fixed-control gate aspirations failed (overlap `≥0.99`, average and worst leakage each `≤0.001`), triggering the preregistered stop before whole-block h12 time and basis references. The configured cap was not the blocker. Scientific logical and spacing admission remain closed.

## Raw handoff

`results/bb8_h12_tail/attempt-01/` preserves the attempt, logs, segment starts, stationary diagnostics and unprojected boundary checkpoints. The full `endpoint.npz` is identical to `boundary-17.npz`, SHA-256 `46e774890431ae87256987686e916590e54491008996476357f8c8fd5263af43`. Consumers must require `execution.json` status `COMPLETED`, `outcome.json` status `FULL_MOTIF_DIAGNOSTIC_COMPLETE`, the recorded SHA-256, and this exact format:

| Field | Shape and meaning |
|---|---|
| `states` | complex128 `(6561,16)`, unprojected full-H output in native h12 local eigenlevel axes |
| `embedding` | complex128 `(6561,16)`, saved native h12 idle-dressed input/output embedding |
| `raw_map` | complex128 `(16,16)`, `embedding† @ states` before rotating-frame correction |
| `computational_map` | complex128 `(16,16)`, `raw_map` with the nominal h2 local demodulation and virtual-Z/output angles, without loss renormalization |
| `target` | complex128 `(16,16)`, `CNOT(X1,D5) @ CNOT(X0,D4)` |
| `bits` | int64 `(16,4)`, lexicographic binary labels in `(X0,D4,X1,D5)` order, Stim `(8,4,9,5)` |
| `frame_offsets_rad` | float64 `(4,)`, accumulated output offsets including both final frame events |
| `endpoint_ns` | float64 scalar, `2571.735662024877` absolute ns |

The archived nominal carrier coefficients and exact per-segment absolute boundaries are in the admission record. `states` is a physical isometry; only `computational_map` has undergone the stated computational readout frame correction. The stored offsets are `[3.953069001311734, 0.49360437649202005, -1.59847519465446, 0.32427091730778956]` rad. Grouping the two simultaneous end events as in the legacy worker differs from summing all events sequentially by `2.22e-16` rad; use the registered `1e-10` frame tolerance. Use the endpoint only with a verified leakage-transport convention. A `matched_full` state can be computed from this full arm for a given preparation; no same-matrix `no_parasitic` evolution was run, so its controls, contrasts and full/no-parasitic ratios are absent. `G4` was not established, and no h12 time, basis or EM margin follows from the full block or its archival h2 comparisons.

The first decoder-adapter readback (`run_bb8_transport_risk.py --h12-tail`) refused the endpoint because it compared the independently summed offsets for bitwise equality. This is the rounding difference above; the separate physics readback passed. No exact risk was produced by that invocation. Diagnostic scoring should use the verified frame and report the representation and matched preparation without supplying any missing arms or margins.

Acquisition: `scripts/bb8_h12_tail.py {register,launch,publish}` (write-once; the existing attempt blocks replay). Independent readback: `scripts/bb8_h12_tail_readback.py --publish` (single-thread, read-only for NPZs; recomputes the frame and scores without dynamics).
