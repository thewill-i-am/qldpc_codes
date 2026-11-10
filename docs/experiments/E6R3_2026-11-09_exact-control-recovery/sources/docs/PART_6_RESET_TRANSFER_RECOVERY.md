# E6R3 — Exact-control recovery inside the authorized eight-hour total

E6R2 retained two complete full-arm L9 propagations, then closed at its
9000 s/job ceiling while L11 and the control fine trajectory were running. That
resource failure remains sealed; no scientific numerical failure is relabeled.

This prospective recovery uses only the **remaining** portion of the owner's
28800 active seconds. Its active ceiling is 28800 minus all E6R2 closed session
time, with 900 s reserved for analysis. The new per-job ceiling is 12000 s, also
bounded by the remaining aggregate allowance. The earlier per-job limit is not
retroactively changed. Completed L9 full-arm arrays are reused byte-for-byte,
with lineage and zero newly charged propagation seconds.

## Exact computational change

Only the already defined no-parasitic arm has all four cross-pair coefficients
identically zero. Its Hamiltonian is exactly `H01 tensor I + I tensor H23` at
every time, including drives/flux. Its propagator factorizes. Local modes,
energies and charge matrices are shared directly with the four-node system;
coupling coefficients are copied exactly. Full n^2-by-n^2 pair unitaries act on
the complete entangled n^4-by-25 prepared state. There is no product-state
assumption, computational truncation, RWA, Duffing approximation or replacement
of the full-arm Hamiltonian.

Before reference jobs, validate at L9 for 40 ns with carried absolute time and
frames: full-four-mode split versus factored identical split must agree within
2e-9 operator norm, and the sparse full-H versus tensor-sum residual must be
<=1e-10 Frobenius. Small complex-entangled-state/frame tests and a cross-coupling
rejection test precede registration. Thereafter constant pair segments use full
finite-pair eigensystems; driven/ramp segments retain the validated split.

## Registered recovery family

- Reuse two completed full-arm L9 configurations without repropagation.
- One full-arm L11 retry with the original four-node worker and physics.
- Three no-parasitic configurations at the original time/level points, using
  validated exact factorization.
- One full-size factorization validation job before admission of those jobs.
- Seven local definitions including two imported results; conservatively eleven
  cumulative definitions including E6R2's six. A further two-arm refinement pair
  cannot fit the original twelve-definition ceiling and is not admitted. If
  baseline numerical comparisons fail, retain that limitation.

All boundary hypotheses, first-block states, common rank25 basis, candidate
ranks/cutoffs and scientific tolerances are unchanged. No second-block output
trains the basis or selects new physical controls. Old and new method/source
records are retained. The final report must state cumulative active time and
both resource decisions. No extension beyond the owner's eight active hours,
automatic full G6, decoded QEC, commit or push is included.
