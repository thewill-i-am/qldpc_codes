# BB8 readiness after Campaign VII

The read-only intake was executed again in VII: **80, 120 and 160 µm** are
still `NOT_RUN`; **100 µm** is the accepted archived h2/p3 matrix with its
engineering veto and missing EM variants. h12/p3 describes the same layout
spacing with a different numerical extraction. Neither it nor the five
cross-pair Hamiltonian coefficients supplies additional physical points.
Both the prospective matrix authority and physical risk approval registries
are empty.

## First work on each genuine return

1. Preserve the original E9S `EXTRACTED` EM-only JSON and the independently
   delivered raw SHA-256, actual-voltage normalization, signed Maxwell matrix
   and SI inverse, ordered `[X0,D4,X1,D5]` terminals, solver/build, fixed stack
   and geometry/audit artifacts. Preserve the E9S numerical variation records
   separately. A template is not a candidate and a matching matrix shape is
   not provenance.
2. Check both lanes without propagation. A new matrix is immediately useful
   for intake; await its appropriate independent roles and matched EM variants
   before any numerical or physical admission.

```bash
PY=/home/aguilw/quantum-metal/.venv/bin/python
V2=scripts/run_bb8_production_calibration_v2.py
"$PY" -B scripts/bb8_joint_spacing_intake.py --compact

# MATRIX is the original repository-relative JSON from Dan; SHA is the
# independently supplied digest of its original bytes.
"$PY" -B scripts/bb8_joint_spacing_intake.py --matrix "$MATRIX" --matrix-sha256 "$SHA"
"$PY" -B scripts/run_bb8_geometry_risk.py --dry-run --matrix "$MATRIX"
"$PY" -B "$V2" dry-run --role training --matrix "$MATRIX" --matrix-sha256 "$SHA"
```

3. Run the fixed-waveform early feasibility screen under its own measured
   resource grant. Keep a failed gate diagnostic. If justified, separately
   register matrix-bound training, then freeze controls from the full arm
   before fresh full/no-parasitic replay. Both arms need their shared
   full-derived embedded preparation/readout and the same waveform and
   chronological phases. The V2 paired grid is L7/N22/.025 ns, L7/.0125 ns,
   L9/.025 ns and L9/.0125 ns; the fixed-control validation grid has its own
   historical definitions. See the exact benchmark, grant, freeze, role, and
   restart commands in the [production runbook](../BB8_2026-11-24_production-closure/DAN_RUNBOOK.md).
4. Rebuild each arm's own complete flagged pair marginals, and validate the
   representation, live phases, time/basis and crossed roles at that actual
   point. Test operational stationarity only in the registered one-window
   continuation; no arbitrary repeated-window product is admitted. Retain
   pointwise range and diagnostics even if engineering fails. No more local
   Monte Carlo tightens the unknown physical phase tolerance.
5. After independent authority and a passing endpoint chain, evaluate the
   sealed exact effects using the tested V2 join and approvals. Use the
   [pointwise contract](../BB8_2026-11-24_production-closure/risk/AGENT9_INTERFACE.md).
   Report the full and own-matched risks, the same-geometry physical
   no-parasitic ratio and other references with separate labels. Propagate the
   declared EM comparisons and do not turn unknown EM error into a zero
   margin. Evaluate factor two only pointwise against the registered physical
   reference; the ideal SI1000 and the 100 µm physical comparison are different.

**Stop condition:** unresolved input, physical, numerical or representation
evidence leaves its scope unadmitted. The existing BB8 calibration/risk
pipeline is ready to accept and screen genuine returns, not to guarantee a
passing point. No pre-EM physics rerun is required. Original BB72 runtime
metadata/counts or written professor feedback can be incorporated if received
without delaying intake. No sampled coefficient establishes a safe spacing.
