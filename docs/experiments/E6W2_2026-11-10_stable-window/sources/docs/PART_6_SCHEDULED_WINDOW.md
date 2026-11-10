# E6W — Scheduled BB8 window and operational matched-marginal loop

This registered saved-state experiment replaces only the first-layer local
edges X0->D4 and X1->D5 in the frozen three-round X/Z BB8 circuits. The other
three interaction layers remain before the real ancilla measurement; reset and
preparation remain at the actual next-round boundary. No terminal motif reset
is moved into the syndrome schedule. All SI1000 channels remain at their saved
locations, exactly once. This is closed-H local dynamics plus a frozen ideal
external circuit/noise boundary, not a new physical-duration decoherence model.

## Interface and declared hypotheses

The input is the frozen four-logical-qubit dressed embedding. At the output, a
specified canonical unitary coordinate completion carries that embedding into
binary logical coordinates, with the already frozen computational output frame.
This convention is **not** a physical undressing operation or calibrated
isolated-level readout. Local leakage flags are local to the declared completed
logical frame. The E6R3 terminal readout instrument is not reused as though it
could measure ancillas after the first layer.

Outside the modeled four-mode block, ideal logical gates have two predeclared
extensions: skip a CNOT if either participant is leaked (`dark`), or fully
randomize the nonleaked participant if exactly one is leaked (`randomize`).
Leaked measurements assign bit one with probability 0/.5/1, followed by the
original measurement-bit noise. No hypothesis is selected as hardware truth.
Two-qubit SI1000 noise with one leaked participant has its exact live-leg
depolarizing marginal 4p/5; it is neither dropped nor applied twice.

For each initial four-mode flag sector, the continuation is a Clifford/Pauli
noise circuit on the live qubits. A leaked ancilla produces its declared readout
record and becomes live only at its real reset. Data flags survive until final
readout. This permits exact Heisenberg evaluation with no trajectory sampling.

## Reduction and independent control

The candidate loop first tests a population-only interface, retaining failure.
It then tests coherent computational blocks with four local leakage flags. The
full multilevel reference is contracted independently into sector observables;
the reduced process uses positive sector Choi blocks. The local-flag reduction
is exact only for the declared block-diagonal continuation/readout algebra.
Record a comp/leak inter-sector coherence lower-bound witness separately; a
failed full-state claim is not repaired by passing endpoint observables.

The prefix at the first CX layer is verified to be a product preparation on
the four logical inputs. For each fixed preparation, construct two **linear
CPTP pair channels** by fixing the other pair's input and tracing its output.
Their product matches complete pair output density matrices at the insertion
interface. Choi positivity/trace preservation and operational state marginals
are checked. The control is not a state replacement channel, not the
no-parasitic Hamiltonian arm, and not a universal matched-marginal process for
other spectator preparations. Final detector singles may differ after later
interactions; that is not a failure of insertion-site marginal matching.

## Observables and admission

- Frozen three-round X and Z memories, all 16 detector singles and 120 pairs,
  two raw logical parity events and their union, plus first-readout singles/pair.
- Four unnormalized two-data-qutrit states conditioned on the first two records,
  evaluated after the actual next-round reset/H. They describe the flagged
  block-diagonal algebra, not all comp/leak coherences of a physical data state.
- Absolute event/CQ tolerance 1e-3; observed time/basis variation <=2e-4; CP,
  codec and marginal guard 1e-9. Existing 20% resolved-contrast criterion above
  4e-4 is retained. Identity and deterministic Pauli responses must independently
  recover the frozen Stim DEM within 1e-10.
- Report extension/readout sensitivity. A spread above 1e-3 means the result is
  hypothesis-sensitive, even if each conditional reduction passes. It does not
  identify an actual hardware response or authorize unconditional physical QEC.

## Bounded execution

Six saved-state process jobs and twelve circuit-context jobs; at most 24 jobs,
3600 active seconds, 900 s/job, 256 MiB raw output, two one-thread workers and
8 GiB aggregate ceiling. Register sources, input hashes and the complete family
before execution. Preserve old artifacts. Stop after the declared finite loop
or a resource/interface limitation. No new physical propagation, hardware fit,
Monte Carlo, decoded logical rate, budget extension, commit or push is included.
