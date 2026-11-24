# Agent 9: bounded performance measurements

Inputs: accepted archived h2/p3 capacitance and diagnostic archived h12/p3
capacitance, frozen ML controls as recorded in the sealed h12 follow-up
registration, charge cutoff 22. Probe the `full` and `no_parasitic` Hamiltonians
at the registered `reference` (L9, 0.00625 ns), `time` (L9, 0.0125 ns) and
`basis` (L11, 0.0125 ns) roles. Use the full-arm idle dressed embedding as the
shared input convention. Measure 0.125 ns windows at the center of the first
microwave pulse and first rising CZ ramp, including setup and readout of the
split kernel; report three timings per window. Measure construction of the
first 128-vector stationary spectrum at the first CZ hold and a cache hit;
do not use this probe to authorize stationary evolution. Try concatenating
two 16-column inputs to the same microwave window at the same role and
compare against repeated propagation with a shared worker cache.

For the exact decoder evaluator, use archived nominal `reference` endpoint
states from both arms, with their original ideal and matched-marginal bundles.
Use the X/dark/0 and Z/randomize/0.5 contexts and both archived decoders. Time
ten blocks of 30 calls on those two fixed workloads, including state trace
and positivity guards and exact probability checks. Time preparation
separately. Validate against the upstream evaluator and sealed per-arm joint
distributions at absolute error <1e-10. The exact contraction benchmark uses
the archived interface convention; it cannot qualify a transported codec.

Each process has a 90 s alarm, one numerical thread and a 2 GiB hard address
space cap (or tighter inherited cap). Run sequentially. Stop/mark incomplete
on deadline, OOM, failed source integrity or numerical guard. Use the existing
1e-9 isometry guard, <1e-10 absolute physical batching comparison, and no
truncation, normalization repair, probability clipping or change to NP norms.
No complete motif, new shots, EM attempt or change to an upstream kernel.

Bounded retry rule: following the h2/full/basis timeouts, a separate
`--split-only` invocation may omit the stationary spectrum build, but never
raise the deadline or memory cap. Retain the omitted stationary measurement as
missing.
