# Campaign VII / Agent 9 — nominal BB8 contrast bounds

**Result.** Directly bounding the contrast change reduces the finest-reference
unit-effect bound by 47.25% (X, full), 52.42% (X, no parasitic), 9.50% (Z,
full) and 11.42% (Z, no parasitic). The unit-effect and block spectral bounds
still leave the candidate sign unresolved in every row. The archived framed
pair itself stays positive in X and negative in full-arm Z. In no-parasitic
Z it reverses sign in every row, below the `4e-4` working floor.

## Scope and observable

The evaluation reuses the existing Campaign II [isolated-occupation
instrument](../../BB8_2026-11-24_leakage-transport/observables/README.md) on the
six sealed nominal endpoints: full (`scale=1`) and no parasitic (`scale=0`),
each at `L9/.00625 ns` (reference), `L9/.0125 ns` (time), and `L11/.0125 ns`
(basis), cutoff 22. The unmodified, framed dressed codec is the reference;
rebuilding the anchored completion at its identity anchor yields the same
Choi arrays at stored precision. The candidate is isolated `{0,1}` vs `≥2`
occupation with the archived live frame. X and Z each use their own frozen
noisy prefix; bridge (`dark`/`randomize`), leaked-bit response (`0/.5/1`), and
decoder (BP+OSD or BP+LSD) index separate fixed effects. There are **144**
arm/role/context/decoder comparisons, **48** at the finest reference. The
nominal archive is the source for this workstream; the numbers do not depend
on Agent 8's new files.

Let `R,S` be the two prepared correlated CQ states, with flag and live labels
in common `(X0,D4,X1,D5)` order. For each state rebuild its own `P(R)=R_A ⊗ R_B`
or `P(S)=S_A ⊗ S_B`, with complete flagged marginals on `(X0,D4)` and
`(X1,D5)`. This is the matched-pair control on the actual product preparation;
it gives no matching guarantee for a different input. For one row, use the
**same** `F=⊕_s F_s` (`0 ≤ F ≤ I`) on both representations and both arms:

```text
Δ_F(T) = Tr[F (T − P(T))]
A = S − R,  B = P(S) − P(R),  H = A − B
Δ_F(S) − Δ_F(R) = Tr(FH).
```

For each saved state divide the sum of all 16 block contractions by its
**complete** mass, as in E8. This is equivalent to globally normalizing
each of the four state bundles before taking differences. There is no per-flag
normalization or postselection. The result includes the raw version with
all trace offsets retained. The largest `|mass−1|` was `1.52401425e-10`;
the raw-to-normalized shift difference was at most `1.98915428e-13`.

## Signed support with trace offsets

Write `H_s=H_{s,+}−H_{s,−}`, with `p_s=Tr H_{s,+}` and `n_s=Tr H_{s,−}`.
Over all failure effects, `Tr(FH)` lies in the sharp signed interval
`[−Σ_s n_s, Σ_s p_s]` (project onto the negative or positive eigenspaces to
attain the ends). For `Tr H=0` this is `±½||H||₁`; the more general midpoint is
`Tr H/2`. If only block spectral extrema `l_s I≤F_s≤u_s I` are used, positivity
gives the sharp interval over that block-constrained class:

```text
[ Σ_s(l_s p_s − u_s n_s), Σ_s(u_s p_s − l_s n_s) ]
= Σ_s [ m_s t_s − r_s ||H_s||₁, m_s t_s + r_s ||H_s||₁ ]
  t_s = Tr H_s,   m_s = (u_s+l_s)/2,   r_s = (u_s−l_s)/2.
```

The sector offsets `m_s t_s` cannot be dropped even when `Σ_s t_s=0`.
For example, in reference X/dark/0/BP+OSD/full the raw direct total trace is
`+2.03958e-15`, but `t_0000 = +3.75961e-7` and `t_0100 = −3.44302e-7`.
The corresponding effect spectra are `[.0741943952,.9700364353]` and
`[.1914475892,.8625613271]`. The same interval formula applies directly to
unequal raw total masses.

The arm-wise comparator subtracts intervals, `[L_A−U_B,U_A−L_B]`. The
direct evaluation uses `H` before taking any absolute values, retaining
cancellation for the common `F`. For normalized states this replaces
`½||A||₁+½||B||₁` by `½||A−B||₁`. The block spectral version likewise applies
the triangle inequality within each sector, but retains the same trace center.
The fixed-effect **entry bound** further uses the exact diagonal sum
`Σ_{s,u} (F_s)_{uu}(H_s)_{uu}` with radius
`2 Σ_{s,u<v} |(F_s)_{vu}(H_s)_{uv}|` in the declared live basis. This last
bound becomes exact for a diagonal `F`; it is specific to the fixed matrix,
and need not be tighter than the spectral bound for an arbitrary `F`.

### Quantitative readback

Each entry below is the largest absolute endpoint of the indicated interval
over the 12 finest-reference rows of that basis and physical arm. All values
are in failure-probability units. The ratio column compares direct to arm-wise
block spectral radii **row by row** (maximum absolute interval endpoints).

| Basis / arm | Unit effect: arm-wise → direct | Block spectral: arm-wise → direct | Spectral direct / arm-wise | Max actual `|Δ shift|` |
|---|---:|---:|---:|---:|
| X / full | `.01963023156 → .01035496700` | `.01723706399 → .008960310647` | `.487914–.519828` | `6.29712983e-4` |
| X / no parasitic | `.01773486874 → .008438184978` | `.01570444851 → .007383477057` | `.447213–.470152` | `5.72088093e-4` |
| Z / full | `.01846688522 → .01671225149` | `.01470119566 → .01334336347` | `.905077–.907639` | `9.55869959e-4` |
| Z / no parasitic | `.01587217201 → .01405925292` | `.01254182649 → .01117652712` | `.891100–.905281` | `3.52694827e-4` |

For example, reference X/dark/0/BP+OSD/full gives a direct block spectral
shift interval `[−.008960304497740,+.008960310646568]`, against the arm-wise
`[−.017237057837363,+.017237063986190]`. The observed shift is
`−.000629712983243` (`+.000744464294295 → +.000114751311052`). Adding either
of these intervals to the dressed contrast leaves zero in the candidate
enclosure. For Z the saved `F` entries are exactly diagonal at stored
precision, so the entry interval determines the bare sign for all 72 Z rows.
The entry bound still leaves the X candidate sign unresolved in all 72 X rows.

| Basis / arm | Dressed contrast range | Framed occupation contrast range | Sign on the archived pair (finest reference) | Both `|Δ| > 4e-4` |
|---|---:|---:|---|---:|
| X / full | `[+7.02828289e-5,+7.44464294e-4]` | `[+1.13811289e-4,+2.03311217e-4]` | Positive 12/12 | 0/12 |
| X / no parasitic | `[+3.24027130e-5,+5.86845885e-4]` | `[+1.19040972e-5,+6.00285229e-5]` | Positive 12/12 | 0/12 |
| Z / full | `[−1.13187775e-3,−1.08401958e-3]` | `[−2.08769067e-3,−2.03987291e-3]` | Negative 12/12 | 12/12 |
| Z / no parasitic | `[−3.52639745e-4,−3.14622285e-4]` | `[+5.41070256e-8,+2.15265666e-7]` | Straddles zero 12/12 | 0/12 |

The time and basis rows have the same classifications (36/36 in each group
counting all roles). The floor column only screens magnitudes on the tested
pair; it does not apply the E8 historical numerical-resolution rule. The
counts describe deterministic contexts, not independent observations.

## Uniform bound for a declared active phase-only family

For the **occupation instrument only**, allow an additional on-site
`diag(1,exp(iθ_j))` on each live qubit (identity on a flagged site). This is
the same form as the instrument's declared local frame and preserves flag
weights. The matched product transforms by the same `U_s(θ)` as the
correlated state, by partial trace and the product structure of the rotations
across the two pairs. `F` stays fixed. This is an active modification of the
input to the suffix; a passive co-rotation of states and effects would leave
each contraction invariant.

Writing `C=S−P(S)`, group entries of `F_{vu} C_{uv}` over the sectors and
live words by the signed bit difference `d=u−v∈{−1,0,1}⁴`. Use one member
of each conjugate pair (first nonzero bit positive). The contrast is exactly
`c₀ + 2 Re Σ_d a_d exp(i d·θ)`. In particular:

* `L_j = 2 Σ_{d:d_j≠0} |a_d|` bounds the partial derivative uniformly on the
  torus, hence `|Δ(θ)−Δ(0)| ≤ Σ_j L_j |θ_j|` for principal offsets.
* For `|θ_j|≤ε_j`, each harmonic's phase is in `[-w_d,w_d]` where
  `w_d=Σ_j |d_j|ε_j`. Sum the separate cosine extrema for a signed interval.
  The chord movement bound is `4 Σ_d |a_d| sin(min(π,w_d)/2)`.
* With only one site varied at a time, the contrast is a constant plus a
  single sinusoid. Its extrema are attained, so opposite signs in this slice
  can establish a straddle on the whole torus even if the joint enclosure
  cannot determine the torus extrema.

At **each** archived role the diagnostic box `|θ_j|≤.01 rad` preserves the
bare sign in every row. At the finest reference the X box enclosures across
rows are `[+3.19480669e-5,+2.84342336e-4]` (full) and
`[+9.96027693e-6,+6.18531400e-5]` (no parasitic). The largest `Σ_j L_j` is
`.01213549494 rad⁻¹` and `.0006899760528 rad⁻¹`, respectively. For unrestricted
phases the torus **straddles zero in every X row**: each bare anchor is
positive, and the analytic minimum over the four exact one-site minima at
the finest reference ranges from `−1.41221473e-3` to `−9.37489118e-4` in full,
and `−2.26334972e-4` to `−5.78652526e-5` in no parasitic. For example, adding
`+3.04839227455 rad` at D5 alone attains `−9.37489117817e-4` in reference
X/dark/0/BP+OSD/full. In Z all `L_j=0` for the stored effects; the entire
torus stays negative for full and positive for no parasitic (the latter is
below the floor). The independent unframed occupation probe checks the
Fourier evaluation; it is outside the framed comparison.

The box size is a diagnostic parameter; a calibrated hardware radius is
**unknown**. The inequalities are exact mathematical statements for their
specified inputs. The archived numerical evaluations use floating point and
input/readback checks, without error enclosures. A `1e-10` readback guard is
also used to leave near-zero labels unresolved. Intermediate E8 scales are
outside this run, as are other instruments, paths, EM geometries, the
continuum time/basis limit, and hardware discrimination or admission. Neither
the archived pair nor the phase-only model provides a bound on those scopes.

## Evidence and reproduction

[`result.json`](result.json) contains all signed intervals, row classifications,
the per-sector witness, input and source hashes, and tool versions. SHA-256:
`e59d3b57b72f3087fab08b7a0615239fa9d87e2f54ea2f4e195728ec58e506c1`.
The 96 pinned source files include the signed nominal C, Campaign II seal and
certificate, ML endpoint arrays, E8 Choi arrays, and each fixed reachable
decoder/effect and exact joint. The largest rate discrepancies versus the E8
grid, E8 joints and Campaign II CSV were `5.55e-17`, `4.16e-16`, and
`4.98e-14`, respectively. The phase probe agreed to `2.46e-15`, and phase-only
flag masses to `3.33e-16`. The execution took about 39 s with one numerical
thread; a repeat verified identical result bytes. No new propagation,
sampling, or EM jobs ran.

From the repository root with the pinned machine-local `results/` inputs:

```bash
PY=/home/aguilw/quantum-metal/.venv/bin/python
"$PY" -B scripts/bb8_vii_contrast_bounds.py \
  --output docs/experiments/BB8_2026-11-24_scientific-closure/bounds/result.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 "$PY" -B -m pytest -q -p no:cacheprovider \
  tests/test_bb8_vii_contrast_bounds.py tests/test_bb8_leakage_uncertainty.py \
  tests/test_bb8_leakage_observables.py tests/test_bb8_leakage_transport.py
```

The 28 focused tests passed. Their closed-form witnesses include an
asymmetric nonzero-trace interval that exceeds `½||H||₁`, globally traceless
sector transfer between different scalar effects, direct cancellation for a
nonzero contrast change, raw mass offsets, and a complex Bell-coherence phase
harmonic with analytically attained extrema.
