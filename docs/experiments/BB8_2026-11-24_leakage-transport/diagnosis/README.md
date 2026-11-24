# Legacy L3 leakage-label diagnosis

**Finding.** The legacy rank-one completion is discontinuous at the bare
anchor on the mathematical active branch. In the exact L3 predecessor
fixture it changes a nearly unit-probability flag from `1000` to `0100`.
At the same nonzero step, holding the physical endpoint and embedding fixed
and changing only the completion produces a detector-distribution TV of
`0.205669994071` under the frozen Z/dark BB8 continuation with its actual
preparation. Carrying the continuation with the coordinate change restores
the distribution to within `7e-12`. This is an exact finite-model sensitivity
diagnosis on a controlled isometry, not a jump observed during physical BB8
propagation.

## Exact predecessor fixture

The source is the byte-sealed [predecessor audit](../../BB8_2026-11-24_pre-em-campaign/audit/followup_pipeline.md)
(`followup_pipeline.md` SHA-256 `32b1235de1549800208c1ca749ce22c8573a8056d22078d31dbddd93e84c9a11`).
Use tensor order `(X0,D4,X1,D5)`, three levels per node, and lexicographic
binary column order. Let \(B\) be the bare binary embedding and set

\[
e=|0000\rangle,\quad a=|2000\rangle,\quad b=|0200\rangle,\quad
d=(a+b)/\sqrt{2},\quad c=\cos\epsilon,\quad s=\sin\epsilon.
\]

Copy \(B\) to \(W\) and \(V\), replace \(W_0\) by \(a\) and \(V_0\) by
\(ce+sd\), and keep every other column bare. Set the endpoint frame to
identity (so \(M=V^\dagger W\)). \(W\) is independent of \(\epsilon\). The witness
input \(|0000\rangle\) has physical output \(|2000\rangle\) at every step.
The actual archived stable implementation, `window_codec_stable.port_states`,
gives:

| Epsilon | Legacy result for witness | \(\lVert P_\epsilon-P_0\rVert_2\) | Dressed computational survival |
|---:|---|---:|---:|
| 0 | `1000` = 1 | 0 | 0 |
| `1e-6` | `0100` = `0.9999999999995`, `0000` = `5.00088904534e-13`, `1000` = `6.25111130667e-26` | `1.00000000004e-6` | `4.999999999998333e-13` |
| `1e-8` | codec assertion stopped; no port, channel or risk assigned | `1.000000005e-8` | `5e-17` |

At `1e-6` the codec's assignment and port-map defects are `8.89006e-11`
and `6.28622e-11`; the computed TP defect is zero and the minimum Choi
eigenvalue is `-5.01e-15` (roundoff). The total physical leakage is
\(1-s^2/2\) for this witness. The state and projector can thus change little
or not at all while the specific leaked-node label changes almost completely.

## Directional limit

In one active stage with unit vectors \(v,e\), set \(\delta=e-v\). With
\(e^\dagger v=\alpha\), the unitary taking \(v\mapsto e\) is

\[
H=I+\frac{\delta\delta^\dagger}{\alpha-1}
 =I+\frac{u u^\dagger}{-1/2+i\eta},\qquad
u=\delta/\lVert\delta\rVert,\qquad \eta=\operatorname{Im}\alpha/\lVert\delta\rVert^2.
\]

The second form uses \(\operatorname{Re}(\alpha-1)=-\|\delta\|^2/2\).
It avoids subtractive cancellation in the denominator; it does not constrain
the normalized direction. If \(u u^\dagger\) and finite \(\eta\) have limits,
the update retains a rank-one phase of finite size. If \(|\eta|\to\infty\)
it tends to identity. More explicitly, for a unit path
\(v=e+t A+t^2 B_2+o(t^2)\), \(A\ne0\), the first-order parallel component
\(e^\dagger A\) is imaginary. If it is nonzero, \(H\to I\). If it vanishes,

\[
H\to I+\frac{AA^\dagger}{-\|A\|^2/2+i\operatorname{Im}(e^\dagger B_2)}.
\]

For a real overlap gauge with a nonzero transverse direction the limit is the
reflection \(I-2AA^\dagger/\|A\|^2\). This is a directional limit of the exact
active formula. The executable skips below its `norm2 < 1e-24` cutoff and may
stop on an assignment defect before the cutoff. Neither the skip nor the
normalization makes the active branch a continuous completion.

Here all subsequent stages are identity in exact arithmetic. On the
\((e,d)\) plane the active legacy unitary and continuous alternative are

\[
H=\begin{pmatrix}c&s\\s&-c\end{pmatrix},\qquad
R=\begin{pmatrix}c&s\\-s&c\end{pmatrix},
\]

and both are identity on the orthogonal complement of that plane. Both take
\(V\mapsto B\), but \(HR^\dagger=I-2dd^\dagger\) and \(\|H-R\|_2=2\) on
the active branch. Thus as \(\epsilon\to0\), \(Ha\to-b\) while \(Ra\to a\).
At the measured step, undoing the two completions recovers the common columns
of \(W\) with operator errors `6.28623e-11` (legacy) and `4.45e-17` (rotation).

## What is invariant, and what the continuation measures

With the physical Hilbert space identified, let \(P=VV^\dagger\),
\(Q=I-P\), and let \(W\) and \(V\) be isometries. For fixed \(W,V\),
the raw ordered map \(V^\dagger W\), its specified frame-corrected map \(M\),
and the complementary effects \(W^\dagger P W\), \(W^\dagger QW\)
are invariant under choice of completion. If the computational columns are
rephased or rotated, the matrix of the map changes covariantly with the
coordinate convention; compare framed maps with a fixed basis and target.
\(P\), the computational survival \(\operatorname{tr}(PW\rho W^\dagger)\),
and the unlabelled leakage state \(QW\rho W^\dagger Q\) do not depend on a
choice of basis within \(\operatorname{im} V\). Between epsilon steps the
projector itself does change, with exact distance \(|\sin\epsilon|\).

A completion \(C\) with \(CV=B\) fixes an **additional** convention on \(Q\).
The historical port matrix is \(BM+CQW\); the no-flag block is determined by
\(M\), but individual flag projectors in physical coordinates are
\(C^\dagger\Pi_f C\) for nonzero flags. Each sector also specifies a reduction
to its live qubits (trace higher-level multiplicities). Even if a complement
unitary preserves all flag projectors, it may change the conditional live
qubit state, for example by a relative phase on a surviving qubit. Flag
populations alone therefore cannot certify the continuation.

For two completions with \(G=C_2 C_1^\dagger\), the same physical event has
port operators \(E_2=G E_1 G^\dagger\) in the two conventions and the same
trace with their corresponding state. Keeping the frozen local flags,
responses, and continuation *numerically fixed* instead changes their
physical pullbacks. This distinction holds for the whole detector/logical
POVM as well as for each decoder failure effect. In the toy the second
calculation is performed both ways, including replay of the common physical
continuation by applying \(G^\dagger\) to the legacy port **before** sector
reduction. In general it cannot be reconstructed from dephased blocks alone.

## Frozen continuation and exact results

At `1e-6` both representations use the same \(W, V, M\), frozen BB8 schedule,
noise, record conversion and decoder tables. The main input is the actual
factorized frozen prefix, using its basis-dependent **full** prepared pair
density matrices; the `0000` witness is an additional input at the cut. The
matched control in each convention is the tensor product of its two full
flagged pair marginals. Their maximum marginal discrepancy is `4.97e-17`
and the direct/Choi check is below `4.51e-16`. In particular, the controls are
matched **within** each representation, and need not coincide between them.
The witness is already a product across the two intended pairs in either
representation, giving zero correlation contrast.

The E7R kernels implement the actual frozen measurement/reset suffix, with
registered alternatives for participation of leaked nodes (`dark` or
`randomize`) and leaked measurement bit probability \(p_1\). The E8V BP+OSD
and BP+LSD lookups are checked on the certified reachable detector domain.
Compute the exact aggregate 18-bit detector/logical distribution, low 16 bits
for the detectors and high two for the logical masks. Compare the logical
masks with each table, and independently contract the archived E8V failure
effects with the sector blocks (max discrepancy `4.45e-16`). Detector TV
uses the full 16-bit marginal. The detector summaries are unconditional; no
postselection on leakage or decoding success is used.

Z/dark/\(p_1=0\), all entries are probabilities:

| Preparation / arm | Any detector, legacy → rotation | BP+OSD, legacy → rotation | BP+LSD, legacy → rotation |
|---|---:|---:|---:|
| Frozen prefix / correlated | `0.972142493632` → `0.808149414991` | `0.776115805200` → `0.690190820239` | `0.776030431914` → `0.690177031310` |
| Frozen prefix / matched | `0.890656225217` → `0.808199050981` | `0.697655786844` → `0.690194233572` | `0.697593254167` → `0.690180210423` |
| `0000` witness / both arms | `0.901718973058` → `0.241183082441` | `0.417590402310` → `0.071499354217` | `0.417297926440` → `0.071495207813` |

The frozen-prefix correlated and matched detector TVs in this context are
`0.205669994071` and `0.205652994564`; the joint detector/logical TVs are
`0.209380205711` and `0.208447557386`. Witness detector TV is `0.828403331607`.
The Z/dark correlated-minus-matched contrast goes from `+0.078460018356` to
`-0.000003413333` for BP+OSD and from `+0.078437177746` to `-0.000003179113`
for BP+LSD. This is a formal convention-dependent sign change in the fixture;
the small negative entries are far below the predecessor contrast floor and
are not robust negative effects.

Over all 12 frozen contexts, frozen-prefix correlated detector TV ranges from
`0.051866897751` to `0.23420793013`, with maximum signed legacy-minus-rotation
rate differences `0.085924984960` (BP+OSD) and `0.085853400604` (BP+LSD).
The corresponding matched-control maxima are `0.027034622920` and
`0.025896839840`. The detector TV can be large when an aggregate event or
decoder rate is insensitive: for X/dark/\(p_1=1\), the correlated detector TV
is `0.060290953556` while the change in any detector is `2.93493e-5` and in
BP+OSD is `7.42186e-5`. With the continuation carried along, the maximum
correlated detector TV, joint TV and decoder discrepancy across both inputs
and all contexts are `6.561e-12`, `7.046e-12` and `3.560e-12`, respectively.

## Corrected representation specification and limits

1. **Identify physical coordinates first.** Declare node order, local bases
   (including changes of local basis in charge coordinates), truncation,
   ordered dressed basis, and the independently checked computational frame
   \(M=D V^\dagger W\) with the frozen phase convention \(D\). Report isometry,
   basis alignment and survival independently of the flag instrument.
2. **Register the additional measurement convention.** At the archived
   nominal embedding, use identity transport of the archived codec/instrument
   and replay the archived port/blocks and continuation to `1e-10`. Away from
   it, declare the complement transport, reference, domain and path policy,
   or define physically motivated positive local observables and their output
   instrument explicitly. The no-flag probability must equal dressed
   survival if this is declared a dressed flag model. The remaining effects
   must sum to \(Q\); report local support/order, live-qubit phase conventions,
   positivity, trace preservation, numerical residuals and complete pair
   marginals. An isolated-level measurement in bare local coordinates is a
   distinct observable choice and need not have no-flag effect \(P\).
3. **A continuous convention is possible but not unique.** The plane rotation
   above is only a fixture comparator. For an equal-dimensional anchor
   neighborhood with \(\|P-P_0\|<1\), a candidate is the unitary polar factor of
   \(S=PP_0+(I-P)(I-P_0)\), which carries \(P_0\) to \(P\). If this factor is
   \(U_P\), align the ordered frames by composing on the right with
   \(V_0(V_0^\dagger U_P^\dagger V)V_0^\dagger+(I-P_0)\), then use the adjoint
   of this transport before the archived codec. This construction gives the
   identity for the same ordered anchor and is only a local chart. Other
   continuous transports can differ on the complement; segmenting a path
   can rotate it further, and a different level truncation requires an
   explicitly checked common-space comparison. Record and test admissible
   path, step and convention alternatives; do not assume uniqueness from
   continuity.
4. **Keep the response model explicit.** Score flags and live states with a
   specified readout/reset/bridge hypothesis and frozen circuit and decoders.
   To verify pure gauge covariance, transform the instrument or continuation
   too. To measure semantic sensitivity, hold the BB8 continuation fixed and
   score both correlated and freshly pair-matched states. Preserve all
   failed guards and avoid assigning missing rates or calling a contrast sign
   robust under unresolved representation sensitivity.

This fixture uses no shots, pulse propagation, EM jobs or hardware
calibration. Its exact finite-model probabilities have no sampling interval
or seed; checks above are numerical tolerances. It measures neither a
spacing-dependent BB8 risk nor the size of an error on a physical endpoint;
it shows why passing CP/TP, computational map, and pair-match checks does not
establish the needed off-anchor flag semantics.

## Reproduce and use

Run at the repository root with the local E7R/E8V raw archives available:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  /home/aguilw/quantum-metal/.venv/bin/python scripts/diagnose_bb8_leakage_labels.py
```

The default bounded job emits JSON for the twelve frozen contexts and two
inputs (about 63 seconds in the recorded run; Python 3.11.16, NumPy 1.26.4,
Stim 1.16.0). Use `--context z dark 0` to select a single context. The JSON
includes every detector marginal, both arms' exact rates, signed legacy-minus-
rotation changes, numerical and common-continuation checks, and SHA-256
bindings for the read-only source chain. Inputs come from
`geometry_risk_archive.History.decoder_sources()` and `.context_sources()`;
`geometry_risk_exact.exact_context()` validates continuation and effects,
`geometry_risk_physics.process_states()` produces complete matched controls,
and `e7_sampler.exact_distribution()` and `geometry_risk_exact.joint_rate()`
give the joint cross-check. No predecessor archive was regenerated or edited.

Importable diagnostic entry points: `legacy_counterexample(epsilons=...)`,
`l3_fixture(epsilon) -> (W,V,B,d)`, `l3_completion(epsilon, reflected=False)`,
`same_endpoint() -> (ports,W,G,checks)` with `G` mapping rotation to legacy
coordinates, and `run_diagnosis(root=..., contexts=...) -> dict`.
