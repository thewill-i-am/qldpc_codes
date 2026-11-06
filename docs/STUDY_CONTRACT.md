# BB8 Study Contract — Software Baseline

**Scope fixed:** BB [[8,2,2]] only. **Active part:** Part 1 / E1.

## 1. Frozen baseline conventions

- Orders (2,2), A=1+x, B=1+y; Hx=[A|B], Hz=[Bᵀ|Aᵀ].
- Data q0–q7 = h00, h01, h10, h11, v00, v01, v10, v11.
- Four X checks and four Z checks; ancillas 8–11 and 12–15 respectively.
- The logical basis is the four symplectic rows in the preserved reference
  `qualification/code.json`, ordered X0, X1, Z0, Z1; each row is [X support | Z support].
- The primary experiment prepares/reads X memory, measures two logical observables,
  and runs three syndrome-extraction rounds. Z memory is retained for validation.
- X-check CNOT direction is ancilla→data; Z-check direction is data→ancilla.
  The four-layer concurrency/order is fixed by the preserved `schedule.json`.
- A shot fails if the decoder prediction differs from either sampled logical
  observable. pL is the failure probability per complete three-round experiment,
  not a per-round rate and not a postselected rate.
- SI1000 p=0.001 is the primary baseline. Physical/layout-derived faults are absent.
- BP+OSD is primary. BP+LSD is a separate robustness arm. Depolarizing noise with
  BP+OSD is descriptive and is not a matched physical-noise model.
- Full constructor and effective decoder settings are preserved in
  `qualification/decoders.json`: product-sum BP, 80 iterations, parallel, OSD_0/order 0.

## 2. Timing, units and identities

The 165 ns syndrome round and 530 ns three-round/readout convention are sourced
simulation settings, not measured BB8 device timing. SI1000 probabilities are
fixed independently. No physical gate implementation or stack is adopted here.

Data/check IDs, row indices, circuit instruction positions and logical-observable
indices are distinct. Circuit observables are identified by their preparation
and final-readout `OBSERVABLE_INCLUDE` entries; the local runner exports that map.
Physical objects and coupling mechanisms will receive separate IDs in later parts.

Geometry lengths, capacitances, angular rates, durations and probabilities must
carry units or explicit dimensionless labels. No mapping from capacitance or
spacing to Pauli probability is defined by this software contract.

## 3. Registered local reproduction

The executable protocol is `configs/bb8_baseline.json`. It is written before
new local baseline sampling and is frozen into the run record at registration.

- Two fixed 20,000-shot seeds for each of three arms: 120,000 total shots.
- Reuse the historical seeds and report exact agreement, if observed, separately.
- Pointwise two-sided 95% Wilson intervals for each estimate.
- Within-arm absolute difference between the two seeded estimates ≤0.01.
- Same-arm/same-seed absolute difference from the historical estimate ≤0.01.
  This additional local adoption criterion is declared before new sampling;
  it is a compatibility gate, not a significance test.
- Both retained local builds must match all 17 historical qualification artifacts.
- No result-dependent stopping, decoder tuning or post-result tolerance changes.

Record source commit/worktree state, all local input/source hashes, environment,
commands, logs, checks and metrics. New outputs use unique ignored run folders;
small canonical checks, metrics and completion notes are retained in documentation.

## 4. Scope of reuse and downstream decisions

Only the corrected BB8 software baseline and its reproduction records are
imported from the earlier project. The snapshot does not import geometry,
electromagnetic, quantum-dynamics, embedding or repair studies. A historical
hardware-scope disclaimer is retained for byte integrity; it is not a physical
contract for this study. The old record validator is not imported or claimed
as rerun; this project uses explicit local validation with recorded provenance.

William owns later hardware/EM choices; Dan owns baseline/injection/decoder
integration; both review channel validation and statistics. Native gates,
physical materials, geometry, channel reduction, correlated-noise grids and
spacing interpretation remain undecided and do not block software-baseline
reproduction. They must be specified and validated before the corresponding
scientific stages. No larger-code benchmark is required.
