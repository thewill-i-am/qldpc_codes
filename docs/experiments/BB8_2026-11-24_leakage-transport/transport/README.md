# BB8 anchored complement transport

## Construction and integration

Use the archived embedding `V0` and the archived unitary `U0` from dressed to
bare coordinates as the boundary condition. For each ordered neighboring pair
of computational projectors, take their Kato/direct rotation. If `T` is the
product from the archive to the endpoint in common coordinates, `A` converts
the endpoint's native coordinates to common coordinates, `V1` is the final
frame in common coordinates with labels fixed, and `H = V1† T V0`, then

```
C0 = I + V0 (H - I) V0†
U  = U0 C0 T† A  (endpoint native -> archived bare output)
```

`C0` corrects the computational holonomy and is identity on the archive
complement. The unitary maps `A† V1` to the archive bare binary frame. The
reverse transformation uses the adjoints in reverse order. A nontrivial
closed path can still act on the complement even if its endpoint is the
archive projector. An empty path, and an exactly constant path with unchanged
labels and identity local alignment, call the original stable port routine
directly; this preserves its floating-point operation order.

For each step, obtain paired principal vectors `a,b` from the small SVD of
`X†Y`. With diagonal principal cosines `c`, put `q = b - a c`. The step is
`I + [a q] K [a q]†`, with blocks `K11 = diag(c-1)`, `K21 = I`, `K12 = -I`,
and `K22 = -diag(1/(1+c))`. Compute `c-1` as `-||b-a||²/2` per column and
never divide by the sine: identical or nearly identical directions are
well-conditioned. A thin QR reduces this expression to a checked unitary
core of order at most 32. Storage is proportional to `D × 32` per path step
plus small cores; at `D = 11⁴ = 14,641` no square ambient-space matrix is
constructed. A step fails when its minimum principal cosine is at or below
`1e-6` by default; subdivision is an explicit path choice. The code checks
the isometries, assignment, step unitarity and endpoint holonomy at the
historical `1e-9` numerical guard. There is no state re-orthogonalization.

### Agent 4 / Agent 8 API

```python
from qldpc_study.leakage_transport import AnchoredTransport, LabeledFrame, physical_transport
from qldpc_study.window_interface import channels

# The anchor is omitted from path. V1 is already in common coordinates.
t = AnchoredTransport(V_archive, levels, path=(V1,))
port, checks = t.port_states(W_native, M_fixed)
flag_blocks, cp_checks = channels(port, levels)

# A passive change of the internal endpoint basis preserves fixed labels.
t_equivalent = AnchoredTransport(V_archive, levels, path=(LabeledFrame(V1).relabel(R),))

# Alternatively build from ordered full-H models, omitting the archive node.
t, tracking = physical_transport(nominal_full, (middle_full, endpoint_full), V_archive,
                                 local_alignment="charge_polar", phase_alignment="legacy")
```

- `t.embedding` is the **native endpoint frame in fixed labels**. For the
  legacy phase convention, compare it to the worker's native embedding before
  reusing its fixed-frame `M`. Use the same full-H embeddings for full and
  no-parasitic arms as in the historical comparison.
- `port_states(W, M)` applies the unitary to `V M + (I - VV†) W`. Supply `M`
  already demodulated in those fixed output labels. `to_bare(X)` is the linear
  unitary without this map replacement; `from_bare(X)` is its adjoint and can
  pull back arbitrary effect factors independently of any physical state.
  `to_anchor` / `from_anchor` omit the legacy codec; `parallel_forward` /
  `parallel_backward` expose the uncorrected path in common coordinates.
- `LabeledFrame.labels` maps fixed labels into coefficients of `basis`.
  `relabel(R)` changes these together; `to_labels` / `from_labels` convert
  coefficient rows. `align_label_phases` aligns already assigned columns
  without mixing them. An explicit change of the fixed label phases requires
  transforming any reused computational map and the referenced inputs/effects
  consistently.
- `physical_frame(system, nominal, ...)` returns a common-coordinate
  `LabeledFrame`, `LocalBasisAlignment`, and diagnostics. Both physical APIs
  use `geometry_risk_physics.embedding` for bare and nominal charge-overlap
  assignment and the sparse eigen-residual check. Additional guards reject
  unresolved gaps among the selected dressed labels or retained local labels;
  this is not a measurement of the full gap to the unselected spectrum.
  `bare` uses equal native level indices; `charge_polar` takes the unitary
  polar factors of four retained charge-basis overlaps and guards their
  minimum singular values. The raw truncated charge overlaps are not
  unitaries and are not applied to endpoint states. `phase_alignment="legacy"`
  retains native bare-pivot phases; `"nominal"` explicitly aligns labeled
  columns to the nominal frame in common coordinates.

## Physical interpretation

For a fixed physical endpoint `W`, the dressed survival effect is
`W†VV†W`. Its complementary effect, total leakage, is independent of this
codec. Individual port sector effects are `W†U†Π_f U W` (or evaluated on the
explicitly fixed-frame columns), and their split can change under a different
path or alignment. The legacy anchor fixes a particular output convention.
Its smooth continuation does not by itself identify the hardware readout,
and a different unitary on the complement need not leave those sector
predictions invariant when the bare sector effects are held fixed. A passive
change of representation transforms both states and effects and preserves
probabilities. Independently defined native local level projectors and the
dressed survival effect answer different physical questions; the path
calculation does not establish which readout or response model applies.

## Executed checks

[Registration](static_registration.json) and [recorded results](static_result.json).
Archived anchor replay passed for all six L9/L11 arms/roles. All ports were
array-equal to a fresh call to the legacy implementation, and every stored
Choi element and every stored port array matched exactly. The two reference
processes do not store a separate port. Applying the reusable linear operator
to the independently framed columns instead differed by at most `1.211e-13`
in operator norm.

For the accepted h2/p3 and historical h12/p3 matrices at the same geometry, the
auxiliary L5 run compared 1, 2 and 4 equal-parameter steps along the straight
capacitance segment. The table gives operator-norm differences between the
transports on the entire anchor complement, evaluated in the thin joint span:

| Common-basis convention | 1 vs 2 steps | 2 vs 4 steps | 1 vs 4 steps |
|---|---:|---:|---:|
| Bare retained-level indices | 3.705e-7 | 3.933e-7 | 1.305e-7 |
| Charge-overlap polar factors | 4.652e-8 | 1.163e-8 | 5.815e-8 |

The bare-index sequence is not monotone on these three grids. Neither sequence
certifies a limiting convention or an uncertainty on decoded risk. The
L9/L11 physical step comparison returned no completed report under its cap;
the L5 comparison does not fill that gap. This run was static; the h12
waveform and any later diagnostic scoring are separate evidence.

Reproduce from the repository root with the project environment:

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export BLIS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
/home/aguilw/quantum-metal/.venv/bin/python -m pytest -q tests/test_bb8_leakage_transport.py
(ulimit -v 2097152 && PYTHONPATH=src timeout --verbose 60s \
  /home/aguilw/quantum-metal/.venv/bin/python \
  docs/experiments/BB8_2026-11-24_leakage-transport/transport/check_static.py)
```
