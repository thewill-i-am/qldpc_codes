# Completed rs02 h2/p3 extraction and convergence review

**OWNER-ACCEPTED FINAL NOMINAL EM SOLUTION (November 8, 2026).**

The owner explicitly accepted the h=2 um, p3 solution as accurate enough and final.
Further mesh/domain convergence work and the accuracy of h12/p3 are not acceptance
requirements for this selected input. The frozen downstream matrix is
[`data/em/bb8_glass_h2_p3_final.json`](../../../data/em/bb8_glass_h2_p3_final.json);
the decision is recorded in `owner_acceptance.json`. Proceed to the circuit and
Hamiltonian stage with this matrix. Historical diagnostic outcomes below remain
preserved; project acceptance does not relabel them as passing convergence proofs.

**Historical numerical assessment:** extraction and algebraic checks PASS;
static-basis diagnostic PASS; certified/full numerical G4 not established;
domain convergence NOT RUN. These are retained evidence, not additional work
required before using the owner-selected final solution.

This is a new owner-requested four-terminal extraction at 2 um near-edge size on rs-02.ecse.rpi.edu. All four solves converged in **151, 151, 150 and 150 iterations**, and the MPI launcher exited with code 0. Runtime was **62,372.93 s (17 h 19 min 33 s)**, reconstructed from the original launcher start and monitor handover. The run contains **1,694,016 nodes**, **9,734,934 tetrahedra** and **44,450,560 H1 p3 degrees of freedom**. Palace estimated 255.7G peak per node; the sampled summed-RSS peak after monitor handover was 255.75 GiB. These are distinct memory estimates; the original monitor's in-memory peak was not recovered.

The 12-hour cutoff was removed at the owner's request without restarting the solver. Original registration, initial sources and the handover amendment are preserved. The completion notification was acknowledged by ntfy on its first attempt. Previous h4 global-OOM and h5 cgroup-OOM attempts remain unchanged; no result was obtained from those failed attempts.

## Completed checks

| Check | Observed result | Criterion | Assessment |
|---|---|---|---|
| Four terminal solves / geometry / finite matrix / signs / positive energy and row sums | All passed; independently reread saved tables and solver log | Registered algebraic policy | PASS |
| Symmetry relative defect | 0 | <=1e-10 | PASS |
| Energy-voltage closure relative defect | 6.39e-13 | <=1e-10 | PASS |
| Inverse consistency relative defect | 2.15e-13 | <=1e-9 | PASS |
| Static basis plus charge-cutoff phase movement | 1.0498e-8 rad | <=0.001 rad | PASS |
| Minimum computational assignment weight | 0.997279 | >=0.5 | PASS |
| h12/p3 to h2/p3 maximum unintended conditional movement | 81.9592 Hz; 3.08979e-5 rad over 60 ns | Existing 0.005 rad allowance | WITHIN ALLOWANCE; not full mesh convergence |
| Original workstation mesh/order screen | Non-increasing raw h changes was false | Original registration | Historical FAIL preserved |
| Additional h2 mesh convergence | One much finer result, unequal mesh step and a different binary build | No new prospective gate was registered | NOT ESTABLISHED |
| Domain dependence | No new domain solves | Registered domain variations remain outstanding | NOT RUN |

The 0.005 rad allowance alone is not a sufficient observable-specific relative-precision claim; the earlier report already identifies this limitation. The additional h2 result does not retrospectively change any historical gate or tolerance.

## h12/p3 to h2/p3 comparison

The maximum signed-matrix movement in magnitude is **7.93186 fF**. Self capacitances move by up to **1.3410%**, and mutual entries by up to **4.4501%**, with h12 denominators. These are reported changes, not failures of an invented percentage tolerance. The maximum isolated f01 movement is **16.8758 MHz**, which is separate from the 81.9592 Hz unintended conditional-interaction change.

The p3 raw maximum conditional-frequency changes are 14.5517 Hz for 20->16 um, 33.9525 Hz for 16->12 um and 81.9592 Hz for 12->2 um. The final mesh step is 10 um rather than 4 um, and uses another binary build. These raw differences do not establish an asymptotic rate, a continuum limit, or mathematical divergence. There is no successful h4/h5 result to supply an intermediate comparison, nor a p2/p3 or vertical pair on the h2 mesh.

Direct normal-field self-charge estimates remain approximately **5.104%-5.106% below energy-derived self capacitances**, improved from approximately 10.50%-10.51% on h12/p3. This remains estimator disagreement, not a certified true-error estimate; no capacitance rescaling or correction was applied. Palace reported an error-indicator norm of 0.2446 with AMR disabled; the solve did not perform adaptive refinement or establish an estimator-driven tolerance.

## Comparison controls and evidence

The normalized Palace configuration matches the saved h12/p3 reference after removing output and mesh paths. Physical stack, geometry/material/terminal definitions, fine-band width, vertical layers, p3 order, six MPI ranks, one thread, Tol=1e-10, MaxIts=200, Jacobi estimator and disabled AMR are retained. Physics contracts and relevant analysis-source hashes match the saved workstation registration. Both logs identify Palace changeset **869ee5c**, but binary/dependency builds and host architectures differ. No same-mesh rs02/workstation bridge was executed; the reported cross-run differences therefore include that implementation change as well as mesh refinement.

The byte-preserved imported server result is `raw_result.json`; its hash matches server `closure.json`. A fresh local readback of all matrix tables and the solver log exactly reproduced the server diagnostics. `convergence_review.json` records comparison inputs/hashes and every criterion. `derived_static_analysis.json` contains newly computed static models with 3/4/5 retained levels and the 22-charge-cutoff check. `matrix_entries.csv` preserves all signed C, inverse-C, direct-flux entries and h-step differences; `comparisons.csv` summarizes each available p3 reference. The analysis uses the existing local venv without dependency changes; the prescribed old-machine venv is absent here.

Large mesh/field files remain in the remote ignored results directory. This completed numerical extraction and static sensitivity calculation do not establish hardware calibration, scheduled dynamics, a reduced fault channel, resolved spacing guidance or physical QEC risk. No stochastic sampling was performed; deterministic finite differences have no sampling confidence interval and are not certified error bounds. No successor PDE run was launched.

## Storage and repository policy

Measured on rs02 after completion: full raw run approximately 3.6 GiB; `export/` approximately 560 MiB (the mesh itself is 578,712,638 bytes, approximately 552 MiB); `postpro/` approximately 3.1 GiB. The compact local evidence record is approximately 300 kB before the owner-acceptance additions. The selected matrix artifact is approximately 3.1 kB. Sizes reported by `du` are allocated usage and rounded.

Both repositories already ignore `results/`, and no local `results/` files are tracked. Keep mesh and grid functions there. Commit the selected matrix, acceptance decision, compact tables/logs/provenance, configurations and source; keep a separate backed-up raw archive outside ordinary Git. Do not force-add bulk output or private ntfy configuration. Publication is separate from the scientific acceptance decision.
