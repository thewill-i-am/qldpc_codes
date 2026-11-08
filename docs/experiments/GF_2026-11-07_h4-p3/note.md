# Requested 4 um glass-stack p3 attempt

**Outcome: FAIL_KERNEL_OOM.**

This is a new owner-authorized local mesh rebuild and resource-feasibility attempt. The prior 0.5 um planar preflight was too large; the owner then selected 4 um. Historical GC/GP3/workstation results remain unchanged.

The near-edge mesh length changes from 12 to 4 um. The 20 um fine-band width, 250 um far size, original vertical layers, physical stack, numerical exterior, terminals, material parameters, EJ and static Hamiltonian are fixed. The actual Palace configuration retains p3, six MPI ranks, one thread per rank, Tol=1e-10, MaxIts=200, Jacobi estimator and AMR off.

The exact column-topology forecast is 486,936 mesh vertices, 2,794,224 tetrahedra and 12,764,710 global H1 p3 DoF. Linear H1 scaling of measured h12/p3 cost suggests 75.84 GiB summed RSS and 6025 s; these are illustrative planning scenarios, not bounds. Available host RAM was about 43 GiB. The owner-authorized attempt is monitored with a 50 GiB aggregate RSS limit and a 2 GiB host available-memory reserve.

The attempt did not produce an admitted complete result: `Kernel global out-of-memory killer terminated Palace rank 1447441 at 2026-11-07 08:04:20 America/New_York (13:04:20 UTC), during multigrid/operator assembly. No terminal solve or complete capacitance matrix. Controller and notification watcher also exited; software resource monitor did not stop the attempt before kernel intervention.`.

Any partial fields and terminal outputs remain raw diagnostics. They are not a completed capacitance extraction or convergence conclusion. No automatic mesh or solver substitution follows.

Large meshes and fields remain in the matching ignored results/glass_convergence directory. Compact registration, audit, solver logs, configuration, source snapshots and result hashes are preserved here. Sampled summed RSS counts shared pages per process and is not unique physical memory or a certified peak. No stochastic sampling or physical-QEC validation is claimed. The requested old-machine venv is absent; the existing repository venv is used without additional dependency changes.
