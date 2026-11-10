# E7C — Sector, semantic-wire and convex-channel closure audit

This prospective audit protects the corrected record interface before the E7
checkpoint. It preserves all E7P/E7R evidence, physics, decoder, hypotheses,
seeds and original 50000-shot final cohorts.

## Registered family

Twelve contexts (X/Z memory, dark/randomize bridge, leaked-readout 0/.5/1), all
sixteen sectors and two synthetic coherent state families per sector. Every
sector is tested at unit trace, so a rare physical probability cannot hide a
record-index bug. Check all raw record singles, registered event parity masks
and 64 fixed random parities against independent Heisenberg pullback.
Characteristic operators on the complete live-core Hilbert space are also
compared, so the selected record-query checks cover arbitrary live-core states.

Randomly permute all internal wires while retaining the sixteen physical labels.
The same measurements must convert identically, the actual reset boundaries
must remain intact, and both raw-record characters and conditioned flagged-data
states must be invariant. Equal-weight mixtures give every sector probability
1/16. The legacy unaligned contraction remains a diagnostic, not a valid model.

For every context and four physical/control arms, evaluate
`E_s=(1-s)E_ideal+s E_arm` at s=0/.1/.25/.5/.75/.9/1. This is a convex mixture of
complete channels, **not Hamiltonian coupling scaling or amplitude interpolation**.
Mix unnormalized sector blocks, preserving their probabilities. Compare:

1. The fixed decoder's full coherent failure POVM.
2. A reconstructed full 2^18 detector/logical distribution, recomputing the
   no-leak conditional Born probabilities from the mixed density and carrying
   the independently computed nonzero-sector Fourier response.
3. The saved original endpoint joint distributions and affine endpoint rate.
4. Raw-record characteristic and total flagged-probability affine laws.

In dark/unbiased X/Z contexts, additionally sample 4096 shots per method at
s=.25/.5/.75 for each arm: direct density-mixture sampling versus an independent
global ideal/physical channel-branch draw. Record all raw measurements, flags,
seeds and counts. Use a predeclared simultaneous Hoeffding sanity bound with
family false-alarm .001; exact gates are 1e-10. CDF roundoff remains <=1e-9.
Diagnostic shots are separate from E7R's original final cohort and uncertainty.

## Resources and stopping

Twelve process jobs, 900 s/job, 3600 active seconds, 256 MiB raw output, two
one-thread workers, 8 GiB aggregate ceiling. Register hashes and the entire
family before execution. Stop on a failed gate, a resource cap or fixed-family
completion. Export compact evidence and independently verify it before commit.
No new Hamiltonian propagation, decoder training, hardware calibration or
physical coupling grid is part of this software closure.
