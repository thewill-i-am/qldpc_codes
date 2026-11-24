# BB8 leakage-transport adversarial audit

**Result:** the independent reference and both production comparisons passed the registered numerical tolerances. A closed path with unchanged computational survival changed the leakage-sector effects. The isolated-level and anchored dressed conventions also gave different effects on the same synthetic endpoint.

[Reference registration](registration.json) · [Production-comparison registration](integration_registration.json) · [Audit script](../../../../scripts/audit_bb8_transport_stress.py) · [Tests](../../../../tests/test_bb8_transport_adversarial.py)

## Reproduce

From the repository root, using Python 3.11.16, NumPy 1.26.4 and SciPy 1.17.1 in the project environment:

```bash
PYTHONPATH=src /home/aguilw/quantum-metal/.venv/bin/python scripts/audit_bb8_transport_stress.py
PYTHONPATH=src /home/aguilw/quantum-metal/.venv/bin/python scripts/audit_bb8_transport_stress.py --integration-only
(
  ulimit -v 3145728
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 BLIS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
    /home/aguilw/quantum-metal/.venv/bin/python -m pytest -q -ra tests/test_bb8_transport_adversarial.py
)
```

The audit emits JSON, records caught check failures, and returns nonzero for a required failure. `--tiny-only` omits the static and capacitance-loop eigensolves. The independent stage does not import either production implementation. If a production module or an optional sealed binary is absent, the relevant audit reports `NOT RUN`; an existing binary with the wrong hash fails closed. Single-thread controls and a 3 GiB hard address-space cap are set inside the audit before importing NumPy. The final serial verification reported peak RSS of 107,996 KiB (reference) and 134,268 KiB (integration), with about 10 s and 9 s in their respective check cases. The targeted test suite finished with **8 passed**.

The integrations use uncommitted source on `research/bb8-leakage-transport`, base `d8136edbe9ed12d6c701e55ec09693433e2df3fb`. Tested production SHA-256 values:

- `leakage_transport.py`: `d5e0f57e3d68c1918840f0a0faf2108bab3c3c37543661a8cbcb6f907f4bc28e`
- `leakage_observables.py`: `39bc804ff5ab9b560e0a0a56385abae09d6d26163e40591c4291a3d6cbe267e7`

## What was tested

The reference builds the direct rotation as the full SVD polar of the operator `A = QP + (I-Q)(I-P)` only in the five-dimensional analytic fixture. Its independent larger-space implementation uses `A†A = I-(Q-P)^2` and applies a short inverse-square-root series via thin projector actions. The eigensolve at `L=9` (`D=6561`) and the synthetic capacitance loop at `L=5` (`D=625`) use tensor-factor Hamiltonian actions through a `LinearOperator`. The tests forbid building an ambient Hamiltonian for those comparisons. Dense matrices outside the tiny comparator are limited to rectangular state/eigenvector batches and reduced local, logical, Choi or instrument coordinates.

Changing the capacitance generally changes the truncated isolated space. For the reference, identify each target local basis with the nominal finite carrier by taking the polar of the target-to-nominal charge overlap. The largest worst-direction squared-norm loss of an original local overlap for h2/h12 is `3.09e-4`, before taking its polar. This choice therefore defines a finite coordinate convention; it does not identify the truncated charge subspaces exactly. The minimum dressed projective overlap singular value was `0.99996438`. The independent eigensolver residuals were below `9e-14 GHz`; minimum bare-assignment weights were `0.997279` (h2) and `0.997239` (h12). The production comparison exercises `LocalBasisAlignment` and `AnchoredTransport` on these independent frames, without invoking the production physical-frame wrapper that assembles a sparse Hamiltonian.

- **Phase, permutation and degeneracy.** Independent phase changes, column permutations and a genuine degenerate `U(2)` eigenbasis change preserve the projector rotation. The maximum dense-oracle gauge error was `4.45e-16`. The production holonomy agreed with the closed form through `3.56e-15`. Independently gauging all intermediate frames changed the production action by at most `4.98e-15`. For fixed computational labels, the production adapter also accounted for the basis permutation and phases (`9.10e-15` error at h12).
- **Cycle, reverse and refinement.** The analytic cycle has complementary eigenphases with opposite signs and a spectator, so the holonomy cannot be removed by a global phase. Its continuum error fell by factors `4.17`, `4.04`, `4.01` on doubling the steps from 8 to 64. Reversing the discrete sequence undid the action within `2.84e-14` in the dense oracle. In the capacitance loop, the 2-step h2→h12→h2 path cancelled but did not resolve the loop. Results at 4 and 8 steps changed the fixed-label port even though the endpoints were byte-identical. The finest observed result is not a continuum limit.

| Synthetic capacitance steps | Raw output change (operator norm) | Max reference sector-effect change | Production fixed-label port change |
|---:|---:|---:|---:|
| 2 | `2.05e-14` | `4.00e-14` | `1.14e-13` |
| 4 | `1.97e-5` | `8.97e-7` | `1.02e-5` |
| 8 | `2.77e-5` | `1.26e-6` | `1.44e-5` |

- **Nominal identity and h12.** The digest-verified archival nominal `W,V,M` gave bitwise identity replay with the stable legacy codec. The anchored h12 port on synthetic states agreed with the matrix-free independent port through `1.18e-13`; the pulled-back no-flag effect agreed with `W†P_dressed W` through `3.50e-14`. The bare no-flag effect uses `P_bare` instead. On the same synthetic h12 endpoint, the tight survival-effect gap was `6.01e-3` versus the ambient projector bound `5.25e-2`. The signed survival range was `[-0.00325318, 0.00600652]`, so neither convention uniformly dominated. The largest sector-effect gap across conventions was `1.22e-2`.
- **CP and matched control.** Explicit digit-enumerated Kraus operators check all 16 flag effects, CP/TP and full pair marginals (including both flags and live coherences). Bare production matched-block error was `1.20e-16`. In the anchored synthetic h12 fixture the excess probability of both pairs leaking relative to the complete matched-marginal control was `0.0499275`.
- **Exact fixed effects.** The sealed E8V `z/dark/leaked_one=0` effects were present. Sector traces and independently pulled-back effects agreed within `3.34e-16` across the runs. For the production h12 fixture, the correlated-minus-matched contractions for BP+OSD were `-0.00506543` (anchored) and `-0.00517168` (bare); for BP+LSD they were `-0.00506494` and `-0.00517123`. These are contractions on engineered states, not BB8 device failure-rate estimates or sign-admission evidence.

## Retained failures, rejections and limits

- Exact projector orthogonality was rejected (`s_min=0`); at `s_min=1e-5` the default production branch matched the tiny dense polar within `4.15e-13`, while the explicit `1e-4` floor rejected the same step. A declared midpoint bridged the exact cut to `1.12e-16`. The audit also rejects a scaled non-isometry and the isolated-label tracker rejects a genuine label swap. Coordinate permutations with an explicit inverse label adapter are a separate case.
- **Failed exploratory expectation, first test run: 1 failed / 7 passed.** We initially expected a live-site phase to move the sealed decoder contraction as well as the Choi blocks. Both decoder shifts were exactly zero: all sealed effects in the chosen Z context are diagonal. The corrected test retains that blindness as a regression and tests a separate synthetic `(I + X_first)/2` no-flag effect, which moved by `+0.01568889` on the same phase change. Flags were unchanged to `2.23e-16`; a unitary mixing traced leakage levels left the Choi entries unchanged to `2.78e-17`. Neither flag agreement nor agreement under this Z effect certifies equality of the instruments.
- **Nonphysical synthetic:** the analytic loop, changing diagonal/mutual perturbation, made-up endpoint isometries, input density and phase probe are not calibrated trajectories or measurements. The static h2/h12 inputs and nominal archive replay have their own sealed provenance. This work measures no step bound for a physical waveform, no truncation or EM convergence, no leakage response, and no uncertainty on decoder risk. Only one fixed decoder-effect context was checked; there were no additional shots, drives, or EM runs.

## Full-motif h12 extension: path and alignment on the saved endpoint

[Preregistration](h12_path_registration.json) · [Full JSON results](h12_path_result.json) · [Runner](run_h12_path_extension.py)

The extension reused the completed L9/N22 h12/p3 full-arm endpoint (saved `dt=0.0125 ns`, end `2571.735662024877 ns`) and the archived h2 embedding. Every treatment fixed the **same h12 native labeled embedding, raw state columns and framed map `M`**. Only the two midpoint eigenspaces were rebuilt, with a matrix-free Hamiltonian; their largest residual was `8.85e-14 GHz`. The one-step paths are identical. The two-step straight path uses `(C_h2+C_h12)/2`; the two-step bent path first changes all diagonals to h12 while keeping h2 mutuals. Both are artificial paths between two extraction matrices for the **same geometry**. Bare-level alignment here means identification of the retained tensor indices *inside the anchored codec*; it is a different comparison from the bare occupation instrument above.

Across all six treatments the average and worst computational survivals were `0.9678926508` and `0.8764625143`. The no-flag effect stayed within `1.15e-13` of `M†M`, the maximum native label readback error was `2.13e-15`, and complete matched-pair marginal error was at most `5.01e-11`. All 12 frozen contexts were scored for BP+OSD, BP+LSD, any-detector and any-raw-logical effects. The one-step bare-level treatment agreed exactly with Agent 8's published anchored values (full, matched and contrast) in every stored context, checked by comparing the JSON files without rerunning replay.

| Paired comparison | Alignment | Max full flagged-state trace distance | Max decoder probability shift (full) | Max decoder contrast shift (full minus matched) |
|---|---|---:|---:|---:|
| Straight 2 vs direct 1 | Bare levels | `1.21e-10` | `1.35e-11` | `1.14e-11` |
| Straight 2 vs direct 1 | Charge polar | `3.37e-11` | `2.85e-12` | `1.76e-12` |
| Bent 2 vs direct 1 | Bare levels | `3.39e-9` | `5.28e-10` | `4.72e-10` |
| Bent 2 vs direct 1 | Charge polar | `2.79e-8` | `3.89e-9` | `1.03e-9` |
| Bent 2 vs straight 2 | Bare levels | `3.42e-9` | `5.22e-10` | `4.61e-10` |
| Bent 2 vs straight 2 | Charge polar | `2.80e-8` | `3.89e-9` | `1.03e-9` |
| Charge polar vs bare levels, max over same-path pairs | Each path held fixed | `2.67e-5` | `2.73e-6` | `1.04e-6` |

For the tested paths, the straight step-count decoder shifts are below the `1e-10` operator check scale. Changing the local identification had a larger effect than changing the path at fixed identification. No treatment pair straddled zero in its within-context full-minus-matched contrast, even before applying the historical `4e-4` floor. These are observed displacements on one saved endpoint, not a step-convergence or representation-envelope bound. The JSON retains the nine paired comparisons for each context, including signed probability shifts, full and matched flagged-state trace distances, flag TV, individual sector masses, and marginal checks. The largest matched decoder shifts were `4.91e-9` for a fixed-alignment path comparison and `2.16e-6` for a fixed-path alignment comparison.

**Execution record.** The single attempt finished the complete numeric result in `70.81 s` (peak RSS `357848 KiB`) using one numerical thread and a `4 GiB` hard address-space cap. The launcher then exited `1` while writing the terminal trace record: `elapsed_seconds` was passed twice. The JSON had already been written and was read back with all 12 context rows and all 108 paired comparisons. The append-only execution trace `results/bb8_leakage_transport/agent4-h12-path.trace.jsonl` retains the six guarded ports and all 12 completed contexts; it lacks only the terminal record. The runner's final trace-call formatting was fixed without a second attempt or edits to the result. The saved result SHA-256 is `75d848f6347265c81f7320f1af22fea34282ff8c0c2659e9fe06d8203fcb768c`. For an independent replay, the runner takes fresh `--output` and `--trace` paths and is intended to run under `timeout --signal=TERM --kill-after=5s 235s`.
