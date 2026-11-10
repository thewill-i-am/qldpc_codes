# E8A — Registered fixed-control coupling-coefficient sweep

After E7 closure/commit, this first E8 family varies the actual cross-pair
Hamiltonian coefficients, not the E7C software channel-mixture parameter s.
Use scales 0/.25/.5/.75/1 with
`H_a=H_no_parasitic+a*(H_full-H_no_parasitic)`. Keep all diagonal charging
energies, two intended interactions, EJ, charge cutoff22, isolated modes,
calibrated pulses, absolute carrier/frame convention and nominal full-arm input
embedding fixed. For 0<=a<=1 the inverse coefficient matrix remains positive
definite by convexity of the block-diagonal and full endpoints. Derived nodal
matrices are diagnostics, not new EM/geometry evidence or a spacing map.

## Physical family and evidence reuse

Reuse both already validated endpoint processes at L9 dt=.0125/.00625 and L11
dt=.0125. New full multilevel charge-H propagation runs one motif at each of
.25/.5/.75 and those three settings: nine jobs. There is no Duffing/RWA/ZZ-only
substitution, reset, projection or conditional-state repair during propagation.
The same shared nominal embedding is loaded from the sealed first-block
references; it is not recomputed for each coupling strength.

Construct the same stable canonical logical-coordinate/flag process used by
corrected E7. For both memory preparations, derive fresh linear CPTP pair
controls with fixed spectator inputs and verify their operational marginals.
Apply all twelve frozen E7 decoded-failure POVMs and exact baseline decoder
tables. E7C tested these continuation operators on arbitrary live-core states;
the E6W cross-sector record correction remains in force. The new physical
input/output states still require pointwise numerical validation.

## Decisions and stopping

At each new scale compare decoded logical-risk time/basis variation against
2e-4; isometry and channel/marginal guards remain 1e-9. If time fails, permit
one additional L9 dt=.003125 job at that scale, at most three in total. Retain
basis, numerical and interface failures and restrict any conclusion accordingly.
Full/control nominal endpoint rates must reproduce E7 within 1e-10.
Keep the existing 4e-4 resolved-contrast floor and 20% relative criterion:
report a scale-versus-zero contrast as working numerically resolved only if
the summed observed time/basis variations at both points meet that fraction.
Sub-floor or reference-margin-limited differences remain explicitly unresolved;
an exact finite-model point value is not itself a hardware uncertainty bound.

Report rates for the complete and matched-independent processes over every
scale, basis and leakage hypothesis, pL(a)/pL(0) using the **physical no-parasitic
endpoint**, and pL(a)/pL(ideal) separately. Search only the registered finite
points for a factor-two crossing; retain absent/unresolved crossings. Do not
assume the resulting channel or risk is affine in a, or interpolate geometry
or a physical threshold between points. Preserve E7's Monte Carlo intervals
as their original cohort; new exact rates have model/numerical qualifications,
not fabricated shot counts or confidence intervals.

Limits: 12 new jobs, 7200 s/job, 14400 active seconds, 256 MiB raw output; two
single-thread workers and 8 GiB aggregate ceiling. Reserve 180 s for final
analysis. Stop at the fixed family, a concrete limitation or any cap. No
automatic extension, new EM, waveform retuning, decoder change, hardware-risk
claim, push or further commit is part of this family.
